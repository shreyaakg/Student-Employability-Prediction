"""
database.py — SQLAlchemy ORM layer for Student Employability Predictor.

Schema
------
students          : id, name, roll_number (UNIQUE)
results           : id, student_id (FK), academic marks, test scores,
                    profile_score, placement, salary, confidence,
                    eligibility_status, suggested_companies (JSON),
                    comm_raw, apt_raw, created_at
prediction_history: full snapshot per prediction attempt (allows multiple
                    attempts per student without the unique-index constraint)
"""

import os
import json
import sqlite3
from datetime import datetime

from sqlalchemy import (
    create_engine, Column, Integer, Float, String, Text,
    DateTime, ForeignKey, UniqueConstraint, event, text
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker, scoped_session

# ── Engine & session ──────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH  = os.path.join(BASE_DIR, 'database.db')
DB_URL   = f'sqlite:///{DB_PATH}'

engine = create_engine(DB_URL, connect_args={"check_same_thread": False}, echo=False)

# Enable WAL mode for better concurrent read performance
@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_conn, _):
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()

SessionFactory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Session = scoped_session(SessionFactory)

Base = declarative_base()


# ── ORM Models ────────────────────────────────────────────────────────────────

class Student(Base):
    __tablename__ = 'students'

    id          = Column(Integer, primary_key=True, autoincrement=True)
    name        = Column(String(200), nullable=False)
    roll_number = Column(String(100), nullable=False, unique=True)

    results  = relationship('Result',            back_populates='student', cascade='all, delete-orphan')
    history  = relationship('PredictionHistory', back_populates='student', cascade='all, delete-orphan')

    def __repr__(self):
        return f'<Student {self.roll_number} — {self.name}>'


class Result(Base):
    """
    Latest result per student (unique on student_id + academic + test scores).
    Mirrors the original `results` table exactly, with three new columns added.
    """
    __tablename__ = 'results'
    __table_args__ = (
        UniqueConstraint('student_id', 'tenth', 'twelfth', 'degree',
                         'comm_score', 'apt_score', name='uq_result'),
    )

    id                  = Column(Integer, primary_key=True, autoincrement=True)
    student_id          = Column(Integer, ForeignKey('students.id'), nullable=False)

    # Academic marks
    tenth               = Column(Float)
    twelfth             = Column(Float)
    degree              = Column(Float)

    # Test scores (scaled 0-10)
    comm_score          = Column(Float)
    apt_score           = Column(Float)

    # Raw test scores (new)
    comm_raw            = Column(Integer, default=0)
    apt_raw             = Column(Integer, default=0)

    # Derived
    profile_score       = Column(Float)

    # ML prediction
    placement           = Column(String(10))
    salary              = Column(Float)
    confidence          = Column(Float)

    # Eligibility engine (new)
    eligibility_status  = Column(String(20), default='Unknown')   # Eligible / Not Eligible
    suggested_companies = Column(Text, default='[]')              # JSON list of company names

    created_at          = Column(DateTime, default=datetime.utcnow)

    student = relationship('Student', back_populates='results')

    @property
    def companies_list(self):
        """Return suggested_companies as a Python list."""
        try:
            return json.loads(self.suggested_companies or '[]')
        except (json.JSONDecodeError, TypeError):
            return []

    def to_dict(self):
        return {
            'id':                  self.id,
            'name':                self.student.name        if self.student else '',
            'roll_number':         self.student.roll_number if self.student else '',
            'tenth':               self.tenth,
            'twelfth':             self.twelfth,
            'degree':              self.degree,
            'comm_score':          self.comm_score,
            'apt_score':           self.apt_score,
            'comm_raw':            self.comm_raw,
            'apt_raw':             self.apt_raw,
            'profile_score':       self.profile_score,
            'placement':           self.placement,
            'salary':              self.salary,
            'confidence':          self.confidence,
            'eligibility_status':  self.eligibility_status,
            'suggested_companies': self.companies_list,
            'created_at':          self.created_at.strftime('%Y-%m-%d %H:%M') if self.created_at else '',
        }


class PredictionHistory(Base):
    """
    Full history — every prediction attempt is stored here regardless of
    whether it duplicates an existing Result row.  Allows admins to see
    all attempts, not just the latest unique one.
    """
    __tablename__ = 'prediction_history'

    id                  = Column(Integer, primary_key=True, autoincrement=True)
    student_id          = Column(Integer, ForeignKey('students.id'), nullable=False)

    tenth               = Column(Float)
    twelfth             = Column(Float)
    degree              = Column(Float)
    comm_score          = Column(Float)
    apt_score           = Column(Float)
    comm_raw            = Column(Integer, default=0)
    apt_raw             = Column(Integer, default=0)
    profile_score       = Column(Float)
    placement           = Column(String(10))
    salary              = Column(Float)
    confidence          = Column(Float)
    eligibility_status  = Column(String(20), default='Unknown')
    suggested_companies = Column(Text, default='[]')
    created_at          = Column(DateTime, default=datetime.utcnow)

    student = relationship('Student', back_populates='history')

    @property
    def companies_list(self):
        try:
            return json.loads(self.suggested_companies or '[]')
        except (json.JSONDecodeError, TypeError):
            return []

    def to_dict(self):
        return {
            'id':                  self.id,
            'name':                self.student.name        if self.student else '',
            'roll_number':         self.student.roll_number if self.student else '',
            'tenth':               self.tenth,
            'twelfth':             self.twelfth,
            'degree':              self.degree,
            'comm_score':          self.comm_score,
            'apt_score':           self.apt_score,
            'comm_raw':            self.comm_raw,
            'apt_raw':             self.apt_raw,
            'profile_score':       self.profile_score,
            'placement':           self.placement,
            'salary':              self.salary,
            'confidence':          self.confidence,
            'eligibility_status':  self.eligibility_status,
            'suggested_companies': self.companies_list,
            'created_at':          self.created_at.strftime('%Y-%m-%d %H:%M') if self.created_at else '',
        }


# ── Schema migration helper ───────────────────────────────────────────────────

def _migrate_existing_db():
    """
    Safely add new columns to existing tables if they don't exist yet.
    Uses raw SQLite so it works even before SQLAlchemy creates the tables.
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        cur  = conn.cursor()

        # Columns to add: (table, column, definition)
        migrations = [
            ('results', 'comm_raw',            'INTEGER DEFAULT 0'),
            ('results', 'apt_raw',             'INTEGER DEFAULT 0'),
            ('results', 'eligibility_status',  "TEXT DEFAULT 'Unknown'"),
            ('results', 'suggested_companies', "TEXT DEFAULT '[]'"),
        ]

        for table, col, defn in migrations:
            # Check if column already exists
            cur.execute(f"PRAGMA table_info({table})")
            existing_cols = [row[1] for row in cur.fetchall()]
            if col not in existing_cols:
                cur.execute(f"ALTER TABLE {table} ADD COLUMN {col} {defn}")
                print(f"[DB] Migration: added column '{col}' to '{table}'")

        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[DB] Migration warning: {e}")


# ── Public API ────────────────────────────────────────────────────────────────

def init_db():
    """Create all tables (if not exist) and run column migrations."""
    _migrate_existing_db()          # add new cols to existing tables first
    Base.metadata.create_all(engine)  # create any brand-new tables
    _cleanup_duplicate_results()
    print("[DB] Database initialised (SQLAlchemy)")


def save_student(name: str, roll_number: str) -> int:
    """Insert student if not exists; return their id."""
    db = Session()
    try:
        student = db.query(Student).filter_by(roll_number=roll_number).first()
        if not student:
            student = Student(name=name, roll_number=roll_number)
            db.add(student)
            db.commit()
            db.refresh(student)
        return student.id
    except Exception as e:
        db.rollback()
        print(f"[DB] save_student error: {e}")
        raise
    finally:
        Session.remove()


def save_result(student_id: int,
                tenth: float, twelfth: float, degree: float,
                comm_score: float, apt_score: float,
                profile_score: float, placement: str,
                salary: float, confidence: float,
                # New optional fields — default to safe values so existing
                # callers that don't pass them still work
                eligibility_status: str = 'Unknown',
                suggested_companies: list | None = None,
                comm_raw: int = 0,
                apt_raw:  int = 0) -> int | None:
    """
    Upsert into `results` (unique per student + scores) and always append
    a new row to `prediction_history`.
    Returns the result id, or None on failure.
    """
    companies_json = json.dumps(suggested_companies or [])
    db = Session()
    try:
        # ── Upsert into results ──────────────────────────────────────────
        existing = db.query(Result).filter_by(
            student_id=student_id,
            tenth=tenth, twelfth=twelfth, degree=degree,
            comm_score=comm_score, apt_score=apt_score
        ).first()

        if existing:
            # Update the enriched fields even if the core scores match
            existing.eligibility_status  = eligibility_status
            existing.suggested_companies = companies_json
            existing.comm_raw            = comm_raw
            existing.apt_raw             = apt_raw
            existing.profile_score       = profile_score
            existing.placement           = placement
            existing.salary              = salary
            existing.confidence          = confidence
            db.commit()
            result_id = existing.id
            print(f"[DB] Result updated for student_id={student_id}")
        else:
            result = Result(
                student_id=student_id,
                tenth=tenth, twelfth=twelfth, degree=degree,
                comm_score=comm_score, apt_score=apt_score,
                comm_raw=comm_raw, apt_raw=apt_raw,
                profile_score=profile_score,
                placement=placement, salary=salary, confidence=confidence,
                eligibility_status=eligibility_status,
                suggested_companies=companies_json,
            )
            db.add(result)
            db.commit()
            db.refresh(result)
            result_id = result.id
            print(f"[DB] New result saved for student_id={student_id}")

        # ── Always append to prediction_history ─────────────────────────
        history = PredictionHistory(
            student_id=student_id,
            tenth=tenth, twelfth=twelfth, degree=degree,
            comm_score=comm_score, apt_score=apt_score,
            comm_raw=comm_raw, apt_raw=apt_raw,
            profile_score=profile_score,
            placement=placement, salary=salary, confidence=confidence,
            eligibility_status=eligibility_status,
            suggested_companies=companies_json,
        )
        db.add(history)
        db.commit()

        return result_id

    except Exception as e:
        db.rollback()
        print(f"[DB] save_result error: {e}")
        return None
    finally:
        Session.remove()


def get_all_results() -> list[dict]:
    """Return all results joined with student info, newest first."""
    db = Session()
    try:
        rows = (
            db.query(Result)
            .join(Student)
            .order_by(Result.created_at.desc())
            .all()
        )
        return [r.to_dict() for r in rows]
    except Exception as e:
        print(f"[DB] get_all_results error: {e}")
        return []
    finally:
        Session.remove()


def get_result_by_id(result_id: int) -> dict | None:
    """Return a single result dict by its id."""
    db = Session()
    try:
        row = db.query(Result).filter_by(id=result_id).first()
        return row.to_dict() if row else None
    except Exception as e:
        print(f"[DB] get_result_by_id error: {e}")
        return None
    finally:
        Session.remove()


def get_prediction_history(student_id: int | None = None) -> list[dict]:
    """
    Return prediction history rows.
    If student_id is given, filter to that student only.
    """
    db = Session()
    try:
        q = db.query(PredictionHistory).join(Student)
        if student_id:
            q = q.filter(PredictionHistory.student_id == student_id)
        rows = q.order_by(PredictionHistory.created_at.desc()).all()
        return [r.to_dict() for r in rows]
    except Exception as e:
        print(f"[DB] get_prediction_history error: {e}")
        return []
    finally:
        Session.remove()


def get_db_stats() -> dict:
    """Return aggregate stats for the admin dashboard."""
    db = Session()
    try:
        total_students  = db.query(Student).count()
        total_results   = db.query(Result).count()
        total_history   = db.query(PredictionHistory).count()
        placed          = db.query(Result).filter_by(placement='YES').count()
        eligible        = db.query(Result).filter_by(eligibility_status='Eligible').count()
        return {
            'total_students':  total_students,
            'total_results':   total_results,
            'total_history':   total_history,
            'placed':          placed,
            'not_placed':      total_results - placed,
            'eligible':        eligible,
            'not_eligible':    total_results - eligible,
            'placement_rate':  round((placed / total_results * 100) if total_results else 0, 1),
        }
    except Exception as e:
        print(f"[DB] get_db_stats error: {e}")
        return {k: 0 for k in ['total_students','total_results','total_history',
                                'placed','not_placed','eligible','not_eligible','placement_rate']}
    finally:
        Session.remove()


# ── Internal helpers ──────────────────────────────────────────────────────────

def _cleanup_duplicate_results():
    """Remove duplicate rows from the legacy results table (raw SQL)."""
    try:
        with engine.connect() as conn:
            conn.execute(text('''
                DELETE FROM results
                WHERE id NOT IN (
                    SELECT MAX(id)
                    FROM results
                    GROUP BY student_id, tenth, twelfth, degree, comm_score, apt_score
                )
            '''))
            conn.commit()
    except Exception as e:
        print(f"[DB] Cleanup warning: {e}")
