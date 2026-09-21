import { useEffect, useState } from "react";
import "./App.css";

const API = "http://127.0.0.1:8000";

const activeSubjectStyles = (
  <style>{`
    .active-subject-box {
      background: linear-gradient(135deg, #eef2ff, #f8fafc);
      border: 1px solid #c7d2fe;
      border-radius: 14px;
      padding: 14px 16px;
    }
    .active-subject-box label {
      display: block;
      font-size: 13px;
      font-weight: 800;
      color: #3730a3;
      margin-bottom: 8px;
      text-transform: uppercase;
      letter-spacing: .04em;
    }
    .active-subject-box select {
      width: 100%;
      padding: 10px 12px;
      border: 1px solid #c7d2fe;
      border-radius: 9px;
      background: white;
      color: #172554;
      font-weight: 700;
      outline: none;
    }
    .active-subject-note {
      margin-bottom: 16px;
      padding: 12px 15px;
      border-radius: 10px;
      background: #f8fafc;
      border: 1px solid #e2e8f0;
      color: #475569;
      font-size: 14px;
    }
    .study-active-subject {
      margin-top: 24px;
      max-width: 520px;
    }
    @media (max-width: 700px) {
      .ask-ai-panel > div:first-of-type {
        grid-template-columns: 1fr !important;
      }
    }
  `}</style>
);


function App() {
  const [activeSection, setActiveSection] = useState("dashboard");

  // ============================================================
  // Student Login
  // ============================================================

  const [student, setStudent] = useState(() => {
    try {
      const saved = localStorage.getItem("student");
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });

  const [loginEmail, setLoginEmail] = useState("");
  const [loginPassword, setLoginPassword] = useState("");
  const [loginLoading, setLoginLoading] = useState(false);
  const [loginError, setLoginError] = useState("");

  // ============================================================
  // Student Sign Up
  // ============================================================

  const [authMode, setAuthMode] = useState("login");
  const [signupName, setSignupName] = useState("");
  const [signupEmail, setSignupEmail] = useState("");
  const [signupPassword, setSignupPassword] = useState("");
  const [signupConfirmPassword, setSignupConfirmPassword] = useState("");
  const [signupLoading, setSignupLoading] = useState(false);
  const [signupError, setSignupError] = useState("");


  // ============================================================
  // Student Profile
  // ============================================================

  const [profileRequired, setProfileRequired] = useState(() => {
    try {
      const saved = localStorage.getItem("student");
      return saved ? JSON.parse(saved).profile_completed === false : false;
    } catch {
      return false;
    }
  });

  const [editingProfile, setEditingProfile] = useState(false);
  const [profileCourse, setProfileCourse] = useState("");
  const [profileBranch, setProfileBranch] = useState("");
  const [profileYear, setProfileYear] = useState("");
  const [profileSemester, setProfileSemester] = useState("");
  const [profileSubjects, setProfileSubjects] = useState([""]);
  const [profileGoal, setProfileGoal] = useState("");
  const [profileLoading, setProfileLoading] = useState(false);
  const [profileError, setProfileError] = useState("");

  // ============================================================
  // Ask AI / History
  // ============================================================

  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [chatHistory, setChatHistory] = useState([]);
  const [loading, setLoading] = useState(false);

  // ============================================================
  // Study Materials
  // ============================================================

  const [file, setFile] = useState(null);
  const [uploadMessage, setUploadMessage] = useState("");
  const [uploading, setUploading] = useState(false);
  const [materials, setMaterials] = useState([]);
  const [selectedMaterial, setSelectedMaterial] = useState("");
  const [selectedSubject, setSelectedSubject] = useState("");
  const [activeSubject, setActiveSubject] = useState("");

  // ============================================================
  // Quiz / Performance
  // ============================================================

  const [quiz, setQuiz] = useState([]);
  const [quizLoading, setQuizLoading] = useState(false);
  const [selectedAnswers, setSelectedAnswers] = useState({});
  const [performance, setPerformance] = useState(null);
  const [weakTopics, setWeakTopics] = useState([]);
  const [weakConcepts, setWeakConcepts] = useState([]);
  const [recommendations, setRecommendations] = useState([]);
  const [performanceHistory, setPerformanceHistory] = useState([]);
  const [quizSourceMaterial, setQuizSourceMaterial] = useState("");

  // ============================================================
  // PYQ Analysis
  // ============================================================

  const [pyqs, setPyqs] = useState([]);
  const [selectedPyqId, setSelectedPyqId] = useState("");
  const [pyqAnalysis, setPyqAnalysis] = useState(null);
  const [pyqFile, setPyqFile] = useState(null);
  const [pyqUploadMessage, setPyqUploadMessage] = useState("");
  const [pyqUploading, setPyqUploading] = useState(false);
  const [pyqAnalyzing, setPyqAnalyzing] = useState(false);
  const [pyqQuizLoading, setPyqQuizLoading] = useState(false);

  // ============================================================
  // Profile Helpers
  // ============================================================

  const loadProfileIntoForm = (data) => {
    setProfileCourse(data?.course || "");
    setProfileBranch(data?.branch || "");
    setProfileYear(data?.year ? String(data.year) : "");
    setProfileSemester(data?.semester ? String(data.semester) : "");

    const subjects =
      Array.isArray(data?.subjects) && data.subjects.length
        ? data.subjects
        : [""];

    setProfileSubjects(subjects);
    setProfileGoal(data?.academic_goal || "");
    setProfileError("");
  };

  const updateProfileSubject = (index, value) => {
    setProfileSubjects((current) =>
      current.map((subject, i) => (i === index ? value : subject))
    );
  };

  const addProfileSubject = () => {
    setProfileSubjects((current) => [...current, ""]);
  };

  const removeProfileSubject = (index) => {
    setProfileSubjects((current) => {
      if (current.length === 1) return [""];
      return current.filter((_, i) => i !== index);
    });
  };

  // ============================================================
  // Student-specific data loading
  // ============================================================

  const clearStudentData = () => {
    setMaterials([]);
    setSelectedMaterial("");
    setSelectedSubject("");
    setActiveSubject("");
    setChatHistory([]);
    setQuestion("");
    setAnswer("");
    setFile(null);
    setUploadMessage("");
    setQuiz([]);
    setSelectedAnswers({});
    setPerformance(null);
    setWeakTopics([]);
    setWeakConcepts([]);
    setRecommendations([]);
    setPerformanceHistory([]);
    setQuizSourceMaterial("");
    setPyqQuizLoading(false);
    setPyqs([]);
    setSelectedPyqId("");
    setPyqAnalysis(null);
    setPyqFile(null);
    setPyqUploadMessage("");
  };

 const loadStudentData = async (studentId) => {
  if (!studentId) {
    clearStudentData();
    return;
  }

  // Clear old student's data before loading the new student's data.
  clearStudentData();

  try {
    const [
      materialsResponse,
      historyResponse,
      performanceResponse,
      pyqResponse,
    ] = await Promise.all([
      fetch(`${API}/study-materials?student_id=${studentId}`),
      fetch(`${API}/question-history?student_id=${studentId}`),
      fetch(`${API}/performance-history?student_id=${studentId}`),
      fetch(`${API}/pyq-materials?student_id=${studentId}`),
    ]);

    const materialsData = await materialsResponse.json();
    const historyData = await historyResponse.json();
    const performanceData = await performanceResponse.json();
    const pyqData = await pyqResponse.json();

    if (
      materialsResponse.ok &&
      materialsData.status === "success"
    ) {
      const studentMaterials = materialsData.materials || [];
      setMaterials(studentMaterials);

      if (studentMaterials.length > 0) {
        setSelectedMaterial(studentMaterials[0].filename);
        setSelectedSubject(studentMaterials[0].subject || "");
      }
    }

    if (
      historyResponse.ok &&
      historyData.status === "success"
    ) {
      const history = [...(historyData.history || [])].reverse();
      setChatHistory(history);
    }

    // Load ONLY this student's quiz history
    if (
      performanceResponse.ok &&
      performanceData.status === "success"
    ) {
      setPerformanceHistory(
        performanceData.attempts || []
      );
    }

    if (pyqResponse.ok && pyqData.status === "success") {
      const studentPyqs = pyqData.pyqs || [];
      setPyqs(studentPyqs);
      if (studentPyqs.length > 0) {
        setSelectedPyqId(String(studentPyqs[0].id));
      }
    }
  } catch (error) {
    console.error("Could not load student data:", error);
  }
};

// Load only when a logged-in student exists.
useEffect(() => {
  if (student?.id) {
    loadStudentData(student.id);
  } else {
    clearStudentData();
  }
}, [student?.id]);


  // ============================================================
  // Login
  // ============================================================

  const handleLogin = async (event) => {
    event.preventDefault();

    if (!loginEmail.trim() || !loginPassword.trim()) {
      setLoginError("Please enter your email and password.");
      return;
    }

    setLoginLoading(true);
    setLoginError("");

    try {
      const response = await fetch(`${API}/students/login`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          email: loginEmail.trim(),
          password: loginPassword,
        }),
      });

      const data = await response.json();

      if (!response.ok || data.status !== "success") {
        setLoginError(data.detail || "Invalid email or password.");
        return;
      }

      const loggedInStudent = data.student;

      clearStudentData();
      setStudent(loggedInStudent);
      localStorage.setItem("student", JSON.stringify(loggedInStudent));

      setProfileRequired(loggedInStudent.profile_completed === false);
      loadProfileIntoForm(loggedInStudent);

      const savedSubjects =
        Array.isArray(loggedInStudent.subjects)
          ? loggedInStudent.subjects.filter(Boolean)
          : [];

      setActiveSubject(savedSubjects[0] || "");

      setActiveSection("dashboard");
      setEditingProfile(false);
      setLoginEmail("");
      setLoginPassword("");
    } catch (error) {
      console.error("Login error:", error);
      setLoginError(
        "Could not connect to the backend. Make sure FastAPI is running."
      );
    } finally {
      setLoginLoading(false);
    }
  };

  // ============================================================
  // Logout
  // ============================================================

  // ============================================================
  // Student Sign Up
  // ============================================================

  const handleSignup = async (event) => {
    event.preventDefault();

    if (!signupName.trim() || !signupEmail.trim() || !signupPassword) {
      setSignupError("Please enter your name, email and password.");
      return;
    }

    if (signupPassword.length < 6) {
      setSignupError("Password must contain at least 6 characters.");
      return;
    }

    if (signupPassword !== signupConfirmPassword) {
      setSignupError("Passwords do not match.");
      return;
    }

    setSignupLoading(true);
    setSignupError("");

    try {
      const response = await fetch(`${API}/students`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          name: signupName.trim(),
          email: signupEmail.trim(),
          password: signupPassword,
        }),
      });

      const data = await response.json();

      if (!response.ok || data.status !== "success") {
        setSignupError(data.detail || "Could not create your account.");
        return;
      }

      const newStudent = data.student;

      // Store the new account locally and immediately continue
      // to the academic profile setup.
      clearStudentData();
      setStudent(newStudent);
      localStorage.setItem("student", JSON.stringify(newStudent));

      setProfileRequired(true);
      loadProfileIntoForm(newStudent);
      setActiveSubject("");
      setActiveSection("dashboard");

      setSignupName("");
      setSignupEmail("");
      setSignupPassword("");
      setSignupConfirmPassword("");
    } catch (error) {
      console.error("Signup error:", error);
      setSignupError(
        "Could not connect to the backend. Make sure FastAPI is running."
      );
    } finally {
      setSignupLoading(false);
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("student");

    clearStudentData();

    setStudent(null);
    setProfileRequired(false);
    setEditingProfile(false);

    setProfileCourse("");
    setProfileBranch("");
    setProfileYear("");
    setProfileSemester("");
    setProfileSubjects([""]);
    setProfileGoal("");

    setActiveSection("dashboard");
  };

  // ============================================================
  // Save / Edit Profile
  // ============================================================

  const saveStudentProfile = async () => {
    if (!student) return;

    if (
      !profileCourse.trim() ||
      !profileBranch.trim() ||
      !profileYear ||
      !profileSemester
    ) {
      setProfileError(
        "Please enter your course, branch, year and semester."
      );
      return;
    }

    const cleanedSubjects = profileSubjects
      .map((subject) => subject.trim())
      .filter(Boolean);

    if (!cleanedSubjects.length) {
      setProfileError("Please enter at least one subject.");
      return;
    }

    setProfileLoading(true);
    setProfileError("");

    try {
      const response = await fetch(
        `${API}/students/${student.id}/profile`,
        {
          method: "PUT",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            course: profileCourse.trim(),
            branch: profileBranch.trim(),
            year: Number(profileYear),
            semester: Number(profileSemester),
            subjects: cleanedSubjects,
            academic_goal: profileGoal.trim() || null,
          }),
        }
      );

      const data = await response.json();

      if (!response.ok || data.status !== "success") {
        setProfileError(
          data.detail || "Could not save your profile."
        );
        return;
      }

      const updatedStudent = data.student;

      setStudent(updatedStudent);
      localStorage.setItem("student", JSON.stringify(updatedStudent));

      setProfileRequired(false);
      setEditingProfile(false);

      const updatedSubjects =
        Array.isArray(updatedStudent.subjects)
          ? updatedStudent.subjects.filter(Boolean)
          : [];

      setActiveSubject((current) =>
        updatedSubjects.includes(current)
          ? current
          : updatedSubjects[0] || ""
      );

      setActiveSection("dashboard");
    } catch (error) {
      console.error("Profile save error:", error);
      setProfileError(
        "Could not connect to the backend. Make sure FastAPI is running."
      );
    } finally {
      setProfileLoading(false);
    }
  };

  const openEditProfile = () => {
    loadProfileIntoForm(student);
    setEditingProfile(true);
    setProfileRequired(false);
  };

  // ============================================================
  // Ask AI
  // ============================================================

  const askAI = async () => {
    if (!student?.id) {
      alert("Please login first.");
      return;
    }

    if (!question.trim()) {
      alert("Please enter a question.");
      return;
    }

    if (!activeSubject) {
      alert("Please select an active subject first.");
      return;
    }

    if (!selectedMaterial) {
      alert("Please select a study material first.");
      return;
    }

    const currentQuestion = question.trim();

    setLoading(true);
    setAnswer("");

    try {
      const response = await fetch(
        `${API}/ask-ai?question=${encodeURIComponent(
          currentQuestion
        )}&material=${encodeURIComponent(
          selectedMaterial
        )}&subject=${encodeURIComponent(
          activeSubject
        )}&student_id=${student.id}`,
        { method: "POST" }
      );

      const data = await response.json();

      if (response.ok && data.status === "success") {
        const newChat = {
          id: data.history_id,
          question: currentQuestion,
          answer: data.answer,
          material: selectedMaterial,
          subject: activeSubject,
        };

        setChatHistory((previous) => [...previous, newChat]);
        setAnswer(data.answer);
        setQuestion("");
      } else {
        alert(data.detail || "Could not get an answer.");
      }
    } catch (error) {
      console.error("Ask AI error:", error);
      alert(
        "Could not connect to the backend. Make sure FastAPI is running."
      );
    } finally {
      setLoading(false);
    }
  };

  // ============================================================
  // Upload PDF
  // ============================================================

  const uploadPDF = async () => {
    if (!student?.id) {
      alert("Please login first.");
      return;
    }

    if (!activeSubject) {
      setUploadMessage("Please select the subject for this PDF first.");
      return;
    }

    if (!file) {
      setUploadMessage("Please select a PDF first.");
      return;
    }

    setUploading(true);
    setUploadMessage("");

    const formData = new FormData();
    formData.append("file", file);

    try {
      const response = await fetch(
        `${API}/upload-material?student_id=${student.id}&subject=${encodeURIComponent(
          activeSubject
        )}`,
        {
          method: "POST",
          body: formData,
        }
      );

      const data = await response.json();

      if (response.ok && data.status === "success") {
        setUploadMessage(
          `Uploaded successfully: ${data.filename} (${data.pages} pages)`
        );

        setFile(null);
        await loadStudentData(student.id);
      } else {
        setUploadMessage(data.detail || "Upload failed.");
      }
    } catch (error) {
      console.error("Upload error:", error);
      setUploadMessage(
        "Could not connect to the backend. Make sure FastAPI is running."
      );
    } finally {
      setUploading(false);
    }
  };

  // ============================================================
  // PYQ Upload / Analysis
  // ============================================================

  const uploadPYQ = async () => {
    if (!student?.id) {
      alert("Please login first.");
      return;
    }

    if (!activeSubject) {
      setPyqUploadMessage("Please select the active subject first.");
      return;
    }

    if (!pyqFile) {
      setPyqUploadMessage("Please select a PYQ PDF first.");
      return;
    }

    setPyqUploading(true);
    setPyqUploadMessage("");
    setPyqAnalysis(null);

    const formData = new FormData();
    formData.append("file", pyqFile);

    try {
      const response = await fetch(
        `${API}/upload-pyq?student_id=${student.id}&subject=${encodeURIComponent(activeSubject)}`,
        { method: "POST", body: formData }
      );

      const data = await response.json();

      if (response.ok && data.status === "success") {
        setPyqUploadMessage(`Uploaded successfully: ${data.filename} (${data.pages} pages)`);
        setPyqFile(null);
        await loadStudentData(student.id);
        if (data.pyq_id) setSelectedPyqId(String(data.pyq_id));
      } else {
        setPyqUploadMessage(data.detail || "PYQ upload failed.");
      }
    } catch (error) {
      console.error("PYQ upload error:", error);
      setPyqUploadMessage("Could not connect to the backend. Make sure FastAPI is running.");
    } finally {
      setPyqUploading(false);
    }
  };

  const analyzePYQ = async () => {
    if (!student?.id) {
      alert("Please login first.");
      return;
    }

    if (!selectedPyqId) {
      alert("Please select a PYQ first.");
      return;
    }

    setPyqAnalyzing(true);

    try {
      const response = await fetch(
        `${API}/analyze-pyq?student_id=${student.id}&pyq_id=${selectedPyqId}`,
        { method: "POST" }
      );

      const data = await response.json();

      if (response.ok && data.status === "success") {
        setPyqAnalysis(data);
      } else {
        alert(data.detail || "Could not analyze PYQ.");
      }
    } catch (error) {
      console.error("PYQ analysis error:", error);
      alert("Could not connect to the backend. Make sure FastAPI is running.");
    } finally {
      setPyqAnalyzing(false);
    }
  };

  // ============================================================
  // Generate Quiz from PYQ
  // ============================================================

  const generatePYQQuiz = async () => {
    if (!student?.id) {
      alert("Please login first.");
      return;
    }

    if (!selectedPyqId) {
      alert("Please select a PYQ first.");
      return;
    }

    setPyqQuizLoading(true);
    setQuiz([]);
    setSelectedAnswers({});
    setPerformance(null);
    setWeakTopics([]);
    setWeakConcepts([]);
    setRecommendations([]);

    try {
      const response = await fetch(
        `${API}/generate-pyq-quiz?pyq_id=${selectedPyqId}&student_id=${student.id}`,
        { method: "POST" }
      );

      const data = await response.json();

      if (response.ok && data.status === "success") {
        setQuiz(data.questions || []);
        setSelectedSubject(data.subject || "");
        setSelectedMaterial(data.material || "");
        setQuizSourceMaterial(data.material || "");
        setActiveSection("quiz");
      } else {
        alert(data.detail || "Could not generate quiz from PYQ.");
      }
    } catch (error) {
      console.error("PYQ quiz error:", error);
      alert(
        "Could not connect to the backend. Make sure FastAPI is running."
      );
    } finally {
      setPyqQuizLoading(false);
    }
  };

  // ============================================================
  // PYQ Analysis Section
  // ============================================================

  const renderPYQ = () => {
    const analysis = pyqAnalysis?.analysis;

    return (
      <>
        <div className="page-card">
          <div className="page-title">
            <span>📄</span>
            <div>
              <span className="section-label">PREVIOUS YEAR QUESTIONS</span>
              <h2>PYQ Analysis</h2>
              <p>Upload a previous-year question paper and analyze important questions and keywords.</p>
            </div>
          </div>

          <div className="active-subject-box" style={{ marginBottom: "18px" }}>
            <label>🎯 Active Subject</label>
            <select value={activeSubject} onChange={(e) => setActiveSubject(e.target.value)}>
              <option value="">Select subject</option>
              {(student.subjects || []).filter(Boolean).map((subject, index) => (
                <option key={`${subject}-${index}`} value={subject}>{subject}</option>
              ))}
            </select>
          </div>

          <div className="upload-box">
            <div className="upload-icon">📄</div>
            <h3>Upload PYQ PDF</h3>
            <p>This PYQ will be saved under the active subject.</p>
            <input type="file" accept=".pdf" onChange={(e) => setPyqFile(e.target.files[0] || null)} />
            <button className="primary-button" onClick={uploadPYQ} disabled={pyqUploading}>
              {pyqUploading ? "Uploading..." : "Upload PYQ"}
            </button>
            {pyqUploadMessage && <p className="upload-message">{pyqUploadMessage}</p>}
          </div>
        </div>

        <div className="page-card">
          <span className="section-label">YOUR PYQ LIBRARY</span>
          <h2>📚 Uploaded PYQs</h2>

          {!pyqs.length ? (
            <div className="empty-state">
              <span>📂</span>
              <p>No PYQs uploaded yet.</p>
            </div>
          ) : (
            <>
              <select
                value={selectedPyqId}
                onChange={(e) => { setSelectedPyqId(e.target.value); setPyqAnalysis(null); }}
                style={{ width: "100%", padding: "12px", borderRadius: "10px", border: "1px solid #cbd5e1", marginTop: "12px" }}
              >
                {pyqs
                  .filter((pyq) => !activeSubject || pyq.subject === activeSubject)
                  .map((pyq) => (
                    <option key={pyq.id} value={pyq.id}>
                      {pyq.subject} — {pyq.filename}
                    </option>
                  ))}
              </select>

              <div style={{ display: "flex", gap: "10px", flexWrap: "wrap", marginTop: "14px" }}>
                <button
                  className="primary-button"
                  onClick={analyzePYQ}
                  disabled={pyqAnalyzing || !selectedPyqId}
                >
                  {pyqAnalyzing ? "Analyzing..." : "Analyze PYQ →"}
                </button>

                <button
                  className="primary-button"
                  onClick={generatePYQQuiz}
                  disabled={pyqQuizLoading || !selectedPyqId}
                >
                  {pyqQuizLoading
                    ? "Generating Quiz..."
                    : "Generate Quiz from PYQ →"}
                </button>
              </div>
            </>
          )}
        </div>

        {analysis && (
          <>
            <div className="page-card">
              <span className="section-label">ANALYSIS RESULT</span>
              <h2>📊 {pyqAnalysis.filename}</h2>
              <p><strong>Subject:</strong> {pyqAnalysis.subject}</p>

              <div className="performance-grid" style={{ marginTop: "18px" }}>
                <div className="performance-stat">
                  <span className="performance-icon">📝</span>
                  <h3>{analysis.total_questions}</h3>
                  <p>Questions Found</p>
                </div>
                <div className="performance-stat score-stat">
                  <span className="performance-icon">🔥</span>
                  <h3>{analysis.important_keywords?.length || 0}</h3>
                  <p>Important Keywords</p>
                </div>
              </div>
            </div>

            <div className="page-card">
              <span className="section-label">FREQUENTLY OCCURRING TERMS</span>
              <h2>🔥 Important Keywords</h2>
              <div style={{ display: "flex", gap: "10px", flexWrap: "wrap", marginTop: "16px" }}>
                {(analysis.important_keywords || []).map(([keyword, count]) => (
                  <span key={keyword} style={{ padding: "9px 13px", borderRadius: "999px", background: "#eef2ff", color: "#3730a3", fontWeight: 700 }}>
                    {keyword} × {count}
                  </span>
                ))}
              </div>
            </div>

            <div className="page-card">
              <span className="section-label">EXTRACTED QUESTIONS</span>
              <h2>📋 Questions Found</h2>
              <div style={{ display: "grid", gap: "12px", marginTop: "18px" }}>
                {(analysis.questions || []).map((item) => (
                  <div key={item.question_number} style={{ padding: "15px", border: "1px solid #e2e8f0", borderRadius: "12px", background: "#f8fafc" }}>
                    <strong>Question {item.question_number}</strong>
                    <p style={{ margin: "8px 0 0", lineHeight: 1.6 }}>{item.question}</p>
                  </div>
                ))}
              </div>
            </div>
          </>
        )}
      </>
    );
  };

  // ============================================================
  // Quiz
  // ============================================================

  const generateQuiz = async () => {
    if (!student?.id) {
      alert("Please login first.");
      return;
    }

    if (!activeSubject) {
      alert("Please select an active subject first.");
      return;
    }

    if (!selectedMaterial) {
      alert("Please select a study material first.");
      return;
    }

    setQuizLoading(true);
    setQuizSourceMaterial(selectedMaterial || "");
    setQuiz([]);
    setSelectedAnswers({});
    setPerformance(null);
    setWeakTopics([]);
    setWeakConcepts([]);
    setRecommendations([]);

    try {
      const response = await fetch(
        `${API}/generate-quiz?material=${encodeURIComponent(
          selectedMaterial
        )}&subject=${encodeURIComponent(
          activeSubject
        )}&student_id=${student.id}`,
        { method: "POST" }
      );

      const data = await response.json();

      if (response.ok && data.status === "success") {
        setQuiz(data.questions || []);
        setSelectedSubject(data.subject || "");
        setQuizSourceMaterial(data.material || selectedMaterial || "");
      } else {
        alert(data.detail || "Could not generate quiz.");
      }
    } catch (error) {
      console.error("Quiz error:", error);
      alert(
        "Could not connect to the backend. Make sure FastAPI is running."
      );
    } finally {
      setQuizLoading(false);
    }
  };

  const selectAnswer = (questionNumber, answerValue) => {
    setSelectedAnswers((previous) => ({
      ...previous,
      [questionNumber]: answerValue,
    }));
  };

  const submitQuiz = async () => {
    if (!quiz.length) return;

    const results = quiz.map((q) => ({
      topic: selectedSubject,
      question: q.question,
      correct:
        selectedAnswers[q.question_number] === q.correct_answer,
    }));

    try {
      const response = await fetch(
            `${API}/analyze-performance?student_id=${student.id}&material=${encodeURIComponent(
              quizSourceMaterial || selectedMaterial
              )}`,
         {
           method: "POST",
          headers: {
          "Content-Type": "application/json",
            },
           body: JSON.stringify(results),
            }
               );
      const data = await response.json();

      if (response.ok && data.status === "success") {
  setPerformance(data.performance);
  setWeakTopics(data.weak_topics || []);
  setRecommendations(data.recommendations || []);
  setWeakConcepts(data.weak_concepts || []);

  // Add the newly completed quiz to the student's history
  const newAttempt = {
    id: data.attempt_id,
    subject: selectedSubject,
    material: selectedMaterial,
    total_questions: data.performance.total_questions,
    correct_answers: data.performance.correct_answers,
    incorrect_answers: data.performance.incorrect_answers,
    score_percentage: data.performance.score_percentage,
    attempted_at: new Date().toISOString(),
  };

  setPerformanceHistory((previous) => [
    newAttempt,
    ...previous,
  ]);

  setActiveSection("performance");

        alert(
          `Quiz completed!\n\nScore: ${data.performance.correct_answers}/${data.performance.total_questions}\nPercentage: ${data.performance.score_percentage}%`
        );
      } else {
        alert(data.detail || "Could not analyze performance.");
      }
    } catch (error) {
      console.error("Performance error:", error);
      alert(
        "Could not connect to the backend. Make sure FastAPI is running."
      );
    }
  };

  const handleMaterialChange = (event) => {
    const filename = event.target.value;
    setSelectedMaterial(filename);

    const selected = materials.find(
      (material) => material.filename === filename
    );

    setSelectedSubject(selected?.subject || "");
  };

  // ============================================================
  // Profile UI
  // ============================================================

  const renderStudentProfile = (isFirstSetup = false) => (
    <div
      style={{
        maxWidth: "900px",
        margin: "30px auto",
        background: "white",
        borderRadius: "24px",
        padding: "38px",
        boxShadow: "0 14px 40px rgba(30, 41, 59, 0.10)",
        border: "1px solid #e2e8f0",
      }}
    >
      <div style={{ marginBottom: "28px" }}>
        <span className="section-label">
          {isFirstSetup ? "FIRST-TIME SETUP" : "STUDENT PROFILE"}
        </span>

        <h2 style={{ marginBottom: "8px", color: "#172554" }}>
          {isFirstSetup
            ? "Complete Your Academic Profile 🎓"
            : "Edit Academic Profile ✏️"}
        </h2>

        <p style={{ color: "#64748b", lineHeight: 1.6 }}>
          {isFirstSetup
            ? "Tell us about your course and subjects so we can personalize your learning experience."
            : "Update your academic information whenever it changes."}
        </p>
      </div>

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))",
          gap: "18px",
        }}
      >
        <div>
          <label className="profile-label">Course</label>
          <input
            className="profile-input"
            value={profileCourse}
            onChange={(e) => setProfileCourse(e.target.value)}
            placeholder="e.g. B.Tech"
          />
        </div>

        <div>
          <label className="profile-label">Branch</label>
          <input
            className="profile-input"
            value={profileBranch}
            onChange={(e) => setProfileBranch(e.target.value)}
            placeholder="e.g. Data Science"
          />
        </div>

        <div>
          <label className="profile-label">Year</label>
          <select
            className="profile-input"
            value={profileYear}
            onChange={(e) => setProfileYear(e.target.value)}
          >
            <option value="">Select year</option>
            {[1, 2, 3, 4].map((year) => (
              <option key={year} value={year}>
                Year {year}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="profile-label">Semester</label>
          <select
            className="profile-input"
            value={profileSemester}
            onChange={(e) => setProfileSemester(e.target.value)}
          >
            <option value="">Select semester</option>
            {Array.from({ length: 8 }, (_, index) => (
              <option key={index + 1} value={index + 1}>
                Semester {index + 1}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div style={{ marginTop: "28px" }}>
        <label className="profile-label">Your Subjects</label>

        <p
          style={{
            color: "#64748b",
            fontSize: "14px",
            marginTop: 0,
            marginBottom: "16px",
          }}
        >
          Enter the subjects you are currently studying. Add as many as you
          need.
        </p>

        <div
          style={{
            display: "flex",
            flexDirection: "column",
            gap: "12px",
          }}
        >
          {profileSubjects.map((subject, index) => (
            <div
              key={index}
              style={{
                display: "flex",
                alignItems: "center",
                gap: "10px",
              }}
            >
              <span
                style={{
                  minWidth: "85px",
                  fontWeight: 600,
                  color: "#334155",
                }}
              >
                Subject {index + 1}
              </span>

              <input
                type="text"
                className="profile-input"
                value={subject}
                onChange={(e) =>
                  updateProfileSubject(index, e.target.value)
                }
                placeholder="Enter subject name"
                style={{ flex: 1 }}
              />

              <button
                type="button"
                onClick={() => removeProfileSubject(index)}
                disabled={profileSubjects.length === 1}
                style={{
                  margin: 0,
                  padding: "10px 13px",
                  border: "1px solid #fecaca",
                  borderRadius: "8px",
                  background: "#fff1f2",
                  color: "#dc2626",
                  cursor:
                    profileSubjects.length === 1
                      ? "not-allowed"
                      : "pointer",
                }}
              >
                ✕
              </button>
            </div>
          ))}
        </div>

        <button
          type="button"
          onClick={addProfileSubject}
          style={{
            marginTop: "14px",
            padding: "10px 16px",
            border: "1px solid #c7d2fe",
            borderRadius: "9px",
            background: "#eef2ff",
            color: "#3730a3",
            fontWeight: 600,
            cursor: "pointer",
          }}
        >
          + Add Subject
        </button>
      </div>

      <div style={{ marginTop: "26px" }}>
        <label className="profile-label">
          Academic Goal <span style={{ color: "#94a3b8" }}>(Optional)</span>
        </label>

        <textarea
          className="profile-input profile-textarea"
          value={profileGoal}
          onChange={(e) => setProfileGoal(e.target.value)}
          placeholder="e.g. Prepare for placements, improve DBMS..."
        />
      </div>

      {profileError && (
        <div
          style={{
            marginTop: "20px",
            padding: "12px 15px",
            borderRadius: "10px",
            background: "#fef2f2",
            color: "#b91c1c",
          }}
        >
          ⚠️ {profileError}
        </div>
      )}

      <div
        style={{
          display: "flex",
          justifyContent: "flex-end",
          gap: "12px",
          marginTop: "28px",
        }}
      >
        {!isFirstSetup && (
          <button
            className="secondary-button"
            onClick={() => setEditingProfile(false)}
            disabled={profileLoading}
          >
            Cancel
          </button>
        )}

        <button
          className="primary-button"
          onClick={saveStudentProfile}
          disabled={profileLoading}
        >
          {profileLoading
            ? "Saving..."
            : isFirstSetup
            ? "Save & Continue →"
            : "Save Changes →"}
        </button>
      </div>
    </div>
  );

  // ============================================================
  // Login / Sign Up UI
  // ============================================================

  const renderLogin = () => {
    const isSignup = authMode === "signup";

    return (
      <div
        style={{
          minHeight: "calc(100vh - 40px)",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          padding: "30px 20px",
        }}
      >
        <div
          style={{
            width: "100%",
            maxWidth: "460px",
            background: "white",
            borderRadius: "24px",
            padding: "40px",
            boxShadow: "0 18px 50px rgba(30, 41, 59, 0.12)",
            border: "1px solid #e2e8f0",
          }}
        >
          <div style={{ textAlign: "center", marginBottom: "28px" }}>
            <div
              style={{
                width: "76px",
                height: "76px",
                margin: "0 auto 16px",
                borderRadius: "20px",
                background: "#eef2ff",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                fontSize: "42px",
              }}
            >
              🎓
            </div>

            <h1 style={{ margin: 0, color: "#172554", fontSize: "28px" }}>
              {isSignup ? "Create Student Account" : "Student Login"}
            </h1>

            <p style={{ marginTop: "10px", color: "#64748b", lineHeight: 1.6 }}>
              {isSignup
                ? "Create your account first. We'll ask for your academic details next."
                : "Login to access your personalized AI learning assistant."}
            </p>
          </div>

          {!isSignup ? (
            <form onSubmit={handleLogin}>
              <label className="profile-label">Email</label>
              <input
                type="email"
                value={loginEmail}
                onChange={(e) => setLoginEmail(e.target.value)}
                placeholder="Enter your email"
                autoComplete="email"
                className="profile-input"
                style={{ marginBottom: "18px" }}
              />

              <label className="profile-label">Password</label>
              <input
                type="password"
                value={loginPassword}
                onChange={(e) => setLoginPassword(e.target.value)}
                placeholder="Enter your password"
                autoComplete="current-password"
                className="profile-input"
                style={{ marginBottom: "18px" }}
              />

              {loginError && (
                <div
                  style={{
                    marginBottom: "18px",
                    padding: "12px 14px",
                    borderRadius: "10px",
                    background: "#fef2f2",
                    color: "#b91c1c",
                  }}
                >
                  ⚠️ {loginError}
                </div>
              )}

              <button
                type="submit"
                className="primary-button"
                disabled={loginLoading}
                style={{ width: "100%" }}
              >
                {loginLoading ? "Logging in..." : "Login →"}
              </button>
            </form>
          ) : (
            <form onSubmit={handleSignup}>
              <label className="profile-label">Full Name</label>
              <input
                type="text"
                value={signupName}
                onChange={(e) => setSignupName(e.target.value)}
                placeholder="Enter your full name"
                autoComplete="name"
                className="profile-input"
                style={{ marginBottom: "18px" }}
              />

              <label className="profile-label">Email</label>
              <input
                type="email"
                value={signupEmail}
                onChange={(e) => setSignupEmail(e.target.value)}
                placeholder="Enter your email"
                autoComplete="email"
                className="profile-input"
                style={{ marginBottom: "18px" }}
              />

              <label className="profile-label">Password</label>
              <input
                type="password"
                value={signupPassword}
                onChange={(e) => setSignupPassword(e.target.value)}
                placeholder="At least 6 characters"
                autoComplete="new-password"
                className="profile-input"
                style={{ marginBottom: "18px" }}
              />

              <label className="profile-label">Confirm Password</label>
              <input
                type="password"
                value={signupConfirmPassword}
                onChange={(e) => setSignupConfirmPassword(e.target.value)}
                placeholder="Re-enter your password"
                autoComplete="new-password"
                className="profile-input"
                style={{ marginBottom: "18px" }}
              />

              {signupError && (
                <div
                  style={{
                    marginBottom: "18px",
                    padding: "12px 14px",
                    borderRadius: "10px",
                    background: "#fef2f2",
                    color: "#b91c1c",
                  }}
                >
                  ⚠️ {signupError}
                </div>
              )}

              <button
                type="submit"
                className="primary-button"
                disabled={signupLoading}
                style={{ width: "100%" }}
              >
                {signupLoading ? "Creating account..." : "Create Account →"}
              </button>
            </form>
          )}

          <div
            style={{
              marginTop: "24px",
              paddingTop: "20px",
              borderTop: "1px solid #e2e8f0",
              textAlign: "center",
            }}
          >
            <span style={{ color: "#64748b", fontSize: "14px" }}>
              {isSignup ? "Already have an account?" : "Don't have an account?"}
            </span>

            <button
              type="button"
              onClick={() => {
                setAuthMode(isSignup ? "login" : "signup");
                setLoginError("");
                setSignupError("");
              }}
              style={{
                marginTop: 0,
                marginLeft: "6px",
                padding: 0,
                border: "none",
                background: "transparent",
                color: "#4338ca",
                fontWeight: 800,
                fontSize: "14px",
                cursor: "pointer",
              }}
            >
              {isSignup ? "Login" : "Sign Up"}
            </button>
          </div>
        </div>
      </div>
    );
  };

  // ============================================================
  // Dashboard
  // ============================================================

  const renderDashboard = () => (
    <>
      <section className="dashboard-welcome card">
        <h2>🏠 Student Dashboard</h2>
        <p>Welcome to your personalized AI-powered learning assistant.</p>

        <div className="dashboard-grid">
          <div
            className="dashboard-card study-card"
            onClick={() => setActiveSection("study")}
          >
            <div className="dashboard-icon">📚</div>
            <div className="card-number">01</div>
            <h3>Study Material</h3>
            <p>Upload and learn from your study PDFs.</p>
            <span className="card-action">Open Materials →</span>
          </div>

          <div
            className="dashboard-card quiz-card"
            onClick={() => setActiveSection("quiz")}
          >
            <div className="dashboard-icon">📝</div>
            <div className="card-number">02</div>
            <h3>Quiz</h3>
            <p>Test your knowledge with AI-generated questions.</p>
            <span className="card-action">Start Quiz →</span>
          </div>

          <div
            className="dashboard-card performance-card"
            onClick={() => setActiveSection("performance")}
          >
            <div className="dashboard-icon">📊</div>
            <div className="card-number">03</div>
            <h3>Performance</h3>
            <p>Track your learning performance and weak areas.</p>
            <span className="card-action">View Progress →</span>
          </div>

          <div
            className="dashboard-card history-card"
            onClick={() => setActiveSection("history")}
          >
            <div className="dashboard-icon">📖</div>
            <div className="card-number">04</div>
            <h3>Question History</h3>
            <p>Review your previous AI questions and answers.</p>
            <span className="card-action">View History →</span>
          </div>
        </div>
      </section>

      <section className="ask-ai-panel">
        <div className="ask-ai-header">
          <div className="ai-title-icon">🤖</div>
          <div>
            <span className="section-label">YOUR AI STUDY PARTNER</span>
            <h2>Ask AI Anything</h2>
            <p>
              Ask questions about your selected study material and get answers
              based on your PDFs.
            </p>
          </div>
        </div>

        <div
          style={{
            display: "grid",
            gridTemplateColumns: "minmax(220px, 0.8fr) minmax(280px, 1.2fr)",
            gap: "14px",
            marginBottom: "18px",
          }}
        >
          <div className="active-subject-box">
            <label>🎯 Active Subject</label>
            <select
              value={activeSubject}
              onChange={(e) => setActiveSubject(e.target.value)}
            >
              <option value="">Select subject</option>
              {(student.subjects || []).filter(Boolean).map((subject, index) => (
                <option key={`${subject}-${index}`} value={subject}>
                  {subject}
                </option>
              ))}
            </select>
          </div>

          <div className="selected-material-bar">
            <span>📄 Study Material:</span>
            <strong>{selectedMaterial || "No material selected"}</strong>
          </div>
        </div>

        <div className="active-subject-note">
          Questions and quizzes will use <strong>{activeSubject || "your selected subject"}</strong>.
          Your PDF is assigned to the subject you choose when uploading it.
        </div>

        <div className="ask-input-area">
          <textarea
            placeholder="Ask a question about your study material..."
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />

          <button
            className="primary-button ask-button"
            onClick={askAI}
            disabled={loading}
          >
            {loading ? "Thinking..." : "Ask AI →"}
          </button>
        </div>

        {answer && (
          <div className="answer modern-answer">
            <div className="answer-heading">
              <span>🤖</span>
              <h3>AI Answer</h3>
            </div>
            <p>{answer}</p>
          </div>
        )}
      </section>
    </>
  );

  // ============================================================
  // Study Material
  // ============================================================

  const renderStudyMaterial = () => (
    <div className="page-card">
      <div className="page-title">
        <span>📚</span>
        <div>
          <span className="section-label">LEARNING RESOURCES</span>
          <h2>Study Material</h2>
          <p>Upload and manage your study material PDFs.</p>
        </div>
      </div>

      <div className="upload-box">
        <div className="upload-icon">📄</div>
        <h3>Upload Study Material</h3>
        <p>
          Choose the subject yourself. The system will not guess the subject
          from the PDF.
        </p>

        <label className="profile-label" style={{ textAlign: "left" }}>
          Assign PDF to Subject
        </label>

        <select
          value={activeSubject}
          onChange={(e) => setActiveSubject(e.target.value)}
          style={{
            width: "100%",
            maxWidth: "520px",
            marginBottom: "16px",
          }}
        >
          <option value="">Select subject</option>
          {(student.subjects || []).filter(Boolean).map((subject, index) => (
            <option key={`${subject}-${index}`} value={subject}>
              {subject}
            </option>
          ))}
        </select>

        <input
          type="file"
          accept=".pdf"
          onChange={(e) => setFile(e.target.files[0] || null)}
        />

        <button
          className="primary-button"
          onClick={uploadPDF}
          disabled={uploading}
        >
          {uploading ? "Uploading..." : "Upload PDF"}
        </button>

        {uploadMessage && (
          <p className="upload-message">{uploadMessage}</p>
        )}
      </div>

      <div className="active-subject-box study-active-subject">
        <label>🎯 Active Subject</label>
        <select
          value={activeSubject}
          onChange={(e) => setActiveSubject(e.target.value)}
        >
          <option value="">Select subject</option>
          {(student.subjects || []).filter(Boolean).map((subject, index) => (
            <option key={`${subject}-${index}`} value={subject}>
              {subject}
            </option>
          ))}
        </select>
      </div>

      <div className="content-divider"></div>

      <h3 className="subsection-title">📚 Available Study Materials</h3>

      {!materials.length ? (
        <div className="empty-state">
          <span>📂</span>
          <p>No study materials uploaded yet.</p>
        </div>
      ) : (
        <div className="materials-grid">
          {materials.map((material) => (
            <div className="material-item" key={material.id}>
              <div className="material-icon">📄</div>
              <div>
                <h4>{material.subject}</h4>
                <p>{material.filename}</p>
                <small>{material.pages} pages</small>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );

  // ============================================================
  // Quiz
  // ============================================================

  const renderQuiz = () => (
    <div className="page-card">
      <div className="page-title">
        <span>📝</span>
        <div>
          <span className="section-label">PRACTICE & LEARN</span>
          <h2>AI Quiz</h2>
          <p>Generate practice questions from your study material.</p>
        </div>
      </div>

      <div className="quiz-generator-box">
        <label>🎯 Active Subject</label>

        <select
          value={activeSubject}
          onChange={(e) => {
            const subject = e.target.value;
            setActiveSubject(subject);

            const firstMaterial = materials.find(
              (material) => material.subject === subject
            );

            setSelectedMaterial(firstMaterial?.filename || "");
            setSelectedSubject(subject);
          }}
        >
          <option value="">Select subject</option>
          {(student.subjects || []).filter(Boolean).map((subject, index) => (
            <option key={`${subject}-${index}`} value={subject}>
              {subject}
            </option>
          ))}
        </select>

        <label>📚 Select Study Material</label>

        <select value={selectedMaterial} onChange={handleMaterialChange}>
          <option value="">Select a PDF</option>
          {materials
            .filter(
              (material) =>
                !activeSubject || material.subject === activeSubject
            )
            .map((material) => (
              <option key={material.id} value={material.filename}>
                {material.subject} — {material.filename}
              </option>
            ))}
        </select>

        <button
          className="primary-button"
          onClick={generateQuiz}
          disabled={quizLoading || !selectedMaterial}
        >
          {quizLoading ? "Generating..." : "Generate Quiz →"}
        </button>
      </div>

      {activeSubject && (
        <div className="active-subject-note" style={{ marginTop: "18px" }}>
          🎯 Quiz subject: <strong>{activeSubject}</strong>
        </div>
      )}

      {quiz.length > 0 && (
        <div className="quiz-container">
          {quiz.map((q) => (
            <div className="quiz-question" key={q.question_number}>
              <h3>
                Question {q.question_number}
              </h3>

              <p>{q.question}</p>

              <div className="quiz-options">
                {(q.options || []).map((option, index) => (
                  <label
                    className={
                      selectedAnswers[q.question_number] === option
                        ? "option selected-option"
                        : "option"
                    }
                    key={index}
                  >
                    <input
                      type="radio"
                      name={`question-${q.question_number}`}
                      value={option}
                      checked={
                        selectedAnswers[q.question_number] === option
                      }
                      onChange={() =>
                        selectAnswer(q.question_number, option)
                      }
                    />
                    <span>{option}</span>
                  </label>
                ))}
              </div>
            </div>
          ))}

          <button
            className="primary-button submit-button"
            onClick={submitQuiz}
          >
            Submit Quiz →
          </button>
        </div>
      )}
    </div>
  );

  // ============================================================
  // Performance
  // ============================================================

  const renderPerformance = () => (
    <>
      {!performance &&
        !weakTopics.length &&
        !recommendations.length &&
        !weakConcepts.length && (
          <div className="page-card empty-performance">
            <div className="large-empty-icon">📊</div>
            <h2>Performance</h2>
            <p>Complete a quiz to see your personalized performance analysis.</p>
            <button
              className="primary-button"
              onClick={() => setActiveSection("quiz")}
            >
              Take a Quiz →
            </button>
          </div>
        )}

      {performance && (
        <div className="page-card">
          <div className="page-title">
            <span>📊</span>
            <div>
              <span className="section-label">YOUR ANALYTICS</span>
              <h2>Performance</h2>
              <p>Here's how you performed in your latest quiz.</p>
            </div>
          </div>

          <div className="performance-grid large-performance">
            <div className="performance-stat">
              <span className="performance-icon">📝</span>
              <h3>{performance.total_questions}</h3>
              <p>Total Questions</p>
            </div>

            <div className="performance-stat success-stat">
              <span className="performance-icon">✓</span>
              <h3>{performance.correct_answers}</h3>
              <p>Correct Answers</p>
            </div>

            <div className="performance-stat error-stat">
              <span className="performance-icon">✕</span>
              <h3>{performance.incorrect_answers}</h3>
              <p>Incorrect Answers</p>
            </div>

            <div className="performance-stat score-stat">
              <span className="performance-icon">⭐</span>
              <h3>{performance.score_percentage}%</h3>
              <p>Score</p>
            </div>
          </div>
        </div>
      )}
      {performanceHistory.length > 0 && (
  <div className="page-card">
    <span className="section-label">QUIZ HISTORY</span>

    <h2>📈 Previous Quiz Attempts</h2>

    <div
      style={{
        display: "grid",
        gap: "12px",
        marginTop: "18px",
      }}
    >
      {performanceHistory.map((attempt) => (
        <div
          key={attempt.id}
          style={{
            padding: "16px",
            border: "1px solid #e2e8f0",
            borderRadius: "14px",
            background: "#f8fafc",
          }}
        >
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              gap: "15px",
              flexWrap: "wrap",
            }}
          >
            <div>
              <strong>{attempt.subject}</strong>

              {attempt.material && (
                <div
                  style={{
                    fontSize: "13px",
                    color: "#64748b",
                    marginTop: "5px",
                  }}
                >
                  📄 {attempt.material}
                </div>
              )}

              <div
                style={{
                  fontSize: "12px",
                  color: "#94a3b8",
                  marginTop: "5px",
                }}
              >
                {new Date(
                  attempt.attempted_at
                ).toLocaleString()}
              </div>
            </div>

            <div style={{ textAlign: "right" }}>
              <strong
                style={{
                  fontSize: "22px",
                  color:
                    attempt.score_percentage >= 75
                      ? "#15803d"
                      : attempt.score_percentage >= 50
                      ? "#b45309"
                      : "#dc2626",
                }}
              >
                {attempt.score_percentage}%
              </strong>

              <div
                style={{
                  fontSize: "13px",
                  color: "#64748b",
                }}
              >
                {attempt.correct_answers}/
                {attempt.total_questions} correct
              </div>
            </div>
          </div>
        </div>
      ))}
    </div>
  </div>
)}
      {performanceHistory.length > 0 && (
        <div className="page-card">
          <span className="section-label">SUBJECT ANALYTICS</span>

          <h2>📚 Subject-wise Performance</h2>

          {(() => {
            const subjectData = {};

            performanceHistory.forEach((attempt) => {
              const subject = attempt.subject || "Unknown";

              if (!subjectData[subject]) {
                subjectData[subject] = {
                  totalScore: 0,
                  attempts: 0,
                };
              }

              subjectData[subject].totalScore +=
                Number(attempt.score_percentage) || 0;

              subjectData[subject].attempts += 1;
            });

            const subjects = Object.entries(subjectData).map(
              ([subject, data]) => ({
                subject,
                average:
                  data.totalScore / data.attempts,
                attempts: data.attempts,
              })
            );

            return (
              <div
                style={{
                  display: "grid",
                  gap: "14px",
                  marginTop: "20px",
                }}
              >
                {subjects.map((item) => (
                  <div
                    key={item.subject}
                    style={{
                      padding: "16px",
                      border: "1px solid #e2e8f0",
                      borderRadius: "14px",
                      background: "#f8fafc",
                    }}
                  >
                    <div
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                        gap: "15px",
                      }}
                    >
                      <div>
                        <strong>{item.subject}</strong>

                        <div
                          style={{
                            fontSize: "13px",
                            color: "#64748b",
                            marginTop: "5px",
                          }}
                        >
                          {item.attempts}{" "}
                          {item.attempts === 1
                            ? "quiz attempt"
                            : "quiz attempts"}
                        </div>
                      </div>

                      <strong
                        style={{
                          fontSize: "22px",
                          color:
                            item.average >= 75
                              ? "#15803d"
                              : item.average >= 50
                              ? "#b45309"
                              : "#dc2626",
                        }}
                      >
                        {item.average.toFixed(1)}%
                      </strong>
                    </div>

                    <div
                      style={{
                        height: "8px",
                        background: "#e2e8f0",
                        borderRadius: "10px",
                        marginTop: "12px",
                        overflow: "hidden",
                      }}
                    >
                      <div
                        style={{
                          width: `${Math.min(
                            100,
                            Math.max(0, item.average)
                          )}%`,
                          height: "100%",
                          background: "#4f46e5",
                          borderRadius: "10px",
                        }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            );
          })()}
        </div>
      )}
      {/* ============================================================
          Weak Subject Detection
          ============================================================ */}

      {performanceHistory.length > 0 && (
        <div className="page-card">
          <span className="section-label">PERSONALIZED ANALYSIS</span>

          <h2>⚠️ Subject Strength Analysis</h2>

          {(() => {
            const subjectData = {};

            performanceHistory.forEach((attempt) => {
              const subject = attempt.subject || "Unknown";

              if (!subjectData[subject]) {
                subjectData[subject] = {
                  totalScore: 0,
                  attempts: 0,
                };
              }

              subjectData[subject].totalScore +=
                Number(attempt.score_percentage) || 0;

              subjectData[subject].attempts += 1;
            });

            const subjects = Object.entries(subjectData)
              .map(([subject, data]) => {
                const average =
                  data.totalScore / data.attempts;

                let status = "Strong";

                if (average < 50) {
                  status = "Weak";
                } else if (average < 75) {
                  status = "Needs Improvement";
                }

                return {
                  subject,
                  average,
                  attempts: data.attempts,
                  status,
                };
              })
              .sort((a, b) => a.average - b.average);

            return (
              <div
                style={{
                  display: "grid",
                  gap: "12px",
                  marginTop: "20px",
                }}
              >
                {subjects.map((item) => (
                  <div
                    key={item.subject}
                    style={{
                      padding: "16px",
                      border: "1px solid #e2e8f0",
                      borderRadius: "14px",
                      background: "#f8fafc",
                    }}
                  >
                    <div
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                        gap: "15px",
                        flexWrap: "wrap",
                      }}
                    >
                      <div>
                        <strong>{item.subject}</strong>

                        <div
                          style={{
                            fontSize: "13px",
                            color: "#64748b",
                            marginTop: "5px",
                          }}
                        >
                          {item.attempts}{" "}
                          {item.attempts === 1
                            ? "quiz attempt"
                            : "quiz attempts"}
                        </div>
                      </div>

                      <div
                        style={{
                          textAlign: "right",
                        }}
                      >
                        <strong
                          style={{
                            fontSize: "20px",
                            color:
                              item.average >= 75
                                ? "#15803d"
                                : item.average >= 50
                                ? "#b45309"
                                : "#dc2626",
                          }}
                        >
                          {item.average.toFixed(1)}%
                        </strong>

                        <div
                          style={{
                            fontSize: "13px",
                            marginTop: "4px",
                            fontWeight: "600",
                            color:
                              item.average >= 75
                                ? "#15803d"
                                : item.average >= 50
                                ? "#b45309"
                                : "#dc2626",
                          }}
                        >
                          {item.status}
                        </div>
                      </div>
                    </div>

                    <div
                      style={{
                        height: "8px",
                        background: "#e2e8f0",
                        borderRadius: "10px",
                        marginTop: "12px",
                        overflow: "hidden",
                      }}
                    >
                      <div
                        style={{
                          width: `${Math.min(
                            100,
                            Math.max(0, item.average)
                          )}%`,
                          height: "100%",
                          background:
                            item.average >= 75
                              ? "#16a34a"
                              : item.average >= 50
                              ? "#f59e0b"
                              : "#dc2626",
                          borderRadius: "10px",
                        }}
                      />
                    </div>
                  </div>
                ))}
                      {/* ============================================================
          Personalized Recommendations
          ============================================================ */}

      {performanceHistory.length > 0 && (
        <div className="page-card">
          <span className="section-label">
            PERSONALIZED SUPPORT
          </span>

          <h2>🎯 Personalized Recommendations</h2>

          {(() => {
            const subjectData = {};

            performanceHistory.forEach((attempt) => {
              const subject = attempt.subject || "Unknown";

              if (!subjectData[subject]) {
                subjectData[subject] = {
                  totalScore: 0,
                  attempts: 0,
                };
              }

              subjectData[subject].totalScore +=
                Number(attempt.score_percentage) || 0;

              subjectData[subject].attempts += 1;
            });

            const subjects = Object.entries(subjectData)
              .map(([subject, data]) => {
                const average =
                  data.totalScore / data.attempts;

                return {
                  subject,
                  average,
                  attempts: data.attempts,
                };
              })
              .sort((a, b) => a.average - b.average);

            return (
              <div
                style={{
                  display: "grid",
                  gap: "14px",
                  marginTop: "20px",
                }}
              >
                {subjects.map((item) => {
                  let title;
                  let recommendation;
                  let icon;

                  if (item.average < 50) {
                    title = "Needs Immediate Attention";
                    icon = "🔴";

                    recommendation =
                      `Your average score in ${item.subject} is ` +
                      `${item.average.toFixed(
                        1
                      )}%. Focus on revising this subject, ` +
                      `review your study material, and take another quiz.`;
                  } else if (item.average < 75) {
                    title = "Needs Improvement";
                    icon = "🟡";

                    recommendation =
                      `Your average score in ${item.subject} is ` +
                      `${item.average.toFixed(
                        1
                      )}%. Practice more questions and ` +
                      `revise the concepts where you made mistakes.`;
                  } else {
                    title = "Doing Well";
                    icon = "🟢";

                    recommendation =
                      `Your average score in ${item.subject} is ` +
                      `${item.average.toFixed(
                        1
                      )}%. Continue regular revision ` +
                      `to maintain your performance.`;
                  }

                  return (
                    <div
                      key={item.subject}
                      style={{
                        padding: "18px",
                        border: "1px solid #e2e8f0",
                        borderRadius: "14px",
                        background: "#f8fafc",
                      }}
                    >
                      <div
                        style={{
                          display: "flex",
                          justifyContent: "space-between",
                          alignItems: "center",
                          gap: "15px",
                          flexWrap: "wrap",
                        }}
                      >
                        <div>
                          <h3
                            style={{
                              margin: 0,
                            }}
                          >
                            {icon} {item.subject}
                          </h3>

                          <div
                            style={{
                              fontSize: "14px",
                              fontWeight: "600",
                              marginTop: "6px",
                            }}
                          >
                            {title}
                          </div>
                        </div>

                        <strong
                          style={{
                            fontSize: "22px",
                          }}
                        >
                          {item.average.toFixed(1)}%
                        </strong>
                      </div>

                      <p
                        style={{
                          marginTop: "12px",
                          lineHeight: "1.6",
                          color: "#475569",
                        }}
                      >
                        {recommendation}
                      </p>
                    </div>
                  );
                })}
              </div>
            );
          })()}
        </div>
      )}
              </div>
            );
          })()}
        </div>
      )}

{performanceHistory.length >= 2 && (
  <div className="page-card">
    <span className="section-label">PROGRESS TRACKING</span>

    <h2>📈 Performance Progress</h2>

    <div
      style={{
        display: "flex",
        alignItems: "flex-end",
        gap: "12px",
        height: "180px",
        marginTop: "25px",
        padding: "10px 5px",
        overflowX: "auto",
      }}
    >
      {performanceHistory
        .slice()
        .reverse()
        .map((attempt, index) => {
          const height = Math.max(
            10,
            Math.min(100, attempt.score_percentage)
          );

          return (
            <div
              key={attempt.id}
              style={{
                minWidth: "65px",
                height: "100%",
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                justifyContent: "flex-end",
              }}
            >
              <strong style={{ marginBottom: "6px" }}>
                {attempt.score_percentage}%
              </strong>

              <div
                style={{
                  width: "38px",
                  height: `${height}%`,
                  minHeight: "10px",
                  background: "#4f46e5",
                  borderRadius: "8px 8px 3px 3px",
                }}
              />

              <span
                style={{
                  fontSize: "12px",
                  color: "#64748b",
                  marginTop: "7px",
                }}
              >
                Attempt {index + 1}
              </span>
            </div>
          );
        })}
    </div>

    {(() => {
      const first =
        performanceHistory[performanceHistory.length - 1]
          ?.score_percentage;

      const latest =
        performanceHistory[0]?.score_percentage;

      if (first == null || latest == null) return null;

      const difference = latest - first;

      return (
        <div
          style={{
            marginTop: "18px",
            padding: "14px",
            borderRadius: "12px",
            background: "#f8fafc",
          }}
        >
          <strong>
            {difference > 0
              ? `↗ You improved by ${difference}%`
              : difference < 0
              ? `↘ Your score decreased by ${Math.abs(
                  difference
                )}%`
              : "→ Your score is unchanged"}
          </strong>
        </div>
      );
    })()}
  </div>
)}

      {weakTopics.length > 0 && (
        <div className="page-card">
          <span className="section-label">AREAS TO IMPROVE</span>
          <h2>⚠️ Weak Topics</h2>

          <div className="weak-topics-list">
            {weakTopics.map((topic, index) => (
              <div className="weak-topic" key={index}>
                <div>
                  <h3>{topic.topic}</h3>
                  <p>
                    Score: <strong>{topic.score_percentage}%</strong>
                  </p>
                </div>
                <span className="weak-badge">{topic.status}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {recommendations.length > 0 && (
        <div className="page-card">
          <span className="section-label">PERSONALIZED SUPPORT</span>
          <h2>💡 Study Recommendations</h2>

          <div className="recommendations-grid">
            {recommendations.map((item, index) => (
              <div className="recommendation-card" key={index}>
                <h3>{item.topic}</h3>
                <p>Score: {item.score_percentage}%</p>
                <p>
                  Priority: <strong>{item.priority}</strong>
                </p>
                <p>{item.recommendation}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {weakConcepts.length > 0 && (
        <div className="page-card">
          <span className="section-label">FOCUS AREAS</span>
          <h2>🎯 Specific Concepts to Revise</h2>

          <div className="weak-concepts-grid">
            {weakConcepts.map((item, index) => (
              <div className="weak-concept-card" key={index}>
                <span className="question-number">
                  Question {index + 1}
                </span>
                <p>
                  {item.question || "Question information unavailable."}
                </p>
                <strong>⚠️ {item.status}</strong>
              </div>
            ))}
          </div>
        </div>
      )}
    </>
  );

  // ============================================================
  // History
  // ============================================================

  const renderHistory = () => (
    <div className="page-card">
      <div className="page-title">
        <span>📖</span>
        <div>
          <span className="section-label">YOUR ACTIVITY</span>
          <h2>Question History</h2>
          <p>Your previous questions and AI answers are stored here.</p>
        </div>
      </div>

      {!chatHistory.length ? (
        <div className="empty-state large-empty">
          <span>💬</span>
          <h3>No questions yet</h3>
          <p>Ask AI a question and your conversation will appear here.</p>
          <button
            className="primary-button"
            onClick={() => setActiveSection("dashboard")}
          >
            Ask AI →
          </button>
        </div>
      ) : (
        <div className="chat-history">
          {chatHistory.map((chat, index) => (
            <div
              className="chat-item"
              key={chat.id || `${chat.question}-${index}`}
            >
              <div className="history-question">
                <span className="history-number">{index + 1}</span>
                <div>
                  <span className="history-label">QUESTION</span>
                  <h3>{chat.question}</h3>
                </div>
              </div>

              <div className="history-answer">
                <div className="answer-heading">
                  <span>🤖</span>
                  <h3>AI Answer</h3>
                </div>
                <p>{chat.answer}</p>
              </div>

              {chat.subject && (
                <small>🎯 Subject: {chat.subject}</small>
              )}
              {chat.material && <small>📄 {chat.material}</small>}
            </div>
          ))}
        </div>
      )}
    </div>
  );

  // ============================================================
  // Main states
  // ============================================================

  if (!student) {
    return <div className="app">{renderLogin()}</div>;
  }

  if (profileRequired) {
    return (
      <div className="app">
        <header className="app-header">
          <div className="header-content">
            <div>
              <h1>🎓 Agentic AI Student Assistant</h1>
              <p>Personalized AI-powered learning assistant</p>
            </div>
          </div>
        </header>
        <main>{renderStudentProfile(true)}</main>
      </div>
    );
  }

  if (editingProfile) {
    return (
      <div className="app">
        <header className="app-header">
          <div className="header-content">
            <div>
              <h1>🎓 Agentic AI Student Assistant</h1>
              <p>Personalized AI-powered learning assistant</p>
            </div>

            <div style={{ display: "flex", gap: "10px" }}>
              <button
                className="secondary-button"
                onClick={() => setEditingProfile(false)}
              >
                ← Back
              </button>
              <button className="secondary-button" onClick={handleLogout}>
                Logout
              </button>
            </div>
          </div>
        </header>

        <main>{renderStudentProfile(false)}</main>
      </div>
    );
  }

  return (
    <div className="app">
      {activeSubjectStyles}
      <header className="app-header">
        <div className="header-content">
          <div>
            <h1>🎓 Agentic AI Student Assistant</h1>
            <p>Personalized AI-powered learning assistant</p>
          </div>

          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: "10px",
              flexWrap: "wrap",
            }}
          >
            <span style={{ color: "white", fontWeight: 600 }}>
              👋 {student.name}
            </span>

            <button
              className="secondary-button"
              onClick={openEditProfile}
            >
              👤 Profile
            </button>

            <button className="secondary-button" onClick={handleLogout}>
              Logout
            </button>
          </div>
        </div>
      </header>

      <nav className="main-navigation">
        <button
          className={
            activeSection === "dashboard"
              ? "nav-button active"
              : "nav-button"
          }
          onClick={() => setActiveSection("dashboard")}
        >
          🏠 Dashboard
        </button>

        <button
          className={
            activeSection === "study" ? "nav-button active" : "nav-button"
          }
          onClick={() => setActiveSection("study")}
        >
          📚 Study Material
        </button>

        <button
          className={
            activeSection === "quiz" ? "nav-button active" : "nav-button"
          }
          onClick={() => setActiveSection("quiz")}
        >
          📝 Quiz
        </button>

        <button
          className={
            activeSection === "performance"
              ? "nav-button active"
              : "nav-button"
          }
          onClick={() => setActiveSection("performance")}
        >
          📊 Performance
        </button>

        <button
          className={
            activeSection === "pyq" ? "nav-button active" : "nav-button"
          }
          onClick={() => setActiveSection("pyq")}
        >
          📄 PYQ Analysis
        </button>

        <button
          className={
            activeSection === "history" ? "nav-button active" : "nav-button"
          }
          onClick={() => setActiveSection("history")}
        >
          📖 History
        </button>
      </nav>

      <main>
        {activeSection === "dashboard" && renderDashboard()}
        {activeSection === "study" && renderStudyMaterial()}
        {activeSection === "quiz" && renderQuiz()}
        {activeSection === "performance" && renderPerformance()}
        {activeSection === "pyq" && renderPYQ()}
        {activeSection === "history" && renderHistory()}
      </main>

      <footer className="app-footer">
        <p>🎓 Agentic AI Student Assistant</p>
        <span>Learn smarter. Practice better. Improve continuously.</span>
      </footer>
    </div>
  );
}

export default App;
