# -----------------------------
# Generate Study Recommendations
# -----------------------------

def generate_recommendations(weak_topics):

    recommendations = []

    for topic in weak_topics:

        subject = topic["topic"]
        score = topic["score_percentage"]

        if score < 40:
            priority = "High"
            message = (
                f"Focus strongly on {subject}. "
                f"Revise the study material and practice more questions."
            )

        elif score < 60:
            priority = "Medium"
            message = (
                f"Revise {subject} and practice additional questions."
            )

        else:
            priority = "Low"
            message = (
                f"Do a quick revision of {subject}."
            )

        recommendations.append({
            "topic": subject,
            "score_percentage": score,
            "priority": priority,
            "recommendation": message
        })

    return recommendations