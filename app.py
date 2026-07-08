import os
import json
import pickle
import secrets
import time
import numpy as np
from flask import Flask, render_template, request, session, redirect, url_for, flash, send_file
from werkzeug.utils import secure_filename
from utils.ocr import extract_marks_from_file, KEYWORDS, _detect_doc_type, validate_doc_type
from utils.test_generator import generate_test, calculate_scores
from utils.practice_generator import generate_practice_questions
from utils.company_engine import evaluate_all_companies
from utils.job_api import fetch_jobs
from database import (init_db, save_student, save_result, get_all_results,
                       get_result_by_id, get_prediction_history, get_db_stats)
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_CENTER, TA_LEFT
import tempfile

# ── Startup OCR check ──────────────────────────────────────────────────────────
try:
    import pytesseract
    print("[STARTUP] Tesseract version:", pytesseract.get_tesseract_version())
except Exception as e:
    print(f"[STARTUP] Tesseract not reachable: {e}")
    print("[STARTUP] OCR will be unavailable. Install Tesseract from https://github.com/UB-Mannheim/tesseract/wiki")

app = Flask(__name__)
# Fixed secret key — using secrets.token_hex at startup is fine for dev,
# but a rotating key invalidates sessions on every restart.
# Use a stable key so sessions survive the submit_test → /result redirect.
app.secret_key = os.environ.get('FLASK_SECRET_KEY', 'sprint2-stable-secret-key-do-not-change')

UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'pdf', 'jpg', 'jpeg', 'png'}
ADMIN_USER = 'admin'
ADMIN_PASS = 'admin123'

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

os.makedirs(os.path.join(UPLOAD_FOLDER, 'marks'), exist_ok=True)
os.makedirs('session_store', exist_ok=True)  # server-side question store
init_db()


# ── Server-side question store (avoids 4 KB cookie limit) ─────────────────────
def _store_questions(sid, comm_q, apt_q):
    """Write full question data to a server-side JSON file."""
    try:
        path = os.path.join('session_store', f'{sid}.json')
        with open(path, 'w', encoding='utf-8') as f:
            json.dump({'comm': comm_q, 'apt': apt_q}, f)
    except Exception as e:
        print(f'[STORE] Failed to write questions: {e}')


def _load_questions(sid):
    """Read full question data from server-side JSON file."""
    try:
        path = os.path.join('session_store', f'{sid}.json')
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception as e:
        print(f'[STORE] Failed to read questions: {e}')
    return None


def _delete_questions(sid):
    """Remove server-side question file after submission."""
    try:
        path = os.path.join('session_store', f'{sid}.json')
        if os.path.exists(path):
            os.remove(path)
    except Exception:
        pass


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def load_models():
    try:
        with open('models/placement_model.pkl', 'rb') as f:
            placement = pickle.load(f)
        with open('models/salary_model.pkl', 'rb') as f:
            salary = pickle.load(f)
        
        # Validate model structure
        if 'model' not in placement or 'scaler' not in placement:
            raise Exception("Invalid placement model file - missing model or scaler")
        if 'model' not in salary or 'scaler' not in salary:
            raise Exception("Invalid salary model file - missing model or scaler")
        
        # Validate model types (ensure RandomForest, not DecisionTree)
        from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
        if not isinstance(placement['model'], RandomForestClassifier):
            raise Exception(f"Expected RandomForestClassifier, got {type(placement['model'])}")
        if not isinstance(salary['model'], RandomForestRegressor):
            raise Exception(f"Expected RandomForestRegressor, got {type(salary['model'])}")
        
        print(f"[MODEL] Successfully loaded compatible models")
        print(f"[MODEL] Placement model: {type(placement['model']).__name__}")
        print(f"[MODEL] Salary model: {type(salary['model']).__name__}")
        
        return placement, salary
    except Exception as e:
        print(f"[MODEL] Error loading models: {e}")
        return None, None


def compute_derived(tenth, twelfth, degree, comm_score, apt_score):
    average_marks = round((tenth + twelfth + degree) / 3, 2)
    skill_score   = round((comm_score + apt_score) / 2, 2)
    profile_score = round(0.6 * average_marks + 0.4 * skill_score * 10, 2)
    return average_marks, skill_score, profile_score


def predict_employability(tenth, twelfth, degree, comm_score, apt_score):
    placement_data, salary_data = load_models()
    average_marks, skill_score, _ = compute_derived(tenth, twelfth, degree, comm_score, apt_score)
    X = np.array([[tenth, twelfth, degree, comm_score, apt_score]])

    if placement_data is None:
        placed = average_marks >= 65 and skill_score >= 5
        salary = round(3 + (average_marks - 65) * 0.1 + skill_score * 0.2, 2) if placed else 0
        confidence = min(95, max(50, int(average_marks * 0.6 + skill_score * 4)))
        return "YES" if placed else "NO", max(salary, 0), confidence

    scaler   = placement_data['scaler']
    X_scaled = scaler.transform(X)
    placed_prob = placement_data['model'].predict_proba(X_scaled)[0]
    placed      = placement_data['model'].predict(X_scaled)[0]
    confidence  = round(max(placed_prob) * 100, 1)

    salary = 0.0
    if placed == 1:
        salary = round(float(salary_data['model'].predict(X_scaled)[0]), 2)
        salary = max(2.0, salary)

    return ("YES" if placed == 1 else "NO"), salary, confidence


def get_career_recommendations(comm_score, apt_score):
    careers = []
    if apt_score > 7 and comm_score > 7:
        careers.append({"title": "Data Analyst / Business Analyst",
                        "icon": "📊", "reason": "Strong in both aptitude and communication"})
    if apt_score > 7:
        careers.append({"title": "Software Developer",
                        "icon": "💻", "reason": "High aptitude score suits technical roles"})
    if comm_score > 7:
        careers.append({"title": "HR / Management",
                        "icon": "🤝", "reason": "Excellent communication skills"})
    if apt_score > 5:
        careers.append({"title": "Systems Analyst",
                        "icon": "🔍", "reason": "Good logical reasoning ability"})
    if not careers:
        careers.append({"title": "Explore Entry-Level Roles",
                        "icon": "🌱", "reason": "Build skills to unlock more career paths"})
    return careers


def get_learning_path(tenth, twelfth, degree, comm_score, apt_score):
    path = []
    avg = (tenth + twelfth + degree) / 3
    if avg < 60:
        path.append({"area": "Academics", "action": "Improve academic fundamentals — focus on core subjects",
                     "priority": "High", "icon": "📚"})
    if comm_score < 5:
        path.append({"area": "Communication", "action": "Improve communication — join speaking clubs, read daily",
                     "priority": "High", "icon": "💬"})
    elif comm_score < 7:
        path.append({"area": "Communication", "action": "Enhance communication with group discussions and writing",
                     "priority": "Medium", "icon": "💬"})
    if apt_score < 5:
        path.append({"area": "Aptitude", "action": "Practice aptitude daily — logical reasoning and quantitative math",
                     "priority": "High", "icon": "🧠"})
    elif apt_score < 7:
        path.append({"area": "Aptitude", "action": "Solve timed mock tests to improve speed and accuracy",
                     "priority": "Medium", "icon": "🧠"})
    path.append({"area": "Certifications", "action": "Complete an online certification in your target domain",
                 "priority": "Medium", "icon": "🏆"})
    path.append({"area": "Projects", "action": "Build 2–3 portfolio projects to showcase to recruiters",
                 "priority": "Medium", "icon": "🛠️"})
    return path


def get_suggestions(placement, tenth, twelfth, degree, comm_score, apt_score):
    tips = []
    avg = (tenth + twelfth + degree) / 3
    if avg < 65:
        tips.append("Focus on improving your academic performance — aim for 65%+ overall.")
    if comm_score < 5:
        tips.append("Communication needs work — practice writing, reading, and speaking daily.")
    elif comm_score < 7:
        tips.append("Good communication! Push further with group discussions and presentations.")
    if apt_score < 5:
        tips.append("Aptitude is low — practice logical reasoning and math problems daily.")
    elif apt_score < 7:
        tips.append("Decent aptitude — solve more puzzles and timed mock tests to improve.")
    if placement == "NO":
        tips.append("Consider internships and certifications to boost your employability profile.")
        tips.append("Build projects and contribute to open-source to strengthen your resume.")
    else:
        tips.append("Great profile! Apply to top companies and prepare for technical interviews.")
        tips.append("Keep upskilling with industry-relevant certifications.")
    return tips


def get_explanations(placement, tenth, twelfth, degree, comm_score, apt_score):
    reasons = []
    avg = (tenth + twelfth + degree) / 3
    if avg >= 70:
        reasons.append("Strong academic record improved your placement chances.")
    elif avg >= 60:
        reasons.append("Average academics — borderline for most recruiters.")
    else:
        reasons.append("Low academic scores reduced your placement chances significantly.")
    if comm_score >= 7:
        reasons.append("Strong communication skills boosted your profile.")
    elif comm_score < 5:
        reasons.append("Low communication score negatively impacted your result.")
    if apt_score >= 7:
        reasons.append("Good aptitude score strengthened your candidacy.")
    elif apt_score < 5:
        reasons.append("Weak aptitude score pulled down your overall assessment.")
    reasons.append("Combined profile meets the employability threshold." if placement == "YES"
                   else "Combined profile did not meet the employability threshold.")
    return reasons


# ─── ROUTES ────────────────────────────────────────────────────────────────────

@app.route('/')
def home():
    session.clear()
    return render_template('home.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        name        = request.form.get('name', '').strip()
        roll_number = request.form.get('roll_number', '').strip()
        if not name or not roll_number:
            flash('Please enter both name and roll number.', 'error')
            return render_template('login.html')
        
        # Clear any previous session data to prevent duplicates
        session.clear()
        
        student_id = save_student(name, roll_number)
        session['student_id']   = student_id
        session['student_name'] = name
        session['roll_number']  = roll_number
        return redirect(url_for('upload'))
    return render_template('login.html')


@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        if (request.form.get('username') == ADMIN_USER and
                request.form.get('password') == ADMIN_PASS):
            session['is_admin'] = True
            return redirect(url_for('admin_dashboard'))
        flash('Invalid admin credentials.', 'error')
    return render_template('admin_login.html')


@app.route('/admin')
def admin():
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/dashboard')
def admin_dashboard():
    if not session.get('is_admin'):
        return redirect(url_for('admin_login'))
    results = get_all_results()
    return render_template('admin_dashboard.html', results=results)


@app.route('/admin/logout')
def admin_logout():
    session.pop('is_admin', None)
    return redirect(url_for('admin_login'))


@app.route('/admin/history')
def admin_history():
    if not session.get('is_admin'):
        return redirect(url_for('admin_login'))
    history = get_prediction_history()
    stats   = get_db_stats()
    return render_template('admin_history.html', history=history, stats=stats)


@app.route('/admin/record/<int:result_id>')
def admin_record(result_id):
    if not session.get('is_admin'):
        return redirect(url_for('admin_login'))
    record = get_result_by_id(result_id)
    if not record:
        flash('Record not found.', 'error')
        return redirect(url_for('admin_dashboard'))
    return render_template('admin_record.html', record=record)


@app.route('/upload', methods=['GET', 'POST'])
def upload():
    if not session.get('student_id'):
        return redirect(url_for('login'))

    if request.method == 'POST':
        marks  = {}
        errors = []
        fields = [
            ('tenth_file',   '10th'),
            ('twelfth_file', '12th'),
            ('degree_file',  'degree'),
        ]
        for file_field, label in fields:
            file = request.files.get(file_field)
            if not file or not file.filename or not allowed_file(file.filename):
                errors.append(f"Please upload a valid image/PDF for {label} marksheet.")
                continue

            filename = secure_filename(file.filename)
            path = os.path.join(UPLOAD_FOLDER, 'marks', filename)
            file.save(path)

            pct, ocr_text, err = extract_marks_from_file(path)
            print(f"[OCR] {label}: pct={pct}")

            # Hard fail only when OCR returned nothing at all
            if pct is None and err:
                errors.append(f"Could not read {label} marksheet: {err}")
                continue

            # Accept partial OCR — if pct is 0, prompt manual entry fallback
            if pct is None or pct == 0:
                manual_key = f"{label.replace('th','').replace('degree','deg')}_manual"
                manual_val = request.form.get(manual_key, '').strip()
                if manual_val:
                    try:
                        pct = float(manual_val)
                        if not (0 <= pct <= 100):
                            raise ValueError
                    except ValueError:
                        errors.append(f"Invalid manual percentage for {label}.")
                        continue
                else:
                    errors.append(
                        f"Could not extract marks from {label} marksheet automatically. "
                        f"Please enter the percentage manually in the field provided."
                    )
                    continue

            # ── Document type validation (hard block on mismatch) ──────────
            validation = validate_doc_type(ocr_text, label)
            if not validation["is_valid"]:
                errors.append(f"❌ {validation['reason']}")
                continue

            marks[label] = pct

        if errors:
            return render_template('upload.html', errors=errors)

        session['tenth']   = marks['10th']
        session['twelfth'] = marks['12th']
        session['degree']  = marks['degree']

        comm_q, apt_q = generate_test()
        # Do NOT store full questions in the cookie — they are 9+ KB and overflow
        # the 4 KB Flask session cookie limit. Store server-side instead.
        sid = session.get('student_id', 'anon')
        _store_questions(sid, comm_q, apt_q)
        # Keep only the answer key in the cookie (~1 KB)
        session['test_answers_key'] = {
            'comm': [q['answer'] for q in comm_q],
            'apt':  [q['answer'] for q in apt_q],
        }
        session['test_questions_slim'] = {
            'comm': [{'q': q['q']} for q in comm_q],
            'apt':  [{'q': q['q']} for q in apt_q],
        }
        session.modified = True
        return redirect(url_for('test'))

    return render_template('upload.html', errors=[])


@app.route('/test', methods=['GET', 'POST'])
def test():
    # Accept either the old cookie key or the new slim key
    has_questions = (
        'comm_questions' in session
        or 'test_answers_key' in session
        or _load_questions(session.get('student_id', 'anon')) is not None
    )
    if not has_questions:
        return redirect(url_for('upload'))

    sid = session.get('student_id', 'anon')

    if request.method == 'GET':
        if 'test_start_time' not in session:
            session['test_start_time'] = int(time.time())

        # Load full questions from server-side store
        stored = _load_questions(sid)
        if stored:
            comm_q = stored['comm']
            apt_q  = stored['apt']
        elif 'comm_questions' in session:
            # Legacy: migrate from cookie to server-side store
            comm_q = session['comm_questions']
            apt_q  = session['apt_questions']
            _store_questions(sid, comm_q, apt_q)
            # Remove bulky data from cookie now
            session.pop('comm_questions', None)
            session.pop('apt_questions',  None)
        else:
            return redirect(url_for('upload'))

        # Keep only slim data in cookie
        session['test_answers_key'] = {
            'comm': [q['answer'] for q in comm_q],
            'apt':  [q['answer'] for q in apt_q],
        }
        session['test_questions_slim'] = {
            'comm': [{'q': q['q']} for q in comm_q],
            'apt':  [{'q': q['q']} for q in apt_q],
        }
        # Remove any leftover bulky keys
        session.pop('comm_questions', None)
        session.pop('apt_questions',  None)
        session.modified = True

        return render_template('test.html', comm_questions=comm_q, apt_questions=apt_q)

    return redirect(url_for('submit_test'))


@app.route('/result')
def result():
    print("[RESULT] Route hit — checking session keys:", list(session.keys()))

    required = ['tenth', 'twelfth', 'degree', 'comm_scaled', 'apt_scaled']
    missing  = [k for k in required if k not in session]
    if missing:
        print(f"[RESULT] Missing session keys: {missing} — redirecting to home")
        flash('Session expired or incomplete. Please start over.', 'error')
        return redirect(url_for('home'))

    try:
        tenth   = float(session['tenth'])
        twelfth = float(session['twelfth'])
        degree  = float(session['degree'])
        comm    = float(session['comm_scaled'])
        apt     = float(session['apt_scaled'])

        # Safe reads for raw scores — default to 0 if somehow missing
        comm_raw = int(session.get('comm_raw', 0))
        apt_raw  = int(session.get('apt_raw',  0))

        print(f"[RESULT] Scores: comm_scaled={comm}, apt_scaled={apt}, comm_raw={comm_raw}, apt_raw={apt_raw}")

        placement, salary, confidence = predict_employability(tenth, twelfth, degree, comm, apt)
        print(f"[RESULT] Prediction Generated: placement={placement}, salary={salary}, confidence={confidence}")

        average_marks, skill_score, profile_score = compute_derived(tenth, twelfth, degree, comm, apt)
        suggestions   = get_suggestions(placement, tenth, twelfth, degree, comm, apt)
        explanations  = get_explanations(placement, tenth, twelfth, degree, comm, apt)
        careers       = get_career_recommendations(comm, apt)
        learning_path = get_learning_path(tenth, twelfth, degree, comm, apt)

        company_results      = evaluate_all_companies(tenth, twelfth, degree, apt, comm)
        eligible_companies   = [c for c in company_results if c['status'] == 'Eligible']
        partial_companies    = [c for c in company_results if c['status'] == 'Partially Eligible']
        ineligible_companies = [c for c in company_results if c['status'] == 'Not Eligible']

        is_eligible        = apt >= 6 and comm >= 6 and salary > 4
        eligibility_status = 'Eligible' if is_eligible else 'Not Eligible'
        suggested_names    = [c['name'] for c in eligible_companies[:8]]

        # Save to DB (only once per session)
        if session.get('student_id') and not session.get('result_saved'):
            save_result(
                session['student_id'], tenth, twelfth, degree,
                comm, apt, profile_score, placement, salary, confidence,
                eligibility_status=eligibility_status,
                suggested_companies=suggested_names,
                comm_raw=comm_raw,
                apt_raw=apt_raw,
            )
            session['result_saved'] = True

        # Load full review details from server-side file if available
        review_details = {'comm_details': [], 'apt_details': []}
        try:
            review_path = os.path.join('session_store', f"{session.get('student_id', 'anon')}_review.json")
            if os.path.exists(review_path):
                with open(review_path, 'r', encoding='utf-8') as f:
                    review_details = json.load(f)
        except Exception:
            pass

        # Merge lightweight cookie flags with full server-side details
        cookie_review = session.get('test_review', {})
        full_review = {
            'comm_details':  review_details.get('comm_details', []),
            'apt_details':   review_details.get('apt_details',  []),
            'time_exceeded': cookie_review.get('time_exceeded', False),
            'elapsed_time':  cookie_review.get('elapsed_time',  0),
        }

        print("[RESULT] Rendering Result Page")
        return render_template('result.html',
            student_name=session.get('student_name', ''),
            roll_number=session.get('roll_number', ''),
            tenth=tenth, twelfth=twelfth, degree=degree,
            comm_score=comm_raw,
            apt_score=apt_raw,
            comm_scaled=comm,
            apt_scaled=apt,
            placement=placement, salary=salary, confidence=confidence,
            average_marks=average_marks, skill_score=skill_score,
            profile_score=profile_score,
            suggestions=suggestions, explanations=explanations,
            careers=careers, learning_path=learning_path,
            eligible_companies=eligible_companies,
            partial_companies=partial_companies,
            ineligible_companies=ineligible_companies,
            full_review=full_review,
        )

    except Exception as e:
        print(f"[RESULT] EXCEPTION: {e}")
        import traceback
        traceback.print_exc()
        flash(f'Error generating results: {str(e)}', 'error')
        return redirect(url_for('home'))


def generate_practice_pdf(practice_data, student_name):
    """Generate PDF with practice questions"""
    # Create temporary file
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.pdf')
    temp_path = temp_file.name
    temp_file.close()
    
    # Create PDF document
    doc = SimpleDocTemplate(temp_path, pagesize=A4, 
                           rightMargin=72, leftMargin=72, 
                           topMargin=72, bottomMargin=72)
    
    # Get styles
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        spaceAfter=30,
        alignment=TA_CENTER,
        textColor='#1f2937',
        fontName='Helvetica-Bold'
    )
    
    subtitle_style = ParagraphStyle(
        'CustomSubtitle',
        parent=styles['Heading2'],
        fontSize=14,
        spaceAfter=15,
        alignment=TA_CENTER,
        textColor='#4b5563'
    )
    
    section_style = ParagraphStyle(
        'SectionHeader',
        parent=styles['Heading2'],
        fontSize=16,
        spaceAfter=15,
        spaceBefore=25,
        textColor='#1f2937',
        fontName='Helvetica-Bold'
    )
    
    question_style = ParagraphStyle(
        'Question',
        parent=styles['Normal'],
        fontSize=12,
        spaceAfter=8,
        spaceBefore=12,
        textColor='#1f2937',
        fontName='Helvetica-Bold'
    )
    
    option_style = ParagraphStyle(
        'Option',
        parent=styles['Normal'],
        fontSize=11,
        spaceAfter=4,
        leftIndent=25,
        textColor='#374151'
    )
    
    info_style = ParagraphStyle(
        'Info',
        parent=styles['Normal'],
        fontSize=10,
        spaceAfter=5,
        alignment=TA_CENTER,
        textColor='#6b7280'
    )
    
    # Build PDF content
    story = []
    
    # Header
    story.append(Paragraph("🎓 ADAPTIVE PRACTICE QUESTIONS", title_style))
    story.append(Spacer(1, 12))
    
    # Student info
    if student_name and student_name != 'Student':
        story.append(Paragraph(f"<b>Student:</b> {student_name}", subtitle_style))
    
    story.append(Paragraph(f"<b>Communication Level:</b> {practice_data['comm_level'].title()}", subtitle_style))
    story.append(Paragraph(f"<b>Aptitude Level:</b> {practice_data['apt_level'].title()}", subtitle_style))
    
    # Instructions
    story.append(Spacer(1, 20))
    story.append(Paragraph("<i>Instructions: Choose the best answer for each question. Mark your answers clearly.</i>", info_style))
    story.append(Spacer(1, 20))
    
    # Horizontal line
    story.append(HRFlowable(width="100%", thickness=1, lineCap='round', color='#e5e7eb'))
    story.append(Spacer(1, 20))
    
    # Communication Questions
    story.append(Paragraph(f"💬 COMMUNICATION QUESTIONS ({practice_data['comm_level'].upper()} LEVEL)", section_style))
    story.append(Spacer(1, 15))
    
    for i, q in enumerate(practice_data['comm'], 1):
        story.append(Paragraph(f"<b>Question {i}:</b> {q['q']}", question_style))
        
        # Options A, B, C, D
        for j, option in enumerate(q['options']):
            letter = chr(65 + j)  # A, B, C, D
            story.append(Paragraph(f"<b>{letter})</b> {option}", option_style))
        
        story.append(Spacer(1, 18))
    
    # Page break before aptitude questions
    story.append(PageBreak())
    
    # Aptitude Questions
    story.append(Paragraph(f"🧠 APTITUDE QUESTIONS ({practice_data['apt_level'].upper()} LEVEL)", section_style))
    story.append(Spacer(1, 15))
    
    for i, q in enumerate(practice_data['apt'], 1):
        story.append(Paragraph(f"<b>Question {i}:</b> {q['q']}", question_style))
        
        # Options A, B, C, D
        for j, option in enumerate(q['options']):
            letter = chr(65 + j)  # A, B, C, D
            story.append(Paragraph(f"<b>{letter})</b> {option}", option_style))
        
        story.append(Spacer(1, 18))
    
    # Footer
    story.append(Spacer(1, 30))
    story.append(HRFlowable(width="100%", thickness=1, lineCap='round', color='#e5e7eb'))
    story.append(Spacer(1, 10))
    story.append(Paragraph("Generated by Student Employability Predictor - Practice Session", info_style))
    
    # Build PDF
    doc.build(story)
    return temp_path


@app.route('/download_practice')
def download_practice():
    if 'practice_questions' not in session:
        flash('No practice session found. Please start a practice session first.', 'error')
        return redirect(url_for('home'))
    
    practice_data = session['practice_questions']
    student_name = session.get('student_name', 'Student')
    
    try:
        # Generate PDF
        pdf_path = generate_practice_pdf(practice_data, student_name)
        
        # Create filename
        safe_name = "".join(c for c in student_name if c.isalnum() or c in (' ', '-', '_')).rstrip()
        if not safe_name:
            safe_name = "Student"
        filename = f"practice_{safe_name.replace(' ', '_')}.pdf"
        
        def remove_file():
            try:
                os.unlink(pdf_path)
            except:
                pass
        
        # Schedule file cleanup after response
        response = send_file(pdf_path, as_attachment=True, download_name=filename, mimetype='application/pdf')
        response.call_on_close(remove_file)
        return response
    
    except Exception as e:
        flash(f'Error generating PDF: {str(e)}', 'error')
        return redirect(url_for('practice_session'))


@app.route('/submit_test', methods=['POST'])
def submit_test():
    print("[SUBMIT_TEST] FORM SUBMITTED")
    print("[SUBMIT_TEST] Session keys:", list(session.keys()))

    try:
        user_answers = request.form.to_dict()
        sid          = session.get('student_id', 'anon')

        # ── Load answer keys ──────────────────────────────────────────────────
        # Primary: server-side file (full questions)
        # Fallback: slim answer key stored in cookie
        stored = _load_questions(sid)
        if stored:
            comm_questions = stored['comm']
            apt_questions  = stored['apt']
            print(f"[SUBMIT_TEST] QUESTIONS RETRIEVED from server-side store: comm={len(comm_questions)}, apt={len(apt_questions)}")
        elif 'test_answers_key' in session:
            # Fallback: reconstruct minimal question dicts from cookie answer key
            ak = session['test_answers_key']
            slim = session.get('test_questions_slim', {'comm': [], 'apt': []})
            comm_questions = [
                {'q': slim['comm'][i]['q'] if i < len(slim['comm']) else f'Q{i+1}',
                 'answer': ak['comm'][i]}
                for i in range(len(ak['comm']))
            ]
            apt_questions = [
                {'q': slim['apt'][i]['q'] if i < len(slim['apt']) else f'Q{i+1}',
                 'answer': ak['apt'][i]}
                for i in range(len(ak['apt']))
            ]
            print(f"[SUBMIT_TEST] QUESTIONS RETRIEVED from cookie fallback: comm={len(comm_questions)}, apt={len(apt_questions)}")
        elif 'test_questions' in session:
            # Legacy fallback for old sessions
            tq = session['test_questions']
            comm_questions = tq.get('comm', [])
            apt_questions  = tq.get('apt',  [])
            print(f"[SUBMIT_TEST] QUESTIONS RETRIEVED from legacy session: comm={len(comm_questions)}, apt={len(apt_questions)}")
        else:
            print("[SUBMIT_TEST] ERROR: No question data found in any store")
            flash('Test session not found. Please start the test again.', 'error')
            return redirect(url_for('upload'))

        if not comm_questions or not apt_questions:
            print("[SUBMIT_TEST] ERROR: Empty question lists")
            flash('Test data is empty. Please start the test again.', 'error')
            return redirect(url_for('upload'))

        # ── Timer validation ──────────────────────────────────────────────────
        start         = session.get('test_start_time', int(time.time()))
        elapsed       = int(time.time()) - start
        TIME_LIMIT    = 600
        time_exceeded = elapsed > TIME_LIMIT + 30
        if time_exceeded:
            flash('Time limit exceeded. Your answers have been submitted as-is.', 'warning')

        # ── Score communication questions ─────────────────────────────────────
        comm_score   = 0
        comm_details = []
        for i, q in enumerate(comm_questions):
            correct    = q['answer']
            user_ans   = user_answers.get(f'comm_{i}', '')
            is_correct = (user_ans == correct)
            if is_correct:
                comm_score += 1
            comm_details.append({
                'question':       q.get('q', f'Question {i+1}'),
                'correct_answer': correct,
                'user_answer':    user_ans,
                'is_correct':     is_correct,
            })
        print(f"[SUBMIT_TEST] SCORES CALCULATED: comm={comm_score}/{len(comm_questions)}")

        # ── Score aptitude questions ──────────────────────────────────────────
        apt_score   = 0
        apt_details = []
        for i, q in enumerate(apt_questions):
            correct    = q['answer']
            user_ans   = user_answers.get(f'apt_{i}', '')
            is_correct = (user_ans == correct)
            if is_correct:
                apt_score += 1
            apt_details.append({
                'question':       q.get('q', f'Question {i+1}'),
                'correct_answer': correct,
                'user_answer':    user_ans,
                'is_correct':     is_correct,
            })
        print(f"[SUBMIT_TEST] SCORES CALCULATED: apt={apt_score}/{len(apt_questions)}")

        # ── Scale to 0-10 ─────────────────────────────────────────────────────
        total_comm  = len(comm_questions)
        total_apt   = len(apt_questions)
        comm_scaled = round((comm_score / total_comm) * 10, 2) if total_comm else 0.0
        apt_scaled  = round((apt_score  / total_apt)  * 10, 2) if total_apt  else 0.0

        # ── Write scores to session BEFORE clearing anything ──────────────────
        session['comm_raw']    = comm_score
        session['apt_raw']     = apt_score
        session['comm_scaled'] = comm_scaled
        session['apt_scaled']  = apt_scaled
        session['comm_total']  = total_comm
        session['apt_total']   = total_apt
        # Store only lightweight review flags in cookie; full details go server-side
        session['test_review'] = {
            'time_exceeded': time_exceeded,
            'elapsed_time':  elapsed,
        }
        # Save full review details server-side so they don't overflow the cookie
        review_path = os.path.join('session_store', f'{sid}_review.json')
        try:
            with open(review_path, 'w', encoding='utf-8') as f:
                json.dump({'comm_details': comm_details, 'apt_details': apt_details}, f)
        except Exception as ex:
            print(f'[SUBMIT_TEST] Could not save review details: {ex}')
        session.modified = True

        # ── Clean up ──────────────────────────────────────────────────────────
        session.pop('test_start_time',      None)
        session.pop('test_questions',       None)
        session.pop('test_answers_key',     None)
        session.pop('test_questions_slim',  None)
        _delete_questions(sid)

        print(f"[SUBMIT_TEST] Session written: comm_scaled={comm_scaled}, apt_scaled={apt_scaled}")
        print(f"[SUBMIT_TEST] Session keys after write: {list(session.keys())}")
        print("[SUBMIT_TEST] PREDICTION GENERATED — redirecting to /result")

        return redirect(url_for('result'))

    except Exception as e:
        print(f"[SUBMIT_TEST] EXCEPTION: {e}")
        import traceback
        traceback.print_exc()
        flash(f'An error occurred while submitting your test: {str(e)}', 'error')
        return redirect(url_for('upload'))


@app.route('/practice_session')
def practice_session():
    required = ['comm_raw', 'apt_raw']
    if not all(k in session for k in required):
        return redirect(url_for('home'))
    
    comm_score = session['comm_raw']
    apt_score = session['apt_raw']
    
    practice_data = generate_practice_questions(comm_score, apt_score)
    session['practice_questions'] = practice_data
    
    return render_template('practice.html', 
                         practice_data=practice_data,
                         comm_score=comm_score,
                         apt_score=apt_score)


@app.route('/company_eligibility', methods=['GET', 'POST'])
def company_eligibility():
    required = ['tenth', 'twelfth', 'degree', 'comm_scaled', 'apt_scaled']
    if not all(k in session for k in required):
        return redirect(url_for('home'))

    tenth   = float(session['tenth'])
    twelfth = float(session['twelfth'])
    degree  = float(session['degree'])
    comm    = float(session['comm_scaled'])
    apt     = float(session['apt_scaled'])

    has_cert       = request.form.get('has_cert')       == 'yes' if request.method == 'POST' else False
    has_internship = request.form.get('has_internship') == 'yes' if request.method == 'POST' else False

    companies = evaluate_all_companies(tenth, twelfth, degree, apt, comm,
                                       has_cert, has_internship)

    eligible_count  = sum(1 for c in companies if c['status'] == 'Eligible')
    partial_count   = sum(1 for c in companies if c['status'] == 'Partially Eligible')
    ineligible_count= sum(1 for c in companies if c['status'] == 'Not Eligible')

    return render_template('company_eligibility.html',
        companies=companies,
        eligible_count=eligible_count,
        partial_count=partial_count,
        ineligible_count=ineligible_count,
        has_cert=has_cert,
        has_internship=has_internship,
        student_name=session.get('student_name', ''),
        tenth=tenth, twelfth=twelfth, degree=degree,
        comm=comm, apt=apt,
    )


@app.route('/job-opportunities')
def job_opportunities():
    required = ['comm_scaled', 'apt_scaled']
    if not all(k in session for k in required):
        return redirect(url_for('home'))

    comm = float(session['comm_scaled'])
    apt  = float(session['apt_scaled'])

    # Build eligible company list from session scores for targeted search
    try:
        tenth   = float(session.get('tenth',   0))
        twelfth = float(session.get('twelfth', 0))
        degree  = float(session.get('degree',  0))
        company_results    = evaluate_all_companies(tenth, twelfth, degree, apt, comm)
        eligible_companies = [c for c in company_results if c['status'] == 'Eligible']
    except Exception:
        eligible_companies = []

    result = fetch_jobs(comm, apt, eligible_companies)

    return render_template(
        'job_opportunities.html',
        jobs=result['jobs'],
        source=result['source'],
        query=result['query'],
        api_error=result['error'],
        student_name=session.get('student_name', ''),
        comm=comm,
        apt=apt,
    )


@app.route('/practice_result', methods=['POST'])
def practice_result():
    if 'practice_questions' not in session:
        return redirect(url_for('home'))
    
    practice_data = session['practice_questions']
    form_data = request.form
    
    # Calculate scores
    comm_correct = 0
    apt_correct = 0
    
    # Check communication answers
    for i, q in enumerate(practice_data['comm']):
        user_answer = form_data.get(f'comm_{i}')
        if user_answer == q['answer']:
            comm_correct += 1
    
    # Check aptitude answers
    for i, q in enumerate(practice_data['apt']):
        user_answer = form_data.get(f'apt_{i}')
        if user_answer == q['answer']:
            apt_correct += 1
    
    practice_results = {
        'comm_score': comm_correct,
        'apt_score': apt_correct,
        'comm_level': practice_data['comm_level'],
        'apt_level': practice_data['apt_level'],
        'total_questions': 10
    }
    
    return render_template('practice_result.html', results=practice_results)


if __name__ == '__main__':
    app.run(debug=True, port=5000)
