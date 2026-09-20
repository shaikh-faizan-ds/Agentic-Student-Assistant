import { useEffect, useState } from "react";
import "./App.css";

function App() {
  // ============================================================
  // Ask AI
  // ============================================================

  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [chatHistory, setChatHistory] = useState([]);
  const [loading, setLoading] = useState(false);

  // ============================================================
  // PDF Upload
  // ============================================================

  const [file, setFile] = useState(null);
  const [uploadMessage, setUploadMessage] = useState("");
  const [uploading, setUploading] = useState(false);

  // ============================================================
  // Quiz
  // ============================================================

  const [quiz, setQuiz] = useState([]);
  const [quizLoading, setQuizLoading] = useState(false);
  const [selectedAnswers, setSelectedAnswers] = useState({});

  // ============================================================
  // Performance
  // ============================================================

  const [performance, setPerformance] = useState(null);
  const [weakTopics, setWeakTopics] = useState([]);
  const [weakConcepts, setWeakConcepts] = useState([]);
  const [recommendations, setRecommendations] = useState([]);

  // ============================================================
  // Study Materials
  // ============================================================

  const [selectedMaterial, setSelectedMaterial] = useState("");
  const [materials, setMaterials] = useState([]);
  const [selectedSubject, setSelectedSubject] = useState("");

  // ============================================================
  // Load Study Materials
  // ============================================================

  const loadMaterials = async () => {
    try {
      const response = await fetch(
        "http://127.0.0.1:8000/study-materials"
      );

      const data = await response.json();

      if (data.status === "success") {
        setMaterials(data.materials);

        if (data.materials.length > 0) {
          const firstMaterial = data.materials[0];

          setSelectedMaterial(firstMaterial.filename);
          setSelectedSubject(firstMaterial.subject);
        }
      }
    } catch (error) {
      console.error(
        "Could not load study materials:",
        error
      );
    }
  };

  // ============================================================
  // Load Previous Question History
  // ============================================================

  const loadQuestionHistory = async () => {
    try {
      const response = await fetch(
        "http://127.0.0.1:8000/question-history"
      );

      const data = await response.json();

      if (data.status === "success") {
        // Backend returns newest first.
        // Reverse it so the oldest question appears first.
        const history = [...data.history].reverse();

        setChatHistory(
          history.map((item) => ({
            id: item.id,
            question: item.question,
            answer: item.answer,
            material: item.material,
            created_at: item.created_at,
          }))
        );
      }
    } catch (error) {
      console.error(
        "Could not load question history:",
        error
      );
    }
  };

  // ============================================================
  // Load Data When Application Starts
  // ============================================================

  useEffect(() => {
    loadMaterials();
    loadQuestionHistory();
  }, []);

  // ============================================================
  // Ask AI
  // ============================================================

  const askAI = async () => {
    if (!question.trim()) {
      alert("Please enter a question.");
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
        `http://127.0.0.1:8000/ask-ai?question=${encodeURIComponent(
          currentQuestion
        )}&material=${encodeURIComponent(selectedMaterial)}`,
        {
          method: "POST",
        }
      );

      const data = await response.json();

      if (data.status === "success") {
        const newChat = {
          id: data.history_id,
          question: currentQuestion,
          answer: data.answer,
          material: selectedMaterial,
        };

        // Add new question without deleting previous history.
        setChatHistory((previousHistory) => [
          ...previousHistory,
          newChat,
        ]);

        setAnswer(data.answer);

        // Clear question box for next question.
        setQuestion("");
      } else {
        alert(
          data.detail ||
            "Could not get an answer."
        );
      }
    } catch (error) {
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
    if (!file) {
      setUploadMessage(
        "Please select a PDF first."
      );
      return;
    }

    setUploading(true);
    setUploadMessage("");

    const formData = new FormData();

    formData.append("file", file);

    try {
      const response = await fetch(
        "http://127.0.0.1:8000/upload-material",
        {
          method: "POST",
          body: formData,
        }
      );

      const data = await response.json();

      if (response.ok) {
        setUploadMessage(
          `Uploaded successfully: ${data.filename} (${data.pages} pages)`
        );

        await loadMaterials();

        setFile(null);
      } else {
        setUploadMessage(
          data.detail || "Upload failed."
        );
      }
    } catch (error) {
      setUploadMessage(
        "Could not connect to the backend. Make sure FastAPI is running."
      );
    } finally {
      setUploading(false);
    }
  };

  // ============================================================
  // Generate Quiz
  // ============================================================

  const generateQuiz = async () => {
    if (!selectedMaterial) {
      alert(
        "Please select a study material first."
      );
      return;
    }

    setQuizLoading(true);

    setQuiz([]);
    setSelectedAnswers({});
    setPerformance(null);
    setWeakTopics([]);
    setWeakConcepts([]);
    setRecommendations([]);

    try {
      const response = await fetch(
        `http://127.0.0.1:8000/generate-quiz?material=${encodeURIComponent(
          selectedMaterial
        )}`,
        {
          method: "POST",
        }
      );

      const data = await response.json();

      if (data.status === "success") {
        setQuiz(data.questions);
        setSelectedSubject(data.subject);
      } else {
        alert(
          data.detail ||
            "Could not generate quiz."
        );
      }
    } catch (error) {
      alert(
        "Could not connect to the backend. Make sure FastAPI is running."
      );
    } finally {
      setQuizLoading(false);
    }
  };

  // ============================================================
  // Select Quiz Answer
  // ============================================================

  const selectAnswer = (
    questionNumber,
    answer
  ) => {
    setSelectedAnswers((previousAnswers) => ({
      ...previousAnswers,
      [questionNumber]: answer,
    }));
  };

  // ============================================================
  // Submit Quiz
  // ============================================================

  const submitQuiz = async () => {
    if (quiz.length === 0) {
      return;
    }

    console.log("QUIZ DATA:", quiz);

    const results = quiz.map((q) => ({
      topic: selectedSubject,
      question: q.question,
      correct:
        selectedAnswers[q.question_number] ===
        q.correct_answer,
    }));

    console.log("QUIZ RESULTS:", results);

    try {
      const response = await fetch(
        "http://127.0.0.1:8000/analyze-performance",
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify(results),
        }
      );

      const data = await response.json();

      console.log("API DATA:", data);
      console.log("API STATUS:", data.status);

      if (data.status === "success") {
        setPerformance(
          data.performance
        );

        setWeakTopics(
          data.weak_topics || []
        );

        setRecommendations(
          data.recommendations || []
        );

        setWeakConcepts(
          data.weak_concepts || []
        );

        alert(
          `Quiz completed!\n\nScore: ${data.performance.correct_answers}/${data.performance.total_questions}\nPercentage: ${data.performance.score_percentage}%`
        );
      } else {
        alert(
          data.detail ||
            "Could not analyze performance."
        );
      }
    } catch (error) {
      console.error(
        "Performance error:",
        error
      );

      alert(
        "Could not connect to the backend. Make sure FastAPI is running."
      );
    }
  };

  // ============================================================
  // Change Selected Study Material
  // ============================================================

  const handleMaterialChange = (event) => {
    const filename = event.target.value;

    setSelectedMaterial(filename);

    const selected = materials.find(
      (material) =>
        material.filename === filename
    );

    if (selected) {
      setSelectedSubject(
        selected.subject
      );
    }
  };

  // ============================================================
  // Render
  // ============================================================

  return (
    <div className="app">

      {/* ======================================================
          Header
      ====================================================== */}

      <header>
        <h1>
          🎓 Agentic AI Student Assistant
        </h1>

        <p>
          Personalized AI-powered learning
          assistant
        </p>
      </header>

      <main>

        {/* ====================================================
            Ask AI
        ==================================================== */}

        <div className="card">

          <h2>🤖 Ask AI</h2>

          <textarea
            placeholder="Ask a question about your study material..."
            value={question}
            onChange={(e) =>
              setQuestion(e.target.value)
            }
          />

          <button
            onClick={askAI}
            disabled={loading}
          >
            {loading
              ? "Thinking..."
              : "Ask AI"}
          </button>

          {/* Current AI Answer */}

          {answer && (
            <div className="answer">

              <h3>AI Answer</h3>

              <p>{answer}</p>

            </div>
          )}

          {/* ==================================================
              Persistent AI Chat History
          ================================================== */}

          {chatHistory.length > 0 && (
            <div className="chat-history">

              <h3>
                📚 Previous Questions
              </h3>

              {chatHistory.map(
                (chat, index) => (
                  <div
                    className="chat-item"
                    key={
                      chat.id ||
                      `${chat.question}-${index}`
                    }
                  >

                    <h4>
                      Question {index + 1}
                    </h4>

                    <p>
                      <strong>
                        Q:
                      </strong>{" "}
                      {chat.question}
                    </p>

                    <p>
                      <strong>
                        AI:
                      </strong>{" "}
                      {chat.answer}
                    </p>

                    {chat.material && (
                      <small>
                        📄 {chat.material}
                      </small>
                    )}

                  </div>
                )
              )}

            </div>
          )}

        </div>

        {/* ====================================================
            Study Material
        ==================================================== */}

        <div className="card upload-card">

          <h2>
            📄 Study Material
          </h2>

          <p>
            Upload your study material PDF.
          </p>

          <input
            type="file"
            accept=".pdf"
            onChange={(e) =>
              setFile(
                e.target.files[0] || null
              )
            }
          />

          <br />

          <button
            onClick={uploadPDF}
            disabled={uploading}
          >
            {uploading
              ? "Uploading..."
              : "Upload PDF"}
          </button>

          {uploadMessage && (
            <p className="upload-message">
              {uploadMessage}
            </p>
          )}

        </div>

        {/* ====================================================
            Quiz
        ==================================================== */}

        <div className="card">

          <h2>📝 Quiz</h2>

          <p>
            Generate a quiz from your uploaded
            study material.
          </p>

          <div className="material-selector">

            <label>
              <strong>
                📚 Select Study Material
              </strong>
            </label>

            <br />

            <select
              value={selectedMaterial}
              onChange={
                handleMaterialChange
              }
            >

              <option value="">
                Select a PDF
              </option>

              {materials.map(
                (material) => (
                  <option
                    key={material.filename}
                    value={material.filename}
                  >
                    {material.subject} —{" "}
                    {material.filename}
                  </option>
                )
              )}

            </select>

          </div>

          <br />

          <button
            onClick={generateQuiz}
            disabled={quizLoading}
          >
            {quizLoading
              ? "Generating..."
              : "Generate Quiz"}
          </button>

          {quiz.length > 0 && (
            <div className="quiz-container">

              {quiz.map((q) => (
                <div
                  className="quiz-question"
                  key={q.question_number}
                >

                  <h3>
                    {q.question_number}.{" "}
                    {q.question}
                  </h3>

                  {q.options.map(
                    (option, index) => (
                      <label
                        className="option"
                        key={index}
                      >

                        <input
                          type="radio"
                          name={`question-${q.question_number}`}
                          value={option}
                          checked={
                            selectedAnswers[
                              q.question_number
                            ] === option
                          }
                          onChange={() =>
                            selectAnswer(
                              q.question_number,
                              option
                            )
                          }
                        />

                        {option}

                      </label>
                    )
                  )}

                </div>
              ))}

              <button
                onClick={submitQuiz}
              >
                Submit Quiz
              </button>

            </div>
          )}

        </div>

        {/* ====================================================
            Performance
        ==================================================== */}

        {performance && (
          <div className="card">

            <h2>📊 Performance</h2>

            <div className="performance-grid">

              <div>
                <h3>
                  {
                    performance.total_questions
                  }
                </h3>

                <p>
                  Total Questions
                </p>
              </div>

              <div>
                <h3>
                  {
                    performance.correct_answers
                  }
                </h3>

                <p>
                  Correct Answers
                </p>
              </div>

              <div>
                <h3>
                  {
                    performance.incorrect_answers
                  }
                </h3>

                <p>
                  Incorrect Answers
                </p>
              </div>

              <div>
                <h3>
                  {
                    performance.score_percentage
                  }%
                </h3>

                <p>
                  Score
                </p>
              </div>

            </div>

          </div>
        )}

        {/* ====================================================
            Weak Topics
        ==================================================== */}

        {weakTopics.length > 0 && (
          <div className="card">

            <h2>
              ⚠️ Weak Topics
            </h2>

            {weakTopics.map(
              (topic, index) => (
                <div
                  className="weak-topic"
                  key={index}
                >

                  <h3>
                    {topic.topic}
                  </h3>

                  <p>
                    Score:{" "}
                    {topic.score_percentage}%
                    {" | "}
                    Status:{" "}
                    {topic.status}
                  </p>

                </div>
              )
            )}

          </div>
        )}

        {/* ====================================================
            Study Recommendations
        ==================================================== */}

        {recommendations.length > 0 && (
          <div className="recommendations-section">

            <h2>
              💡 Study Recommendations
            </h2>

            {recommendations.map(
              (item, index) => (
                <div
                  key={index}
                  className="recommendation-card"
                >

                  <h3>
                    {item.topic}
                  </h3>

                  <p>
                    Score:{" "}
                    {item.score_percentage}%
                  </p>

                  <p>
                    Priority:{" "}
                    <strong>
                      {item.priority}
                    </strong>
                  </p>

                  <p>
                    {item.recommendation}
                  </p>

                </div>
              )
            )}

          </div>
        )}

        {/* ====================================================
            Specific Weak Concepts
        ==================================================== */}

        {weakConcepts.length > 0 && (
          <div className="weak-concepts-section">

            <h2>
              🎯 Specific Concepts to Revise
            </h2>

            {weakConcepts.map(
              (item, index) => (
                <div
                  key={index}
                  className="weak-concept-card"
                >

                  <h3>
                    Question {index + 1}
                  </h3>

                  <p>
                    {item.question ||
                      "Question information unavailable."}
                  </p>

                  <strong>
                    ⚠️ {item.status}
                  </strong>

                </div>
              )
            )}

          </div>
        )}

        {/* ====================================================
            Feature Cards
        ==================================================== */}

        <div className="features">

          <div className="feature-card">

            📄

            <h3>
              Study Material
            </h3>

            <p>
              Upload and learn from your PDFs.
            </p>

          </div>

          <div className="feature-card">

            📝

            <h3>
              Quiz
            </h3>

            <p>
              Generate practice questions.
            </p>

          </div>

          <div className="feature-card">

            📊

            <h3>
              Performance
            </h3>

            <p>
              Track your learning progress.
            </p>

          </div>

          <div className="feature-card">

            ⚠️

            <h3>
              Weak Topics
            </h3>

            <p>
              Identify topics that need revision.
            </p>

          </div>

        </div>

      </main>

    </div>
  );
}

export default App;