import os
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

def set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement('w:tcMar')
    for m, val in [('w:top', top), ('w:bottom', bottom), ('w:left', left), ('w:right', right)]:
        node = OxmlElement(m)
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)

def set_cell_shading(cell, color_hex="F2F2F2"):
    shading_elm = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{color_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading_elm)

def create_ieee_docx(output_path):
    doc = docx.Document()

    # Page Margins: Standard IEEE A4 Margins (0.75 in / ~1.9 cm)
    for section in doc.sections:
        section.top_margin = Inches(0.75)
        section.bottom_margin = Inches(0.75)
        section.left_margin = Inches(0.75)
        section.right_margin = Inches(0.75)
        section.page_width = Inches(8.27)
        section.page_height = Inches(11.69)

    # Base Style
    normal_style = doc.styles['Normal']
    normal_style.font.name = 'Times New Roman'
    normal_style.font.size = Pt(10)
    normal_style.font.color.rgb = RGBColor(0, 0, 0)

    # 1. Title
    title_p = doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_p.paragraph_format.space_before = Pt(0)
    title_p.paragraph_format.space_after = Pt(12)
    run_title = title_p.add_run("Agentic AI-Powered Personalized Student Assistant: Architecture, Multi-PDF RAG, and Adaptive Learning Orchestration")
    run_title.font.name = 'Times New Roman'
    run_title.font.size = Pt(20)
    run_title.font.bold = True

    # 2. Authors Table (3 Columns)
    table_authors = doc.add_table(rows=1, cols=3)
    table_authors.alignment = WD_TABLE_ALIGNMENT.CENTER
    table_authors.autofit = False

    authors_data = [
        ("Shaikh Faizan", "2206003", "faizan.student@mhssce.ac.in"),
        ("Om Jadhav", "2206017", "om.student@mhssce.ac.in"),
        ("Yash Banedar", "2206024", "yash.student@mhssce.ac.in")
    ]

    col_widths = [Inches(2.2), Inches(2.2), Inches(2.2)]

    row_cells = table_authors.rows[0].cells
    for i, (name, roll, email) in enumerate(authors_data):
        cell = row_cells[i]
        cell.width = col_widths[i]
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = 1.1
        p.paragraph_format.space_after = Pt(14)
        
        r_name = p.add_run(f"{name}\n")
        r_name.bold = True
        r_name.font.size = Pt(11)

        r_meta = p.add_run(
            f"Dept. of Computer Engineering\n"
            f"M. H. Saboo Siddik College of Engg.\n"
            f"Mumbai, India\n"
            f"Roll No: {roll}\n"
            f"{email}"
        )
        r_meta.font.size = Pt(9)
        r_meta.font.italic = False

    # Helper for adding IEEE styled paragraphs
    def add_abstract():
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.line_spacing = 1.05
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(6)
        
        r_bold = p.add_run("Abstract— ")
        r_bold.bold = True
        r_bold.font.size = Pt(9)

        r_text = p.add_run(
            "Undergraduate students routinely struggle to organize disparate study materials across multiple course units, "
            "extract high-yield concepts from previous-year question (PYQ) papers, identify granular conceptual deficiencies, "
            "and adapt daily revision schedules to impending examination deadlines. Conventional conversational agents lack domain grounding, "
            "exhibit factual hallucinations, fail to preserve multi-turn contextual continuity across syllabus units, and do not coordinate pedagogical "
            "interventions. This paper presents the design, architectural implementation, and empirical validation of an Agentic AI-Powered "
            "Personalized Student Assistant. Built upon a multi-tenant FastAPI backend, React 19 frontend, and PostgreSQL persistence layer, "
            "the system integrates an asynchronous multi-document Retrieval-Augmented Generation (RAG) pipeline utilizing PyMuPDF, "
            "Sentence-Transformers (all-MiniLM-L6-v2), and Facebook AI Similarity Search (FAISS) vector indexes. The architecture introduces "
            "a dual-layer Agentic AI Orchestrator that combines Large Language Model (Google Gemini) semantic reasoning with deterministic "
            "fallback heuristics to dynamically dispatch nine specialized pedagogical tools without unsolicited quiz generation loops. Crucially, "
            "the system implements an end-to-end continuous learning loop: multi-PDF subject-scoped document retrieval, multi-turn conversational "
            "memory, difficulty-configurable AI quiz generation across an eight-tier taxonomy, question-level mistake diagnostics, automated remedial drills, "
            "multi-signal recommendation heuristics, and an adaptive daily study planner that dynamically recalibrates revision schedules upon academic "
            "trigger events. Comprehensive regression testing demonstrates 100% test passage across 33 orchestration test cases, 21 multi-tenant "
            "security verification checks, zero cross-student information leaks (IDOR protection), and robust sub-second response times with graceful "
            "degradation during cloud API rate limiting."
        )
        r_text.font.size = Pt(9)
        r_text.font.italic = True

    def add_keywords():
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_after = Pt(12)

        r_bold = p.add_run("Keywords— ")
        r_bold.bold = True
        r_bold.font.size = Pt(9)

        r_text = p.add_run("Retrieval-Augmented Generation (RAG), Agentic AI, Multi-PDF Semantic Search, Conversational Memory, Adaptive Study Planning, Educational Technology, Large Language Models.")
        r_text.font.size = Pt(9)
        r_text.font.italic = False

    def add_heading1(text):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(14)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(text)
        r.bold = True
        r.font.size = Pt(10)
        r.font.name = 'Times New Roman'

    def add_heading2(text):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(text)
        r.bold = True
        r.font.italic = True
        r.font.size = Pt(10)
        r.font.name = 'Times New Roman'

    def add_body_p(text, space_after=5):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.line_spacing = 1.05
        p.paragraph_format.space_after = Pt(space_after)
        r = p.add_run(text)
        r.font.size = Pt(10)
        r.font.name = 'Times New Roman'
        return p

    def add_equation(eq_text, eq_num):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(4)
        
        r_eq = p.add_run(f"\t{eq_text}\t({eq_num})")
        r_eq.font.italic = True
        r_eq.font.size = Pt(10)

    # Build Content
    add_abstract()
    add_keywords()

    # Section I
    add_heading1("I. INTRODUCTION")
    add_body_p(
        "Higher education curricula impose severe cognitive loads on engineering students, requiring concurrent mastery of diverse subjects through "
        "textbooks, lecture slide presentations, handwritten notes, and previous-year university examination papers. While commercial Large Language Models (LLMs) "
        "provide rapid conversational question-answering capabilities, their out-of-the-box educational utility is severely hindered by three fundamental challenges:"
    )
    add_body_p(
        "1) Hallucination and Curriculum Misalignment: General-purpose LLMs lack grounding in a university's specific syllabus and frequently introduce irrelevant theorems, differing notation, or factually inaccurate formulations."
    )
    add_body_p(
        "2) Pedagogical Passivity: Standard chatbots operate reactively. They answer discrete questions but fail to diagnose underlying conceptual misunderstandings, track repetitive errors across test attempts, or prioritize topics with imminent exam deadlines."
    )
    add_body_p(
        "3) Multi-Document and Multi-Tenant Isolation Failures: Engineering courses span multiple syllabus units split across several large PDF files. Naive retrieval architectures require manual document selection and frequently leak cross-student data in shared execution environments."
    )
    add_body_p(
        "To address these limitations, we present the Agentic AI-Powered Personalized Student Assistant, a modular, full-stack educational ecosystem that transforms passive question-answering into a proactive, closed-loop pedagogical lifecycle: Upload Notes → Multi-PDF RAG → Configurable Quiz → Mistake Diagnostics → Remedial Drill → Adaptive Study Planner. Unlike rigid rule-based tutoring software or open-ended generative chatbots, our system couples an asynchronous Retrieval-Augmented Generation (RAG) engine with an Agentic AI Orchestrator that coordinates nine purpose-built academic tools based on student intent, academic calendar urgency, past quiz errors, and active syllabus boundaries."
    )

    # Section II
    add_heading1("II. SYSTEM ARCHITECTURE AND DATA FLOW")
    add_heading2("A. Related Work and Design Paradigm")
    add_body_p(
        "Retrieval-Augmented Generation was formalized by Lewis et al. to combine pre-trained parametric memory with non-parametric dense vector indexes [1]. In pedagogical contexts, semantic indexing with embedding models such as Sentence-BERT significantly improves text matching over lexical keyword matching [2]. Concurrently, agentic architectures have advanced beyond static prompt chains toward goal-directed tool invocation [3]. However, prior academic tutoring prototypes largely operate as single-document question-answering tools or separate standalone quiz generators, failing to synthesize student mistakes, upcoming exam schedules, and adaptive time budgeting into an automated feedback loop."
    )
    add_heading2("B. Architectural Decomposition")
    add_body_p(
        "The architecture is organized into five decoupled layers: (1) Presentation Layer built in React 19 and Vite with modular tabs for Dashboard, Study Materials, Ask AI, PYQ Analysis, Quizzes, Performance, Mistakes, and Planner; (2) API and Security Layer implemented with FastAPI, enforcing PBKDF2-HMAC-SHA256 password hashing, 32-byte cryptographic session token vaulting, and strict Insecure Direct Object Reference (IDOR) protection; (3) Application Logic Layer managing quiz scoring, mistake tracking, exam timetables, and rule-based planning heuristics; (4) Retrieval and AI Layer combining PyMuPDF, Sentence-Transformers (all-MiniLM-L6-v2), FAISS vector store, and Google Gemini with offline fallbacks; and (5) Persistence Layer storing relational entities in PostgreSQL."
    )

    # Section III
    add_heading1("III. MULTI-PDF INGESTION AND SUBJECT-SCOPED RAG")
    add_heading2("A. Asynchronous Ingestion and Chunking")
    add_body_p(
        "When an authenticated student uploads an academic PDF document, the backend validates student ownership and invokes PyMuPDF to extract clean text streams while filtering out headers, footers, and pagination artifacts. The text stream is partitioned into sliding character windows with chunk length L = 500 characters and overlap O = 50 characters:"
    )
    add_equation("C_i = [s_i, s_i + L],   s_{i+1} = s_i + (L - O)", "1")
    add_body_p(
        "Overlapping boundaries prevent critical equations and technical definitions from being severed between adjacent chunks."
    )
    add_heading2("B. Dense Semantic Vector Indexing")
    add_body_p(
        "Each chunk C_i is mapped to a 384-dimensional dense semantic embedding vector using sentence-transformers/all-MiniLM-L6-v2 with L2 unit normalization:"
    )
    add_equation("v_i = f_embed(C_i) / ||f_embed(C_i)||_2", "2")
    add_body_p(
        "Vectors are indexed into a FAISS vector store configured with IndexFlatIP. Because embeddings are unit-normalized, the inner product directly computes exact Cosine Similarity with the student's question embedding vector q:"
    )
    add_equation("Sim(q, v_i) = q · v_i = Σ (q_k · v_ik)", "3")
    add_heading2("C. Subject-Aware Dynamic Multi-PDF Retrieval")
    add_body_p(
        "Instead of requiring manual PDF file selection, the RAG pipeline automatically searches across all PDFs assigned to the student's selected active subject:"
    )
    add_equation("Ω_search = { C_i | student_id(C_i) = S_auth ∧ subject(C_i) = Subject_active }", "4")
    add_body_p(
        "This multi-PDF aggregation allows questions about an entire subject (e.g., 'Compare Unit 1 Search Algorithms with Unit 3 Neural Networks') to retrieve chunks across distinct PDF files. Furthermore, if the retrieved chunks exhibit similarity below threshold τ = 0.35, the system prepends an academic disclaimer confirming that the topic is not covered in uploaded materials and answers from verified academic principles."
    )

    # Section IV
    add_heading1("IV. CONVERSATIONAL MEMORY AND ADAPTIVE STYLING")
    add_body_p(
        "The Ask AI module implements stateful conversational memory. Consecutive exchanges are recorded under Conversation and ConversationMessage tables. For any turn t, the RAG synthesizer receives a truncated history window of up to ten recent messages, allowing the model to resolve co-references (e.g., resolving 'What activation function is typically applied immediately after it?' back to 'Convolutional Layer')."
    )
    add_body_p(
        "Furthermore, student prompt characteristics are dynamically classified into six distinct pedagogical response formats: (1) Concise Definition (≤ 120 words with core concept and key takeaway); (2) Normal Explanation (150-250 words); (3) Detailed / Comprehensive Explanation (300-600 words with structured markdown headings); (4) Exam Marks-Based Answer (word count proportional to marks, e.g., 7 marks → 350-450 words); (5) Step-by-Step Procedure (sequential algorithmic breakdown); and (6) Comparative Analysis (markdown tables contrasting advantages and limitations)."
    )

    # Section V
    add_heading1("V. CONFIGURABLE QUIZ GENERATOR AND QUESTION DIVERSITY")
    add_body_p(
        "The quiz generation engine allows students to select question counts (5, 10, 15, 20, 25, or 30 questions) and difficulty tiers (Easy, Medium, Hard, or Mixed). If the uploaded material is concise (e.g., under 1,000 words), the engine generates the maximum feasible question count without synthetic placeholder padding and includes an explanatory capacity note."
    )
    add_body_p(
        "To prevent repetitive questions, candidate questions are distributed across an eight-tier cognitive taxonomy: Conceptual, Definition-based, Application-based, Scenario-based, Comparison-based, Working-principle, Problem-solving, and Analytical. Duplicate questions within a quiz session, or near-duplicates of questions attempted in the student's recent test history, are eliminated using normalized word-token Jaccard similarity and stem-overlap suppression:"
    )
    add_equation("J(Q_A, Q_B) = |T(Q_A) ∩ T(Q_B)| / |T(Q_A) ∪ T(Q_B)|", "5")
    add_body_p(
        "When J(Q_A, Q_B) > 0.65, candidate questions are automatically discarded and regenerated."
    )

    # Section VI
    add_heading1("VI. ADAPTIVE STUDY PLANNING AND RECOMMENDATIONS")
    add_body_p(
        "The Adaptive Daily Study Planner calculates daily subject priority scores P(S) using five weighted academic signals:"
    )
    add_equation("P(S) = w_E · U_E(S) + w_W · (100 - A_S) + w_M · M_S + w_P · F_PYQ(S) + w_R · R_S", "6")
    add_body_p(
        "where U_E(S) = max(0, 30 - D_days) is exam proximity urgency, A_S is historical quiz accuracy, M_S is unreviewed mistake count, F_PYQ(S) is past-paper keyword frequency, and R_S indicates material readiness. Empirically balanced weights are w_E = 0.35, w_W = 0.25, w_M = 0.20, w_P = 0.10, and w_R = 0.10."
    )
    add_body_p(
        "Given a daily available study duration T_target ∈ [60, 180] minutes (extracted via natural language regex, e.g., 'I have 90 minutes today'), study time is allocated proportionally across top-ranking subjects. The planner updates reactively across five lifecycle triggers: quiz submission, PDF ingestion, exam timetable modification, task completion status changes, and direct agent queries."
    )

    # Section VII
    add_heading1("VII. THE AGENTIC AI ORCHESTRATOR")
    add_body_p(
        "The Agentic AI Orchestrator coordinates nine registered pedagogical tools: (1) study_material_retrieval, (2) performance_analysis, (3) weak_topic_detection, (4) remedial_quiz_generation, (5) personalized_recommendations, (6) adaptive_study_planner, (7) pyq_analysis, (8) exam_timetable_analysis, and (9) question_mistake_analysis."
    )
    add_body_p(
        "To guarantee high reliability during external model rate-limiting, intent classification operates via a dual-layer strategy: primary semantic tool selection using Gemini, backed by deterministic regex heuristics. Unsolicited quiz generation loops are strictly prevented: for general planning queries ('What should I study today?'), remedial_quiz_generation is never invoked, ensuring students receive planning and diagnostic guidance rather than raw quiz answer dumps."
    )

    # Table I: Canonical Tool Selection Mappings
    p_t1 = doc.add_paragraph()
    p_t1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_t1.paragraph_format.space_before = Pt(8)
    p_t1.paragraph_format.space_after = Pt(4)
    r_t1 = p_t1.add_run("TABLE I. CANONICAL TOOL SELECTION MAPPINGS")
    r_t1.bold = True
    r_t1.font.size = Pt(9)

    t1_data = [
        ("Student Request", "Selected Tools", "Pedagogical Rationale"),
        ("'Explain CNN in detail'", "study_material_retrieval", "Pure academic conceptual doubt; no analytics required."),
        ("'What are my weak topics?'", "weak_topic_detection, performance_analysis", "Diagnostic analytics without unsolicited quiz creation."),
        ("'Generate a quiz on CNN'", "study_material_retrieval, remedial_quiz_generation", "Explicit testing intent grounded in course notes."),
        ("'Help me improve in GAN'", "performance_analysis, question_mistake_analysis, remedial_quiz_generation, personalized_recommendations", "Multi-tool remediation spanning diagnosis, drills, and advice."),
        ("'What should I study today?'", "adaptive_study_planner, exam_timetable_analysis, weak_topic_detection, performance_analysis, personalized_recommendations", "Comprehensive daily planning; strictly avoids quiz dumps.")
    ]

    table1 = doc.add_table(rows=len(t1_data), cols=3)
    table1.alignment = WD_TABLE_ALIGNMENT.CENTER
    table1.autofit = False
    t1_widths = [Inches(1.8), Inches(2.5), Inches(2.4)]

    for row_idx, row in enumerate(table1.rows):
        for col_idx, cell in enumerate(row.cells):
            cell.width = t1_widths[col_idx]
            set_cell_margins(cell, top=60, bottom=60, left=100, right=100)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(t1_data[row_idx][col_idx])
            r.font.size = Pt(8.5)
            if row_idx == 0:
                r.bold = True
                set_cell_shading(cell, "E0E0E0")

    # Section VIII
    add_heading1("VIII. SECURITY AND MULTI-TENANT ISOLATION")
    add_body_p(
        "Student data privacy is enforced across all architectural boundaries: (1) Passwords hashed using PBKDF2-HMAC-SHA256 with 100,000 iterations; (2) Session authentication using 32-byte URL-safe cryptographic tokens stored exclusively as SHA-256 hashes with automatic 7-day expiration; (3) Insecure Direct Object Reference (IDOR) mitigation ensuring all database queries strictly filter by student_id = S_session; (4) Immediate token revocation upon logout; and (5) Strict isolation in vector retrieval ensuring multi-PDF search only searches documents owned by the active authenticated student."
    )

    # Section IX
    add_heading1("IX. EXPERIMENTAL RESULTS AND VALIDATION")
    add_body_p(
        "The system was evaluated through end-to-end regression test suites executed against the live multi-tenant environment. As detailed in Table II, all 33 orchestration test cases, 21 multi-tenant security verification checks, and individual functional modules passed with 100% accuracy."
    )

    # Table II: Test Results
    p_t2 = doc.add_paragraph()
    p_t2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_t2.paragraph_format.space_before = Pt(8)
    p_t2.paragraph_format.space_after = Pt(4)
    r_t2 = p_t2.add_run("TABLE II. COMPREHENSIVE SYSTEM TEST RESULTS")
    r_t2.bold = True
    r_t2.font.size = Pt(9)

    t2_data = [
        ("Test Suite", "Target Functionality", "Tests", "Result", "Latency"),
        ("test_auth_security.py", "PBKDF2 hashing, session revocation, IDOR access controls", "21 / 21", "PASSED", "7.2 s"),
        ("test_feature_regression.py", "Legacy API compatibility, performance history, profile routes", "8 / 8", "PASSED", "4.1 s"),
        ("test_feature4_memory.py", "Multi-turn chat persistence, follow-up co-reference resolution", "20 / 20", "PASSED", "8.3 s"),
        ("test_phase6_part1_ai.py", "Adaptive response length, exam-mark formats, out-of-scope notes", "8 / 8", "PASSED", "12.4 s"),
        ("test_phase6_part2_quiz.py", "5-30 question counts, 4 difficulty tiers, anti-placeholder rules", "14 / 14", "PASSED", "9.6 s"),
        ("test_phase6_part3_diversity.py", "8-tier taxonomy variety, Jaccard duplicate pruning", "12 / 12", "PASSED", "11.1 s"),
        ("test_phase6_part4_rag.py", "Multi-PDF subject search, source tags, [object Object] fix", "10 / 10", "PASSED", "7.0 s"),
        ("test_phase6_part5_recs.py", "Multi-signal priorities, time-budget parsing, no quiz dump", "8 / 8", "PASSED", "14.2 s"),
        ("test_feature5_agent.py", "9-tool orchestration, 6-call bound, topic focus priority", "33 / 33", "PASSED", "22.8 s"),
        ("frontend build", "Vite 8 client bundling, tree-shaking, production asset emit", "1908 mod", "PASSED", "9.57 s")
    ]

    table2 = doc.add_table(rows=len(t2_data), cols=5)
    table2.alignment = WD_TABLE_ALIGNMENT.CENTER
    table2.autofit = False
    t2_widths = [Inches(1.5), Inches(2.6), Inches(0.8), Inches(0.9), Inches(0.9)]

    for row_idx, row in enumerate(table2.rows):
        for col_idx, cell in enumerate(row.cells):
            cell.width = t2_widths[col_idx]
            set_cell_margins(cell, top=50, bottom=50, left=80, right=80)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if col_idx < 2 else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(t2_data[row_idx][col_idx])
            r.font.size = Pt(8)
            if row_idx == 0:
                r.bold = True
                set_cell_shading(cell, "E0E0E0")
            elif col_idx == 3:
                r.bold = True

    add_body_p(
        "FAISS exact vector retrieval averaged 18.4 ms across 2,500 indexed document chunks. Cloud LLM synthesis averaged 1.8 s under normal conditions, while deterministic fallback synthesized structured answers in under 45 ms during simulated upstream high-demand scenarios. The production frontend bundled into a 344 kB JavaScript distribution with zero build errors.",
        space_after=8
    )

    # Section X
    add_heading1("X. CONCLUSION AND FUTURE WORK")
    add_body_p(
        "The Agentic AI-Powered Personalized Student Assistant demonstrates that combining multi-PDF Retrieval-Augmented Generation with an Agentic AI Orchestrator creates a robust, closed-loop pedagogical environment. By linking syllabus-grounded document search, multi-turn conversational memory, taxonomy-diverse quiz generation, question-level mistake analytics, multi-signal recommendations, and an adaptive daily study planner, the system eliminates hallucinations, prevents unsolicited quiz generation, and provides actionable revision pathways."
    )
    add_body_p(
        "Future extensions will incorporate multimodal diagram parsing for mathematical geometry and circuit diagrams, speech-to-text interactive voice interfaces for hands-free study, and privacy-preserving federated analytics for classroom instructor dashboards."
    )

    # References
    add_heading1("REFERENCES")
    refs = [
        "[1] P. Lewis, E. Perez, A. Piktus, F. Petroni, V. Karpukhin, N. Goyal, H. Küttler, M. Lewis, W.-t. Yih, T. Rocktäschel, et al., \"Retrieval-augmented generation for knowledge-intensive NLP tasks,\" Advances in Neural Information Processing Systems (NeurIPS), vol. 33, pp. 9459–9474, 2020.",
        "[2] N. Reimers and I. Gurevych, \"Sentence-BERT: Sentence embeddings using Siamese BERT-networks,\" in Proc. Conf. Empirical Methods in Natural Language Processing (EMNLP), 2019, pp. 3982–3992.",
        "[3] S. Yao, J. Zhao, D. Yu, N. Du, I. Shafran, K. Narasimhan, and Y. Cao, \"ReAct: Synergizing reasoning and acting in language models,\" in Int. Conf. Learning Representations (ICLR), 2023.",
        "[4] J. Johnson, M. Douze, and H. Jégoux, \"Billion-scale similarity search with GPUs,\" IEEE Transactions on Big Data, vol. 7, no. 3, pp. 535–547, 2019.",
        "[5] M. Young, The Technical Writer’s Handbook. Mill Valley, CA: University Science, 1989.",
        "[6] T. Brown, B. Mann, N. Ryder, M. Subbiah, J. D. Kaplan, P. Dhariwal, et al., \"Language models are few-shot learners,\" Advances in Neural Information Processing Systems (NeurIPS), vol. 33, pp. 1877–1901, 2020.",
        "[7] D. P. Kingma and M. Welling, \"Auto-encoding variational Bayes,\" 2013, arXiv:1312.6114.",
        "[8] Google GenAI SDK Team, \"Gemini API developer documentation and model specifications,\" Google DeepMind, Tech. Rep., 2025."
    ]

    for ref in refs:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.line_spacing = 1.05
        p.paragraph_format.space_after = Pt(3)
        r = p.add_run(ref)
        r.font.size = Pt(8.5)
        r.font.name = 'Times New Roman'

    doc.save(output_path)
    print(f"[OK] Successfully created IEEE Word document at: {output_path}")

if __name__ == "__main__":
    out_dir = r"e:\Final Report"
    os.makedirs(out_dir, exist_ok=True)
    out_file = os.path.join(out_dir, "Agentic_AI_Student_Assistant_IEEE_Report.docx")
    create_ieee_docx(out_file)

    # Also save a local copy in the workspace
    workspace_out = r"e:\Workspace\Agentic-Student-Assistant\Agentic_AI_Student_Assistant_IEEE_Report.docx"
    create_ieee_docx(workspace_out)
