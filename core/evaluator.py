from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Dict, Optional

from utils.angle_utils import calculate_angle, midpoint, vertical_alignment_score


@dataclass
class EvaluationState:
    reps: int = 0
    stage: str = "ready"
    score: int = 0
    last_feedback: str = "Waiting for pose..."
    # Posture hold timing
    posture_hold_start: float = field(default_factory=lambda: 0.0)
    posture_hold_counted: bool = False


class ExerciseEvaluator:
    def __init__(self):
        self.state = EvaluationState()

    def reset(self) -> None:
        self.state = EvaluationState()

    def evaluate(self, exercise_id: str, landmarks: Optional[Dict[str, object]]) -> dict:
        if not landmarks:
            return {
                "pose_detected": False,
                "reps": self.state.reps,
                "stage": self.state.stage,
                "score": 0,
                "angles": {},
                "issue": "Step back until your full body is visible in the camera.",
            }

        # Check landmark visibility
        key_landmarks = ["left_shoulder", "right_shoulder", "left_hip", "right_hip"]
        for lm_name in key_landmarks:
            lm = landmarks.get(lm_name)
            if lm and hasattr(lm, "visibility") and lm.visibility < 0.4:
                return {
                    "pose_detected": False,
                    "reps": self.state.reps,
                    "stage": self.state.stage,
                    "score": 0,
                    "angles": {},
                    "issue": "Move back so your full body is visible.",
                }

        if exercise_id in {"squat", "step_up"}:
            return self._evaluate_squat_like(landmarks)
        if exercise_id in {"arm_raise", "shoulder_abduction"}:
            return self._evaluate_arm_raise(landmarks)
        if exercise_id == "wall_pushup":
            return self._evaluate_wall_pushup(landmarks)
        if exercise_id == "leg_raise":
            return self._evaluate_leg_raise(landmarks)
        if exercise_id in {"posture_hold", "range_of_motion", "weight_shift"}:
            return self._evaluate_posture_hold(landmarks)
        if exercise_id in {"hip_hinge", "gentle_stretch"}:
            return self._evaluate_hip_hinge(landmarks)
        return self._evaluate_posture_hold(landmarks)

    def _avg_angle(self, landmarks, side: str, joint: str) -> float:
        if joint == "knee":
            return calculate_angle(
                landmarks[f"{side}_hip"].as_tuple(),
                landmarks[f"{side}_knee"].as_tuple(),
                landmarks[f"{side}_ankle"].as_tuple(),
            )
        if joint == "elbow":
            return calculate_angle(
                landmarks[f"{side}_shoulder"].as_tuple(),
                landmarks[f"{side}_elbow"].as_tuple(),
                landmarks[f"{side}_wrist"].as_tuple(),
            )
        if joint == "shoulder":
            return calculate_angle(
                landmarks[f"{side}_hip"].as_tuple(),
                landmarks[f"{side}_shoulder"].as_tuple(),
                landmarks[f"{side}_elbow"].as_tuple(),
            )
        raise ValueError(joint)

    def _evaluate_squat_like(self, landmarks) -> dict:
        left_knee = self._avg_angle(landmarks, "left", "knee")
        right_knee = self._avg_angle(landmarks, "right", "knee")
        knee_angle = (left_knee + right_knee) / 2

        hip = midpoint(
            (landmarks["left_hip"].x, landmarks["left_hip"].y),
            (landmarks["right_hip"].x, landmarks["right_hip"].y),
        )
        ankle = midpoint(
            (landmarks["left_ankle"].x, landmarks["left_ankle"].y),
            (landmarks["right_ankle"].x, landmarks["right_ankle"].y),
        )
        alignment = vertical_alignment_score(hip, ankle, tolerance=0.16)

        issue = None
        if alignment < 45:
            issue = "Keep your hips centered — avoid leaning too far forward."
        elif knee_angle < 105 and self.state.stage == "standing":
            issue = "Good depth! Now push back up through your heels."
        elif knee_angle > 155 and self.state.stage == "ready":
            issue = "Bend your knees to lower into the squat."

        # State machine: standing → down → standing = 1 rep
        if knee_angle < 105 and self.state.stage in {"ready", "standing"}:
            self.state.stage = "down"
        elif knee_angle > 155 and self.state.stage == "down":
            self.state.stage = "standing"
            self.state.reps += 1

        depth_score = (
            100 - min(100, abs(knee_angle - 110) * 1.2)
            if self.state.stage == "down"
            else min(100, max(55, knee_angle - 70))
        )
        score = int(max(0, min(100, 0.7 * depth_score + 0.3 * alignment)))
        self.state.score = score

        return self._payload({"knee_angle": round(knee_angle, 1), "alignment": round(alignment, 1)}, issue)

    def _evaluate_arm_raise(self, landmarks) -> dict:
        left = self._avg_angle(landmarks, "left", "shoulder")
        right = self._avg_angle(landmarks, "right", "shoulder")
        shoulder_angle = max(left, right)

        issue = None
        if shoulder_angle < 45:
            issue = "Raise your arm higher — aim for shoulder height."
        elif shoulder_angle > 120:
            issue = "Don't raise above shoulder height to protect the joint."

        # State machine: lowered → extended → lowered = 1 rep
        if shoulder_angle > 75 and self.state.stage in {"ready", "lowered"}:
            self.state.stage = "extended"
        elif shoulder_angle < 35 and self.state.stage == "extended":
            self.state.stage = "lowered"
            self.state.reps += 1

        target_score = 100 - min(100, abs(shoulder_angle - 90) * 1.1)
        score = int(max(0, min(100, target_score)))
        self.state.score = score
        return self._payload({"shoulder_angle": round(shoulder_angle, 1)}, issue)

    def _evaluate_wall_pushup(self, landmarks) -> dict:
        left = self._avg_angle(landmarks, "left", "elbow")
        right = self._avg_angle(landmarks, "right", "elbow")
        elbow_angle = (left + right) / 2

        issue = None
        if elbow_angle > 155 and self.state.stage == "ready":
            issue = "Lean toward the wall and bend your elbows."
        elif 95 < elbow_angle < 145:
            issue = "Bend your elbows more, then press back slowly."

        # State machine: extended → bent → extended = 1 rep
        if elbow_angle < 95 and self.state.stage in {"ready", "extended"}:
            self.state.stage = "bent"
        elif elbow_angle > 155 and self.state.stage == "bent":
            self.state.stage = "extended"
            self.state.reps += 1

        score = int(max(0, min(100, 100 - abs(elbow_angle - 155) * 0.7)))
        self.state.score = score
        return self._payload({"elbow_angle": round(elbow_angle, 1)}, issue)

    def _evaluate_leg_raise(self, landmarks) -> dict:
        """Straight leg raise — hip flexion angle."""
        left_hip_angle = calculate_angle(
            landmarks["left_shoulder"].as_tuple(),
            landmarks["left_hip"].as_tuple(),
            landmarks["left_knee"].as_tuple(),
        )
        right_hip_angle = calculate_angle(
            landmarks["right_shoulder"].as_tuple(),
            landmarks["right_hip"].as_tuple(),
            landmarks["right_knee"].as_tuple(),
        )
        # Use the leg that is more raised (smaller angle = more flexion)
        hip_angle = min(left_hip_angle, right_hip_angle)

        issue = None
        if hip_angle > 155:
            issue = "Lift one leg forward while keeping the knee straight."
        elif hip_angle < 100:
            issue = "Good lift! Lower slowly and with control."

        # State machine: down → raised → down = 1 rep
        if hip_angle < 130 and self.state.stage in {"ready", "down"}:
            self.state.stage = "raised"
        elif hip_angle > 155 and self.state.stage == "raised":
            self.state.stage = "down"
            self.state.reps += 1

        score = int(max(0, min(100, 100 - abs(hip_angle - 120) * 0.9)))
        self.state.score = score
        return self._payload({"hip_angle": round(hip_angle, 1)}, issue)

    def _evaluate_hip_hinge(self, landmarks) -> dict:
        """Hip hinge / gentle stretch — torso forward lean."""
        shoulder = midpoint(
            (landmarks["left_shoulder"].x, landmarks["left_shoulder"].y),
            (landmarks["right_shoulder"].x, landmarks["right_shoulder"].y),
        )
        hip = midpoint(
            (landmarks["left_hip"].x, landmarks["left_hip"].y),
            (landmarks["right_hip"].x, landmarks["right_hip"].y),
        )
        # Vertical offset: shoulder y vs hip y (normalized coords, y increases downward)
        forward_lean = shoulder[1] - hip[1]  # negative = leaning forward

        issue = None
        if forward_lean > -0.05:
            issue = "Hinge forward from your hips, keeping your spine long."
        elif forward_lean < -0.35:
            issue = "Don't lean too far — keep a neutral spine."

        # State machine: upright → hinged → upright = 1 rep
        if forward_lean < -0.12 and self.state.stage in {"ready", "upright"}:
            self.state.stage = "hinged"
        elif forward_lean > -0.04 and self.state.stage == "hinged":
            self.state.stage = "upright"
            self.state.reps += 1

        alignment = vertical_alignment_score(shoulder, hip, tolerance=0.12)
        score = int(max(0, min(100, alignment)))
        self.state.score = score
        return self._payload({"forward_lean": round(forward_lean, 3), "alignment": round(alignment, 1)}, issue)

    def _evaluate_posture_hold(self, landmarks) -> dict:
        """Posture hold — counts a rep every ~3 seconds of good posture."""
        shoulder = midpoint(
            (landmarks["left_shoulder"].x, landmarks["left_shoulder"].y),
            (landmarks["right_shoulder"].x, landmarks["right_shoulder"].y),
        )
        hip = midpoint(
            (landmarks["left_hip"].x, landmarks["left_hip"].y),
            (landmarks["right_hip"].x, landmarks["right_hip"].y),
        )
        score = int(vertical_alignment_score(shoulder, hip, tolerance=0.09))
        issue = None

        now = time.time()
        HOLD_DURATION = 3.0  # seconds of good posture = 1 rep

        if score >= 75:
            self.state.stage = "aligned"
            if self.state.posture_hold_start == 0.0:
                self.state.posture_hold_start = now
                self.state.posture_hold_counted = False
            elif not self.state.posture_hold_counted and (now - self.state.posture_hold_start) >= HOLD_DURATION:
                self.state.reps += 1
                self.state.posture_hold_start = now  # reset for next hold
                self.state.posture_hold_counted = False
        else:
            issue = "Keep your shoulders stacked over your hips."
            self.state.stage = "misaligned"
            self.state.posture_hold_start = 0.0
            self.state.posture_hold_counted = False

        self.state.score = score
        return self._payload({"posture_alignment": score}, issue)

    def _payload(self, angles: dict, issue: Optional[str]) -> dict:
        return {
            "pose_detected": True,
            "reps": self.state.reps,
            "stage": self.state.stage,
            "score": self.state.score,
            "angles": angles,
            "issue": issue,
        }
