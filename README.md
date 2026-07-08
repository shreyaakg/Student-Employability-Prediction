# Predictive Analytics for Student Employability - Sprint 2

## Project Overview
A Flask-based web application for assessing student employability through academic evaluation, communication skills testing, and aptitude assessment.

## Features
- Modern, responsive UI with Bootstrap
- Multi-step assessment process
- Session-based data handling
- Clean and colorful design
- **NEW**: Adaptive practice session after evaluation
- **NEW**: PDF download of practice questions

## Project Structure
```
sprint2/
├── app.py
├── templates/
│   ├── base.html
│   ├── home.html
│   ├── assessment.html
│   ├── communication_test.html
│   ├── aptitude_test.html
│   └── result.html
├── static/
│   ├── css/
│   │   └── style.css
│   └── js/
│       └── script.js
└── README.md
```

## Installation & Setup

### Prerequisites
- Python 3.7 or higher
- pip (Python package manager)

### Step 1: Install Dependencies
Open terminal in VS Code and run:
```bash
pip install flask reportlab
```

Or install all dependencies at once:
```bash
pip install -r requirements.txt
```

### Step 2: Run the Application
```bash
python app.py
```

### Step 3: Access the Application
Open your browser and navigate to:
```
http://localhost:5000
```

## Usage Flow
1. **Home Page** (`/`) - Introduction and start button
2. **Assessment** (`/assessment`) - Enter academic details
3. **Communication Test** (`/communication`) - Answer 5 MCQ questions
4. **Aptitude Test** (`/aptitude`) - Answer 5 logical questions
5. **Results** (`/result`) - View summary of all submitted data
6. **NEW: Practice Session** (`/practice_session`) - Adaptive questions based on performance
7. **NEW: PDF Download** (`/download_practice`) - Download practice questions as PDF

## Routes
- `GET /` - Home page
- `GET/POST /assessment` - Academic assessment form
- `GET/POST /communication` - Communication test
- `GET/POST /aptitude` - Aptitude test
- `GET /result` - Results summary
- **NEW**: `GET /practice_session` - Adaptive practice questions
- **NEW**: `POST /practice_result` - Practice session results
- **NEW**: `GET /download_practice` - Download practice questions PDF

## Technologies Used
- **Backend**: Flask (Python)
- **Frontend**: HTML5, CSS3, JavaScript
- **CSS Framework**: Bootstrap 5
- **Session Management**: Flask sessions

## Notes
- No machine learning or prediction logic included (Sprint 2 focus)
- All data is stored in Flask sessions
- Port: 5000 (default)
- Debug mode: Enabled for development

## Troubleshooting
If you encounter any issues:
1. Ensure Flask is installed: `pip list | findstr Flask`
2. Check if port 5000 is available
3. Verify all files are in correct directories
4. Clear browser cache if styles don't load

## Future Enhancements (Not in Sprint 2)
- Machine learning integration
- Database storage
- User authentication
- Advanced analytics
