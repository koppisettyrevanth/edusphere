import math
import os
import secrets
from datetime import date, datetime, timedelta, timezone
from functools import wraps
from flask import Flask, jsonify, render_template, request, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
environment = os.environ.get("APP_ENV", "development").lower()
configured_secret = os.environ.get("SECRET_KEY")
if environment == "production" and (not configured_secret or len(configured_secret) < 32):
    raise RuntimeError("Production requires a SECRET_KEY of at least 32 characters")
app.config["SECRET_KEY"] = configured_secret or secrets.token_hex(32)
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///students.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = environment == "production"
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=12)

db = SQLAlchemy(app)


@app.after_request
def add_security_headers(response):
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; script-src 'self'; style-src 'self' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com; connect-src 'self'; img-src 'self' data:; "
        "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'",
    )
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    return response


@app.before_request
def enforce_api_csrf():
    if request.path.startswith("/api/") and request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        token = session.get("csrf_token")
        if not token or request.headers.get("X-CSRF-Token") != token:
            return jsonify({"error": "Invalid or missing CSRF token"}), 400


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)

    def to_dict(self):
        return {"id": self.id, "username": self.username, "role": self.role}


class Student(db.Model):
    __tablename__ = "students"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    student_id = db.Column(db.String(40), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    class_name = db.Column(db.String(80), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="Active")
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    attendance_records = db.relationship(
        "AttendanceRecord", back_populates="student", cascade="all, delete-orphan"
    )
    enrollments = db.relationship("Enrollment", back_populates="student", cascade="all, delete-orphan")
    grades = db.relationship("GradeRecord", back_populates="student", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "student_id": self.student_id,
            "email": self.email,
            "class_name": self.class_name,
            "status": self.status,
        }


class AttendanceRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False)
    attendance_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), nullable=False)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
    student = db.relationship("Student", back_populates="attendance_records")
    __table_args__ = (
        db.UniqueConstraint("student_id", "attendance_date", name="uq_attendance_student_date"),
    )


class Course(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(30), unique=True, nullable=False)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(500), nullable=False, default="")
    enrollments = db.relationship("Enrollment", back_populates="course", cascade="all, delete-orphan")
    grades = db.relationship("GradeRecord", back_populates="course", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "code": self.code,
            "title": self.title,
            "description": self.description,
            "enrollment_count": len(self.enrollments),
        }


class Enrollment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    enrolled_at = db.Column(db.Date, nullable=False, default=date.today)
    student = db.relationship("Student", back_populates="enrollments")
    course = db.relationship("Course", back_populates="enrollments")
    grades = db.relationship("GradeRecord", back_populates="enrollment", cascade="all, delete-orphan")
    __table_args__ = (
        db.UniqueConstraint("student_id", "course_id", name="uq_enrollment_student_course"),
    )


class GradeRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    enrollment_id = db.Column(db.Integer, db.ForeignKey("enrollment.id"), nullable=False)
    title = db.Column(db.String(120), nullable=False)
    score = db.Column(db.Float, nullable=False)
    max_score = db.Column(db.Float, nullable=False)
    graded_at = db.Column(db.Date, nullable=False, default=date.today)
    notes = db.Column(db.String(500), nullable=False, default="")
    student = db.relationship("Student", back_populates="grades")
    course = db.relationship("Course", back_populates="grades")
    enrollment = db.relationship("Enrollment", back_populates="grades")

    def to_dict(self):
        return {
            "id": self.id,
            "student_id": self.student_id,
            "student_name": self.student.name,
            "course_id": self.course_id,
            "course_code": self.course.code,
            "course_title": self.course.title,
            "title": self.title,
            "score": self.score,
            "max_score": self.max_score,
            "percentage": round(self.score / self.max_score * 100, 1),
            "graded_at": self.graded_at.isoformat(),
            "notes": self.notes,
        }


def current_user():
    user_id = session.get("user_id")
    return db.session.get(User, user_id) if user_id else None


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            return jsonify({"error": "Login required"}), 401
        return view(*args, **kwargs)
    return wrapped


def admin_required():
    user = current_user()
    return user if user and user.role == "Admin" else None


def valid_account_fields(data):
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))
    if len(username) < 3 or len(username) > 80:
        return None, None, "Username must be between 3 and 80 characters"
    if len(password) < 10:
        return None, None, "Password must be at least 10 characters"
    return username, password, None


def initialize_database():
    with app.app_context():
        db.create_all()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/auth/status")
def auth_status():
    user = current_user()
    csrf_token = session.get("csrf_token")
    if not csrf_token:
        csrf_token = secrets.token_urlsafe(32)
        session["csrf_token"] = csrf_token
    return jsonify({
        "configured": User.query.first() is not None,
        "authenticated": user is not None,
        "user": user.to_dict() if user else None,
        "csrf_token": csrf_token,
    })


@app.route("/api/auth/setup", methods=["POST"])
def auth_setup():
    if User.query.first():
        return jsonify({"error": "Initial setup has already been completed"}), 409
    data = request.get_json(force=True)
    username, password, error = valid_account_fields(data)
    if error:
        return jsonify({"error": error}), 400
    user = User(username=username, password_hash=generate_password_hash(password), role="Admin")
    db.session.add(user)
    db.session.commit()
    session.clear()
    session["user_id"] = user.id
    session["csrf_token"] = secrets.token_urlsafe(32)
    session.permanent = True
    return jsonify({**user.to_dict(), "csrf_token": session["csrf_token"]}), 201


@app.route("/api/auth/login", methods=["POST"])
def auth_login():
    data = request.get_json(force=True)
    username = str(data.get("username", "")).strip()
    user = User.query.filter_by(username=username).first()
    if not user or not check_password_hash(user.password_hash, str(data.get("password", ""))):
        return jsonify({"error": "Incorrect username or password"}), 401
    session.clear()
    session["user_id"] = user.id
    session["csrf_token"] = secrets.token_urlsafe(32)
    session.permanent = True
    return jsonify({**user.to_dict(), "csrf_token": session["csrf_token"]})


@app.route("/api/auth/logout", methods=["POST"])
def auth_logout():
    session.clear()
    return jsonify({"success": True})


@app.route("/api/stats")
@login_required
def stats():
    students = Student.query.all()
    return jsonify({
        "total": len(students),
        "active": sum(s.status == "Active" for s in students),
        "inactive": sum(s.status == "Inactive" for s in students),
        "classes": len({s.class_name for s in students}),
    })


@app.route("/api/students", methods=["GET", "POST"])
@login_required
def students():
    if request.method == "POST":
        if not admin_required():
            return jsonify({"error": "Administrator role required"}), 403
        data = request.get_json(force=True)
        required = ("name", "student_id", "email", "class_name")
        if any(not str(data.get(field, "")).strip() for field in required):
            return jsonify({"error": "All fields are required"}), 400

        if Student.query.filter_by(student_id=data["student_id"].strip()).first():
            return jsonify({"error": "Student ID already exists"}), 409
        if Student.query.filter_by(email=data["email"].strip().lower()).first():
            return jsonify({"error": "Email already exists"}), 409

        student = Student(
            name=data["name"].strip(),
            student_id=data["student_id"].strip(),
            email=data["email"].strip().lower(),
            class_name=data["class_name"].strip(),
            status=data.get("status", "Active"),
        )
        db.session.add(student)
        db.session.commit()
        return jsonify(student.to_dict()), 201

    query = request.args.get("q", "").strip().lower()
    class_name = request.args.get("class", "").strip()
    status = request.args.get("status", "").strip()

    students_query = Student.query
    if query:
        students_query = students_query.filter(
            db.or_(
                db.func.lower(Student.name).contains(query),
                db.func.lower(Student.student_id).contains(query),
                db.func.lower(Student.email).contains(query),
            )
        )
    if class_name:
        students_query = students_query.filter(Student.class_name == class_name)
    if status:
        students_query = students_query.filter(Student.status == status)

    return jsonify([student.to_dict() for student in students_query.order_by(Student.created_at.desc()).all()])


@app.route("/api/students/<int:student_db_id>", methods=["PUT", "DELETE"])
@login_required
def student_detail(student_db_id):
    if not admin_required():
        return jsonify({"error": "Administrator role required"}), 403
    student = db.session.get(Student, student_db_id)
    if not student:
        return jsonify({"error": "Student not found"}), 404

    if request.method == "DELETE":
        db.session.delete(student)
        db.session.commit()
        return jsonify({"success": True})

    data = request.get_json(force=True)
    student.name = data.get("name", student.name).strip()
    student.student_id = data.get("student_id", student.student_id).strip()
    student.email = data.get("email", student.email).strip().lower()
    student.class_name = data.get("class_name", student.class_name).strip()
    student.status = data.get("status", student.status)
    db.session.commit()
    return jsonify(student.to_dict())


@app.route("/api/attendance", methods=["GET", "POST"])
@login_required
def attendance():
    if request.method == "GET":
        date_value = request.args.get("date", date.today().isoformat())
        try:
            attendance_date = date.fromisoformat(date_value)
        except ValueError:
            return jsonify({"error": "Date must use YYYY-MM-DD format"}), 400

        records = {
            record.student_id: record.status
            for record in AttendanceRecord.query.filter_by(attendance_date=attendance_date).all()
        }
        active_students = Student.query.filter_by(status="Active").order_by(Student.name).all()
        return jsonify({
            "date": attendance_date.isoformat(),
            "students": [
                {
                    **student.to_dict(),
                    "attendance": records.get(student.id, "Unmarked"),
                }
                for student in active_students
            ],
        })

    data = request.get_json(force=True)
    try:
        attendance_date = date.fromisoformat(str(data.get("date", "")))
    except ValueError:
        return jsonify({"error": "Date must use YYYY-MM-DD format"}), 400

    status = data.get("status")
    if status not in {"Present", "Absent", "Late", "Excused", "Unmarked"}:
        return jsonify({"error": "Choose a valid attendance status"}), 400

    student = db.session.get(Student, data.get("student_id"))
    if not student or student.status != "Active":
        return jsonify({"error": "Active student not found"}), 404

    record = AttendanceRecord.query.filter_by(
        student_id=student.id, attendance_date=attendance_date
    ).first()
    if status == "Unmarked":
        if record:
            db.session.delete(record)
    elif record:
        record.status = status
    else:
        db.session.add(AttendanceRecord(
            student_id=student.id,
            attendance_date=attendance_date,
            status=status,
        ))
    db.session.commit()
    return jsonify({"student_id": student.id, "date": attendance_date.isoformat(), "status": status})


@app.route("/api/users", methods=["GET", "POST"])
@login_required
def users():
    if not admin_required():
        return jsonify({"error": "Administrator role required"}), 403
    if request.method == "GET":
        return jsonify([user.to_dict() for user in User.query.order_by(User.username).all()])

    data = request.get_json(force=True)
    username, password, error = valid_account_fields(data)
    if error:
        return jsonify({"error": error}), 400
    role = data.get("role")
    if role not in {"Admin", "Teacher"}:
        return jsonify({"error": "Role must be Admin or Teacher"}), 400
    if User.query.filter_by(username=username).first():
        return jsonify({"error": "Username already exists"}), 409
    user = User(username=username, password_hash=generate_password_hash(password), role=role)
    db.session.add(user)
    db.session.commit()
    return jsonify(user.to_dict()), 201


@app.route("/api/users/<int:user_id>", methods=["DELETE"])
@login_required
def user_detail(user_id):
    if not admin_required():
        return jsonify({"error": "Administrator role required"}), 403
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404
    if user.id == current_user().id:
        return jsonify({"error": "You cannot delete your own account"}), 400
    if user.role == "Admin" and User.query.filter_by(role="Admin").count() == 1:
        return jsonify({"error": "The last administrator cannot be deleted"}), 400
    db.session.delete(user)
    db.session.commit()
    return jsonify({"success": True})


@app.route("/api/courses", methods=["GET", "POST"])
@login_required
def courses():
    if request.method == "GET":
        return jsonify([course.to_dict() for course in Course.query.order_by(Course.code).all()])
    if not admin_required():
        return jsonify({"error": "Administrator role required"}), 403
    data = request.get_json(force=True)
    code = str(data.get("code", "")).strip().upper()
    title = str(data.get("title", "")).strip()
    description = str(data.get("description", "")).strip()
    if not code or not title:
        return jsonify({"error": "Course code and title are required"}), 400
    if Course.query.filter_by(code=code).first():
        return jsonify({"error": "Course code already exists"}), 409
    course = Course(code=code, title=title, description=description)
    db.session.add(course)
    db.session.commit()
    return jsonify(course.to_dict()), 201


@app.route("/api/courses/<int:course_id>", methods=["DELETE"])
@login_required
def course_detail(course_id):
    if not admin_required():
        return jsonify({"error": "Administrator role required"}), 403
    course = db.session.get(Course, course_id)
    if not course:
        return jsonify({"error": "Course not found"}), 404
    db.session.delete(course)
    db.session.commit()
    return jsonify({"success": True})


@app.route("/api/courses/<int:course_id>/enrollments", methods=["GET", "POST"])
@login_required
def course_enrollments(course_id):
    course = db.session.get(Course, course_id)
    if not course:
        return jsonify({"error": "Course not found"}), 404
    if request.method == "GET":
        return jsonify([
            {
                **enrollment.student.to_dict(),
                "enrolled_at": enrollment.enrolled_at.isoformat(),
            }
            for enrollment in Enrollment.query.filter_by(course_id=course.id)
            .join(Student).order_by(Student.name).all()
        ])
    if not admin_required():
        return jsonify({"error": "Administrator role required"}), 403
    data = request.get_json(force=True)
    student = db.session.get(Student, data.get("student_id"))
    if not student or student.status != "Active":
        return jsonify({"error": "Active student not found"}), 404
    if Enrollment.query.filter_by(course_id=course.id, student_id=student.id).first():
        return jsonify({"error": "Student is already enrolled"}), 409
    enrollment = Enrollment(course=course, student=student)
    db.session.add(enrollment)
    db.session.commit()
    return jsonify({"success": True, "student": student.to_dict()}), 201


@app.route("/api/courses/<int:course_id>/enrollments/<int:student_id>", methods=["DELETE"])
@login_required
def enrollment_detail(course_id, student_id):
    if not admin_required():
        return jsonify({"error": "Administrator role required"}), 403
    enrollment = Enrollment.query.filter_by(course_id=course_id, student_id=student_id).first()
    if not enrollment:
        return jsonify({"error": "Enrollment not found"}), 404
    db.session.delete(enrollment)
    db.session.commit()
    return jsonify({"success": True})


@app.route("/api/grades", methods=["GET", "POST"])
@login_required
def grades():
    if request.method == "GET":
        query = GradeRecord.query.join(Course).join(Student)
        course_id = request.args.get("course_id", type=int)
        if course_id:
            query = query.filter(GradeRecord.course_id == course_id)
        return jsonify([grade.to_dict() for grade in query.order_by(GradeRecord.graded_at.desc(), GradeRecord.id.desc()).all()])

    data = request.get_json(force=True)
    title = str(data.get("title", "")).strip()
    notes = str(data.get("notes", "")).strip()
    if not title:
        return jsonify({"error": "Assessment title is required"}), 400
    try:
        score = float(data.get("score"))
        max_score = float(data.get("max_score"))
    except (TypeError, ValueError):
        return jsonify({"error": "Score and maximum score must be numbers"}), 400
    if not math.isfinite(score) or not math.isfinite(max_score) or max_score <= 0 or score < 0 or score > max_score:
        return jsonify({"error": "Score must be between zero and a positive maximum score"}), 400
    try:
        graded_at = date.fromisoformat(data.get("graded_at", date.today().isoformat()))
    except (TypeError, ValueError):
        return jsonify({"error": "Grade date must use YYYY-MM-DD format"}), 400

    enrollment = Enrollment.query.filter_by(
        course_id=data.get("course_id"), student_id=data.get("student_id")
    ).first()
    if not enrollment:
        return jsonify({"error": "Enroll the student in this course before adding a grade"}), 400
    grade = GradeRecord(
        enrollment=enrollment,
        course=enrollment.course,
        student=enrollment.student,
        title=title,
        score=score,
        max_score=max_score,
        graded_at=graded_at,
        notes=notes,
    )
    db.session.add(grade)
    db.session.commit()
    return jsonify(grade.to_dict()), 201


@app.route("/api/grades/<int:grade_id>", methods=["DELETE"])
@login_required
def grade_detail(grade_id):
    if not admin_required():
        return jsonify({"error": "Administrator role required"}), 403
    grade = db.session.get(GradeRecord, grade_id)
    if not grade:
        return jsonify({"error": "Grade not found"}), 404
    db.session.delete(grade)
    db.session.commit()
    return jsonify({"success": True})


if __name__ == "__main__":
    initialize_database()
    app.run(host="127.0.0.1", port=5000, debug=False)
