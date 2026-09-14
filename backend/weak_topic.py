def detect_weak_topics(topic_performance, threshold=60):
    """
    Identify topics where the student's score
    is below the given threshold.
    """

    weak_topics = []

    for topic, data in topic_performance.items():

        score = data["score_percentage"]

        if score < threshold:
            weak_topics.append({
                "topic": topic,
                "score_percentage": score,
                "attempted": data["attempted"],
                "correct": data["correct"],
                "status": "Weak"
            })

    weak_topics.sort(
        key=lambda item: item["score_percentage"]
    )

    return weak_topics