
from pathlib import Path
import shutil

ROOT = Path.cwd()
MAIN = ROOT / "backend" / "main.py"
MODELS = ROOT / "backend" / "models.py"
APP = ROOT / "frontend" / "src" / "App.jsx"

def backup(path):
    target = path.with_suffix(path.suffix + ".backup_before_performance")
    if not target.exists():
        shutil.copy2(path, target)

def need(path):
    if not path.exists():
        raise FileNotFoundError(f"Missing file: {path}")

# ---------------- MODELS ----------------
need(MODELS)
backup(MODELS)
models = MODELS.read_text(encoding="utf-8")

if "class QuizAttempt(Base):" not in models:
    if "from sqlalchemy import Column, Integer, String, Text" in models:
        models = models.replace(
            "from sqlalchemy import Column, Integer, String, Text",
            "from sqlalchemy import Column, Integer, String, Text, Float, DateTime",
            1
        )

    study_start = models.find("class StudyMaterial(Base):")
    if study_start >= 0 and "student_id = Column(Integer, nullable=True, index=True)" not in models[study_start:]:
        marker = "    id = Column(\n        Integer,\n        primary_key=True,\n        index=True\n    )\n"
        p = models.find(marker, study_start)
        if p >= 0:
            p += len(marker)
            models = models[:p] + "    student_id = Column(Integer, nullable=True, index=True)\n\n" + models[p:]

    models += 'import json\nfrom sqlalchemy import Column, Integer, String, Text, Float, DateTime\nfrom backend.database import Base\n\nclass Student(Base):\n    __tablename__ = "students"\n    id = Column(Integer, primary_key=True, index=True)\n    name = Column(String(100), nullable=False)\n    email = Column(String(150), unique=True, nullable=False, index=True)\n    password_hash = Column(String(255), nullable=True)\n    course = Column(String(100), nullable=False)\n    branch = Column(String(150), nullable=True)\n    year = Column(Integer, nullable=True)\n    semester = Column(Integer, nullable=False)\n    subjects = Column(Text, nullable=True)\n    academic_goal = Column(Text, nullable=True)\n\n    def get_subjects(self):\n        if not self.subjects:\n            return []\n        try:\n            return json.loads(self.subjects)\n        except (json.JSONDecodeError, TypeError):\n            return []\n\nclass StudyMaterial(Base):\n    __tablename__ = "study_materials"\n    id = Column(Integer, primary_key=True, index=True)\n    student_id = Column(Integer, nullable=True, index=True)\n    filename = Column(String(255), nullable=False)\n    subject = Column(String(150), nullable=False)\n    path = Column(String(500), nullable=False)\n    pages = Column(Integer, nullable=False)\n\nclass QuestionHistory(Base):\n    __tablename__ = "question_history"\n    id = Column(Integer, primary_key=True, index=True)\n    student_id = Column(Integer, nullable=True, index=True)\n    question = Column(Text, nullable=False)\n    answer = Column(Text, nullable=False)\n    material = Column(String(255), nullable=True)\n    created_at = Column(String, nullable=False)\n\nclass QuizAttempt(Base):\n    __tablename__ = "quiz_attempts"\n    id = Column(Integer, primary_key=True, index=True)\n    student_id = Column(Integer, nullable=False, index=True)\n    subject = Column(String(150), nullable=False, index=True)\n    material = Column(String(255), nullable=True)\n    total_questions = Column(Integer, nullable=False)\n    correct_answers = Column(Integer, nullable=False)\n    incorrect_answers = Column(Integer, nullable=False)\n    score_percentage = Column(Float, nullable=False)\n    attempted_at = Column(DateTime, nullable=False)\n'

MODELS.write_text(models, encoding="utf-8")

# ---------------- MAIN ----------------
need(MAIN)
backup(MAIN)
main = MAIN.read_text(encoding="utf-8")

if "QuizAttempt" not in main:
    simple = "from backend.models import Student, StudyMaterial, QuestionHistory"
    multi = """from backend.models import (
    Student,
    StudyMaterial,
    QuestionHistory
)"""
    if simple in main:
        main = main.replace(
            simple,
            "from backend.models import Student, StudyMaterial, QuestionHistory, QuizAttempt",
            1
        )
    elif multi in main:
        main = main.replace(
            multi,
            """from backend.models import (
    Student,
    StudyMaterial,
    QuestionHistory,
    QuizAttempt
)""",
            1
        )
    else:
        raise RuntimeError("Could not find backend.models import block.")

if "CREATE TABLE IF NOT EXISTS quiz_attempts" not in main:
    anchor = "update_database_schema()"
    p = main.find(anchor)
    if p < 0:
        raise RuntimeError("Could not find update_database_schema().")
    p += len(anchor)

    table_block = (
        "\n\n"
        "# ============================================================\n"
        "# Quiz Attempts Table\n"
        "# ============================================================\n\n"
        "def ensure_quiz_attempts_table():\n"
        "    statement = \"\"\"\n"
        "    CREATE TABLE IF NOT EXISTS quiz_attempts (\n"
        "        id SERIAL PRIMARY KEY,\n"
        "        student_id INTEGER NOT NULL,\n"
        "        subject VARCHAR(150) NOT NULL,\n"
        "        material VARCHAR(255),\n"
        "        total_questions INTEGER NOT NULL,\n"
        "        correct_answers INTEGER NOT NULL,\n"
        "        incorrect_answers INTEGER NOT NULL,\n"
        "        score_percentage DOUBLE PRECISION NOT NULL,\n"
        "        attempted_at TIMESTAMP NOT NULL\n"
        "    )\n"
        "    \"\"\"\n"
        "    try:\n"
        "        with engine.begin() as connection:\n"
        "            connection.execute(text(statement))\n"
        "    except Exception as e:\n"
        "        print(\"Quiz attempts table warning:\", e)\n\n"
        "ensure_quiz_attempts_table()\n"
    )
    main = main[:p] + table_block + main[p:]

start = main.find('@app.post("/analyze-performance")')
if start < 0:
    raise RuntimeError("Could not find /analyze-performance.")
next_endpoint = main.find("@app.", start + 10)
if next_endpoint < 0:
    next_endpoint = len(main)

main = main[:start] + '@app.post("/analyze-performance")\ndef analyze_performance(\n    results: list[QuizResult],\n    student_id: int,\n    material: str | None = None,\n    db: Session = Depends(get_db)\n):\n    get_student_or_404(student_id, db)\n\n    if not results:\n        raise HTTPException(status_code=400, detail="No quiz results were provided.")\n\n    result_data = [\n        {\n            "topic": result.topic,\n            "question": result.question,\n            "correct": result.correct\n        }\n        for result in results\n    ]\n\n    performance = calculate_performance(result_data)\n    weak_topics = detect_weak_topics(performance["topic_performance"])\n    recommendations = generate_recommendations(weak_topics)\n    weak_concepts = detect_weak_concepts(result_data)\n\n    subject = (result_data[0]["topic"] or "Unknown").strip()\n\n    attempt = QuizAttempt(\n        student_id=student_id,\n        subject=subject,\n        material=material,\n        total_questions=performance["total_questions"],\n        correct_answers=performance["correct_answers"],\n        incorrect_answers=performance["incorrect_answers"],\n        score_percentage=performance["score_percentage"],\n        attempted_at=datetime.now()\n    )\n\n    db.add(attempt)\n    db.commit()\n    db.refresh(attempt)\n\n    return {\n        "status": "success",\n        "student_id": student_id,\n        "attempt_id": attempt.id,\n        "performance": performance,\n        "weak_topics": weak_topics,\n        "recommendations": recommendations,\n        "weak_concepts": weak_concepts\n    }\n\n\n@app.get("/performance-history")\ndef get_performance_history(\n    student_id: int,\n    db: Session = Depends(get_db)\n):\n    get_student_or_404(student_id, db)\n\n    attempts = (\n        db.query(QuizAttempt)\n        .filter(QuizAttempt.student_id == student_id)\n        .order_by(QuizAttempt.attempted_at.desc())\n        .all()\n    )\n\n    return {\n        "status": "success",\n        "student_id": student_id,\n        "attempts": [\n            {\n                "id": item.id,\n                "subject": item.subject,\n                "material": item.material,\n                "total_questions": item.total_questions,\n                "correct_answers": item.correct_answers,\n                "incorrect_answers": item.incorrect_answers,\n                "score_percentage": item.score_percentage,\n                "attempted_at": item.attempted_at.isoformat()\n            }\n            for item in attempts\n        ]\n    }\n\n\n' + main[next_endpoint:]
MAIN.write_text(main, encoding="utf-8")

# ---------------- APP ----------------
need(APP)
backup(APP)
app = APP.read_text(encoding="utf-8")

state = "  const [recommendations, setRecommendations] = useState([]);"
if "const [performanceHistory, setPerformanceHistory]" not in app:
    if state not in app:
        raise RuntimeError("Could not find recommendations state.")
    app = app.replace(
        state,
        state + "\n  const [performanceHistory, setPerformanceHistory] = useState([]);",
        1
    )

clear_pos = app.find("const clearStudentData")
clear_end = app.find("const loadStudentData", clear_pos)
if clear_pos < 0 or clear_end < 0:
    raise RuntimeError("Could not find student data functions.")

if "setPerformanceHistory([]);" not in app[clear_pos:clear_end]:
    reset = "    setRecommendations([]);"
    p = app.find(reset, clear_pos)
    if p < 0:
        raise RuntimeError("Could not find recommendation reset.")
    app = app[:p] + app[p:].replace(
        reset,
        reset + "\n    setPerformanceHistory([]);",
        1
    )

old_load = """      const [materialsResponse, historyResponse] = await Promise.all([
        fetch(`${API}/study-materials?student_id=${studentId}`),
        fetch(`${API}/question-history?student_id=${studentId}`),
      ]);

      const materialsData = await materialsResponse.json();
      const historyData = await historyResponse.json();"""

new_load = """      const [
        materialsResponse,
        historyResponse,
        performanceResponse,
      ] = await Promise.all([
        fetch(`${API}/study-materials?student_id=${studentId}`),
        fetch(`${API}/question-history?student_id=${studentId}`),
        fetch(`${API}/performance-history?student_id=${studentId}`),
      ]);

      const materialsData = await materialsResponse.json();
      const historyData = await historyResponse.json();
      const performanceData = await performanceResponse.json();"""

if old_load not in app:
    raise RuntimeError("Could not find loadStudentData request block.")
app = app.replace(old_load, new_load, 1)

old_history = """      if (
        historyResponse.ok &&
        historyData.status === "success"
      ) {
        const history = [...(historyData.history || [])].reverse();
        setChatHistory(history);
      }"""

new_history = old_history + """

      if (
        performanceResponse.ok &&
        performanceData.status === "success"
      ) {
        setPerformanceHistory(performanceData.attempts || []);
      }"""

if old_history not in app:
    raise RuntimeError("Could not find history loading block.")
app = app.replace(old_history, new_history, 1)

old_fetch = """`${API}/analyze-performance?student_id=${student.id}`,
        {
          method: "POST","""

new_fetch = """`${API}/analyze-performance?student_id=${student.id}&material=${encodeURIComponent(
          selectedMaterial
        )}`,
        {
          method: "POST","""

if old_fetch not in app:
    raise RuntimeError("Could not find performance fetch.")
app = app.replace(old_fetch, new_fetch, 1)

old_success = """        setWeakConcepts(data.weak_concepts || []);
        setActiveSection("performance");"""

new_success = """        setWeakConcepts(data.weak_concepts || []);

        try {
          const historyResponse = await fetch(
            `${API}/performance-history?student_id=${student.id}`
          );

          const historyData = await historyResponse.json();

          if (
            historyResponse.ok &&
            historyData.status === "success"
          ) {
            setPerformanceHistory(historyData.attempts || []);
          }
        } catch (historyError) {
          console.error(
            "Could not refresh performance history:",
            historyError
          );
        }

        setActiveSection("performance");"""

if old_success not in app:
    raise RuntimeError("Could not find quiz success block.")
app = app.replace(old_success, new_success, 1)

marker = """        {weakTopics.length > 0 && (
          <div className="page-card">"""

if "Previous Quiz Attempts" not in app:
    if marker not in app:
        raise RuntimeError("Could not find Performance section.")
    app = app.replace(marker, '        {performanceHistory.length > 0 && (\n          <div className="page-card">\n            <span className="section-label">QUIZ HISTORY</span>\n            <h2>📈 Previous Quiz Attempts</h2>\n            <div style={{ display: "grid", gap: "12px", marginTop: "18px" }}>\n              {performanceHistory.map((attempt) => (\n                <div key={attempt.id} style={{\n                  display: "flex",\n                  justifyContent: "space-between",\n                  alignItems: "center",\n                  gap: "16px",\n                  flexWrap: "wrap",\n                  padding: "16px 18px",\n                  border: "1px solid #e2e8f0",\n                  borderRadius: "14px",\n                  background: "#f8fafc"\n                }}>\n                  <div>\n                    <strong style={{ color: "#172554" }}>{attempt.subject}</strong>\n                    {attempt.material && (\n                      <div style={{ color: "#64748b", fontSize: "13px", marginTop: "4px" }}>\n                        📄 {attempt.material}\n                      </div>\n                    )}\n                    <div style={{ color: "#94a3b8", fontSize: "12px", marginTop: "4px" }}>\n                      {new Date(attempt.attempted_at).toLocaleString()}\n                    </div>\n                  </div>\n                  <div style={{ textAlign: "right" }}>\n                    <strong style={{\n                      fontSize: "22px",\n                      color:\n                        attempt.score_percentage >= 75 ? "#15803d" :\n                        attempt.score_percentage >= 50 ? "#b45309" : "#dc2626"\n                    }}>\n                      {attempt.score_percentage}%\n                    </strong>\n                    <div style={{ color: "#64748b", fontSize: "13px" }}>\n                      {attempt.correct_answers}/{attempt.total_questions} correct\n                    </div>\n                  </div>\n                </div>\n              ))}\n            </div>\n          </div>\n        )}\n\n' + marker, 1)

APP.write_text(app, encoding="utf-8")

print("Performance update applied successfully.")
print("Updated backend/models.py, backend/main.py and frontend/src/App.jsx")
print("Backups were created automatically.")
