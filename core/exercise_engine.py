from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List


class ExerciseEngine:
    def __init__(self, exercise_file: str | Path):
        self.exercise_file = Path(exercise_file)
        self.exercises: Dict[str, List[dict]] = self._load()

    def _load(self) -> Dict[str, List[dict]]:
        with self.exercise_file.open("r", encoding="utf-8") as file:
            return json.load(file)

    def classify_condition(self, injury_text: str) -> str:
        text = injury_text.lower()
        if any(token in text for token in ["knee", "acl", "meniscus", "patella", "leg"]):
            return "knee pain"
        if any(token in text for token in ["shoulder", "rotator", "arm", "elbow", "neck"]):
            return "shoulder injury"
        if any(token in text for token in ["back", "spine", "lumbar", "posture", "sciatica"]):
            return "back pain"
        if any(token in text for token in ["surgery", "operation", "post-op", "post op", "reconstruction"]):
            return "post-surgery recovery"
        return "back pain"

    def get_plan(self, injury_text: str) -> tuple[str, List[dict]]:
        condition = self.classify_condition(injury_text)
        return condition, self.exercises.get(condition, [])

    def find_exercise(self, exercise_id: str) -> dict:
        for plan in self.exercises.values():
            for exercise in plan:
                if exercise["id"] == exercise_id:
                    return exercise
        raise KeyError(f"Exercise not found: {exercise_id}")
