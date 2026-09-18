# -----------------------------
# Analyze Weak Concepts
# -----------------------------

def detect_weak_concepts(results):

    weak_concepts = []

    for result in results:

        if not result["correct"]:

            weak_concepts.append({
                "question": result.get("question"),
                "status": "Needs Revision"
            })

    return weak_concepts