from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Tuple
from urllib.request import urlretrieve

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

from utils.helpers import DATA_DIR


MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
    "pose_landmarker_lite/float16/latest/pose_landmarker_lite.task"
)
MODEL_PATH = DATA_DIR / "pose_landmarker_lite.task"


@dataclass
class Landmark:
    x: float
    y: float
    z: float
    visibility: float

    def as_tuple(self) -> Tuple[float, float, float]:
        return (self.x, self.y, self.z)


# Landmark index mapping (MediaPipe Pose Landmarker indices)
LANDMARK_NAMES = {
    "nose": 0,
    "left_eye_inner": 1,
    "left_eye": 2,
    "left_eye_outer": 3,
    "right_eye_inner": 4,
    "right_eye": 5,
    "right_eye_outer": 6,
    "left_ear": 7,
    "right_ear": 8,
    "mouth_left": 9,
    "mouth_right": 10,
    "left_shoulder": 11,
    "right_shoulder": 12,
    "left_elbow": 13,
    "right_elbow": 14,
    "left_wrist": 15,
    "right_wrist": 16,
    "left_pinky": 17,
    "right_pinky": 18,
    "left_index": 19,
    "right_index": 20,
    "left_thumb": 21,
    "right_thumb": 22,
    "left_hip": 23,
    "right_hip": 24,
    "left_knee": 25,
    "right_knee": 26,
    "left_ankle": 27,
    "right_ankle": 28,
    "left_heel": 29,
    "right_heel": 30,
    "left_foot_index": 31,
    "right_foot_index": 32,
}

# Key landmarks we care about for exercise evaluation
KEY_LANDMARK_NAMES = {
    "left_shoulder": 11,
    "right_shoulder": 12,
    "left_elbow": 13,
    "right_elbow": 14,
    "left_wrist": 15,
    "right_wrist": 16,
    "left_hip": 23,
    "right_hip": 24,
    "left_knee": 25,
    "right_knee": 26,
    "left_ankle": 27,
    "right_ankle": 28,
}

# Skeleton connections for drawing
POSE_CONNECTIONS = [
    # Torso
    (11, 12), (11, 23), (12, 24), (23, 24),
    # Left arm
    (11, 13), (13, 15),
    # Right arm
    (12, 14), (14, 16),
    # Left leg
    (23, 25), (25, 27), (27, 29), (27, 31),
    # Right leg
    (24, 26), (26, 28), (28, 30), (28, 32),
]


class PoseDetector:
    def __init__(
        self,
        min_detection_confidence: float = 0.55,
        min_tracking_confidence: float = 0.55,
    ):
        self.model_path = self._ensure_model(MODEL_PATH)
        base_options = python.BaseOptions(model_asset_path=str(self.model_path))
        options = vision.PoseLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.VIDEO,
            num_poses=1,
            min_pose_detection_confidence=min_detection_confidence,
            min_pose_presence_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )
        self.pose = vision.PoseLandmarker.create_from_options(options)
        self._timestamp_ms: int = 0

    def _ensure_model(self, model_path: Path) -> Path:
        model_path.parent.mkdir(parents=True, exist_ok=True)
        if model_path.exists() and model_path.stat().st_size > 0:
            return model_path
        try:
            print(f"Downloading pose model to {model_path} ...")
            urlretrieve(MODEL_URL, model_path)
            print("Model downloaded successfully.")
        except Exception as exc:
            raise RuntimeError(
                "MediaPipe PoseLandmarker model not found. "
                f"Download it from:\n  {MODEL_URL}\n"
                f"and save it to:\n  {model_path}"
            ) from exc
        return model_path

    def process(self, frame):
        """Process a BGR frame and return pose landmarks result."""
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        self._timestamp_ms += 33  # ~30 fps
        results = self.pose.detect_for_video(image, self._timestamp_ms)
        return results

    def draw(self, frame, results) -> np.ndarray:
        """Draw skeleton overlay on the frame using OpenCV directly."""
        if not results.pose_landmarks:
            return frame

        h, w = frame.shape[:2]
        landmarks_raw = results.pose_landmarks[0]

        # Draw connections
        for start_idx, end_idx in POSE_CONNECTIONS:
            if start_idx >= len(landmarks_raw) or end_idx >= len(landmarks_raw):
                continue
            start_lm = landmarks_raw[start_idx]
            end_lm = landmarks_raw[end_idx]

            # Skip low-visibility landmarks
            start_vis = getattr(start_lm, "visibility", 1.0)
            end_vis = getattr(end_lm, "visibility", 1.0)
            if start_vis < 0.3 or end_vis < 0.3:
                continue

            x1, y1 = int(start_lm.x * w), int(start_lm.y * h)
            x2, y2 = int(end_lm.x * w), int(end_lm.y * h)

            # Clamp to frame bounds
            x1 = max(0, min(w - 1, x1))
            y1 = max(0, min(h - 1, y1))
            x2 = max(0, min(w - 1, x2))
            y2 = max(0, min(h - 1, y2))

            cv2.line(frame, (x1, y1), (x2, y2), (16, 185, 129), 3, cv2.LINE_AA)

        # Draw joint circles
        for idx in KEY_LANDMARK_NAMES.values():
            if idx >= len(landmarks_raw):
                continue
            lm = landmarks_raw[idx]
            vis = getattr(lm, "visibility", 1.0)
            if vis < 0.3:
                continue
            cx, cy = int(lm.x * w), int(lm.y * h)
            cx = max(0, min(w - 1, cx))
            cy = max(0, min(h - 1, cy))
            cv2.circle(frame, (cx, cy), 7, (255, 255, 255), -1, cv2.LINE_AA)
            cv2.circle(frame, (cx, cy), 7, (16, 185, 129), 2, cv2.LINE_AA)

        return frame

    def landmarks(self, results) -> Optional[Dict[str, Landmark]]:
        """Extract named landmarks from results. Returns None if no pose detected."""
        if not results.pose_landmarks:
            return None

        raw = results.pose_landmarks[0]
        extracted = {}
        for name, index in KEY_LANDMARK_NAMES.items():
            if index >= len(raw):
                continue
            lm = raw[index]
            extracted[name] = Landmark(
                x=lm.x,
                y=lm.y,
                z=lm.z,
                visibility=getattr(lm, "visibility", 1.0),
            )

        # Require at least the core landmarks to be present
        required = {"left_shoulder", "right_shoulder", "left_hip", "right_hip"}
        if not required.issubset(extracted.keys()):
            return None

        return extracted

    def close(self) -> None:
        try:
            self.pose.close()
        except Exception:
            pass
