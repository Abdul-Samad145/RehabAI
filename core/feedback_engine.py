from __future__ import annotations

import random


# Motivational messages by score tier
_HIGH_SCORE_MESSAGES = [
    "Excellent form! Keep that rhythm going.",
    "Perfect movement — you're nailing it!",
    "Great posture. Stay controlled and breathe.",
    "Outstanding! Your body is responding well.",
]

_MID_SCORE_MESSAGES = [
    "Good effort. Small adjustments will improve your score.",
    "Solid movement. Focus on control over speed.",
    "You're doing well — keep the pace steady.",
    "Nice work. Breathe through each rep.",
]


class FeedbackEngine:
    def generate(self, exercise_id: str, metrics: dict) -> str:
        if not metrics.get("pose_detected"):
            issue = metrics.get("issue", "")
            return issue if issue else "Step back so I can see your full body."

        score = metrics.get("score", 0)
        stage = metrics.get("stage", "ready")
        issue = metrics.get("issue")
        reps = metrics.get("reps", 0)

        # Always surface a specific issue first
        if issue:
            return issue

        # Rep milestone feedback
        if reps > 0 and reps % 5 == 0 and stage in {"standing", "lowered", "extended", "down", "upright"}:
            return f"{reps} reps done — great consistency!"

        if score >= 88 and stage in {"extended", "standing", "aligned", "raised", "hinged"}:
            return random.choice(_HIGH_SCORE_MESSAGES)

        if score >= 75:
            return random.choice(_MID_SCORE_MESSAGES)

        # Exercise-specific corrections
        if exercise_id in {"squat", "step_up"}:
            if stage == "ready":
                return "Stand tall, feet shoulder-width apart. Bend your knees to begin."
            return "Keep your knees aligned with your toes and chest lifted."

        if exercise_id in {"arm_raise", "shoulder_abduction"}:
            if stage == "ready":
                return "Stand tall. Raise your arm smoothly to shoulder height."
            return "Raise your arm smoothly — avoid shrugging the shoulder."

        if exercise_id == "wall_pushup":
            if stage == "ready":
                return "Place hands on the wall at shoulder height. Lean in and push back."
            return "Bend your elbows slowly, then press back with control."

        if exercise_id == "leg_raise":
            return "Lift one leg forward with a straight knee. Lower slowly."

        if exercise_id in {"posture_hold", "range_of_motion", "weight_shift"}:
            return "Stand tall — shoulders relaxed, spine neutral, breathe steadily."

        if exercise_id in {"hip_hinge", "gentle_stretch"}:
            return "Hinge from your hips with a long spine. Return slowly."

        return "Move slowly and stay within a comfortable range."

    def status_label(self, score: int) -> str:
        if score >= 88:
            return "Excellent"
        if score >= 75:
            return "Good"
        if score >= 55:
            return "Needs correction"
        return "Reposition"

    def feedback_level(self, metrics: dict) -> str:
        if not metrics.get("pose_detected"):
            return "error"
        if metrics.get("issue"):
            return "warning"

        score = int(metrics.get("score", 0))
        if score >= 75:
            return "success"
        if score >= 50:
            return "warning"
        return "error"
