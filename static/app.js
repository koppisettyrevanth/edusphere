const rows = document.getElementById("studentRows");
const searchInput = document.getElementById("searchInput");
const classFilter = document.getElementById("classFilter");
const statusFilter = document.getElementById("statusFilter");
const modal = document.getElementById("modalBackdrop");
const form = document.getElementById("studentForm");
const attendanceRows = document.getElementById("attendanceRows");
const attendanceDate = document.getElementById("attendanceDate");
const attendanceClassFilter = document.getElementById("attendanceClassFilter");
const appShell = document.getElementById("appShell");
const authScreen = document.getElementById("authScreen");
const courseRows = document.getElementById("courseRows");
const gradeRows = document.getElementById("gradeRows");
const userRows = document.getElementById("userRows");
let students = [];
let attendanceStudents = [];
let coursesList = [];
let currentUser = null;
let initialSetup = false;
let selectedCourseId = null;
let csrfToken = "";

attendanceDate.value = new Date().toLocaleDateString("en-CA");

async function load() {
  const params = new URLSearchParams();
  if (searchInput.value) params.set("q", searchInput.value);
  if (classFilter.value) params.set("class", classFilter.value);
  if (statusFilter.value) params.set("status", statusFilter.value);

  const [studentRes, statsRes] = await Promise.all([
    apiFetch(`/api/students?${params}`),
    apiFetch("/api/stats")
  ]);
  students = await studentRes.json();
  const stats = await statsRes.json();

  document.getElementById("totalCount").textContent = stats.total;
  document.getElementById("activeCount").textContent = stats.active;
  document.getElementById("inactiveCount").textContent = stats.inactive;
  document.getElementById("classCount").textContent = stats.classes;

  const classes = [...new Set(students.map(s => s.class_name))].sort();
  const currentClass = classFilter.value;
  classFilter.innerHTML = '<option value="">All classes</option>' +
    classes.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join("");
  classFilter.value = currentClass;

  render();
}

async function loadAttendance() {
  const response = await apiFetch(`/api/attendance?date=${encodeURIComponent(attendanceDate.value)}`);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Could not load attendance");
  attendanceStudents = data.students;
  const classes = [...new Set(attendanceStudents.map(student => student.class_name))].sort();
  const selectedClass = attendanceClassFilter.value;
  attendanceClassFilter.innerHTML = '<option value="">All classes</option>' +
    classes.map(name => `<option value="${escapeHtml(name)}">${escapeHtml(name)}</option>`).join("");
  attendanceClassFilter.value = selectedClass;
  renderAttendance();
}

function renderAttendance() {
  const filtered = attendanceStudents.filter(student =>
    !attendanceClassFilter.value || student.class_name === attendanceClassFilter.value
  );
  attendanceRows.innerHTML = filtered.map(student => `
    <tr>
      <td><div class="student-cell"><div class="student-avatar">${escapeHtml(student.name.split(/\s+/).map(n => n[0]).slice(0, 2).join("").toUpperCase())}</div><div><strong>${escapeHtml(student.name)}</strong><span>${escapeHtml(student.email)}</span></div></div></td>
      <td>${escapeHtml(student.student_id)}</td>
      <td>${escapeHtml(student.class_name)}</td>
      <td>
        <select class="attendance-select status-${student.attendance.toLowerCase()}" data-action="attendance" data-student-id="${student.id}" aria-label="Attendance status for ${escapeHtml(student.name)}">
          ${["Unmarked", "Present", "Absent", "Late", "Excused"].map(status => `<option${student.attendance === status ? " selected" : ""}>${status}</option>`).join("")}
        </select>
      </td>
    </tr>`).join("");
  document.getElementById("attendanceEmpty").classList.toggle("visible", filtered.length === 0);
  document.getElementById("attendanceCount").textContent = `${filtered.length} student${filtered.length === 1 ? "" : "s"}`;
  const counts = attendanceStudents.reduce((result, student) => {
    result[student.attendance.toLowerCase()] += 1;
    return result;
  }, { present: 0, absent: 0, late: 0, excused: 0, unmarked: 0 });
  document.getElementById("presentCount").textContent = counts.present;
  document.getElementById("absentCount").textContent = counts.absent;
  document.getElementById("lateCount").textContent = counts.late;
  document.getElementById("excusedCount").textContent = counts.excused;
  document.getElementById("unmarkedCount").textContent = counts.unmarked;
}

async function saveAttendance(studentId, select) {
  select.disabled = true;
  try {
    const response = await apiFetch("/api/attendance", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        student_id: studentId,
        date: attendanceDate.value,
        status: select.value
      })
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "Could not save attendance");
    const student = attendanceStudents.find(item => item.id === studentId);
    if (student) student.attendance = result.status;
    renderAttendance();
  } catch (error) {
    alert(error.message);
    await loadAttendance();
  } finally {
    select.disabled = false;
  }
}

function setSection(section) {
  if (section === "dashboard") section = "students";
  document.querySelectorAll(".nav-item").forEach(button =>
    button.classList.toggle("active", button.dataset.section === section)
  );
  const titles = {
    students: "Student Directory",
    attendance: "Daily Attendance",
    courses: "Courses & Enrollments",
    grades: "Gradebook",
    users: "Staff Accounts",
  };
  document.getElementById("pageTitle").textContent = titles[section] || titles.students;
  document.getElementById("addStudent").hidden = section !== "students" || currentUser.role !== "Admin";
  document.getElementById("addCourse").hidden = section !== "courses" || currentUser.role !== "Admin";
  document.getElementById("addGrade").hidden = section !== "grades";
  document.getElementById("addUser").hidden = section !== "users" || currentUser.role !== "Admin";
  document.getElementById("studentStats").hidden = section !== "students";
  document.getElementById("attendanceStats").hidden = section !== "attendance";
  document.getElementById("gradeStats").hidden = section !== "grades";
  document.getElementById("studentDirectory").hidden = section !== "students";
  document.getElementById("attendanceDirectory").hidden = section !== "attendance";
  document.getElementById("coursesDirectory").hidden = section !== "courses";
  document.getElementById("gradesDirectory").hidden = section !== "grades";
  document.getElementById("usersDirectory").hidden = section !== "users";
  if (section === "attendance") loadAttendance().catch(error => alert(error.message));
  if (section === "courses") loadCourses().catch(error => alert(error.message));
  if (section === "grades") loadGrades().catch(error => alert(error.message));
  if (section === "users") loadUsers().catch(error => alert(error.message));
}

function render() {
  rows.innerHTML = students.map(student => {
    const initials = student.name.split(/\s+/).map(n => n[0]).slice(0, 2).join("").toUpperCase();
    const actions = currentUser.role === "Admin" ? `<td><div class="row-actions">
        <button class="icon-button" title="Edit" data-action="edit-student" data-id="${student.id}">✎</button>
        <button class="icon-button" title="Delete" data-action="delete-student" data-id="${student.id}">⌫</button>
      </div></td>` : "";
    return `<tr>
      <td><div class="student-cell"><div class="student-avatar">${escapeHtml(initials)}</div><div><strong>${escapeHtml(student.name)}</strong><span>${escapeHtml(student.email)}</span></div></div></td>
      <td>${escapeHtml(student.student_id)}</td>
      <td>${escapeHtml(student.class_name)}</td>
      <td><span class="status ${student.status.toLowerCase()}">${escapeHtml(student.status)}</span></td>
      ${actions}
    </tr>`;
  }).join("");
  document.getElementById("emptyState").classList.toggle("visible", students.length === 0);
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, char => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;" }[char]));
}

async function apiFetch(url, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (["POST", "PUT", "PATCH", "DELETE"].includes((options.method || "GET").toUpperCase())) {
    headers["X-CSRF-Token"] = csrfToken;
  }
  const response = await fetch(url, { ...options, headers });
  if (response.status === 401 && currentUser && !url.includes("/api/auth/")) {
    currentUser = null;
    appShell.hidden = true;
    authScreen.hidden = false;
    initializeAuth();
  }
  return response;
}

function openDialog(id) {
  document.getElementById(id).classList.add("open");
}

function closeDialog(id) {
  document.getElementById(id).classList.remove("open");
}

async function initializeAuth() {
  const response = await fetch("/api/auth/status");
  const state = await response.json();
  csrfToken = state.csrf_token;
  initialSetup = !state.configured;
  if (state.authenticated) {
    enterApp(state.user, state.csrf_token);
    return;
  }
  appShell.hidden = true;
  authScreen.hidden = false;
  document.getElementById("authTitle").textContent = initialSetup ? "Set up your school" : "Welcome back";
  document.getElementById("authDescription").textContent = initialSetup
    ? "Create the first administrator account to secure your student records."
    : "Sign in to manage students, attendance, courses, and grades.";
  document.getElementById("authSubmit").textContent = initialSetup ? "Create administrator" : "Sign in";
  document.getElementById("authFootnote").hidden = !initialSetup;
  document.getElementById("authPassword").autocomplete = initialSetup ? "new-password" : "current-password";
  document.getElementById("authError").textContent = "";
}

function enterApp(user, token) {
  currentUser = user;
  csrfToken = token || csrfToken;
  authScreen.hidden = true;
  appShell.hidden = false;
  document.getElementById("profileName").textContent = user.username;
  document.getElementById("profileRole").textContent = user.role;
  const initials = user.username.split(/[\s._-]+/).filter(Boolean).slice(0, 2).map(part => part[0]).join("");
  document.getElementById("profileAvatar").textContent = (initials || user.username.slice(0, 2)).toUpperCase();
  document.querySelectorAll(".nav-item.admin-only").forEach(button => {
    button.hidden = user.role !== "Admin";
  });
  setSection("students");
  load();
  loadCourses().catch(error => alert(error.message));
}

async function loadCourses() {
  const response = await apiFetch("/api/courses");
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Could not load courses");
  coursesList = data;
  courseRows.innerHTML = coursesList.map(course => `
    <tr>
      <td><div class="course-code">${escapeHtml(course.code)}</div><strong>${escapeHtml(course.title)}</strong></td>
      <td class="description-cell">${escapeHtml(course.description || "—")}</td>
      <td>${course.enrollment_count}</td>
      <td><div class="row-actions">
        <button class="secondary-button small-button" data-action="open-enrollment" data-id="${course.id}">Enrollments</button>
        ${currentUser.role === "Admin" ? `<button class="icon-button" title="Delete course" data-action="delete-course" data-id="${course.id}">⌫</button>` : ""}
      </div></td>
    </tr>`).join("");
  document.getElementById("coursesEmpty").classList.toggle("visible", coursesList.length === 0);
  const options = '<option value="">All courses</option>' +
    coursesList.map(course => `<option value="${course.id}">${escapeHtml(course.code)} — ${escapeHtml(course.title)}</option>`).join("");
  const selectedFilter = document.getElementById("gradeCourseFilter").value;
  document.getElementById("gradeCourseFilter").innerHTML = options;
  if (coursesList.some(course => String(course.id) === selectedFilter)) {
    document.getElementById("gradeCourseFilter").value = selectedFilter;
  }
  document.getElementById("gradeCourse").innerHTML = coursesList.map(course =>
    `<option value="${course.id}">${escapeHtml(course.code)} — ${escapeHtml(course.title)}</option>`
  ).join("");
}

async function openEnrollment(courseId) {
  selectedCourseId = courseId;
  const course = coursesList.find(item => item.id === courseId);
  document.getElementById("enrollModalTitle").textContent = `Enrollments · ${course.code}`;
  document.getElementById("enrollError").textContent = "";
  openDialog("enrollModalBackdrop");
  await refreshEnrollments();
}

async function refreshEnrollments() {
  const [enrollmentResponse, studentResponse] = await Promise.all([
    apiFetch(`/api/courses/${selectedCourseId}/enrollments`),
    apiFetch("/api/students?status=Active")
  ]);
  const [enrolled, activeStudents] = await Promise.all([enrollmentResponse.json(), studentResponse.json()]);
  if (!enrollmentResponse.ok) throw new Error(enrolled.error || "Could not load enrollments");
  const enrolledIds = new Set(enrolled.map(student => student.id));
  const available = activeStudents.filter(student => !enrolledIds.has(student.id));
  document.getElementById("enrollStudent").innerHTML = available.length
    ? available.map(student => `<option value="${student.id}">${escapeHtml(student.name)} · ${escapeHtml(student.student_id)}</option>`).join("")
    : '<option value="">All active students are enrolled</option>';
  document.getElementById("enrollStudent").disabled = available.length === 0;
  document.querySelector("#enrollForm button[type=submit]").disabled = available.length === 0;
  document.getElementById("enrollmentList").innerHTML = enrolled.length
    ? enrolled.map(student => `<div class="enrollment-row"><span>${escapeHtml(student.name)} <small>${escapeHtml(student.student_id)}</small></span>${currentUser.role === "Admin" ? `<button class="icon-button" title="Remove enrollment" data-action="remove-enrollment" data-id="${student.id}">×</button>` : ""}</div>`).join("")
    : '<p class="muted-copy">No students enrolled yet.</p>';
  await loadCourses();
}

async function removeEnrollment(studentId) {
  if (!confirm("Remove this student from the course? Their grades will also be removed.")) return;
  const response = await apiFetch(`/api/courses/${selectedCourseId}/enrollments/${studentId}`, { method: "DELETE" });
  if (!response.ok) {
    const result = await response.json();
    alert(result.error || "Could not remove enrollment");
    return;
  }
  await refreshEnrollments();
}

async function deleteCourse(courseId) {
  if (!confirm("Delete this course, its enrollments, and its grades?")) return;
  const response = await apiFetch(`/api/courses/${courseId}`, { method: "DELETE" });
  if (!response.ok) {
    const result = await response.json();
    alert(result.error || "Could not delete course");
    return;
  }
  await loadCourses();
  await loadGrades();
}

async function loadEnrolledForGrade() {
  const courseId = document.getElementById("gradeCourse").value;
  if (!courseId) {
    document.getElementById("gradeStudent").innerHTML = '<option value="">Create a course first</option>';
    return;
  }
  const response = await apiFetch(`/api/courses/${courseId}/enrollments`);
  const studentsInCourse = await response.json();
  document.getElementById("gradeStudent").innerHTML = studentsInCourse.length
    ? studentsInCourse.map(student => `<option value="${student.id}">${escapeHtml(student.name)} · ${escapeHtml(student.student_id)}</option>`).join("")
    : '<option value="">Enroll students in this course first</option>';
}

async function openGradeDialog() {
  if (!coursesList.length) {
    alert("Create a course and enroll students before recording grades.");
    return;
  }
  document.getElementById("gradeForm").reset();
  document.getElementById("gradeError").textContent = "";
  document.getElementById("gradeCourse").value =
    document.getElementById("gradeCourseFilter").value || String(coursesList[0].id);
  document.getElementById("gradedAt").value = new Date().toLocaleDateString("en-CA");
  await loadEnrolledForGrade();
  openDialog("gradeModalBackdrop");
}

async function loadGrades() {
  if (!coursesList.length) await loadCourses();
  const courseId = document.getElementById("gradeCourseFilter").value;
  const url = courseId ? `/api/grades?course_id=${encodeURIComponent(courseId)}` : "/api/grades";
  const response = await apiFetch(url);
  const grades = await response.json();
  if (!response.ok) throw new Error(grades.error || "Could not load grades");
  gradeRows.innerHTML = grades.map(grade => `
    <tr>
      <td><strong>${escapeHtml(grade.student_name)}</strong></td>
      <td>${escapeHtml(grade.course_code)}</td>
      <td>${escapeHtml(grade.title)}${grade.notes ? `<span class="secondary-line">${escapeHtml(grade.notes)}</span>` : ""}</td>
      <td><strong>${grade.score} / ${grade.max_score}</strong><span class="score-pill">${grade.percentage}%</span></td>
      <td>${escapeHtml(grade.graded_at)}</td>
      <td>${currentUser.role === "Admin" ? `<button class="icon-button" title="Delete grade" data-action="delete-grade" data-id="${grade.id}">⌫</button>` : ""}</td>
    </tr>`).join("");
  document.getElementById("gradesEmpty").classList.toggle("visible", grades.length === 0);
  document.getElementById("gradeCount").textContent = grades.length;
  document.getElementById("gradeAverage").textContent = grades.length
    ? `${(grades.reduce((sum, grade) => sum + grade.percentage, 0) / grades.length).toFixed(1)}%`
    : "—";
  document.getElementById("gradedStudentCount").textContent = new Set(grades.map(grade => grade.student_id)).size;
  document.getElementById("gradedCourseCount").textContent = new Set(grades.map(grade => grade.course_id)).size;
}

async function deleteGrade(gradeId) {
  if (!confirm("Delete this grade?")) return;
  const response = await apiFetch(`/api/grades/${gradeId}`, { method: "DELETE" });
  if (!response.ok) {
    const result = await response.json();
    alert(result.error || "Could not delete grade");
    return;
  }
  await loadGrades();
}

async function loadUsers() {
  const response = await apiFetch("/api/users");
  const users = await response.json();
  if (!response.ok) throw new Error(users.error || "Could not load accounts");
  userRows.innerHTML = users.map(user => `
    <tr>
      <td><strong>${escapeHtml(user.username)}</strong>${user.id === currentUser.id ? '<span class="secondary-line">You</span>' : ""}</td>
      <td><span class="role-pill">${escapeHtml(user.role)}</span></td>
      <td>${user.id !== currentUser.id ? `<button class="icon-button" title="Delete account" data-action="delete-user" data-id="${user.id}">⌫</button>` : ""}</td>
    </tr>`).join("");
}

async function deleteUser(userId) {
  if (!confirm("Delete this staff account?")) return;
  const response = await apiFetch(`/api/users/${userId}`, { method: "DELETE" });
  if (!response.ok) {
    const result = await response.json();
    alert(result.error || "Could not delete account");
    return;
  }
  await loadUsers();
}

function openModal(student = null) {
  if (currentUser.role !== "Admin") return;
  document.getElementById("modalTitle").textContent = student ? "Edit Student" : "Add Student";
  document.getElementById("studentDbId").value = student?.id || "";
  document.getElementById("name").value = student?.name || "";
  document.getElementById("studentId").value = student?.student_id || "";
  document.getElementById("className").value = student?.class_name || "";
  document.getElementById("email").value = student?.email || "";
  document.getElementById("status").value = student?.status || "Active";
  document.getElementById("formError").textContent = "";
  modal.classList.add("open");
  document.getElementById("name").focus();
}

function closeModal() { modal.classList.remove("open"); form.reset(); }
function editStudent(id) { openModal(students.find(s => s.id === id)); }
async function deleteStudent(id) {
  if (!confirm("Delete this student?")) return;
  const response = await apiFetch(`/api/students/${id}`, { method: "DELETE" });
  if (!response.ok) {
    const result = await response.json();
    alert(result.error || "Could not delete student");
    return;
  }
  load();
}

form.addEventListener("submit", async event => {
  event.preventDefault();
  const id = document.getElementById("studentDbId").value;
  const payload = {
    name: document.getElementById("name").value,
    student_id: document.getElementById("studentId").value,
    class_name: document.getElementById("className").value,
    email: document.getElementById("email").value,
    status: document.getElementById("status").value
  };
  const response = await apiFetch(id ? `/api/students/${id}` : "/api/students", {
    method: id ? "PUT" : "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });
  if (!response.ok) {
    document.getElementById("formError").textContent = (await response.json()).error;
    return;
  }
  closeModal();
  load();
});

document.getElementById("courseForm").addEventListener("submit", async event => {
  event.preventDefault();
  const response = await apiFetch("/api/courses", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      code: document.getElementById("courseCode").value,
      title: document.getElementById("courseTitle").value,
      description: document.getElementById("courseDescription").value
    })
  });
  const result = await response.json();
  if (!response.ok) {
    document.getElementById("courseError").textContent = result.error || "Could not save course";
    return;
  }
  closeDialog("courseModalBackdrop");
  event.target.reset();
  await loadCourses();
});

document.getElementById("enrollForm").addEventListener("submit", async event => {
  event.preventDefault();
  const response = await apiFetch(`/api/courses/${selectedCourseId}/enrollments`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ student_id: Number(document.getElementById("enrollStudent").value) })
  });
  const result = await response.json();
  if (!response.ok) {
    document.getElementById("enrollError").textContent = result.error || "Could not enroll student";
    return;
  }
  await refreshEnrollments();
});

document.getElementById("gradeForm").addEventListener("submit", async event => {
  event.preventDefault();
  const response = await apiFetch("/api/grades", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      course_id: Number(document.getElementById("gradeCourse").value),
      student_id: Number(document.getElementById("gradeStudent").value),
      title: document.getElementById("assessmentTitle").value,
      score: document.getElementById("gradeScore").value,
      max_score: document.getElementById("gradeMaxScore").value,
      graded_at: document.getElementById("gradedAt").value,
      notes: document.getElementById("gradeNotes").value
    })
  });
  const result = await response.json();
  if (!response.ok) {
    document.getElementById("gradeError").textContent = result.error || "Could not save grade";
    return;
  }
  closeDialog("gradeModalBackdrop");
  await loadGrades();
});

document.getElementById("userForm").addEventListener("submit", async event => {
  event.preventDefault();
  const response = await apiFetch("/api/users", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      username: document.getElementById("newUsername").value,
      password: document.getElementById("newPassword").value,
      role: document.getElementById("newUserRole").value
    })
  });
  const result = await response.json();
  if (!response.ok) {
    document.getElementById("userError").textContent = result.error || "Could not create account";
    return;
  }
  closeDialog("userModalBackdrop");
  event.target.reset();
  await loadUsers();
});

document.getElementById("authForm").addEventListener("submit", async event => {
  event.preventDefault();
  const response = await fetch(initialSetup ? "/api/auth/setup" : "/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfToken },
    body: JSON.stringify({
      username: document.getElementById("authUsername").value,
      password: document.getElementById("authPassword").value
    })
  });
  const result = await response.json();
  if (!response.ok) {
    document.getElementById("authError").textContent = result.error || "Could not sign in";
    return;
  }
  event.target.reset();
  enterApp(result, result.csrf_token);
});

document.getElementById("addStudent").addEventListener("click", () => openModal());
document.getElementById("addCourse").addEventListener("click", () => {
  document.getElementById("courseForm").reset();
  document.getElementById("courseError").textContent = "";
  openDialog("courseModalBackdrop");
});
document.getElementById("addGrade").addEventListener("click", () => openGradeDialog().catch(error => alert(error.message)));
document.getElementById("addUser").addEventListener("click", () => {
  document.getElementById("userForm").reset();
  document.getElementById("userError").textContent = "";
  openDialog("userModalBackdrop");
});
document.getElementById("logoutButton").addEventListener("click", async () => {
  await apiFetch("/api/auth/logout", { method: "POST" });
  currentUser = null;
  await initializeAuth();
});
document.getElementById("closeModal").addEventListener("click", closeModal);
document.getElementById("cancelModal").addEventListener("click", closeModal);
modal.addEventListener("click", event => { if (event.target === modal) closeModal(); });
document.querySelectorAll("[data-close]").forEach(button => button.addEventListener("click", () => closeDialog(button.dataset.close)));
document.querySelectorAll(".modal-backdrop").forEach(backdrop => backdrop.addEventListener("click", event => {
  if (event.target === backdrop) closeDialog(backdrop.id);
}));
document.querySelectorAll(".nav-item").forEach(button => button.addEventListener("click", () => setSection(button.dataset.section)));
document.addEventListener("click", event => {
  const button = event.target.closest("[data-action]");
  if (!button) return;
  const id = Number(button.dataset.id);
  switch (button.dataset.action) {
    case "edit-student": editStudent(id); break;
    case "delete-student": deleteStudent(id); break;
    case "open-enrollment": openEnrollment(id).catch(error => alert(error.message)); break;
    case "delete-course": deleteCourse(id); break;
    case "remove-enrollment": removeEnrollment(id); break;
    case "delete-grade": deleteGrade(id); break;
    case "delete-user": deleteUser(id); break;
  }
});
document.addEventListener("change", event => {
  const select = event.target.closest('[data-action="attendance"]');
  if (select) saveAttendance(Number(select.dataset.studentId), select);
});
searchInput.addEventListener("input", load);
classFilter.addEventListener("change", load);
statusFilter.addEventListener("change", load);
attendanceDate.addEventListener("change", () => loadAttendance().catch(error => alert(error.message)));
attendanceClassFilter.addEventListener("change", renderAttendance);
document.getElementById("gradeCourseFilter").addEventListener("change", () => loadGrades().catch(error => alert(error.message)));
document.getElementById("gradeCourse").addEventListener("change", () => loadEnrolledForGrade().catch(error => alert(error.message)));
initializeAuth().catch(error => {
  document.getElementById("authError").textContent = error.message || "Could not connect to the server";
  authScreen.hidden = false;
});
