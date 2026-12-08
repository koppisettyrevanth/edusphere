import os
import unittest

os.environ["APP_ENV"] = "development"
os.environ["DATABASE_URL"] = "sqlite://"

import app


class StudentManagementTests(unittest.TestCase):
    def setUp(self):
        with app.app.app_context():
            app.db.drop_all()
            app.db.create_all()
        self.client = app.app.test_client()
        self.csrf = self.client.get("/api/auth/status").get_json()["csrf_token"]

    def tearDown(self):
        with app.app.app_context():
            app.db.session.remove()
            app.db.engine.dispose()

    def headers(self, token=None):
        return {"X-CSRF-Token": token or self.csrf}

    def create_admin(self):
        response = self.client.post(
            "/api/auth/setup",
            json={"username": "schooladmin", "password": "CorrectHorseBattery9!"},
            headers=self.headers(),
        )
        self.assertEqual(response.status_code, 201, response.get_json())
        self.csrf = response.get_json()["csrf_token"]

    def create_student(self):
        response = self.client.post(
            "/api/students",
            json={
                "name": "Test Student",
                "student_id": "TEST-001",
                "email": "test@example.invalid",
                "class_name": "Grade 9",
            },
            headers=self.headers(),
        )
        self.assertEqual(response.status_code, 201, response.get_json())
        return response.get_json()["id"]

    def test_setup_requires_csrf_and_protects_student_records(self):
        self.assertEqual(self.client.get("/api/students").status_code, 401)
        response = self.client.post(
            "/api/auth/setup",
            json={"username": "schooladmin", "password": "CorrectHorseBattery9!"},
        )
        self.assertEqual(response.status_code, 400)
        self.create_admin()
        self.assertEqual(self.client.get("/api/students").status_code, 200)

    def test_teacher_permissions_and_attendance(self):
        self.create_admin()
        student_id = self.create_student()
        created = self.client.post(
            "/api/users",
            json={"username": "teacher", "password": "TeacherPassphrase9!", "role": "Teacher"},
            headers=self.headers(),
        )
        self.assertEqual(created.status_code, 201, created.get_json())

        teacher = app.app.test_client()
        token = teacher.get("/api/auth/status").get_json()["csrf_token"]
        login = teacher.post(
            "/api/auth/login",
            json={"username": "teacher", "password": "TeacherPassphrase9!"},
            headers={"X-CSRF-Token": token},
        )
        self.assertEqual(login.status_code, 200)
        teacher_headers = {"X-CSRF-Token": login.get_json()["csrf_token"]}
        self.assertEqual(teacher.get("/api/users").status_code, 403)
        self.assertEqual(
            teacher.post(
                "/api/students",
                json={
                    "name": "Unauthorized",
                    "student_id": "TEST-002",
                    "email": "unauthorized@example.invalid",
                    "class_name": "Grade 9",
                },
                headers=teacher_headers,
            ).status_code,
            403,
        )
        marked = teacher.post(
            "/api/attendance",
            json={"student_id": student_id, "date": "2026-12-08", "status": "Present"},
            headers=teacher_headers,
        )
        self.assertEqual(marked.status_code, 200, marked.get_json())

    def test_enrollment_is_required_for_valid_grades(self):
        self.create_admin()
        student_id = self.create_student()
        course = self.client.post(
            "/api/courses",
            json={"code": "MATH-101", "title": "Algebra"},
            headers=self.headers(),
        )
        self.assertEqual(course.status_code, 201, course.get_json())
        course_id = course.get_json()["id"]
        grade = {
            "course_id": course_id,
            "student_id": student_id,
            "title": "Quiz",
            "score": 8,
            "max_score": 10,
        }
        self.assertEqual(
            self.client.post("/api/grades", json=grade, headers=self.headers()).status_code,
            400,
        )
        enrollment = self.client.post(
            f"/api/courses/{course_id}/enrollments",
            json={"student_id": student_id},
            headers=self.headers(),
        )
        self.assertEqual(enrollment.status_code, 201, enrollment.get_json())
        grade_response = self.client.post("/api/grades", json=grade, headers=self.headers())
        self.assertEqual(grade_response.status_code, 201, grade_response.get_json())
        self.assertEqual(grade_response.get_json()["percentage"], 80.0)
        self.assertEqual(
            self.client.delete(f"/api/courses/{course_id}", headers=self.headers()).status_code,
            200,
        )
        self.assertEqual(self.client.get("/api/grades").get_json(), [])


if __name__ == "__main__":
    unittest.main()
