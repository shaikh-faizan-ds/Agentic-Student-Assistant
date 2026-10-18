import { useEffect, useState } from "react";
import {
  LayoutDashboard,
  BookOpen,
  Bot,
  FileSearch,
  CheckSquare,
  BarChart3,
  AlertTriangle,
  CalendarDays,
  Target,
  User,
  LogOut,
  Menu,
  X,
  History,
  GraduationCap,
  MessageSquare,
  Plus,
  Trash2,
  FileText,
  FolderOpen,
  Flame,
  CheckCircle2,
  XCircle,
  HelpCircle,
  Calendar,
  MapPin,
  Edit3,
  Zap,
  Lightbulb,
  Pin,
  RefreshCw,
  TrendingUp,
  Award,
  Layers,
  Sparkles,
  Sliders,
  Check,
  Clock
} from "lucide-react";
import "./App.css";

const rawApiUrl = (import.meta.env.VITE_API_URL || "").trim();
let computedApi = "http://127.0.0.1:8000";

if (rawApiUrl) {
  let url = rawApiUrl;
  if (!url.startsWith("http://") && !url.startsWith("https://")) {
    url = `https://${url}`;
  }
  url = url.replace(/\/$/, "");
  if (url.includes("agentic-student-assistant-backend") && !url.includes(".onrender.com")) {
    url = `${url}.onrender.com`;
  }
  computedApi = url;
} else if (typeof window !== "undefined" && window.location.hostname.includes("onrender.com")) {
  computedApi = "https://agentic-student-assistant-backend.onrender.com";
}

const API = computedApi;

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

// ============================================================
// Phase 6: Robust Source Formatter (Prevents [object Object])
const formatSources = (sources, sourceCitations = []) => {
  const citations = [];
  const seen = new Set();

  const addCitation = (raw) => {
    if (!raw) return;
    let label = "";

    if (typeof raw === "string") {
      const trimmed = raw.trim();
      if (!trimmed || trimmed === "[object Object]" || trimmed === "object Object") return;
      label = trimmed;
    } else if (typeof raw === "object") {
      const meta = raw.metadata || {};
      const fname = meta.filename || raw.filename || raw.source || raw.material || raw.name || "";
      if (!fname || typeof fname !== "string") return;
      const cleanFname = fname.trim();
      if (!cleanFname || cleanFname === "[object Object]") return;

      const page = meta.page !== undefined ? meta.page : raw.page;
      let validPage = "";
      if (page !== null && page !== undefined) {
        const pageNum = Number(page);
        if (!isNaN(pageNum) && pageNum > 0) {
          validPage = ` (Page ${pageNum})`;
        }
      }
      label = `${cleanFname}${validPage}`;
    }

    if (label && !seen.has(label) && label !== "[object Object]") {
      seen.add(label);
      citations.push(label);
    }
  };

  // 1. Process explicit pre-formatted string citations if provided
  if (sourceCitations && Array.isArray(sourceCitations)) {
    for (const c of sourceCitations) {
      addCitation(c);
    }
  }

  // 2. Process sources objects/strings
  if (sources && Array.isArray(sources)) {
    for (const s of sources) {
      addCitation(s);
    }
  }

  return citations;
};

// ============================================================
// Phase 6: Clean Markdown & Math Expression Renderer
// ============================================================

const renderInlineMarkdown = (text) => {
  if (!text) return null;
  // Clean backslash escapes before markdown markers
  let cleanText = String(text)
    .replace(/\\+(#{1,6})/g, "$1")
    .replace(/\\+([*_`~])/g, "$1");

  const parts = [];
  let remaining = cleanText;
  let keyIdx = 0;

  // Regex to match inline tokens: inline math ($...$ or \(...\)), code (`...`), bold-italic (***...***), bold (**...** or __...__), italic (*...* or _..._)
  const inlineRegex = /(\$[^$\n]+\$|\\\([^\)\n]+\\\)|\*\*\*[^*]+\*\*\*|___[^_]+___|\*\*[^*]+\*\*|__[^_]+__|\*[^*]+\*|_[^_]+_|`[^`\n]+`)/;

  while (remaining) {
    const match = remaining.match(inlineRegex);
    if (!match) {
      parts.push(<span key={keyIdx++}>{remaining}</span>);
      break;
    }

    const matchIdx = match.index;
    if (matchIdx > 0) {
      parts.push(<span key={keyIdx++}>{remaining.slice(0, matchIdx)}</span>);
    }

    const token = match[0];
    if (token.startsWith("`") && token.endsWith("`")) {
      parts.push(
        <code
          key={keyIdx++}
          style={{
            background: "rgba(15, 23, 42, 0.08)",
            color: "#0f172a",
            padding: "2px 6px",
            borderRadius: "5px",
            fontSize: "12.5px",
            fontFamily: "ui-monospace, monospace"
          }}
        >
          {token.slice(1, -1)}
        </code>
      );
    } else if (
      (token.startsWith("$") && token.endsWith("$")) ||
      (token.startsWith("\\(") && token.endsWith("\\)"))
    ) {
      const mathBody = token.startsWith("$") ? token.slice(1, -1) : token.slice(2, -2);
      parts.push(
        <span
          key={keyIdx++}
          style={{
            fontFamily: "'KaTeX_Main', 'Cambria Math', 'Times New Roman', serif",
            fontStyle: "italic",
            background: "rgba(99, 102, 241, 0.08)",
            color: "#3730a3",
            padding: "1px 5px",
            borderRadius: "4px",
            fontSize: "13.5px"
          }}
        >
          {mathBody}
        </span>
      );
    } else if (
      (token.startsWith("***") && token.endsWith("***")) ||
      (token.startsWith("___") && token.endsWith("___"))
    ) {
      parts.push(
        <strong key={keyIdx++}>
          <em>{token.slice(3, -3)}</em>
        </strong>
      );
    } else if (
      (token.startsWith("**") && token.endsWith("**")) ||
      (token.startsWith("__") && token.endsWith("__"))
    ) {
      parts.push(
        <strong key={keyIdx++} style={{ fontWeight: 700 }}>
          {token.slice(2, -2)}
        </strong>
      );
    } else if (
      (token.startsWith("*") && token.endsWith("*")) ||
      (token.startsWith("_") && token.endsWith("_"))
    ) {
      parts.push(
        <em key={keyIdx++} style={{ fontStyle: "italic" }}>
          {token.slice(1, -1)}
        </em>
      );
    } else {
      parts.push(<span key={keyIdx++}>{token}</span>);
    }

    remaining = remaining.slice(matchIdx + token.length);
  }

  return parts;
};

const MarkdownRenderer = ({ content, isUser = false }) => {
  if (!content) return null;

  // Clean raw backslashes preceding markdown syntax tokens
  const cleanContent = String(content)
    .replace(/\\+(#{1,6})/g, "$1")
    .replace(/\\+([*_`~])/g, "$1")
    .replace(/^(\s*)\\+([-*+•])\s+/gm, "$1$2 ")
    .replace(/^(\s*)\\+(\d+)[\.\)]\s+/gm, "$1$2. ");

  const lines = cleanContent.split("\n");
  const elements = [];
  let inCodeBlock = false;
  let codeBuffer = [];
  let inList = false;
  let listItems = [];
  let listOrdered = false;

  const flushList = () => {
    if (listItems.length > 0) {
      if (listOrdered) {
        elements.push(
          <ol
            key={`ol-${elements.length}`}
            style={{ paddingLeft: "22px", margin: "6px 0", lineHeight: 1.6 }}
          >
            {listItems.map((item, idx) => (
              <li key={idx} style={{ marginBottom: "4px" }}>
                {renderInlineMarkdown(item)}
              </li>
            ))}
          </ol>
        );
      } else {
        elements.push(
          <ul
            key={`ul-${elements.length}`}
            style={{ paddingLeft: "20px", margin: "6px 0", lineHeight: 1.6 }}
          >
            {listItems.map((item, idx) => (
              <li key={idx} style={{ marginBottom: "4px" }}>
                {renderInlineMarkdown(item)}
              </li>
            ))}
          </ul>
        );
      }
      listItems = [];
      inList = false;
    }
  };

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const trimmedLine = line.trim();

    // Code fence
    if (trimmedLine.startsWith("```")) {
      if (inCodeBlock) {
        elements.push(
          <pre
            key={`code-${elements.length}`}
            style={{
              background: "#0f172a",
              color: "#f8fafc",
              padding: "12px 16px",
              borderRadius: "8px",
              overflowX: "auto",
              fontSize: "13px",
              fontFamily: "monospace",
              margin: "8px 0"
            }}
          >
            <code>{codeBuffer.join("\n")}</code>
          </pre>
        );
        codeBuffer = [];
        inCodeBlock = false;
      } else {
        flushList();
        inCodeBlock = true;
      }
      continue;
    }

    if (inCodeBlock) {
      codeBuffer.push(line);
      continue;
    }

    // Display math blocks $$...$$ or \[...\]
    if (
      (trimmedLine.startsWith("$$") && trimmedLine.endsWith("$$") && trimmedLine.length > 2) ||
      (trimmedLine.startsWith("\\[") && trimmedLine.endsWith("\\]"))
    ) {
      flushList();
      const mathBody = trimmedLine.startsWith("$$") ? trimmedLine.slice(2, -2).trim() : trimmedLine.slice(2, -2).trim();
      elements.push(
        <div
          key={`math-${elements.length}`}
          style={{
            textAlign: "center",
            margin: "10px 0",
            padding: "8px 12px",
            background: "rgba(99, 102, 241, 0.06)",
            borderRadius: "6px",
            fontFamily: "'KaTeX_Main', 'Cambria Math', 'Times New Roman', serif",
            fontStyle: "italic",
            color: "#3730a3",
            fontSize: "14.5px"
          }}
        >
          {mathBody}
        </div>
      );
      continue;
    }

    // Horizontal rule
    if (trimmedLine === "---" || trimmedLine === "***" || trimmedLine === "___") {
      flushList();
      elements.push(
        <hr
          key={`hr-${elements.length}`}
          style={{ border: "none", borderTop: "1px solid #e2e8f0", margin: "12px 0" }}
        />
      );
      continue;
    }

    // Headings (#, ##, ###, ####, etc.)
    const headingMatch = trimmedLine.match(/^(#{1,6})\s*(.*)$/);
    if (headingMatch) {
      flushList();
      const level = headingMatch[1].length;
      const headingText = headingMatch[2];
      if (level === 1) {
        elements.push(
          <h2
            key={`h1-${elements.length}`}
            style={{ fontSize: "18px", fontWeight: 800, margin: "16px 0 8px", color: isUser ? "white" : "#1e293b", borderBottom: "1px solid #e2e8f0", paddingBottom: "4px" }}
          >
            {renderInlineMarkdown(headingText)}
          </h2>
        );
      } else if (level === 2) {
        elements.push(
          <h3
            key={`h2-${elements.length}`}
            style={{ fontSize: "16px", fontWeight: 700, margin: "14px 0 6px", color: isUser ? "white" : "#1e293b" }}
          >
            {renderInlineMarkdown(headingText)}
          </h3>
        );
      } else if (level === 3) {
        elements.push(
          <h4
            key={`h3-${elements.length}`}
            style={{ fontSize: "15px", fontWeight: 700, margin: "12px 0 6px", color: isUser ? "white" : "#1e293b" }}
          >
            {renderInlineMarkdown(headingText)}
          </h4>
        );
      } else {
        elements.push(
          <h5
            key={`h4-${elements.length}`}
            style={{ fontSize: "14px", fontWeight: 700, margin: "10px 0 4px", color: isUser ? "white" : "#1e293b" }}
          >
            {renderInlineMarkdown(headingText)}
          </h5>
        );
      }
      continue;
    }

    // Blockquote
    if (line.startsWith("> ")) {
      flushList();
      elements.push(
        <blockquote
          key={`quote-${elements.length}`}
          style={{
            borderLeft: "3px solid #6366f1",
            paddingLeft: "12px",
            margin: "8px 0",
            fontStyle: "italic",
            color: isUser ? "#e0e7ff" : "#475569"
          }}
        >
          {renderInlineMarkdown(line.slice(2))}
        </blockquote>
      );
      continue;
    }

    // Bullet list
    const bulletMatch = line.match(/^(\s*)([-*•+])\s+(.*)$/);
    if (bulletMatch) {
      if (!inList || listOrdered) {
        flushList();
        inList = true;
        listOrdered = false;
      }
      listItems.push(bulletMatch[3]);
      continue;
    }

    // Ordered list
    const orderedMatch = line.match(/^(\s*)(\d+)[\.\)]\s+(.*)$/);
    if (orderedMatch) {
      if (!inList || !listOrdered) {
        flushList();
        inList = true;
        listOrdered = true;
      }
      listItems.push(orderedMatch[3]);
      continue;
    }

    // Regular line / empty line
    flushList();
    if (trimmedLine.length === 0) {
      elements.push(<div key={`empty-${elements.length}`} style={{ height: "4px" }} />);
    } else {
      elements.push(
        <p
          key={`p-${elements.length}`}
          style={{ margin: "4px 0", lineHeight: 1.6, color: isUser ? "white" : "#1e293b" }}
        >
          {renderInlineMarkdown(line)}
        </p>
      );
    }
  }

  flushList();
  if (inCodeBlock && codeBuffer.length > 0) {
    elements.push(
      <pre
        key={`code-${elements.length}`}
        style={{
          background: "#0f172a",
          color: "#f8fafc",
          padding: "12px 16px",
          borderRadius: "8px",
          overflowX: "auto",
          fontSize: "13px",
          fontFamily: "monospace",
          margin: "8px 0"
        }}
      >
        <code>{codeBuffer.join("\n")}</code>
      </pre>
    );
  }

  return <div style={{ fontSize: "14px" }}>{elements}</div>;
};


function App() {
  const [activeSection, setActiveSection] = useState("dashboard");
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);

  // ============================================================
  // Centralized Authenticated Fetch Helper
  // ============================================================

  const apiFetch = async (url, options = {}) => {
    let token = null;
    try {
      const saved = localStorage.getItem("student");
      if (saved) {
        const parsed = JSON.parse(saved);
        token = parsed?.token || null;
      }
    } catch (e) {
      token = null;
    }

    const headers = { ...(options.headers || {}) };
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }

    const response = await fetch(url, { ...options, headers });

    if (response.status === 401) {
      console.warn("Session expired or unauthorized (401). Logging out...");
      handleLogout();
      alert("Your session has expired or is invalid. Please log in again.");
    } else if (response.status === 403) {
      console.warn("Forbidden access (403):", url);
      alert("Access denied: You do not have permission to access this resource.");
    }

    return response;
  };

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
  // Ask AI / Conversational Memory / History
  // ============================================================

  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [chatHistory, setChatHistory] = useState([]);
  const [loading, setLoading] = useState(false);
  const [conversations, setConversations] = useState([]);
  const [activeConversationId, setActiveConversationId] = useState(null);
  const [activeConversationMessages, setActiveConversationMessages] = useState([]);
  const [conversationsLoading, setConversationsLoading] = useState(false);
  const [conversationError, setConversationError] = useState("");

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
  const [isRemedial, setIsRemedial] = useState(false);
  const [remedialLoading, setRemedialLoading] = useState(false);
  const [quizQuestionCount, setQuizQuestionCount] = useState(5);
  const [quizDifficulty, setQuizDifficulty] = useState("Mixed");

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
  // Exam Timetable
  // ============================================================

  const [exams, setExams] = useState([]);
  const [nextExam, setNextExam] = useState(null);
  const [examSubject, setExamSubject] = useState("");
  const [examDate, setExamDate] = useState("");
  const [examStartTime, setExamStartTime] = useState("");
  const [examEndTime, setExamEndTime] = useState("");
  const [examVenue, setExamVenue] = useState("");
  const [examEditingId, setExamEditingId] = useState(null);
  const [examLoading, setExamLoading] = useState(false);
  const [examError, setExamError] = useState("");
  const [examSuccess, setExamSuccess] = useState("");

  // ============================================================
  // Adaptive Study Planner
  // ============================================================

  const [studyPlan, setStudyPlan] = useState(null);
  const [planTargetMinutes, setPlanTargetMinutes] = useState(120);
  const [planLoading, setPlanLoading] = useState(false);
  const [planError, setPlanError] = useState("");
  const [planSuccess, setPlanSuccess] = useState("");

  // ============================================================
  // Question-Level Mistake Tracking
  // ============================================================

  const [mistakes, setMistakes] = useState([]);
  const [mistakesLoading, setMistakesLoading] = useState(false);
  const [mistakeSubjectFilter, setMistakeSubjectFilter] = useState("");
  const [mistakeTopicFilter, setMistakeTopicFilter] = useState("");
  const [mistakeFrequentTopics, setMistakeFrequentTopics] = useState([]);
  const [lastQuizResponses, setLastQuizResponses] = useState([]);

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
    setExams([]);
    setNextExam(null);
    setExamSubject("");
    setExamDate("");
    setExamStartTime("");
    setExamEndTime("");
    setExamVenue("");
    setExamEditingId(null);
    setExamError("");
    setExamSuccess("");
    setStudyPlan(null);
    setPlanTargetMinutes(120);
    setPlanError("");
    setPlanSuccess("");
    setMistakes([]);
    setMistakesLoading(false);
    setMistakeSubjectFilter("");
    setMistakeTopicFilter("");
    setMistakeFrequentTopics([]);
    setLastQuizResponses([]);
    setQuizQuestionCount(5);
    setQuizDifficulty("Mixed");
    setConversations([]);
    setActiveConversationId(null);
    setActiveConversationMessages([]);
    setConversationsLoading(false);
    setConversationError("");
  };

  const fetchMistakes = async (studentId, subject = "", topic = "") => {
    if (!studentId) return;
    setMistakesLoading(true);
    try {
      let url = `${API}/mistakes?student_id=${studentId}&incorrect_only=true`;
      if (subject) url += `&subject=${encodeURIComponent(subject)}`;
      if (topic) url += `&topic=${encodeURIComponent(topic)}`;
      const response = await apiFetch(url);
      const data = await response.json();
      if (response.ok && data.status === "success") {
        setMistakes(data.mistakes || []);
        setMistakeFrequentTopics(data.frequent_topics || []);
      }
    } catch (err) {
      console.error("Failed to fetch mistakes:", err);
    } finally {
      setMistakesLoading(false);
    }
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
        examsResponse,
        nextExamResponse,
        planResponse,
        mistakesResponse,
      ] = await Promise.all([
        apiFetch(`${API}/study-materials?student_id=${studentId}`),
        apiFetch(`${API}/question-history?student_id=${studentId}`),
        apiFetch(`${API}/performance-history?student_id=${studentId}`),
        apiFetch(`${API}/pyq-materials?student_id=${studentId}`),
        apiFetch(`${API}/exams?student_id=${studentId}`),
        apiFetch(`${API}/exams/next?student_id=${studentId}`),
        apiFetch(`${API}/study-plan?student_id=${studentId}`),
        apiFetch(`${API}/mistakes?student_id=${studentId}&incorrect_only=true`),
      ]);

      const materialsData = await materialsResponse.json();
      const historyData = await historyResponse.json();
      const performanceData = await performanceResponse.json();
      const pyqData = await pyqResponse.json();
      const examsData = await examsResponse.json();
      const nextExamData = await nextExamResponse.json();
      const planData = await planResponse.json();
      const mistakesData = await mistakesResponse.json();

      if (
        materialsResponse.ok &&
        materialsData.status === "success"
      ) {
        const studentMaterials = materialsData.materials || [];
        setMaterials(studentMaterials);

        if (studentMaterials.length > 0) {
          const matching = activeSubject
            ? studentMaterials.filter(
                (m) => (m.subject || "").trim().toLowerCase() === activeSubject.trim().toLowerCase()
              )
            : [];
          if (matching.length > 0) {
            setSelectedMaterial(matching[0].filename);
            setSelectedSubject(matching[0].subject || activeSubject);
          } else if (activeSubject) {
            setSelectedMaterial("");
            setSelectedSubject(activeSubject);
          } else {
            setSelectedMaterial(studentMaterials[0].filename);
            setSelectedSubject(studentMaterials[0].subject || "");
          }
        } else {
          setSelectedMaterial("");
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

      if (examsResponse.ok && examsData.status === "success") {
        setExams(examsData.exams || []);
      }

      if (nextExamResponse.ok && nextExamData.status === "success") {
        setNextExam(nextExamData.next_exam || null);
      }

      if (planResponse.ok && planData.status === "success") {
        setStudyPlan(planData.plan || null);
      }

      if (mistakesResponse.ok && mistakesData.status === "success") {
        setMistakes(mistakesData.mistakes || []);
        setMistakeFrequentTopics(mistakesData.frequent_topics || []);
      }

      // Fetch AI Personalized Recommendations for Dashboard & Performance
      try {
        const recsRes = await apiFetch(`${API}/recommendations?student_id=${studentId}`);
        const recsData = await recsRes.json();
        if (recsRes.ok && recsData.status === "success") {
          setRecommendations(recsData.recommendations || []);
          if (recsData.weak_topics && recsData.weak_topics.length > 0) {
            setWeakTopics(recsData.weak_topics);
          }
        }
      } catch (recErr) {
        console.warn("Could not load recommendations:", recErr);
      }

      // Feature 4: Load Persistent Conversations for Ask AI
      fetchConversations();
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

  const handleLogout = async () => {
    let token = null;
    try {
      const saved = localStorage.getItem("student");
      if (saved) {
        token = JSON.parse(saved)?.token;
      }
    } catch (e) {}

    if (token) {
      try {
        await fetch(`${API}/students/logout`, {
          method: "POST",
          headers: {
            "Authorization": `Bearer ${token}`
          }
        });
      } catch (err) {
        console.warn("Backend logout notification failed:", err);
      }
    }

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
      const response = await apiFetch(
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

      const updatedStudent = {
        ...data.student,
        token: student.token || data.student.token
      };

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
  // Ask AI & Conversational Memory
  // ============================================================

  const fetchConversations = async () => {
    if (!student?.id) return;
    setConversationsLoading(true);
    setConversationError("");
    try {
      const response = await apiFetch(`${API}/conversations`);
      const data = await response.json();
      if (response.ok && data.status === "success") {
        setConversations(data.conversations || []);
      }
    } catch (err) {
      console.error("Failed to fetch conversations:", err);
    } finally {
      setConversationsLoading(false);
    }
  };

  const selectConversation = async (convId) => {
    if (!convId) return;
    setLoading(true);
    setConversationError("");
    try {
      const response = await apiFetch(`${API}/conversations/${convId}`);
      const data = await response.json();
      if (response.ok && data.status === "success") {
        const conv = data.conversation;
        setActiveConversationId(conv.id);
        setActiveConversationMessages(conv.messages || []);
        if (conv.subject) setActiveSubject(conv.subject);
        if (conv.material) setSelectedMaterial(conv.material);
        setAnswer("");
      } else {
        setConversationError(data.detail || "Could not load conversation.");
      }
    } catch (err) {
      console.error("Error loading conversation:", err);
      setConversationError("Could not load conversation details.");
    } finally {
      setLoading(false);
    }
  };

  const handleAskAISubjectChange = (newSubject) => {
    setActiveSubject(newSubject);
    setSelectedSubject(newSubject);

    // If an active conversation belongs to a different subject, reset conversation state
    if (activeConversationId) {
      const currentConv = conversations.find((c) => c.id === activeConversationId);
      if (
        currentConv &&
        currentConv.subject &&
        currentConv.subject.trim().toLowerCase() !== (newSubject || "").trim().toLowerCase()
      ) {
        startNewConversation();
      }
    }

    if (!newSubject) {
      setSelectedMaterial("");
      return;
    }

    const subjectMaterials = materials.filter(
      (m) => (m.subject || "").trim().toLowerCase() === newSubject.trim().toLowerCase()
    );

    if (subjectMaterials.length > 0) {
      setSelectedMaterial(subjectMaterials[0].filename);
    } else {
      setSelectedMaterial("");
    }
  };

  const startNewConversation = () => {
    setActiveConversationId(null);
    setActiveConversationMessages([]);
    setQuestion("");
    setAnswer("");
    setConversationError("");
  };

  const deleteConversationHandler = async (convId, e) => {
    if (e) e.stopPropagation();
    if (!window.confirm("Are you sure you want to delete this conversation?")) return;
    try {
      const response = await apiFetch(`${API}/conversations/${convId}`, {
        method: "DELETE"
      });
      if (response.ok) {
        if (activeConversationId === convId) {
          startNewConversation();
        }
        await fetchConversations();
      } else {
        const data = await response.json();
        alert(data.detail || "Could not delete conversation.");
      }
    } catch (err) {
      console.error("Failed to delete conversation:", err);
      alert("Could not delete conversation.");
    }
  };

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

    const subjectMaterials = materials.filter(
      (m) => (m.subject || "").trim().toLowerCase() === activeSubject.trim().toLowerCase()
    );

    if (subjectMaterials.length === 0) {
      alert(`No study materials uploaded for ${activeSubject}. Please upload a PDF in Study Materials first.`);
      return;
    }

    const currentQuestion = question.trim();

    setLoading(true);
    setAnswer("");
    setConversationError("");

    try {
      let url = `${API}/agent/ask?question=${encodeURIComponent(
        currentQuestion
      )}&student_id=${student.id}`;

      if (activeSubject) {
        url += `&subject=${encodeURIComponent(activeSubject)}`;
      }

      if (activeConversationId) {
        url += `&conversation_id=${activeConversationId}`;
      }

      const response = await apiFetch(url, { method: "POST" });
      const data = await response.json();

      if (response.ok && data.status === "success") {
        const materialLabel = data.material || (data.tools_used && data.tools_used.length > 0 ? `Agent (${data.tools_used.join(", ")})` : `${subjectMaterials.length} PDFs (${activeSubject || "General"})`);
        const newChat = {
          id: data.history_id || Date.now(),
          question: currentQuestion,
          answer: data.answer,
          material: materialLabel,
          subject: activeSubject || data.subject || "General",
          sources: data.sources || [],
          source_materials: data.source_materials || [],
          source_citations: data.source_citations || [],
          tools_used: data.tools_used || []
        };

        setChatHistory((previous) => [...previous, newChat]);
        setAnswer(data.answer);
        setQuestion("");

        // Update active conversation messages
        const newUserMsg = {
          id: Date.now(),
          role: "user",
          content: currentQuestion,
          created_at: new Date().toISOString()
        };
        const newAssistantMsg = {
          id: Date.now() + 1,
          role: "assistant",
          content: data.answer,
          created_at: new Date().toISOString(),
          tools_used: data.tools_used || [],
          sources: data.sources || [],
          source_citations: data.source_citations || []
        };

        setActiveConversationMessages((prev) => [...prev, newUserMsg, newAssistantMsg]);

        if (data.conversation_id) {
          setActiveConversationId(data.conversation_id);
        }

        // Refresh conversation sidebar list to show updated title / timestamp
        fetchConversations();
      } else {
        const errorDetail = Array.isArray(data.detail)
          ? data.detail.map((err) => `${err.loc?.slice(-1)[0] || "Field"}: ${err.msg}`).join(", ")
          : (typeof data.detail === "object" ? JSON.stringify(data.detail) : (data.detail || "Could not get an answer."));
        setConversationError(errorDetail);
      }
    } catch (error) {
      console.error("Ask AI error:", error);
      setConversationError("Could not connect to the backend. Make sure FastAPI is running.");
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
      const response = await apiFetch(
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
      const response = await apiFetch(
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
      const response = await apiFetch(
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
      const response = await apiFetch(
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
            <FileText size={22} className="title-icon" />
            <div>
              <span className="section-label">PREVIOUS YEAR QUESTIONS</span>
              <h2>PYQ Analysis</h2>
              <p>Upload a previous-year question paper and analyze important questions and keywords.</p>
            </div>
          </div>

          <div className="active-subject-box" style={{ marginBottom: "18px" }}>
            <label><Target size={14} style={{ verticalAlign: "-2px", marginRight: "6px", color: "#4f46e5" }} /> Active Subject</label>
            <select value={activeSubject} onChange={(e) => setActiveSubject(e.target.value)}>
              <option value="">Select subject</option>
              {(student.subjects || []).filter(Boolean).map((subject, index) => (
                <option key={`${subject}-${index}`} value={subject}>{subject}</option>
              ))}
            </select>
          </div>

          <div className="upload-box">
            <div className="upload-icon"><FileText size={38} color="#4f46e5" /></div>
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
          <h2><BookOpen size={20} style={{ verticalAlign: "-3px", marginRight: "8px", color: "#4f46e5" }} /> Uploaded PYQs</h2>

          {!pyqs.length ? (
            <div className="empty-state">
              <FolderOpen size={32} style={{ color: "#94a3b8", marginBottom: "8px" }} />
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
              <h2><BarChart3 size={20} style={{ verticalAlign: "-3px", marginRight: "8px", color: "#4f46e5" }} /> {pyqAnalysis.filename}</h2>
              <p><strong>Subject:</strong> {pyqAnalysis.subject}</p>

              <div className="performance-grid" style={{ marginTop: "18px" }}>
                <div className="performance-stat">
                  <span className="performance-icon"><FileText size={20} color="#4f46e5" /></span>
                  <h3>{analysis.total_questions}</h3>
                  <p>Questions Found</p>
                </div>
                <div className="performance-stat score-stat">
                  <span className="performance-icon"><Flame size={20} color="#ef4444" /></span>
                  <h3>{analysis.important_keywords?.length || 0}</h3>
                  <p>Important Keywords</p>
                </div>
              </div>
            </div>

            <div className="page-card">
              <span className="section-label">FREQUENTLY OCCURRING TERMS</span>
              <h2><Flame size={20} style={{ verticalAlign: "-3px", marginRight: "8px", color: "#ef4444" }} /> Key Technical Concepts</h2>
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
              <h2><CheckSquare size={20} style={{ verticalAlign: "-3px", marginRight: "8px", color: "#4f46e5" }} /> Questions Found</h2>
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
    setIsRemedial(false);
    setQuizSourceMaterial(selectedMaterial || "");
    setQuiz([]);
    setSelectedAnswers({});
    setPerformance(null);
    setWeakTopics([]);
    setWeakConcepts([]);
    setRecommendations([]);

    try {
      const response = await apiFetch(
        `${API}/generate-quiz?material=${encodeURIComponent(
          selectedMaterial
        )}&subject=${encodeURIComponent(
          activeSubject
        )}&student_id=${student.id}&number_of_questions=${quizQuestionCount}&difficulty=${encodeURIComponent(
          quizDifficulty
        )}`,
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

  const generateRemedialQuiz = async (subjectFilter = "") => {
    if (!student?.id) {
      alert("Please login first.");
      return;
    }

    setRemedialLoading(true);
    try {
      let url = `${API}/generate-remedial-quiz?student_id=${student.id}&number_of_questions=${quizQuestionCount}&difficulty=${encodeURIComponent(
        quizDifficulty
      )}`;
      if (subjectFilter) {
        url += `&subject=${encodeURIComponent(subjectFilter)}`;
      }

      const response = await apiFetch(url, { method: "POST" });
      const data = await response.json();

      if (response.ok && data.status === "success") {
        if (!data.questions || data.questions.length === 0) {
          alert(data.message || "No remedial questions could be generated.");
          return;
        }

        setQuiz(data.questions);
        setIsRemedial(true);
        setSelectedSubject(data.subject || "Remedial Revision");
        setActiveSubject(data.subject || "Remedial Revision");
        setQuizSourceMaterial("Remedial Practice Drill (Mistakes & Weak Topics)");
        setSelectedAnswers({});
        setPerformance(null);
        setWeakTopics([]);
        setWeakConcepts([]);
        setRecommendations([]);

        // Switch user to quiz tab to take the remedial quiz immediately
        setActiveSection("quiz");
      } else if (data.status === "empty") {
        alert(data.message || "No mistakes recorded! Great job.");
      } else {
        alert(data.detail || data.message || "Could not generate remedial quiz.");
      }
    } catch (error) {
      console.error("Remedial quiz error:", error);
      alert("Could not generate remedial quiz. Make sure the backend is reachable.");
    } finally {
      setRemedialLoading(false);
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
      topic: q.topic || selectedSubject || "General",
      subject: selectedSubject || q.subject || "General",
      question: q.question,
      selected_answer: selectedAnswers[q.question_number] || "",
      correct_answer: q.correct_answer || "",
      correct:
        selectedAnswers[q.question_number] === q.correct_answer,
    }));

    try {
      const response = await apiFetch(
        `${API}/analyze-performance?student_id=${student.id}&material=${encodeURIComponent(
          quizSourceMaterial || selectedMaterial
        )}&difficulty=${encodeURIComponent(quizDifficulty)}`,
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
        setLastQuizResponses(data.question_responses || []);

        // Refresh mistake tracking list
        fetchMistakes(student.id);

        // Feature 3: Refresh Study Plan with updated performance
        if (data.study_plan) {
          setStudyPlan(data.study_plan);
        } else {
          fetchStudyPlan(student.id);
        }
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
            ? "Complete Your Academic Profile"
            : "Edit Academic Profile"}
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
                <X size={15} />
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
          <AlertTriangle size={15} style={{ verticalAlign: "-2px", marginRight: "6px" }} /> {profileError}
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

    const labelStyle = {
      display: "block",
      width: "100%",
      marginBottom: "8px",
      color: "#172554",
      fontWeight: 700,
      fontSize: "15px",
      lineHeight: 1.4,
      boxSizing: "border-box",
    };

    const inputStyle = {
      display: "block",
      width: "100%",
      boxSizing: "border-box",
      padding: "13px 14px",
      margin: "0 0 18px 0",
      border: "1px solid #cbd5e1",
      borderRadius: "10px",
      background: "#ffffff",
      color: "#172554",
      fontSize: "16px",
      lineHeight: 1.4,
      outline: "none",
    };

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
            boxSizing: "border-box",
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
              <GraduationCap size={40} color="#4f46e5" />
            </div>

            <h1 style={{ margin: 0, color: "#172554", fontSize: "28px" }}>
              {isSignup ? "Create Student Account" : "Student Login"}
            </h1>

            <p
              style={{
                marginTop: "10px",
                color: "#64748b",
                lineHeight: 1.6,
              }}
            >
              {isSignup
                ? "Create your account first. We'll ask for your academic details next."
                : "Login to access your personalized AI learning assistant."}
            </p>
          </div>

          {!isSignup ? (
            <form onSubmit={handleLogin}>
              <label style={labelStyle}>Email</label>
              <input
                type="email"
                value={loginEmail}
                onChange={(e) => setLoginEmail(e.target.value)}
                placeholder="Enter your email"
                autoComplete="email"
                className="profile-input"
                style={inputStyle}
              />

              <label style={labelStyle}>Password</label>
              <input
                type="password"
                value={loginPassword}
                onChange={(e) => setLoginPassword(e.target.value)}
                placeholder="Enter your password"
                autoComplete="current-password"
                className="profile-input"
                style={inputStyle}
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
                  <AlertTriangle size={15} style={{ verticalAlign: "-2px", marginRight: "6px" }} /> {loginError}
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
              <label style={labelStyle}>Full Name</label>
              <input
                type="text"
                value={signupName}
                onChange={(e) => setSignupName(e.target.value)}
                placeholder="Enter your full name"
                autoComplete="name"
                className="profile-input"
                style={inputStyle}
              />

              <label style={labelStyle}>Email</label>
              <input
                type="email"
                value={signupEmail}
                onChange={(e) => setSignupEmail(e.target.value)}
                placeholder="Enter your email"
                autoComplete="email"
                className="profile-input"
                style={inputStyle}
              />

              <label style={labelStyle}>Password</label>
              <input
                type="password"
                value={signupPassword}
                onChange={(e) => setSignupPassword(e.target.value)}
                placeholder="At least 6 characters"
                autoComplete="new-password"
                className="profile-input"
                style={inputStyle}
              />

              <label style={labelStyle}>Confirm Password</label>
              <input
                type="password"
                value={signupConfirmPassword}
                onChange={(e) => setSignupConfirmPassword(e.target.value)}
                placeholder="Re-enter your password"
                autoComplete="new-password"
                className="profile-input"
                style={inputStyle}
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
                  <AlertTriangle size={15} style={{ verticalAlign: "-2px", marginRight: "6px" }} /> {signupError}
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
  // Exam Timetable Handlers
  // ============================================================

  const fetchExams = async (studentId) => {
    if (!studentId) return;
    try {
      const [examsRes, nextRes] = await Promise.all([
        apiFetch(`${API}/exams?student_id=${studentId}`),
        apiFetch(`${API}/exams/next?student_id=${studentId}`),
      ]);
      const examsData = await examsRes.json();
      const nextData = await nextRes.json();
      if (examsRes.ok && examsData.status === "success") {
        setExams(examsData.exams || []);
      }
      if (nextRes.ok && nextData.status === "success") {
        setNextExam(nextData.next_exam || null);
      }
    } catch (err) {
      console.error("Failed to fetch exams:", err);
    }
  };

  const handleSaveExam = async (e) => {
    if (e && e.preventDefault) e.preventDefault();
    if (!student?.id) return;
    setExamError("");
    setExamSuccess("");

    if (!examSubject.trim()) {
      setExamError("Please select or enter an exam subject.");
      return;
    }
    if (!examDate) {
      setExamError("Please select a valid exam date.");
      return;
    }

    setExamLoading(true);
    try {
      if (examEditingId) {
        const response = await apiFetch(`${API}/exams/${examEditingId}`, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            student_id: student.id,
            subject: examSubject.trim(),
            exam_date: examDate,
            start_time: examStartTime.trim() || null,
            end_time: examEndTime.trim() || null,
            venue: examVenue.trim() || null,
          }),
        });
        const data = await response.json();
        if (!response.ok) {
          throw new Error(data.detail || "Failed to update exam.");
        }
        setExamSuccess("Exam updated successfully!");
      } else {
        const response = await apiFetch(`${API}/exams`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            student_id: student.id,
            subject: examSubject.trim(),
            exam_date: examDate,
            start_time: examStartTime.trim() || null,
            end_time: examEndTime.trim() || null,
            venue: examVenue.trim() || null,
          }),
        });
        const data = await response.json();
        if (!response.ok) {
          throw new Error(data.detail || "Failed to schedule exam.");
        }
        setExamSuccess("Exam scheduled successfully!");
      }

      setExamEditingId(null);
      setExamSubject("");
      setExamDate("");
      setExamStartTime("");
      setExamEndTime("");
      setExamVenue("");
      await fetchExams(student.id);
      fetchStudyPlan(student.id);
    } catch (err) {
      setExamError(err.message || "Something went wrong.");
    } finally {
      setExamLoading(false);
    }
  };

  const handleStartEditExam = (exam) => {
    setExamEditingId(exam.id);
    setExamSubject(exam.subject || "");
    setExamDate(exam.exam_date || "");
    setExamStartTime(exam.start_time || "");
    setExamEndTime(exam.end_time || "");
    setExamVenue(exam.venue || "");
    setExamError("");
    setExamSuccess("");
  };

  const handleCancelEditExam = () => {
    setExamEditingId(null);
    setExamSubject("");
    setExamDate("");
    setExamStartTime("");
    setExamEndTime("");
    setExamVenue("");
    setExamError("");
    setExamSuccess("");
  };

  const handleDeleteExam = async (examId) => {
    if (!student?.id) return;
    if (!window.confirm("Are you sure you want to delete this exam?")) return;
    try {
      const response = await apiFetch(
        `${API}/exams/${examId}?student_id=${student.id}`,
        { method: "DELETE" }
      );
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || "Failed to delete exam.");
      }
      if (examEditingId === examId) {
        handleCancelEditExam();
      }
      await fetchExams(student.id);
      fetchStudyPlan(student.id);
    } catch (err) {
      alert(err.message || "Could not delete exam.");
    }
  };

  // ============================================================
  // Adaptive Study Planner Handlers
  // ============================================================

  const fetchStudyPlan = async (studentId) => {
    if (!studentId) return;
    try {
      const response = await apiFetch(`${API}/study-plan?student_id=${studentId}`);
      const data = await response.json();
      if (response.ok && data.status === "success") {
        setStudyPlan(data.plan || null);
      }
    } catch (err) {
      console.error("Failed to fetch study plan:", err);
    }
  };

  const handleGenerateStudyPlan = async (e) => {
    if (e && e.preventDefault) e.preventDefault();
    if (!student?.id) return;
    setPlanError("");
    setPlanSuccess("");
    setPlanLoading(true);

    try {
      const response = await apiFetch(`${API}/study-plan/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          student_id: student.id,
          target_minutes: Number(planTargetMinutes) || 120,
        }),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || "Failed to generate study plan.");
      }
      setStudyPlan(data.plan || null);
      setPlanSuccess("Adaptive study plan generated successfully!");
    } catch (err) {
      setPlanError(err.message || "Failed to generate plan.");
    } finally {
      setPlanLoading(false);
    }
  };

  const handleToggleTask = async (taskId, currentCompleted) => {
    if (!student?.id) return;

    // Optimistic UI update
    setStudyPlan((prev) => {
      if (!prev || !prev.tasks) return prev;
      const updatedTasks = prev.tasks.map((t) =>
        t.id === taskId ? { ...t, completed: !currentCompleted } : t
      );
      return { ...prev, tasks: updatedTasks };
    });

    try {
      const response = await apiFetch(`${API}/study-plan/tasks/${taskId}/toggle`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          student_id: student.id,
          completed: !currentCompleted,
        }),
      });
      const data = await response.json();
      if (response.ok && data.status === "success") {
        setStudyPlan(data.plan || null);
      } else {
        // Revert on failure
        fetchStudyPlan(student.id);
      }
    } catch (err) {
      console.error("Failed to toggle task:", err);
      fetchStudyPlan(student.id);
    }
  };

  // ============================================================
  // Dashboard Overview
  // ============================================================

  const renderDashboard = () => {
    const todayStr = new Date().toISOString().split("T")[0];
    const upcomingExamsCount = exams.filter((e) => e.exam_date >= todayStr).length;
    const completedTasksCount = studyPlan?.tasks?.filter((t) => t.completed).length || 0;
    const totalTasksCount = studyPlan?.tasks?.length || 0;

    // Calculate overall quiz average score
    const avgScore = performanceHistory && performanceHistory.length > 0
      ? Math.round(performanceHistory.reduce((acc, curr) => acc + (Number(curr.score_percentage) || 0), 0) / performanceHistory.length)
      : null;

    // Determine current active mission / focus topic
    const activeFocusTask = studyPlan?.tasks?.find((t) => !t.completed) || studyPlan?.tasks?.[0];

    // Compute subject health / readiness breakdown
    const subjectHealthScores = {};
    if (performanceHistory && performanceHistory.length > 0) {
      performanceHistory.forEach((item) => {
        const subj = item.subject || activeSubject || "General";
        if (!subjectHealthScores[subj]) {
          subjectHealthScores[subj] = { total: 0, count: 0 };
        }
        subjectHealthScores[subj].total += (Number(item.score_percentage) || 0);
        subjectHealthScores[subj].count += 1;
      });
    }

    // Combine subjects from materials and health scores
    const uniqueSubjects = Array.from(
      new Set([
        ...Object.keys(subjectHealthScores),
        ...materials.map((m) => m.subject).filter(Boolean),
        ...(activeSubject ? [activeSubject] : [])
      ])
    ).slice(0, 4);

    return (
      <div className="dashboard-content-wrapper">
        {/* Modern Minimalist Student Overview Banner */}
        <section className="dashboard-overview-banner">
          <div className="dashboard-overview-header">
            <div className="dashboard-title-group">
              <span className="bento-card-tag" style={{ color: "#4f46e5", marginBottom: "4px" }}>
                <Sparkles size={13} /> STUDENT OVERVIEW
              </span>
              <h2>Good day, {student.name}</h2>
              <div className="dashboard-meta-pills">
                <span className="meta-pill">Course: <strong>{student.course || "Not set"}</strong></span>
                <span className="meta-pill">Branch: <strong>{student.branch || "Not set"}</strong></span>
                <span className="meta-pill">Semester: <strong>{student.semester || "Not set"}</strong></span>
                {activeSubject && (
                  <span className="meta-pill" style={{ background: "#eef2ff", borderColor: "#c7d2fe", color: "#4338ca" }}>
                    Active Subject: <strong>{activeSubject}</strong>
                  </span>
                )}
              </div>
            </div>
            <div style={{ display: "flex", gap: "10px" }}>
              <button
                type="button"
                className="secondary-button"
                onClick={() => setActiveSection("profile")}
              >
                <User size={14} />
                <span>Edit Profile</span>
              </button>
            </div>
          </div>

          {/* Quick Metrics Row */}
          <div className="metrics-row">
            <div className="metric-tile" onClick={() => setActiveSection("study")} style={{ cursor: "pointer" }}>
              <div className="metric-tile-label">
                <span>Study Materials</span>
                <BookOpen size={14} color="#64748b" />
              </div>
              <div className="metric-tile-value">{materials.length}</div>
              <span className="metric-tile-sub">Indexed documents</span>
            </div>

            <div className="metric-tile" onClick={() => setActiveSection("performance")} style={{ cursor: "pointer" }}>
              <div className="metric-tile-label">
                <span>Quiz Performance</span>
                <BarChart3 size={14} color="#64748b" />
              </div>
              <div className="metric-tile-value">
                <span>{avgScore !== null ? `${avgScore}%` : "—"}</span>
                {avgScore !== null && (
                  <span style={{ fontSize: "12px", color: avgScore >= 70 ? "#10b981" : "#f59e0b", fontWeight: 700 }}>
                    {avgScore >= 70 ? "Proficient" : "Practicing"}
                  </span>
                )}
              </div>
              <span className="metric-tile-sub">
                {performanceHistory.length} quiz {performanceHistory.length === 1 ? "attempt" : "attempts"}
              </span>
            </div>

            <div className="metric-tile" onClick={() => setActiveSection("timetable")} style={{ cursor: "pointer" }}>
              <div className="metric-tile-label">
                <span>Upcoming Exams</span>
                <CalendarDays size={14} color="#64748b" />
              </div>
              <div className="metric-tile-value" style={{ color: upcomingExamsCount > 0 ? "#d97706" : "inherit" }}>
                {upcomingExamsCount}
              </div>
              <span className="metric-tile-sub">
                {nextExam ? `Next: ${nextExam.subject}` : "No immediate tests"}
              </span>
            </div>

            <div className="metric-tile" onClick={() => setActiveSection("mistakes")} style={{ cursor: "pointer" }}>
              <div className="metric-tile-label">
                <span>Review Mistakes</span>
                <AlertTriangle size={14} color="#64748b" />
              </div>
              <div className="metric-tile-value" style={{ color: mistakes.length > 0 ? "#dc2626" : "inherit" }}>
                {mistakes.length}
              </div>
              <span className="metric-tile-sub">
                {mistakes.length > 0 ? "Targeted remedial items" : "All clean!"}
              </span>
            </div>
          </div>
        </section>

        {/* Bento Grid Layout (Asymmetrical Modern Hierarchy) */}
        <div className="bento-grid">
          {/* Bento Cell 1: Today's Active Focus (Hero - 7 cols) */}
          <div className="bento-card bento-hero bento-col-7">
            <div className="bento-card-header">
              <span className="bento-card-tag">
                <Target size={13} color="#4f46e5" />
                <span>Today's Active Focus</span>
              </span>
              {activeFocusTask?.duration_minutes ? (
                <span className="meta-pill" style={{ background: "#eef2ff", borderColor: "#c7d2fe", color: "#4338ca", fontWeight: 700 }}>
                  <Clock size={12} /> {activeFocusTask.duration_minutes}m Target
                </span>
              ) : (
                <span className="meta-pill" style={{ background: "#f8fafc", color: "#64748b" }}>
                  Active Module
                </span>
              )}
            </div>

            <div className="hero-focus-body">
              <div>
                <h3 className="hero-focus-headline">
                  {activeFocusTask
                    ? `${activeFocusTask.subject}: ${activeFocusTask.topic}`
                    : activeSubject
                    ? `Core Revision: ${activeSubject}`
                    : "Welcome to your Personal AI Study Hub"}
                </h3>
                <p className="hero-focus-details">
                  {activeFocusTask
                    ? `Activity: ${activeFocusTask.activity || "Concept Review & Practice"}. Grounded in your uploaded course materials and recent quiz analytics.`
                    : activeSubject
                    ? `Ready to explore study notes, generate active recall quizzes, or review previous exams for ${activeSubject}.`
                    : "Upload your syllabus or study materials to receive tailored revision schedules and AI quizzes."}
                </p>
              </div>

              <div style={{ display: "flex", alignItems: "center", gap: "10px", flexWrap: "wrap", marginTop: "12px" }}>
                <button
                  type="button"
                  className="primary-button"
                  onClick={() => {
                    if (activeFocusTask) {
                      setActiveSection("ask-ai");
                    } else if (materials.length > 0) {
                      setActiveSection("ask-ai");
                    } else {
                      setActiveSection("study");
                    }
                  }}
                >
                  <Bot size={15} />
                  <span>Start Study Session</span>
                </button>
                <button
                  type="button"
                  className="secondary-button"
                  onClick={() => setActiveSection("planner")}
                >
                  <Target size={14} />
                  <span>View Study Schedule</span>
                </button>
              </div>
            </div>
          </div>

          {/* Bento Cell 2: Upcoming Exam Countdown Alert (5 cols) */}
          <div className="bento-card bento-exam-card bento-col-5">
            <div className="bento-card-header">
              <span className="bento-card-tag">
                <CalendarDays size={13} color="#fbbf24" />
                <span>Upcoming Exam Alert</span>
              </span>
              {nextExam && (
                <span className="exam-countdown-pill">
                  {nextExam.days_remaining === 0 ? "Today" : nextExam.days_remaining === 1 ? "1 Day Left" : `${nextExam.days_remaining} Days Left`}
                </span>
              )}
            </div>

            <div style={{ flex: 1, display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
              {nextExam ? (
                <div>
                  <h3 className="bento-card-title" style={{ fontSize: "20px", color: "#ffffff", marginBottom: "8px" }}>
                    {nextExam.subject}
                  </h3>
                  <div style={{ display: "flex", flexDirection: "column", gap: "6px", fontSize: "13px", color: "#94a3b8" }}>
                    <div style={{ display: "flex", alignItems: "center", gap: "7px" }}>
                      <Calendar size={14} color="#64748b" />
                      <span>{nextExam.exam_date}</span>
                    </div>
                    {(nextExam.start_time || nextExam.end_time) && (
                      <div style={{ display: "flex", alignItems: "center", gap: "7px" }}>
                        <Clock size={14} color="#64748b" />
                        <span>{nextExam.start_time || ""}{nextExam.end_time ? ` - ${nextExam.end_time}` : ""}</span>
                      </div>
                    )}
                    {nextExam.venue && (
                      <div style={{ display: "flex", alignItems: "center", gap: "7px" }}>
                        <MapPin size={14} color="#64748b" />
                        <span>Venue: {nextExam.venue}</span>
                      </div>
                    )}
                  </div>
                </div>
              ) : (
                <div>
                  <h3 className="bento-card-title" style={{ fontSize: "17px", color: "#ffffff", marginBottom: "6px" }}>
                    No Imminent Exams
                  </h3>
                  <p style={{ fontSize: "13px", color: "#94a3b8", margin: "4px 0" }}>
                    Keep consistent daily revisions. Add your upcoming midterms and finals to stay organized.
                  </p>
                </div>
              )}

              <div style={{ marginTop: "18px" }}>
                <button
                  type="button"
                  className="secondary-button"
                  onClick={() => setActiveSection("timetable")}
                  style={{ background: "rgba(255, 255, 255, 0.1)", borderColor: "rgba(255, 255, 255, 0.2)", color: "#ffffff" }}
                >
                  <span>{nextExam ? "Full Timetable →" : "Add Exam Schedule +"}</span>
                </button>
              </div>
            </div>
          </div>

          {/* Bento Cell 3: Subject Readiness & Health (4 cols) */}
          <div className="bento-card bento-col-4">
            <div className="bento-card-header">
              <span className="bento-card-tag">
                <BarChart3 size={13} color="#4f46e5" />
                <span>Subject Readiness</span>
              </span>
              <button
                type="button"
                className="secondary-button"
                onClick={() => setActiveSection("performance")}
                style={{ padding: "3px 8px", fontSize: "11px" }}
              >
                Analytics →
              </button>
            </div>

            <div style={{ display: "flex", flexDirection: "column", gap: "4px", flex: 1 }}>
              {uniqueSubjects.length > 0 ? (
                uniqueSubjects.map((subj) => {
                  const data = subjectHealthScores[subj];
                  const score = data ? Math.round(data.total / data.count) : null;
                  const isMastered = score !== null && score >= 75;
                  const isAttention = score !== null && score < 50;

                  return (
                    <div key={subj} className="health-meter-item">
                      <div className="health-meter-header">
                        <strong>{subj}</strong>
                        <span style={{
                          fontSize: "11px",
                          fontWeight: 700,
                          color: isMastered ? "#10b981" : isAttention ? "#ef4444" : score !== null ? "#4f46e5" : "#94a3b8"
                        }}>
                          {score !== null ? `${score}%` : "Untested"}
                        </span>
                      </div>
                      <div className="health-meter-bar-bg">
                        <div
                          className="health-meter-bar-fill"
                          style={{
                            width: score !== null ? `${Math.min(100, Math.max(10, score))}%` : "15%",
                            backgroundColor: isMastered ? "#10b981" : isAttention ? "#ef4444" : score !== null ? "#4f46e5" : "#cbd5e1"
                          }}
                        />
                      </div>
                    </div>
                  );
                })
              ) : (
                <div style={{ textAlign: "center", padding: "20px 0", color: "#94a3b8", fontSize: "13px" }}>
                  Upload study materials to begin tracking subject readiness.
                </div>
              )}
            </div>
          </div>

          {/* Bento Cell 4: Today's Revision Targets Checklist (4 cols) */}
          <div className="bento-card bento-col-4">
            <div className="bento-card-header">
              <span className="bento-card-tag">
                <CheckSquare size={13} color="#4f46e5" />
                <span>Today's Revision Plan</span>
              </span>
              <span style={{ fontSize: "11px", fontWeight: 700, color: "#64748b" }}>
                {completedTasksCount}/{totalTasksCount || 0}
              </span>
            </div>

            <div className="bento-task-list" style={{ flex: 1 }}>
              {studyPlan?.tasks && studyPlan.tasks.length > 0 ? (
                studyPlan.tasks.slice(0, 3).map((task, idx) => (
                  <div key={task.id || idx} className="bento-task-item">
                    <div style={{ display: "flex", alignItems: "center", gap: "8px", minWidth: 0, flex: 1 }}>
                      <input
                        type="checkbox"
                        checked={Boolean(task.completed)}
                        onChange={() => handleToggleTask(task.id, Boolean(task.completed))}
                        style={{ width: "15px", height: "15px", cursor: "pointer", accentColor: "#4f46e5", flexShrink: 0 }}
                      />
                      <span className={`bento-task-title ${task.completed ? "completed" : ""}`} style={{ whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                        {task.topic || task.subject}
                      </span>
                    </div>
                    <span style={{ fontSize: "11px", fontWeight: 700, color: "#4f46e5", background: "#eef2ff", padding: "2px 6px", borderRadius: "4px", flexShrink: 0 }}>
                      {task.duration_minutes}m
                    </span>
                  </div>
                ))
              ) : (
                <div style={{ textAlign: "center", padding: "20px 0", color: "#94a3b8", fontSize: "13px" }}>
                  No revision plan generated yet today.
                  <div style={{ marginTop: "10px" }}>
                    <button
                      type="button"
                      className="secondary-button"
                      onClick={() => setActiveSection("planner")}
                      style={{ fontSize: "12px" }}
                    >
                      Generate Daily Plan →
                    </button>
                  </div>
                </div>
              )}
            </div>

            {studyPlan?.tasks && studyPlan.tasks.length > 0 && (
              <div style={{ marginTop: "12px", textAlign: "right" }}>
                <button
                  type="button"
                  className="secondary-button"
                  onClick={() => setActiveSection("planner")}
                  style={{ padding: "4px 10px", fontSize: "11.5px" }}
                >
                  Full Checklist →
                </button>
              </div>
            )}
          </div>

          {/* Bento Cell 5: AI Diagnostic Priority (4 cols) */}
          <div className="bento-card bento-col-4">
            <div className="bento-card-header">
              <span className="bento-card-tag">
                <Sparkles size={13} color="#16a34a" />
                <span>AI Diagnostic Priority</span>
              </span>
              {recommendations && recommendations[0]?.priority && (
                <span
                  className="meta-pill"
                  style={{
                    fontSize: "10px",
                    fontWeight: 700,
                    background: recommendations[0].priority === "High" ? "#fef2f2" : "#eef2ff",
                    color: recommendations[0].priority === "High" ? "#dc2626" : "#4338ca",
                    borderColor: recommendations[0].priority === "High" ? "#fecaca" : "#c7d2fe"
                  }}
                >
                  {recommendations[0].priority} Priority
                </span>
              )}
            </div>

            <div style={{ flex: 1, display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
              {recommendations && recommendations.length > 0 ? (
                <div>
                  <h4 style={{ margin: "0 0 6px", fontSize: "14.5px", fontWeight: 700, color: "#0f172a" }}>
                    {recommendations[0].title}
                  </h4>
                  <p style={{ margin: 0, fontSize: "12.5px", color: "#475569", lineHeight: "1.5" }}>
                    {recommendations[0].recommendation || recommendations[0].reason}
                  </p>
                </div>
              ) : (
                <div>
                  <h4 style={{ margin: "0 0 6px", fontSize: "14.5px", fontWeight: 700, color: "#0f172a" }}>
                    Diagnostic Diagnostics Ready
                  </h4>
                  <p style={{ margin: 0, fontSize: "12.5px", color: "#64748b", lineHeight: "1.5" }}>
                    Take your first subject quiz to receive personalized AI recommendations and remedial drills.
                  </p>
                </div>
              )}

              <div style={{ marginTop: "16px" }}>
                <button
                  type="button"
                  className="primary-button"
                  onClick={() => {
                    if (recommendations && recommendations.length > 0) {
                      if (recommendations[0].action_type === "remedial_quiz") {
                        setActiveSection("mistakes");
                      } else if (recommendations[0].action_type === "study_plan") {
                        setActiveSection("planner");
                      } else {
                        setActiveSection("performance");
                      }
                    } else {
                      setActiveSection("quiz");
                    }
                  }}
                  style={{ width: "100%", fontSize: "12.5px" }}
                >
                  <span>
                    {recommendations && recommendations.length > 0
                      ? recommendations[0].action_label || "Take Remedial Drill →"
                      : "Start Practice Quiz →"}
                  </span>
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  };

  // ============================================================
  // Exam Timetable Dedicated View
  // ============================================================

  const renderExamTimetable = () => (
    <div className="page-card">
      <div className="page-title">
        <CalendarDays size={22} className="title-icon" />
        <div>
          <span className="section-label">ACADEMIC SCHEDULE</span>
          <h2>Exam Timetable</h2>
          <p>Manage your upcoming exams and monitor your revision countdown.</p>
        </div>
      </div>

      {/* Next Exam Summary Banner */}
      {nextExam ? (
        <div
          style={{
            padding: "20px 24px",
            background: "linear-gradient(135deg, #4f46e5 0%, #3b82f6 100%)",
            borderRadius: "16px",
            color: "white",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            flexWrap: "wrap",
            gap: "16px",
            marginBottom: "24px",
            boxShadow: "0 10px 25px rgba(79, 70, 229, 0.22)",
          }}
        >
          <div>
            <span
              style={{
                fontSize: "12px",
                fontWeight: 800,
                letterSpacing: "1px",
                background: "rgba(255, 255, 255, 0.2)",
                padding: "4px 10px",
                borderRadius: "20px",
                display: "inline-block",
                marginBottom: "8px",
              }}
            >
              UPCOMING EXAM
            </span>
            <h3 style={{ margin: "4px 0", fontSize: "24px", color: "white" }}>
              {nextExam.subject}
            </h3>
            <div
              style={{
                display: "flex",
                gap: "16px",
                fontSize: "14px",
                opacity: 0.95,
                marginTop: "6px",
                flexWrap: "wrap",
              }}
            >
              <span><Calendar size={14} style={{ verticalAlign: "-2px", marginRight: "5px" }} /> {nextExam.exam_date}</span>
              {(nextExam.start_time || nextExam.end_time) && (
                <span>
                  <Clock size={14} style={{ verticalAlign: "-2px", marginRight: "5px" }} /> {nextExam.start_time || ""}
                  {nextExam.end_time ? ` - ${nextExam.end_time}` : ""}
                </span>
              )}
              {nextExam.venue && <span><MapPin size={14} style={{ verticalAlign: "-2px", marginRight: "5px" }} /> {nextExam.venue}</span>}
            </div>
          </div>

          <div
            style={{
              textAlign: "right",
              background: "rgba(255, 255, 255, 0.15)",
              padding: "12px 20px",
              borderRadius: "14px",
              backdropFilter: "blur(4px)",
            }}
          >
            <div style={{ fontSize: "32px", fontWeight: 800, lineHeight: 1 }}>
              {nextExam.days_remaining === 0
                ? "Today!"
                : nextExam.days_remaining === 1
                ? "1 Day"
                : `${nextExam.days_remaining} Days`}
            </div>
            <span style={{ fontSize: "12px", opacity: 0.9, fontWeight: 600 }}>
              {nextExam.days_remaining === 0 ? "Good luck!" : "Remaining"}
            </span>
          </div>
        </div>
      ) : (
        <div
          style={{
            padding: "18px",
            background: "#f8fafc",
            border: "1px dashed #cbd5e1",
            borderRadius: "14px",
            textAlign: "center",
            marginBottom: "24px",
            color: "#64748b",
          }}
        >
          <div style={{ marginBottom: "6px", color: "#94a3b8" }}><Target size={28} /></div>
          <strong>No upcoming exams scheduled.</strong>
          <p style={{ margin: "4px 0 0", fontSize: "13px" }}>
            Add your exam dates below to start tracking your revision countdown!
          </p>
        </div>
      )}

      {/* Add/Edit Exam Form */}
      <div
        style={{
          padding: "20px",
          background: "#f8fafc",
          border: "1px solid #e2e8f0",
          borderRadius: "16px",
          marginBottom: "24px",
        }}
      >
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            marginBottom: "16px",
          }}
        >
          <h3 style={{ margin: 0, fontSize: "17px", color: "#1e293b" }}>
            {examEditingId ? "Edit Scheduled Exam" : "Schedule an Exam"}
          </h3>
          {examEditingId && (
            <button
              type="button"
              className="secondary-button"
              onClick={handleCancelEditExam}
              style={{ padding: "6px 12px", fontSize: "12px" }}
            >
              Cancel Edit
            </button>
          )}
        </div>

        {examError && (
          <div className="error-message" style={{ marginBottom: "14px" }}>
            {examError}
          </div>
        )}
        {examSuccess && (
          <div
            style={{
              padding: "10px 14px",
              background: "#ecfdf5",
              color: "#047857",
              border: "1px solid #a7f3d0",
              borderRadius: "10px",
              fontSize: "13px",
              marginBottom: "14px",
              fontWeight: 600,
            }}
          >
            {examSuccess}
          </div>
        )}

        <form onSubmit={handleSaveExam}>
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))",
              gap: "14px",
              marginBottom: "16px",
            }}
          >
            <div>
              <label
                style={{
                  display: "block",
                  fontSize: "12px",
                  fontWeight: 700,
                  color: "#475569",
                  marginBottom: "6px",
                }}
              >
                Subject *
              </label>
              <select
                value={examSubject}
                onChange={(e) => setExamSubject(e.target.value)}
                style={{
                  width: "100%",
                  padding: "10px 14px",
                  borderRadius: "10px",
                  border: "1px solid #cbd5e1",
                  background: "white",
                  fontSize: "14px",
                }}
              >
                <option value="">Select a subject</option>
                {(student.subjects || []).filter(Boolean).map((sub, idx) => (
                  <option key={`${sub}-${idx}`} value={sub}>
                    {sub}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                style={{
                  display: "block",
                  fontSize: "12px",
                  fontWeight: 700,
                  color: "#475569",
                  marginBottom: "6px",
                }}
              >
                Exam Date *
              </label>
              <input
                type="date"
                value={examDate}
                onChange={(e) => setExamDate(e.target.value)}
                style={{
                  width: "100%",
                  padding: "10px 14px",
                  borderRadius: "10px",
                  border: "1px solid #cbd5e1",
                  background: "white",
                  fontSize: "14px",
                }}
              />
            </div>

            <div>
              <label
                style={{
                  display: "block",
                  fontSize: "12px",
                  fontWeight: 700,
                  color: "#475569",
                  marginBottom: "6px",
                }}
              >
                Start Time (Optional)
              </label>
              <input
                type="time"
                value={examStartTime}
                onChange={(e) => setExamStartTime(e.target.value)}
                style={{
                  width: "100%",
                  padding: "10px 14px",
                  borderRadius: "10px",
                  border: "1px solid #cbd5e1",
                  background: "white",
                  fontSize: "14px",
                }}
              />
            </div>

            <div>
              <label
                style={{
                  display: "block",
                  fontSize: "12px",
                  fontWeight: 700,
                  color: "#475569",
                  marginBottom: "6px",
                }}
              >
                End Time (Optional)
              </label>
              <input
                type="time"
                value={examEndTime}
                onChange={(e) => setExamEndTime(e.target.value)}
                style={{
                  width: "100%",
                  padding: "10px 14px",
                  borderRadius: "10px",
                  border: "1px solid #cbd5e1",
                  background: "white",
                  fontSize: "14px",
                }}
              />
            </div>

            <div>
              <label
                style={{
                  display: "block",
                  fontSize: "12px",
                  fontWeight: 700,
                  color: "#475569",
                  marginBottom: "6px",
                }}
              >
                Venue (Optional)
              </label>
              <input
                type="text"
                placeholder="e.g. Hall 204 / Main Auditorium"
                value={examVenue}
                onChange={(e) => setExamVenue(e.target.value)}
                style={{
                  width: "100%",
                  padding: "10px 14px",
                  borderRadius: "10px",
                  border: "1px solid #cbd5e1",
                  background: "white",
                  fontSize: "14px",
                }}
              />
            </div>
          </div>

          <div style={{ display: "flex", gap: "10px", justifyContent: "flex-end" }}>
            {examEditingId && (
              <button
                type="button"
                className="secondary-button"
                onClick={handleCancelEditExam}
                disabled={examLoading}
              >
                Cancel
              </button>
            )}
            <button
              type="submit"
              className="primary-button"
              disabled={examLoading}
              style={{ padding: "10px 22px" }}
            >
              {examLoading
                ? "Saving..."
                : examEditingId
                ? "Update Exam →"
                : "Save Exam →"}
            </button>
          </div>
        </form>
      </div>

      {/* Upcoming Exams List */}
      <div>
        <h3 style={{ margin: "0 0 14px", fontSize: "17px", color: "#1e293b" }}>
          Scheduled Exams ({exams.length})
        </h3>

        {exams.length === 0 ? (
          <div
            style={{
              padding: "24px",
              textAlign: "center",
              color: "#94a3b8",
              background: "#f8fafc",
              borderRadius: "12px",
              border: "1px solid #e2e8f0",
            }}
          >
            No exams added yet. Use the form above to add your exam schedule.
          </div>
        ) : (
          <div style={{ display: "grid", gap: "12px" }}>
            {exams.map((ex) => {
              const todayStr = new Date().toISOString().split("T")[0];
              const isPassed = ex.exam_date < todayStr;
              const isToday = ex.exam_date === todayStr;

              return (
                <div
                  key={ex.id}
                  style={{
                    padding: "16px 20px",
                    background: isToday ? "#eff6ff" : isPassed ? "#f8fafc" : "white",
                    border: `1px solid ${
                      isToday ? "#93c5fd" : isPassed ? "#e2e8f0" : "#cbd5e1"
                    }`,
                    borderRadius: "14px",
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    gap: "14px",
                    flexWrap: "wrap",
                  }}
                >
                  <div>
                    <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                      <strong
                        style={{
                          fontSize: "17px",
                          color: isPassed ? "#64748b" : "#1e293b",
                        }}
                      >
                        {ex.subject}
                      </strong>
                      {isToday ? (
                        <span
                          style={{
                            fontSize: "11px",
                            fontWeight: 800,
                            background: "#dbeafe",
                            color: "#1d4ed8",
                            padding: "2px 8px",
                            borderRadius: "10px",
                          }}
                        >
                          TODAY
                        </span>
                      ) : isPassed ? (
                        <span
                          style={{
                            fontSize: "11px",
                            fontWeight: 700,
                            background: "#f1f5f9",
                            color: "#64748b",
                            padding: "2px 8px",
                            borderRadius: "10px",
                          }}
                        >
                          COMPLETED
                        </span>
                      ) : null}
                    </div>

                    <div
                      style={{
                        display: "flex",
                        gap: "14px",
                        fontSize: "13px",
                        color: "#64748b",
                        marginTop: "6px",
                        flexWrap: "wrap",
                      }}
                    >
                      <span><Calendar size={14} style={{ verticalAlign: "-2px", marginRight: "5px" }} /> {ex.exam_date}</span>
                      {(ex.start_time || ex.end_time) && (
                        <span>
                          <Clock size={14} style={{ verticalAlign: "-2px", marginRight: "5px" }} /> {ex.start_time || ""}
                          {ex.end_time ? ` - ${ex.end_time}` : ""}
                        </span>
                      )}
                      {ex.venue && <span><MapPin size={14} style={{ verticalAlign: "-2px", marginRight: "5px" }} /> {ex.venue}</span>}
                    </div>
                  </div>

                  <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
                    <button
                      type="button"
                      onClick={() => handleStartEditExam(ex)}
                      className="secondary-button"
                      style={{ padding: "6px 14px", fontSize: "12px" }}
                    >
                      Edit
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDeleteExam(ex.id)}
                      className="secondary-button"
                      style={{
                        padding: "6px 14px",
                        fontSize: "12px",
                        color: "#dc2626",
                        borderColor: "#fca5a5",
                      }}
                    >
                      Delete
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );

  // ============================================================
  // Adaptive Study Planner Dedicated View
  // ============================================================

  const renderStudyPlanner = () => (
    <div className="page-card">
      <div className="page-title">
        <Target size={22} className="title-icon" />
        <div>
          <span className="section-label">ADAPTIVE REVISION</span>
          <h2>Daily Study Planner</h2>
          <p>Smart, goal-driven study tasks prioritized by exam dates, quiz performance, and PYQs.</p>
        </div>
      </div>

      {/* Target Time Budget & Generation Toolbar */}
      <div
        style={{
          padding: "18px 20px",
          background: "#f8fafc",
          border: "1px solid #e2e8f0",
          borderRadius: "14px",
          marginBottom: "20px",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: "14px",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "12px", flexWrap: "wrap" }}>
          <label style={{ fontSize: "13px", fontWeight: 700, color: "#334155" }}>
            ⏱️ Daily Study Target:
          </label>
          <div style={{ display: "flex", gap: "6px" }}>
            {[60, 90, 120, 180].map((mins) => (
              <button
                key={mins}
                type="button"
                onClick={() => setPlanTargetMinutes(mins)}
                style={{
                  padding: "6px 12px",
                  borderRadius: "8px",
                  border: planTargetMinutes === mins ? "2px solid #4f46e5" : "1px solid #cbd5e1",
                  background: planTargetMinutes === mins ? "#eef2ff" : "white",
                  color: planTargetMinutes === mins ? "#4338ca" : "#475569",
                  fontWeight: planTargetMinutes === mins ? 800 : 600,
                  fontSize: "12px",
                  cursor: "pointer",
                }}
              >
                {mins}m
              </button>
            ))}
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: "4px" }}>
            <input
              type="number"
              min="30"
              max="480"
              step="15"
              value={planTargetMinutes}
              onChange={(e) => setPlanTargetMinutes(Number(e.target.value) || 30)}
              style={{
                width: "75px",
                padding: "6px 10px",
                borderRadius: "8px",
                border: "1px solid #cbd5e1",
                fontSize: "13px",
                fontWeight: 600,
              }}
            />
            <span style={{ fontSize: "12px", color: "#64748b" }}>mins</span>
          </div>
        </div>

        <button
          type="button"
          className="primary-button"
          onClick={handleGenerateStudyPlan}
          disabled={planLoading}
          style={{ padding: "9px 20px", fontSize: "13px" }}
        >
          {planLoading
            ? "Generating Plan..."
            : studyPlan
            ? "Regenerate Plan"
            : "Generate Study Plan"}
        </button>
      </div>

      {planError && (
        <div className="error-message" style={{ marginBottom: "16px" }}>
          {planError}
        </div>
      )}
      {planSuccess && (
        <div
          style={{
            padding: "10px 14px",
            background: "#ecfdf5",
            color: "#047857",
            border: "1px solid #a7f3d0",
            borderRadius: "10px",
            fontSize: "13px",
            marginBottom: "16px",
            fontWeight: 600,
          }}
        >
          {planSuccess}
        </div>
      )}

      {/* Study Plan Content */}
      {studyPlan && studyPlan.tasks && studyPlan.tasks.length > 0 ? (
        <div>
          {/* Progress & Summary Bar */}
          {(() => {
            const totalTasks = studyPlan.tasks.length;
            const completedTasks = studyPlan.tasks.filter((t) => t.completed).length;
            const completedMinutes = studyPlan.tasks
              .filter((t) => t.completed)
              .reduce((acc, t) => acc + (t.duration_minutes || 0), 0);
            const progressPct =
              studyPlan.total_allocated_minutes > 0
                ? Math.round((completedMinutes / studyPlan.total_allocated_minutes) * 100)
                : 0;

            return (
              <div
                style={{
                  padding: "16px 20px",
                  background: "#f1f5f9",
                  borderRadius: "14px",
                  marginBottom: "18px",
                  border: "1px solid #e2e8f0",
                }}
              >
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    flexWrap: "wrap",
                    gap: "12px",
                    marginBottom: "10px",
                  }}
                >
                  <div>
                    <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
                      <strong style={{ fontSize: "15px", color: "#1e293b" }}>
                        Plan for {studyPlan.plan_date}
                      </strong>
                      <span
                        style={{
                          fontSize: "11px",
                          fontWeight: 700,
                          padding: "2px 8px",
                          borderRadius: "999px",
                          background: "#e0e7ff",
                          color: "#4338ca",
                        }}
                      >
                        Adaptive Sync Active
                      </span>
                    </div>
                    <div style={{ fontSize: "12px", color: "#64748b", marginTop: "4px" }}>
                      Target: <strong>{studyPlan.target_minutes}m</strong> | Allocated: <strong>{studyPlan.total_allocated_minutes}m</strong>
                      {studyPlan.updated_at && (
                        <span style={{ marginLeft: "10px" }}>
                          • Last Updated: <strong>{new Date(studyPlan.updated_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}</strong>
                        </span>
                      )}
                    </div>
                  </div>
                  <div style={{ fontSize: "13px", fontWeight: 700, color: "#334155" }}>
                    Completed: {completedTasks}/{totalTasks} tasks ({completedMinutes}m / {studyPlan.total_allocated_minutes}m)
                  </div>
                </div>

                {/* Progress Bar */}
                <div
                  style={{
                    height: "8px",
                    background: "#cbd5e1",
                    borderRadius: "10px",
                    overflow: "hidden",
                  }}
                >
                  <div
                    style={{
                      width: `${progressPct}%`,
                      height: "100%",
                      background: progressPct === 100 ? "#10b981" : "#4f46e5",
                      borderRadius: "10px",
                      transition: "width 0.3s ease",
                    }}
                  />
                </div>
              </div>
            );
          })()}

          {/* Tasks List */}
          <div style={{ display: "grid", gap: "14px" }}>
            {studyPlan.tasks.map((task, idx) => {
              const isCompleted = Boolean(task.completed);
              const priorityColor =
                task.priority === "Urgent"
                  ? "#ef4444"
                  : task.priority === "High"
                  ? "#f97316"
                  : task.priority === "Medium"
                  ? "#eab308"
                  : "#10b981";

              const priorityBg =
                task.priority === "Urgent"
                  ? "#fef2f2"
                  : task.priority === "High"
                  ? "#fff7ed"
                  : task.priority === "Medium"
                  ? "#fefce8"
                  : "#ecfdf5";

              return (
                <div
                  key={task.id || idx}
                  style={{
                    padding: "18px 20px",
                    background: isCompleted ? "#f8fafc" : "white",
                    border: `1px solid ${isCompleted ? "#e2e8f0" : "#cbd5e1"}`,
                    borderRadius: "14px",
                    boxShadow: isCompleted ? "none" : "0 2px 6px rgba(0,0,0,0.03)",
                    transition: "all 0.2s ease",
                    opacity: isCompleted ? 0.75 : 1,
                  }}
                >
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "flex-start",
                      gap: "14px",
                      flexWrap: "wrap",
                    }}
                  >
                    <div style={{ display: "flex", gap: "12px", alignItems: "flex-start", flex: 1 }}>
                      <input
                        type="checkbox"
                        checked={isCompleted}
                        onChange={() => handleToggleTask(task.id, isCompleted)}
                        style={{
                          marginTop: "4px",
                          width: "18px",
                          height: "18px",
                          cursor: "pointer",
                          accentColor: "#4f46e5",
                        }}
                      />
                      <div>
                        <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
                          <strong
                            style={{
                              fontSize: "17px",
                              color: isCompleted ? "#64748b" : "#0f172a",
                              textDecoration: isCompleted ? "line-through" : "none",
                            }}
                          >
                            {task.subject}
                          </strong>

                          <span
                            style={{
                              fontSize: "11px",
                              fontWeight: 800,
                              background: priorityBg,
                              color: priorityColor,
                              border: `1px solid ${priorityColor}40`,
                              padding: "2px 8px",
                              borderRadius: "6px",
                            }}
                          >
                            {task.priority === "Urgent" ? "HIGH PRIORITY" : task.priority.toUpperCase()}
                          </span>

                          {task.days_remaining !== null && task.days_remaining !== undefined && (
                            <span
                              style={{
                                fontSize: "11px",
                                fontWeight: 700,
                                background: "#f1f5f9",
                                color: "#475569",
                                padding: "2px 8px",
                                borderRadius: "6px",
                              }}
                            >
                              Exam in {task.days_remaining}d
                            </span>
                          )}
                        </div>

                        <div
                          style={{
                            fontSize: "13px",
                            fontWeight: 600,
                            color: "#4338ca",
                            marginTop: "4px",
                          }}
                        >
                          <Pin size={14} style={{ verticalAlign: "-2px", marginRight: "4px", color: "#4f46e5" }} /> {task.activity} &bull; <span style={{ color: "#334155" }}>{task.topic}</span>
                        </div>

                        <div
                          style={{
                            fontSize: "12px",
                            color: "#64748b",
                            marginTop: "6px",
                            lineHeight: "1.5",
                            background: isCompleted ? "transparent" : "#f8fafc",
                            padding: isCompleted ? "0" : "6px 10px",
                            borderRadius: "8px",
                          }}
                        >
                          <Lightbulb size={14} style={{ verticalAlign: "-2px", marginRight: "4px", color: "#f59e0b" }} /> <strong>Rationale:</strong> {task.reason}
                        </div>
                      </div>
                    </div>

                    <div style={{ textAlign: "right", minWidth: "90px" }}>
                      <span
                        style={{
                          fontSize: "13px",
                          fontWeight: 800,
                          background: "#e0e7ff",
                          color: "#3730a3",
                          padding: "4px 10px",
                          borderRadius: "10px",
                          display: "inline-block",
                        }}
                      >
                        ⏱️ {task.duration_minutes}m
                      </span>
                      {isCompleted && (
                        <div style={{ fontSize: "11px", fontWeight: 700, color: "#10b981", marginTop: "4px" }}>
                          DONE
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      ) : (
        <div
          style={{
            padding: "28px 20px",
            background: "#f8fafc",
            border: "1px dashed #cbd5e1",
            borderRadius: "14px",
            textAlign: "center",
            color: "#64748b",
          }}
        >
          <div style={{ marginBottom: "8px", color: "#94a3b8" }}><BookOpen size={32} /></div>
          <strong style={{ fontSize: "15px", color: "#334155" }}>
            No study plan generated for today yet.
          </strong>
          <p style={{ margin: "6px auto 14px", fontSize: "13px", maxWidth: "480px" }}>
            Click the button below to synthesize your scheduled exams, past quiz performance, and PYQs into an optimized daily revision schedule.
          </p>
          <button
            type="button"
            className="primary-button"
            onClick={handleGenerateStudyPlan}
            disabled={planLoading}
            style={{ padding: "9px 22px" }}
          >
            {planLoading ? "Generating..." : "Generate Today's Plan →"}
          </button>
        </div>
      )}
    </div>
  );

  // ============================================================
  // Ask AI Dedicated View
  // ============================================================

  // ============================================================
  // Ask AI Dedicated View (Feature 4: Conversational Memory)
  // ============================================================

  const renderAskAI = () => (
    <div style={{ display: "grid", gridTemplateColumns: "280px 1fr", gap: "20px", alignItems: "start" }}>
      {/* Conversation History Sidebar */}
      <div
        className="page-card"
        style={{
          padding: "18px",
          display: "flex",
          flexDirection: "column",
          gap: "14px",
          maxHeight: "calc(100vh - 180px)",
          overflowY: "auto",
        }}
      >
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <h3 style={{ margin: 0, fontSize: "16px", color: "#1e293b", display: "flex", alignItems: "center", gap: "6px" }}>
            <MessageSquare size={17} color="#4f46e5" />
            Chats
          </h3>
          <button
            type="button"
            className="primary-button"
            onClick={startNewConversation}
            style={{ padding: "6px 12px", fontSize: "12px", display: "flex", alignItems: "center", gap: "4px" }}
            title="Start a fresh conversation"
          >
            <Plus size={14} />
            New Chat
          </button>
        </div>

        {conversationsLoading ? (
          <div style={{ fontSize: "12px", color: "#64748b", textAlign: "center", padding: "16px" }}>
            Loading chats...
          </div>
        ) : conversations.length === 0 ? (
          <div style={{ textAlign: "center", padding: "24px 8px", color: "#94a3b8", fontSize: "13px" }}>
            <MessageSquare size={22} style={{ marginBottom: "6px", color: "#94a3b8" }} />
            <p style={{ margin: "6px 0 0" }}>No conversation history yet. Ask a question to begin!</p>
          </div>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
            {conversations.map((c) => {
              const isActive = activeConversationId === c.id;
              return (
                <div
                  key={c.id}
                  onClick={() => selectConversation(c.id)}
                  style={{
                    padding: "10px 12px",
                    borderRadius: "10px",
                    border: `1px solid ${isActive ? "#818cf8" : "#e2e8f0"}`,
                    background: isActive ? "#eef2ff" : "#f8fafc",
                    cursor: "pointer",
                    transition: "all 0.15s ease",
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    gap: "8px",
                  }}
                >
                  <div style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", flex: 1 }}>
                    <strong style={{ fontSize: "13px", color: isActive ? "#3730a3" : "#334155", display: "block", overflow: "hidden", textOverflow: "ellipsis" }}>
                      {c.title}
                    </strong>
                    <div style={{ fontSize: "11px", color: "#64748b", marginTop: "2px" }}>
                      {c.message_count} msgs {c.subject ? `• ${c.subject}` : ""}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={(e) => deleteConversationHandler(c.id, e)}
                    style={{
                      background: "transparent",
                      border: "none",
                      color: "#94a3b8",
                      cursor: "pointer",
                      padding: "4px",
                      borderRadius: "6px",
                      display: "flex",
                      alignItems: "center",
                    }}
                    title="Delete conversation"
                    onMouseEnter={(e) => (e.currentTarget.style.color = "#ef4444")}
                    onMouseLeave={(e) => (e.currentTarget.style.color = "#94a3b8")}
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Main Ask AI Chat Panel */}
      <section className="ask-ai-panel page-card" style={{ margin: 0 }}>
        <div className="ask-ai-header">
          <div className="ai-title-icon"><Bot size={24} color="#4f46e5" /></div>
          <div>
            <span className="section-label">YOUR AI STUDY PARTNER</span>
            <h2>Ask AI with Conversational Memory</h2>
            <p>
              Ask questions about your study PDFs. Ask AI remembers previous context for follow-up questions!
            </p>
          </div>
        </div>

        {conversationError && (
          <div className="error-message" style={{ marginBottom: "14px" }}>
            {conversationError}
          </div>
        )}

        {/* Subject Selection & Multi-PDF Scope Badge */}
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "minmax(200px, 0.8fr) minmax(260px, 1.2fr)",
            gap: "14px",
            marginBottom: "16px",
          }}
        >
          <div className="active-subject-box">
            <label><Target size={14} style={{ verticalAlign: "-2px", marginRight: "6px", color: "#4f46e5" }} /> Active Subject</label>
            <select
              value={activeSubject}
              onChange={(e) => handleAskAISubjectChange(e.target.value)}
            >
              <option value="">Select subject</option>
              {(student.subjects || []).filter(Boolean).map((subject, index) => (
                <option key={`${subject}-${index}`} value={subject}>
                  {subject}
                </option>
              ))}
            </select>
          </div>

          <div
            className="selected-material-bar"
            style={{
              display: "flex",
              alignItems: "center",
              gap: "10px",
              padding: "10px 14px",
              background: "#f0fdf4",
              border: "1px solid #bbf7d0",
              borderRadius: "10px",
              color: "#166534",
              fontSize: "13px",
            }}
          >
            <BookOpen size={18} style={{ color: "#4f46e5" }} />
            <div>
              <strong>
                {activeSubject
                  ? `AI searches all ${materials.filter((m) => (m.subject || "").trim().toLowerCase() === activeSubject.trim().toLowerCase()).length} study materials in ${activeSubject}`
                  : "Select an active subject to begin"}
              </strong>
              <div style={{ fontSize: "11px", color: "#15803d", marginTop: "2px" }}>
                Automatic multi-PDF search across all units and topics
              </div>
            </div>
          </div>
        </div>

        {/* Empty Material Notice for Active Subject */}
        {activeSubject && materials.filter((m) => (m.subject || "").trim().toLowerCase() === activeSubject.trim().toLowerCase()).length === 0 && (
          <div
            style={{
              padding: "12px 16px",
              background: "#fffbeb",
              border: "1px solid #fde68a",
              borderRadius: "10px",
              color: "#b45309",
              fontSize: "13px",
              marginBottom: "16px",
              display: "flex",
              alignItems: "center",
              gap: "8px",
            }}
          >
            <AlertTriangle size={18} style={{ color: "#f59e0b" }} />
            <span>No study materials uploaded for <strong>{activeSubject}</strong>. Please upload study materials in the Study Materials section first.</span>
          </div>
        )}

        {/* Informational Message */}
        {activeSubject && materials.filter((m) => (m.subject || "").trim().toLowerCase() === activeSubject.trim().toLowerCase()).length > 0 && (
          <div
            style={{
              padding: "9px 14px",
              background: "#eff6ff",
              border: "1px solid #bfdbfe",
              borderRadius: "8px",
              color: "#1d4ed8",
              fontSize: "12px",
              marginBottom: "16px",
              display: "flex",
              alignItems: "center",
              gap: "6px",
            }}
          >
            <Lightbulb size={18} style={{ color: "#f59e0b" }} />
            <span>AI automatically searches all study materials uploaded for your selected subject ({materials.filter((m) => (m.subject || "").trim().toLowerCase() === activeSubject.trim().toLowerCase()).length} PDFs available). Ask about any unit, topic or concept!</span>
          </div>
        )}

        {/* Message Thread Feed (Active Conversation) */}
        {activeConversationMessages.length > 0 ? (
          <div
            style={{
              display: "flex",
              flexDirection: "column",
              gap: "12px",
              marginBottom: "20px",
              padding: "16px",
              background: "#f8fafc",
              borderRadius: "14px",
              border: "1px solid #e2e8f0",
              maxHeight: "420px",
              overflowY: "auto",
            }}
          >
            {activeConversationMessages.map((msg, idx) => {
              const isUser = msg.role === "user";
              return (
                <div
                  key={msg.id || idx}
                  style={{
                    alignSelf: isUser ? "flex-end" : "flex-start",
                    maxWidth: "80%",
                    padding: "12px 16px",
                    borderRadius: "14px",
                    background: isUser ? "#4f46e5" : "white",
                    color: isUser ? "white" : "#1e293b",
                    boxShadow: "0 2px 6px rgba(0,0,0,0.04)",
                    border: isUser ? "none" : "1px solid #e2e8f0",
                  }}
                >
                  <div style={{ fontSize: "11px", fontWeight: 700, marginBottom: "4px", opacity: 0.85 }}>
                    {isUser ? "You" : "Assistant (Agentic AI)"}
                  </div>
                  <div style={{ fontSize: "14px", lineHeight: 1.6 }}>
                    <MarkdownRenderer content={msg.content} isUser={isUser} />
                  </div>

                  {/* Feature 5: Compact Actions Performed / Tools Used Badge Section */}
                  {!isUser && msg.tools_used && msg.tools_used.length > 0 && (
                    <div
                      style={{
                        marginTop: "10px",
                        paddingTop: "8px",
                        borderTop: "1px solid #e2e8f0",
                        display: "flex",
                        flexWrap: "wrap",
                        gap: "6px",
                        alignItems: "center",
                      }}
                    >
                      <span style={{ fontSize: "11px", fontWeight: 700, color: "#475569" }}>
                        Tools utilized:
                      </span>
                      {msg.tools_used.map((toolName, tIdx) => (
                        <span
                          key={tIdx}
                          style={{
                            fontSize: "11px",
                            fontWeight: 600,
                            background: "#e0e7ff",
                            color: "#3730a3",
                            padding: "2px 8px",
                            borderRadius: "6px",
                          }}
                        >
                          {toolName.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase())}
                        </span>
                      ))}
                    </div>
                  )}

                  {/* Phase 6: Clean Verified Sources (Prevents [object Object]) */}
                  {!isUser && (() => {
                    const citations = formatSources(msg.sources, msg.source_citations);
                    if (!citations || citations.length === 0) return null;
                    return (
                      <div
                        style={{
                          marginTop: "8px",
                          paddingTop: "6px",
                          borderTop: "1px solid #e2e8f0",
                          display: "flex",
                          flexWrap: "wrap",
                          gap: "6px",
                          alignItems: "center",
                        }}
                      >
                        <span style={{ fontSize: "11px", fontWeight: 700, color: "#475569" }}>
                          Verified Sources:
                        </span>
                        {citations.map((c, cIdx) => (
                          <span
                            key={cIdx}
                            style={{
                              fontSize: "11px",
                              fontWeight: 600,
                              background: "#f1f5f9",
                              color: "#334155",
                              border: "1px solid #cbd5e1",
                              padding: "2px 8px",
                              borderRadius: "6px",
                              display: "inline-flex",
                              alignItems: "center",
                              gap: "4px",
                            }}
                          >
                            {c}
                          </span>
                        ))}
                      </div>
                    );
                  })()}
                </div>
              );
            })}
          </div>
        ) : answer ? (
          /* Backward compatible single answer view if no conversation was active yet */
          <div className="answer modern-answer" style={{ marginBottom: "16px" }}>
            <div className="answer-heading">
              <Bot size={18} style={{ color: "#4f46e5" }} />
              <h3>AI Answer</h3>
            </div>
            <div style={{ fontSize: "14px", lineHeight: 1.6 }}>
              <MarkdownRenderer content={answer} isUser={false} />
            </div>
          </div>
        ) : (
          <div
            style={{
              padding: "20px",
              background: "#f8fafc",
              border: "1px dashed #cbd5e1",
              borderRadius: "12px",
              textAlign: "center",
              color: "#64748b",
              marginBottom: "18px",
              fontSize: "13px",
            }}
          >
            <strong>Academic AI Assistant ready:</strong> Ask anything such as:
            <div style={{ display: "flex", flexWrap: "wrap", gap: "8px", justifyContent: "center", marginTop: "10px" }}>
              <span style={{ background: "#e2e8f0", padding: "4px 10px", borderRadius: "12px", fontSize: "12px", color: "#334155" }}>"Help me prepare for my upcoming exam"</span>
              <span style={{ background: "#e2e8f0", padding: "4px 10px", borderRadius: "12px", fontSize: "12px", color: "#334155" }}>"What should I study today?"</span>
              <span style={{ background: "#e2e8f0", padding: "4px 10px", borderRadius: "12px", fontSize: "12px", color: "#334155" }}>"How am I performing?"</span>
              <span style={{ background: "#e2e8f0", padding: "4px 10px", borderRadius: "12px", fontSize: "12px", color: "#334155" }}>"Explain my last quiz mistake"</span>
            </div>
          </div>
        )}

        {/* Input Textarea & Submit */}
        <div className="ask-input-area">
          <textarea
            placeholder={
              activeConversationMessages.length > 0
                ? "Ask a follow-up or any request (e.g. 'What should I study today?', 'Help me prepare for my exam', 'Explain my mistakes')..."
                : "Ask your AI Assistant anything: study plan, weak topics, exam prep, mistakes, or syllabus concepts..."
            }
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            disabled={loading}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                askAI();
              }
            }}
          />

          <button
            className="primary-button ask-button"
            onClick={askAI}
            disabled={loading || !question.trim()}
          >
            {loading ? "Agent Thinking & Executing Tools..." : "Ask Agent →"}
          </button>
        </div>
      </section>
    </div>
  );

  // ============================================================
  // Study Material
  // ============================================================

  const renderStudyMaterial = () => (
    <div className="page-card">
      <div className="page-title">
        <BookOpen size={22} className="title-icon" />
        <div>
          <span className="section-label">LEARNING RESOURCES</span>
          <h2>Study Material</h2>
          <p>Upload and manage your study material PDFs.</p>
        </div>
      </div>

      <div className="upload-box">
        <div className="upload-icon"><FileText size={38} color="#4f46e5" /></div>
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
        <label><Target size={14} style={{ verticalAlign: "-2px", marginRight: "6px", color: "#4f46e5" }} /> Active Subject</label>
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

      <h3 className="subsection-title"><BookOpen size={18} style={{ verticalAlign: "-3px", marginRight: "6px", color: "#4f46e5" }} /> Available Study Materials</h3>

      {!materials.length ? (
        <div className="empty-state">
          <FolderOpen size={32} style={{ color: "#94a3b8", marginBottom: "8px" }} />
          <p>No study materials uploaded yet.</p>
        </div>
      ) : (
        <div className="materials-grid">
          {materials.map((material) => (
            <div className="material-item" key={material.id}>
              <div className="material-icon"><FileText size={22} color="#4f46e5" /></div>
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
        <CheckSquare size={22} className="title-icon" />
        <div>
          <span className="section-label">PRACTICE & LEARN</span>
          <h2>AI Quiz</h2>
          <p>Generate practice questions from your study material.</p>
        </div>
      </div>

      <div className="quiz-generator-box">
        <label><Target size={14} style={{ verticalAlign: "-2px", marginRight: "6px", color: "#4f46e5" }} /> Active Subject</label>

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

        <label><BookOpen size={14} style={{ verticalAlign: "-2px", marginRight: "6px", color: "#4f46e5" }} /> Select Study Material</label>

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

        {/* Phase 6: Configurable Question Count & Difficulty Level */}
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "12px", margin: "14px 0" }}>
          <div>
            <label style={{ fontSize: "12px", fontWeight: 700, color: "#475569", marginBottom: "6px", display: "block" }}>
              Number of Questions
            </label>
            <select
              value={quizQuestionCount}
              onChange={(e) => setQuizQuestionCount(Number(e.target.value))}
              style={{ width: "100%", padding: "9px 12px", borderRadius: "8px", border: "1px solid #cbd5e1", fontSize: "13.5px", background: "white" }}
            >
              <option value={5}>5 Questions (Default)</option>
              <option value={10}>10 Questions</option>
              <option value={15}>15 Questions</option>
              <option value={20}>20 Questions</option>
              <option value={25}>25 Questions</option>
              <option value={30}>30 Questions (Maximum)</option>
            </select>
          </div>

          <div>
            <label style={{ fontSize: "12px", fontWeight: 700, color: "#475569", marginBottom: "6px", display: "block" }}>
              Difficulty Level
            </label>
            <select
              value={quizDifficulty}
              onChange={(e) => setQuizDifficulty(e.target.value)}
              style={{ width: "100%", padding: "9px 12px", borderRadius: "8px", border: "1px solid #cbd5e1", fontSize: "13.5px", background: "white" }}
            >
              <option value="Mixed">Mixed (Balanced)</option>
              <option value="Easy">Easy (Definitions & Terms)</option>
              <option value="Medium">Medium (Working Principles)</option>
              <option value="Hard">Hard (Analysis & Scenarios)</option>
            </select>
          </div>
        </div>

        <button
          className="primary-button"
          onClick={generateQuiz}
          disabled={quizLoading || !selectedMaterial}
        >
          {quizLoading ? "Generating..." : "Generate Quiz →"}
        </button>
      </div>

      {activeSubject && (
        <div className="active-subject-note" style={{ marginTop: "18px", display: "flex", flexWrap: "wrap", alignItems: "center", gap: "8px" }}>
          <span><Target size={14} style={{ verticalAlign: "-2px", marginRight: "5px", color: "#4f46e5" }} /> Quiz subject: <strong>{activeSubject}</strong></span>
          <span style={{ padding: "2px 8px", borderRadius: "6px", background: "#e0e7ff", color: "#3730a3", fontSize: "11px", fontWeight: 700 }}>
            {quizQuestionCount} Questions
          </span>
          <span style={{ padding: "2px 8px", borderRadius: "6px", background: "#f1f5f9", color: "#334155", fontSize: "11px", fontWeight: 700 }}>
            Difficulty: {quizDifficulty}
          </span>
          {isRemedial && (
            <span
              style={{
                padding: "3px 10px",
                borderRadius: "999px",
                background: "#fef3c7",
                border: "1px solid #fde68a",
                color: "#92400e",
                fontWeight: 700,
                fontSize: "12px",
              }}
            >
              Remedial Mode Active (Targeting Past Mistakes)
            </span>
          )}
        </div>
      )}

      {quiz.length > 0 && (
        <div className="quiz-container">
          {quiz.map((q) => (
            <div className="quiz-question" key={q.question_number}>
              {q.capacity_note && (
                <div style={{ padding: "8px 12px", background: "#fef3c7", border: "1px solid #fde68a", borderRadius: "8px", fontSize: "12px", color: "#92400e", marginBottom: "10px" }}>
                  ℹ️ {q.capacity_note}
                </div>
              )}
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "6px", flexWrap: "wrap", gap: "6px" }}>
                <h3 style={{ margin: 0 }}>
                  Question {q.question_number}
                </h3>
                <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
                  {q.topic && (
                    <span style={{ fontSize: "11px", fontWeight: 700, padding: "2px 7px", borderRadius: "6px", background: "#f8fafc", color: "#334155", border: "1px solid #cbd5e1" }}>
                      {q.topic}
                    </span>
                  )}
                  {q.question_type && (
                    <span style={{ fontSize: "11px", fontWeight: 700, padding: "2px 7px", borderRadius: "6px", background: "#f1f5f9", color: "#475569" }}>
                      {q.question_type}
                    </span>
                  )}
                  {q.difficulty && (
                    <span style={{ fontSize: "11px", fontWeight: 700, padding: "2px 7px", borderRadius: "6px", background: "#e0e7ff", color: "#3730a3" }}>
                      {q.difficulty}
                    </span>
                  )}
                </div>
              </div>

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
            <div className="large-empty-icon"><BarChart3 size={48} color="#94a3b8" /></div>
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
            <BarChart3 size={22} className="title-icon" />
            <div>
              <span className="section-label">YOUR ANALYTICS</span>
              <h2>Performance</h2>
              <p>Here's how you performed in your latest quiz.</p>
            </div>
          </div>

          <div className="performance-grid large-performance">
            <div className="performance-stat">
              <span className="performance-icon"><FileText size={20} color="#4f46e5" /></span>
              <h3>{performance.total_questions}</h3>
              <p>Total Questions</p>
            </div>

            <div className="performance-stat success-stat">
              <span className="performance-icon"><CheckCircle2 size={20} color="#16a34a" /></span>
              <h3>{performance.correct_answers}</h3>
              <p>Correct Answers</p>
            </div>

            <div className="performance-stat error-stat">
              <span className="performance-icon"><XCircle size={20} color="#dc2626" /></span>
              <h3>{performance.incorrect_answers}</h3>
              <p>Incorrect Answers</p>
            </div>

            <div className="performance-stat score-stat">
              <span className="performance-icon"><Award size={20} color="#eab308" /></span>
              <h3>{performance.score_percentage}%</h3>
              <p>Score</p>
            </div>
          </div>
        </div>
      )}

      {/* Latest Quiz Detailed Question Breakdown */}
      {lastQuizResponses && lastQuizResponses.length > 0 && (
        <div className="page-card">
          <span className="section-label">LATEST QUIZ BREAKDOWN</span>
          <h2><CheckSquare size={20} style={{ verticalAlign: "-3px", marginRight: "8px", color: "#4f46e5" }} /> Question-by-Question Review</h2>
          <p style={{ color: "#64748b", fontSize: "14px" }}>
            Detailed breakdown of your submitted answers vs. correct answers.
          </p>

          <div style={{ display: "grid", gap: "14px", marginTop: "18px" }}>
            {lastQuizResponses.map((item, idx) => {
              const isCorrect = item.is_correct;
              return (
                <div
                  key={item.id || idx}
                  style={{
                    padding: "16px 18px",
                    borderRadius: "14px",
                    border: isCorrect ? "1px solid #bbf7d0" : "1px solid #fecaca",
                    background: isCorrect ? "#f0fdf4" : "#fef2f2",
                  }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "10px", flexWrap: "wrap" }}>
                    <div style={{ flex: 1 }}>
                      <span
                        style={{
                          fontSize: "11px",
                          fontWeight: 800,
                          padding: "3px 8px",
                          borderRadius: "6px",
                          background: isCorrect ? "#dcfce7" : "#fee2e2",
                          color: isCorrect ? "#15803d" : "#b91c1c",
                          textTransform: "uppercase",
                        }}
                      >
                        Question {idx + 1} • {item.subject || item.topic}
                      </span>
                      <h4 style={{ margin: "8px 0 10px", fontSize: "15px", color: "#1e293b", lineHeight: 1.5 }}>
                        {item.question_text}
                      </h4>
                    </div>

                    <span
                      style={{
                        padding: "5px 12px",
                        borderRadius: "999px",
                        fontSize: "12px",
                        fontWeight: 700,
                        background: isCorrect ? "#22c55e" : "#ef4444",
                        color: "white",
                      }}
                    >
                      {isCorrect ? "Correct" : "Incorrect"}
                    </span>
                  </div>

                  <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: "10px", marginTop: "8px" }}>
                    <div
                      style={{
                        padding: "10px 12px",
                        borderRadius: "8px",
                        background: "white",
                        border: isCorrect ? "1px solid #86efac" : "1px solid #fca5a5",
                        fontSize: "13px",
                      }}
                    >
                      <span style={{ color: "#64748b", display: "block", fontSize: "11px", fontWeight: 600 }}>YOUR ANSWER</span>
                      <strong style={{ color: isCorrect ? "#15803d" : "#b91c1c" }}>
                        {item.selected_answer || "(No answer selected)"}
                      </strong>
                    </div>

                    {!isCorrect && (
                      <div
                        style={{
                          padding: "10px 12px",
                          borderRadius: "8px",
                          background: "white",
                          border: "1px solid #86efac",
                          fontSize: "13px",
                        }}
                      >
                        <span style={{ color: "#64748b", display: "block", fontSize: "11px", fontWeight: 600 }}>CORRECT ANSWER</span>
                        <strong style={{ color: "#15803d" }}>
                          {item.correct_answer}
                        </strong>
                      </div>
                    )}
                  </div>

                  {(() => {
                    const exp = item.explanation || quiz.find((q) => q.question === item.question_text)?.explanation;
                    if (!exp) return null;
                    return (
                      <div
                        style={{
                          marginTop: "10px",
                          padding: "8px 12px",
                          borderRadius: "8px",
                          background: isCorrect ? "#ecfdf5" : "#fffbeb",
                          border: isCorrect ? "1px dashed #86efac" : "1px dashed #fde68a",
                          fontSize: "12.5px",
                          color: "#334155",
                          lineHeight: 1.5,
                        }}
                      >
                        <strong>Explanation:</strong> {exp}
                      </div>
                    );
                  })()}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {performanceHistory.length > 0 && (
  <div className="page-card">
    <span className="section-label">QUIZ HISTORY</span>

    <h2><TrendingUp size={20} style={{ verticalAlign: "-3px", marginRight: "8px", color: "#4f46e5" }} /> Previous Quiz Attempts</h2>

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
              <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
                <strong>{attempt.subject}</strong>
                {attempt.difficulty && (
                  <span style={{ fontSize: "11px", fontWeight: 700, padding: "2px 7px", borderRadius: "6px", background: "#e0e7ff", color: "#3730a3" }}>
                    {attempt.difficulty}
                  </span>
                )}
                {attempt.total_questions && (
                  <span style={{ fontSize: "11px", fontWeight: 700, padding: "2px 7px", borderRadius: "6px", background: "#f1f5f9", color: "#475569" }}>
                    {attempt.total_questions} Questions
                  </span>
                )}
              </div>

              {attempt.material && (
                <div
                  style={{
                    fontSize: "13px",
                    color: "#64748b",
                    marginTop: "5px",
                  }}
                >
                  {attempt.material}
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

          <h2><BookOpen size={20} style={{ verticalAlign: "-3px", marginRight: "8px", color: "#4f46e5" }} /> Subject-wise Performance</h2>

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

          <h2><AlertTriangle size={20} style={{ verticalAlign: "-3px", marginRight: "8px", color: "#f59e0b" }} /> Subject Strength Analysis</h2>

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

          <h2><Target size={20} style={{ verticalAlign: "-3px", marginRight: "8px", color: "#4f46e5" }} /> Targeted Recommendations</h2>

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
                    icon = "attention";

                    recommendation =
                      `Your average score in ${item.subject} is ` +
                      `${item.average.toFixed(
                        1
                      )}%. Focus on revising this subject, ` +
                      `review your study material, and take another quiz.`;
                  } else if (item.average < 75) {
                    title = "Needs Improvement";
                    icon = "warning";

                    recommendation =
                      `Your average score in ${item.subject} is ` +
                      `${item.average.toFixed(
                        1
                      )}%. Practice more questions and ` +
                      `revise the concepts where you made mistakes.`;
                  } else {
                    title = "Doing Well";
                    icon = "good";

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
                            <span style={{ display: "inline-block", width: "10px", height: "10px", borderRadius: "50%", background: icon === "attention" ? "#ef4444" : icon === "warning" ? "#f59e0b" : "#10b981", marginRight: "8px" }}></span>{item.subject}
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

    <h2><TrendingUp size={20} style={{ verticalAlign: "-3px", marginRight: "8px", color: "#4f46e5" }} /> Performance Progress</h2>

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
          <h2><AlertTriangle size={20} style={{ verticalAlign: "-3px", marginRight: "8px", color: "#ef4444" }} /> Weak Topics</h2>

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
          <span className="section-label">AI PERSONALIZED ADVISOR</span>
          <h2><Lightbulb size={20} style={{ verticalAlign: "-3px", marginRight: "8px", color: "#f59e0b" }} /> Study Recommendations</h2>

          <div className="recommendations-grid">
            {recommendations.map((item, index) => {
              const priorityColors = {
                High: { bg: "#fee2e2", border: "#fca5a5", text: "#b91c1c" },
                Medium: { bg: "#fef3c7", border: "#fde68a", text: "#92400e" },
                Low: { bg: "#ecfdf5", border: "#a7f3d0", text: "#047857" },
              };
              const colors = priorityColors[item.priority] || priorityColors.Medium;

              return (
                <div
                  className="recommendation-card"
                  key={index}
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    justifyContent: "space-between",
                    padding: "20px",
                    borderRadius: "14px",
                    border: `1px solid ${colors.border}`,
                    background: "#ffffff",
                    boxShadow: "0 2px 8px rgba(0,0,0,0.04)",
                  }}
                >
                  <div>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "10px" }}>
                      <span
                        style={{
                          fontSize: "11px",
                          fontWeight: 800,
                          padding: "3px 9px",
                          borderRadius: "999px",
                          background: colors.bg,
                          color: colors.text,
                          textTransform: "uppercase",
                        }}
                      >
                        ● {item.priority || "Medium"} Priority
                      </span>
                      {item.estimated_study_time && (
                        <span style={{ fontSize: "12px", color: "#64748b", fontWeight: 600 }}>
                          ⏱️ {item.estimated_study_time}
                        </span>
                      )}
                    </div>

                    <h3 style={{ margin: "0 0 6px", fontSize: "16px", color: "#0f172a" }}>
                      {item.title || item.topic}
                    </h3>

                    <div style={{ fontSize: "12px", fontWeight: 700, color: "#6366f1", marginBottom: "8px" }}>
                      {item.subject} {item.topic && item.topic !== item.subject ? `• ${item.topic}` : ""}
                    </div>

                    <p style={{ fontSize: "13px", lineHeight: "1.5", color: "#334155", margin: "0 0 10px" }}>
                      {item.explanation || item.recommendation}
                    </p>

                    {item.reason && (
                      <div
                        style={{
                          fontSize: "12px",
                          color: "#475569",
                          background: "#f8fafc",
                          padding: "8px 10px",
                          borderRadius: "8px",
                          border: "1px solid #e2e8f0",
                          marginBottom: "12px",
                        }}
                      >
                        <strong>Why:</strong> {item.reason}
                      </div>
                    )}
                  </div>

                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: "10px", borderTop: "1px solid #f1f5f9", paddingTop: "12px" }}>
                    <span style={{ fontSize: "12px", color: "#64748b" }}>
                      Score: <strong>{item.score_percentage !== undefined ? `${item.score_percentage}%` : "N/A"}</strong>
                    </span>

                    {item.suggested_action && (
                      <button
                        type="button"
                        onClick={() => {
                          if (item.action_type === "remedial_quiz" || item.action_type === "practice_quiz") {
                            setActiveSection("mistakes");
                          } else if (item.action_type === "read_material") {
                            setActiveSection("materials");
                          } else if (item.action_type === "exam_prep") {
                            setActiveSection("timetable");
                          } else {
                            setActiveSection("quiz");
                          }
                        }}
                        style={{
                          padding: "6px 12px",
                          borderRadius: "8px",
                          background: "#4f46e5",
                          color: "white",
                          border: "none",
                          fontSize: "12px",
                          fontWeight: 700,
                          cursor: "pointer",
                        }}
                      >
                        {item.action_label || item.suggested_action} →
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {weakConcepts.length > 0 && (
        <div className="page-card">
          <span className="section-label">FOCUS AREAS</span>
          <h2><Target size={20} style={{ verticalAlign: "-3px", marginRight: "8px", color: "#4f46e5" }} /> Concepts for Revision</h2>

          <div className="weak-concepts-grid">
            {weakConcepts.map((item, index) => (
              <div className="weak-concept-card" key={index}>
                <span className="question-number">
                  Question {index + 1}
                </span>
                <p>
                  {item.question || "Question information unavailable."}
                </p>
                <strong>{item.status}</strong>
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
        <History size={22} className="title-icon" />
        <div>
          <span className="section-label">YOUR ACTIVITY</span>
          <h2>Question History</h2>
          <p>Your previous questions and AI answers are stored here.</p>
        </div>
      </div>

      {!chatHistory.length ? (
        <div className="empty-state large-empty">
          <MessageSquare size={36} color="#94a3b8" style={{ marginBottom: "8px" }} />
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
                  <Bot size={18} style={{ color: "#4f46e5" }} />
                  <h3>AI Answer</h3>
                </div>
                <p>{chat.answer}</p>
              </div>

              {chat.subject && (
                <small><Target size={12} style={{ verticalAlign: "-1px", marginRight: "3px" }} /> Subject: {chat.subject}</small>
              )}
              {chat.material && <small><FileText size={12} style={{ verticalAlign: "-1px", marginRight: "3px" }} /> {chat.material}</small>}
            </div>
          ))}
        </div>
      )}
    </div>
  );

  // ============================================================
  // My Mistakes
  // ============================================================

  const renderMistakes = () => {
    const studentSubjects = (student?.subjects || []).filter(Boolean);

    return (
      <div className="page-card">
        <div className="page-title">
          <AlertTriangle size={22} className="title-icon" />
          <div>
            <span className="section-label">ERROR LOG & REMEDIATION</span>
            <h2>My Mistakes</h2>
            <p>
              Review questions answered incorrectly in quizzes, discover repeat patterns, and target your revision.
            </p>
          </div>
        </div>

        {/* Filter Toolbar */}
        <div
          style={{
            padding: "16px 20px",
            background: "#f8fafc",
            borderRadius: "14px",
            border: "1px solid #e2e8f0",
            marginBottom: "20px",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            flexWrap: "wrap",
            gap: "14px",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: "12px", flexWrap: "wrap" }}>
            <div>
              <label style={{ fontSize: "12px", fontWeight: 700, color: "#64748b", display: "block", marginBottom: "4px" }}>
                SUBJECT FILTER
              </label>
              <select
                value={mistakeSubjectFilter}
                onChange={(e) => {
                  const val = e.target.value;
                  setMistakeSubjectFilter(val);
                  fetchMistakes(student.id, val, mistakeTopicFilter);
                }}
                style={{
                  padding: "8px 12px",
                  borderRadius: "8px",
                  border: "1px solid #cbd5e1",
                  fontSize: "13px",
                  fontWeight: 600,
                }}
              >
                <option value="">All Subjects</option>
                {studentSubjects.map((s, idx) => (
                  <option key={`${s}-${idx}`} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label style={{ fontSize: "12px", fontWeight: 700, color: "#64748b", display: "block", marginBottom: "4px" }}>
                SEARCH TOPIC
              </label>
              <input
                type="text"
                placeholder="Filter by topic keyword..."
                value={mistakeTopicFilter}
                onChange={(e) => {
                  const val = e.target.value;
                  setMistakeTopicFilter(val);
                  fetchMistakes(student.id, mistakeSubjectFilter, val);
                }}
                style={{
                  padding: "8px 12px",
                  borderRadius: "8px",
                  border: "1px solid #cbd5e1",
                  fontSize: "13px",
                }}
              />
            </div>

            {(mistakeSubjectFilter || mistakeTopicFilter) && (
              <button
                type="button"
                onClick={() => {
                  setMistakeSubjectFilter("");
                  setMistakeTopicFilter("");
                  fetchMistakes(student.id, "", "");
                }}
                style={{
                  marginTop: "18px",
                  padding: "7px 12px",
                  borderRadius: "8px",
                  border: "1px solid #cbd5e1",
                  background: "white",
                  fontSize: "12px",
                  cursor: "pointer",
                  color: "#64748b",
                  fontWeight: 600,
                }}
              >
                Reset Filters
              </button>
            )}
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: "10px", flexWrap: "wrap" }}>
            <button
              type="button"
              className="primary-button"
              onClick={() => generateRemedialQuiz(mistakeSubjectFilter)}
              disabled={remedialLoading || mistakes.length === 0}
              style={{
                background: "linear-gradient(135deg, #ef4444, #dc2626)",
                boxShadow: "0 4px 12px rgba(220, 38, 38, 0.25)",
                padding: "9px 18px",
                fontSize: "13px",
                fontWeight: 700,
                borderRadius: "10px",
                display: "inline-flex",
                alignItems: "center",
                gap: "8px",
                cursor: mistakes.length === 0 ? "not-allowed" : "pointer",
                opacity: mistakes.length === 0 ? 0.6 : 1,
              }}
              title={mistakes.length === 0 ? "No mistakes available to practice" : "Generate 5 new targeted questions based on past mistakes"}
            >
              <Flame size={16} color="#ef4444" />
              {remedialLoading ? "Generating Remedial Quiz..." : "Practice Remedial Quiz"}
            </button>

            <span
              style={{
                fontSize: "13px",
                fontWeight: 700,
                padding: "6px 14px",
                borderRadius: "999px",
                background: mistakes.length > 0 ? "#fee2e2" : "#ecfdf5",
                color: mistakes.length > 0 ? "#b91c1c" : "#047857",
              }}
            >
              {mistakes.length} Mistake{mistakes.length !== 1 ? "s" : ""} Recorded
            </span>
          </div>
        </div>

        {/* Frequent Mistake Topics */}
        {mistakeFrequentTopics && mistakeFrequentTopics.length > 0 && (
          <div style={{ marginBottom: "22px" }}>
            <span style={{ fontSize: "12px", fontWeight: 800, color: "#64748b", textTransform: "uppercase", display: "block", marginBottom: "8px" }}>
              High-Frequency Mistake Topics
            </span>
            <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
              {mistakeFrequentTopics.map((item, idx) => (
                <span
                  key={idx}
                  style={{
                    padding: "6px 12px",
                    borderRadius: "999px",
                    background: "#fef2f2",
                    border: "1px solid #fecaca",
                    color: "#b91c1c",
                    fontSize: "12px",
                    fontWeight: 700,
                  }}
                >
                  {item.topic} × {item.count}
                </span>
              ))}
            </div>
          </div>
        )}

        {/* Mistakes List */}
        {mistakesLoading ? (
          <div style={{ textAlign: "center", padding: "30px", color: "#64748b" }}>
            Loading mistakes...
          </div>
        ) : mistakes.length === 0 ? (
          <div className="empty-state large-empty" style={{ border: "1px dashed #cbd5e1", borderRadius: "14px", padding: "40px" }}>
            <div style={{ marginBottom: "10px", color: "#10b981" }}><Award size={48} /></div>
            <h3>No mistakes found!</h3>
            <p style={{ maxWidth: "420px", margin: "6px auto 16px" }}>
              {mistakeSubjectFilter || mistakeTopicFilter
                ? "No mistakes match the selected filters. Try resetting the filters."
                : "Great job! As you take quizzes and answer questions, any missed questions will appear here for structured revision."}
            </p>
            <button className="primary-button" onClick={() => setActiveSection("quiz")}>
              Take a Quiz →
            </button>
          </div>
        ) : (
          <div style={{ display: "grid", gap: "16px" }}>
            {mistakes.map((m, idx) => (
              <div
                key={m.id || idx}
                style={{
                  padding: "18px 20px",
                  borderRadius: "14px",
                  border: "1px solid #fecaca",
                  background: "#fffaf0",
                  boxShadow: "0 2px 6px rgba(0,0,0,0.02)",
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "12px", flexWrap: "wrap" }}>
                  <div>
                    <div style={{ display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" }}>
                      <span
                        style={{
                          fontSize: "11px",
                          fontWeight: 800,
                          padding: "3px 8px",
                          borderRadius: "6px",
                          background: "#fee2e2",
                          color: "#b91c1c",
                        }}
                      >
                        {m.subject || "GENERAL"}
                      </span>
                      {m.topic && m.topic !== m.subject && (
                        <span
                          style={{
                            fontSize: "11px",
                            fontWeight: 700,
                            padding: "3px 8px",
                            borderRadius: "6px",
                            background: "#e0e7ff",
                            color: "#3730a3",
                          }}
                        >
                          Topic: {m.topic}
                        </span>
                      )}
                      <span style={{ fontSize: "11px", color: "#94a3b8" }}>
                        Quiz Attempt #{m.quiz_attempt_id} • {new Date(m.created_at).toLocaleDateString()}
                      </span>
                    </div>

                    <h3 style={{ margin: "10px 0 12px", fontSize: "15px", color: "#1e293b", lineHeight: 1.5 }}>
                      {m.question_text}
                    </h3>
                  </div>

                  <span
                    style={{
                      padding: "4px 10px",
                      borderRadius: "999px",
                      fontSize: "11px",
                      fontWeight: 700,
                      background: "#ef4444",
                      color: "white",
                    }}
                  >
                    Incorrect
                  </span>
                </div>

                <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))", gap: "12px", marginTop: "8px" }}>
                  <div
                    style={{
                      padding: "12px 14px",
                      borderRadius: "10px",
                      background: "#fef2f2",
                      border: "1px solid #fca5a5",
                    }}
                  >
                    <span style={{ color: "#991b1b", display: "block", fontSize: "11px", fontWeight: 700 }}>
                      YOUR SELECTED ANSWER
                    </span>
                    <strong style={{ color: "#b91c1c", fontSize: "14px", display: "block", marginTop: "4px" }}>
                      {m.selected_answer || "(None)"}
                    </strong>
                  </div>

                  <div
                    style={{
                      padding: "12px 14px",
                      borderRadius: "10px",
                      background: "#f0fdf4",
                      border: "1px solid #86efac",
                    }}
                  >
                    <span style={{ color: "#166534", display: "block", fontSize: "11px", fontWeight: 700 }}>
                      CORRECT ANSWER
                    </span>
                    <strong style={{ color: "#15803d", fontSize: "14px", display: "block", marginTop: "4px" }}>
                      {m.correct_answer}
                    </strong>
                  </div>
                </div>

                <div
                  style={{
                    marginTop: "12px",
                    padding: "8px 12px",
                    borderRadius: "8px",
                    background: "#f8fafc",
                    fontSize: "12px",
                    color: "#475569",
                    display: "flex",
                    alignItems: "center",
                    gap: "6px",
                  }}
                >
                  <Lightbulb size={18} style={{ color: "#f59e0b" }} />
                  <span>
                    <strong>Recommended Review:</strong> Revisit notes on <em>{m.topic || m.subject}</em> and test this concept again in the Quiz tab.
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    );
  };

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
              <h1><GraduationCap size={28} style={{ verticalAlign: "-5px", marginRight: "10px", color: "#4f46e5" }} /> Student Academic Assistant</h1>
              <p>Personalized AI-powered learning assistant</p>
            </div>
          </div>
        </header>
        <main>{renderStudentProfile(true)}</main>
      </div>
    );
  }

  return (
    <div className="app-layout">
      {activeSubjectStyles}

      {/* Mobile Top Header */}
      <header className="mobile-header">
        <button
          type="button"
          className="mobile-menu-toggle"
          onClick={() => setMobileSidebarOpen(!mobileSidebarOpen)}
          aria-label="Toggle Navigation Menu"
        >
          {mobileSidebarOpen ? <X size={22} /> : <Menu size={22} />}
        </button>

        <div className="mobile-brand">
          <GraduationCap size={22} color="#4f46e5" />
          <span>Student Assistant</span>
        </div>

        <div className="mobile-user-badge">
          {student.name ? student.name.split(" ")[0] : "Student"}
        </div>
      </header>

      {/* Mobile Backdrop */}
      {mobileSidebarOpen && (
        <div
          className="sidebar-backdrop"
          onClick={() => setMobileSidebarOpen(false)}
        />
      )}

      {/* Sidebar Navigation */}
      <aside className={`app-sidebar ${mobileSidebarOpen ? "open" : ""}`}>
        <div className="sidebar-brand">
          <div className="brand-logo-badge">
            <GraduationCap size={24} color="#ffffff" />
          </div>
          <div className="brand-text">
            <h2>Student AI</h2>
            <span>Smart Learning OS</span>
          </div>
        </div>

        <div className="sidebar-student-card">
          <div className="student-avatar">
            {student.name ? student.name.charAt(0).toUpperCase() : "S"}
          </div>
          <div className="student-info">
            <strong>{student.name}</strong>
            <span>{student.email}</span>
          </div>
        </div>

        <nav className="sidebar-menu">
          <div className="sidebar-nav-group-title">WORKSPACE</div>

          <button
            type="button"
            className={`sidebar-nav-item ${activeSection === "dashboard" ? "active" : ""}`}
            onClick={() => {
              setActiveSection("dashboard");
              setMobileSidebarOpen(false);
            }}
          >
            <LayoutDashboard size={18} />
            <span>Dashboard</span>
          </button>

          <button
            type="button"
            className={`sidebar-nav-item ${activeSection === "study" ? "active" : ""}`}
            onClick={() => {
              setActiveSection("study");
              setMobileSidebarOpen(false);
            }}
          >
            <BookOpen size={18} />
            <span>Study Materials</span>
          </button>

          <button
            type="button"
            className={`sidebar-nav-item ${activeSection === "pyq" ? "active" : ""}`}
            onClick={() => {
              setActiveSection("pyq");
              setMobileSidebarOpen(false);
            }}
          >
            <FileSearch size={18} />
            <span>PYQ Analysis</span>
          </button>

          <div className="sidebar-nav-group-title">AI TUTORING & PRACTICE</div>

          <button
            type="button"
            className={`sidebar-nav-item ${activeSection === "ask-ai" ? "active" : ""}`}
            onClick={() => {
              setActiveSection("ask-ai");
              setMobileSidebarOpen(false);
            }}
          >
            <Bot size={18} />
            <span>Ask AI</span>
          </button>

          <button
            type="button"
            className={`sidebar-nav-item ${activeSection === "quiz" ? "active" : ""}`}
            onClick={() => {
              setActiveSection("quiz");
              setMobileSidebarOpen(false);
            }}
          >
            <CheckSquare size={18} />
            <span>Quizzes</span>
          </button>

          <button
            type="button"
            className={`sidebar-nav-item ${activeSection === "mistakes" ? "active" : ""}`}
            onClick={() => {
              setActiveSection("mistakes");
              setMobileSidebarOpen(false);
            }}
          >
            <AlertTriangle size={18} />
            <span>My Mistakes</span>
          </button>

          <div className="sidebar-nav-group-title">PLANNING & ANALYTICS</div>

          <button
            type="button"
            className={`sidebar-nav-item ${activeSection === "planner" ? "active" : ""}`}
            onClick={() => {
              setActiveSection("planner");
              setMobileSidebarOpen(false);
            }}
          >
            <Target size={18} />
            <span>Daily Study Planner</span>
          </button>

          <button
            type="button"
            className={`sidebar-nav-item ${activeSection === "timetable" ? "active" : ""}`}
            onClick={() => {
              setActiveSection("timetable");
              setMobileSidebarOpen(false);
            }}
          >
            <CalendarDays size={18} />
            <span>Exam Timetable</span>
          </button>

          <button
            type="button"
            className={`sidebar-nav-item ${activeSection === "performance" ? "active" : ""}`}
            onClick={() => {
              setActiveSection("performance");
              setMobileSidebarOpen(false);
            }}
          >
            <BarChart3 size={18} />
            <span>Performance</span>
          </button>

          <button
            type="button"
            className={`sidebar-nav-item ${activeSection === "history" ? "active" : ""}`}
            onClick={() => {
              setActiveSection("history");
              setMobileSidebarOpen(false);
            }}
          >
            <History size={18} />
            <span>Question History</span>
          </button>

          <div className="sidebar-nav-group-title">ACCOUNT</div>

          <button
            type="button"
            className={`sidebar-nav-item ${activeSection === "profile" ? "active" : ""}`}
            onClick={() => {
              loadProfileIntoForm(student);
              setActiveSection("profile");
              setMobileSidebarOpen(false);
            }}
          >
            <User size={18} />
            <span>Profile</span>
          </button>

          <button
            type="button"
            className="sidebar-nav-item logout-item"
            onClick={() => {
              setMobileSidebarOpen(false);
              handleLogout();
            }}
          >
            <LogOut size={18} />
            <span>Logout</span>
          </button>
        </nav>

        <div className="sidebar-footer">
          <small>Agentic Student Assistant &bull; v2.0</small>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="app-main-wrapper">
        <header className="desktop-top-bar">
          <div className="current-section-heading">
            <span className="breadcrumb">Platform / Workspace</span>
            <h3>
              {activeSection === "dashboard" && "Dashboard Overview"}
              {activeSection === "study" && "Study Materials"}
              {activeSection === "ask-ai" && "Ask AI Tutor"}
              {activeSection === "pyq" && "Previous Year Questions (PYQ)"}
              {activeSection === "quiz" && "Interactive Quizzes"}
              {activeSection === "performance" && "Performance Analytics"}
              {activeSection === "mistakes" && "Question-Level Mistake Tracking"}
              {activeSection === "timetable" && "Exam Timetable & Countdown"}
              {activeSection === "planner" && "Adaptive Daily Study Planner"}
              {activeSection === "history" && "Question & Answer History"}
              {activeSection === "profile" && "Student Academic Profile"}
            </h3>
          </div>

          <div className="desktop-user-profile-widget">
            <div className="badge-active-sub">
              <span>Subject:</span>
              <strong>{activeSubject || "None Selected"}</strong>
            </div>
            <div className="top-user-pill" onClick={() => { loadProfileIntoForm(student); setActiveSection("profile"); }}>
              <div className="pill-avatar">{student.name ? student.name.charAt(0).toUpperCase() : "S"}</div>
              <span className="pill-name">{student.name}</span>
            </div>
          </div>
        </header>

        <main className="content-container">
          {activeSection === "dashboard" && renderDashboard()}
          {activeSection === "study" && renderStudyMaterial()}
          {activeSection === "ask-ai" && renderAskAI()}
          {activeSection === "pyq" && renderPYQ()}
          {activeSection === "quiz" && renderQuiz()}
          {activeSection === "performance" && renderPerformance()}
          {activeSection === "mistakes" && renderMistakes()}
          {activeSection === "timetable" && renderExamTimetable()}
          {activeSection === "planner" && renderStudyPlanner()}
          {activeSection === "history" && renderHistory()}
          {activeSection === "profile" && renderStudentProfile(false)}
        </main>

        <footer className="app-footer">
          <p>Student Academic Assistant</p>
          <span>Learn smarter. Practice better. Improve continuously.</span>
        </footer>
      </div>
    </div>
  );
}

export default App;
