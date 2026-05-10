from __future__ import annotations

import time

import cv2
import streamlit as st

from assets.gifs.gifs import reference_gif_for
from core.evaluator import ExerciseEvaluator
from core.exercise_engine import ExerciseEngine
from core.feedback_engine import FeedbackEngine
from core.pose_detector import PoseDetector
from core.tracker import ProgressTracker
from ui.dashboard import (
    exercise_banner,
    exercise_card,
    feedback_box,
    frame_to_rgb,
    inject_styles,
    patient_panel,
    reference_card,
    render_header,
    render_history,
    render_progress_metrics,
    render_session_controls,
)
from utils.helpers import CONFIG_DIR, DATA_DIR, camera_index as default_camera_index, ensure_directories, safe_text


st.set_page_config(
    page_title="RehabAI — AI Physiotherapy Coach",
    page_icon=":material/monitor_heart:",
    layout="wide",
)
inject_styles()
ensure_directories()


# ─── Cached singletons ────────────────────────────────────────────────────────

@st.cache_resource
def exercise_engine() -> ExerciseEngine:
    return ExerciseEngine(CONFIG_DIR / "exercises.json")


@st.cache_resource
def progress_tracker() -> ProgressTracker:
    return ProgressTracker(DATA_DIR / "sessions.db")


# ─── Session state initialisation ─────────────────────────────────────────────

def init_state() -> None:
    defaults = {
        "running": False,
        "paused": False,
        "reps": 0,
        "score": 0,
        "stage": "ready",
        "feedback": "Open Settings → Allow Camera, then press Start Session.",
        "feedback_level": "info",
        "session_started_at": None,
        "paused_seconds": 0.0,
        "pause_started_at": None,
        # Camera is allowed by default so users don't have to click Allow first
        "camera_allowed": True,
        "camera_permission_chosen": True,
        "camera_index": default_camera_index(),
        "camera_capture": None,
        "camera_active_id": None,
        "pose_detector": None,
        "evaluator": None,
        "last_frame_rgb": None,
        "selected_exercise_id": None,
        "active_exercise_id": None,
        "active_condition": None,
        "saved_signature": None,
        "patient_name": "Demo Patient",
        "age": 28,
        "injury": "knee pain",
        # Notification toast queue
        "toast_message": None,
        "toast_icon": None,
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)

    try:
        current_camera_index = int(st.session_state.get("camera_index", 0))
    except (TypeError, ValueError):
        current_camera_index = 0
    if current_camera_index not in range(5):
        st.session_state["camera_index"] = 0


# ─── Camera helpers ────────────────────────────────────────────────────────────

def open_camera(index: int):
    """Try to open the webcam with multiple backends for reliability."""
    backends = []
    if hasattr(cv2, "CAP_DSHOW"):
        backends.append(cv2.CAP_DSHOW)
    if hasattr(cv2, "CAP_MSMF"):
        backends.append(cv2.CAP_MSMF)
    backends.append(None)  # default backend

    for backend in backends:
        try:
            cap = (
                cv2.VideoCapture(index, backend)
                if backend is not None
                else cv2.VideoCapture(index)
            )
            if cap.isOpened():
                # Set resolution for better performance
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                cap.set(cv2.CAP_PROP_FPS, 30)
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                return cap, index
            cap.release()
        except Exception:
            pass

    return None, index


def release_session_resources() -> None:
    cap = st.session_state.pop("camera_capture", None)
    if cap is not None:
        try:
            cap.release()
        except Exception:
            pass

    detector = st.session_state.pop("pose_detector", None)
    if detector is not None:
        close_fn = getattr(detector, "close", None)
        if callable(close_fn):
            try:
                close_fn()
            except Exception:
                pass

    st.session_state["evaluator"] = None
    st.session_state["camera_active_id"] = None


# ─── Session timing ────────────────────────────────────────────────────────────

def session_elapsed_seconds() -> int:
    started_at = st.session_state.get("session_started_at")
    if started_at is None:
        return 0

    paused_seconds = float(st.session_state.get("paused_seconds", 0.0))
    if st.session_state.get("paused", False):
        pause_started_at = st.session_state.get("pause_started_at")
        if pause_started_at is not None:
            return int(max(0.0, pause_started_at - started_at - paused_seconds))

    return int(max(0.0, time.time() - started_at - paused_seconds))


# ─── Session lifecycle ─────────────────────────────────────────────────────────

def fail_session(message: str, level: str = "error") -> None:
    release_session_resources()
    st.session_state["running"] = False
    st.session_state["paused"] = False
    st.session_state["pause_started_at"] = None
    st.session_state["feedback"] = message
    st.session_state["feedback_level"] = level
    st.session_state["active_exercise_id"] = None
    st.session_state["active_condition"] = None


def start_session(exercise: dict, condition: str) -> bool:
    if not exercise:
        st.session_state["feedback"] = "Select an exercise before starting."
        st.session_state["feedback_level"] = "warning"
        return False

    release_session_resources()

    requested_camera = int(st.session_state.get("camera_index", default_camera_index()))
    cap, active_camera_id = open_camera(requested_camera)

    if cap is None:
        # Try camera index 0 as fallback
        if requested_camera != 0:
            cap, active_camera_id = open_camera(0)

    if cap is None:
        st.session_state["feedback"] = (
            "Could not open the webcam. Make sure no other app is using it, "
            "then try a different Camera Index in Settings."
        )
        st.session_state["feedback_level"] = "error"
        return False

    try:
        detector = PoseDetector()
    except Exception as exc:
        cap.release()
        st.session_state["feedback"] = f"Pose tracker failed to load: {exc}"
        st.session_state["feedback_level"] = "error"
        return False

    st.session_state.update(
        {
            "running": True,
            "paused": False,
            "session_started_at": time.time(),
            "paused_seconds": 0.0,
            "pause_started_at": None,
            "reps": 0,
            "score": 0,
            "stage": "ready",
            "feedback": "Tracking started — keep your movement controlled.",
            "feedback_level": "info",
            "camera_capture": cap,
            "camera_active_id": active_camera_id,
            "pose_detector": detector,
            "evaluator": ExerciseEvaluator(),
            "last_frame_rgb": None,
            "saved_signature": None,
            "active_exercise_id": exercise["id"],
            "active_condition": condition,
        }
    )
    return True


def toggle_pause_session() -> None:
    if not st.session_state.get("running", False) and not st.session_state.get("paused", False):
        return

    if st.session_state.get("paused", False):
        pause_started_at = st.session_state.get("pause_started_at")
        if pause_started_at is not None:
            st.session_state["paused_seconds"] = float(
                st.session_state.get("paused_seconds", 0.0)
            ) + max(0.0, time.time() - pause_started_at)
        st.session_state["paused"] = False
        st.session_state["pause_started_at"] = None
        st.session_state["feedback"] = "Tracking resumed — keep going!"
        st.session_state["feedback_level"] = "info"
    else:
        st.session_state["paused"] = True
        st.session_state["pause_started_at"] = time.time()
        st.session_state["feedback"] = "Session paused. Press Resume when ready."
        st.session_state["feedback_level"] = "info"


def stop_and_save_session(
    tracker: ProgressTracker,
    name: str,
    age: int,
    condition: str,
    exercise: dict | None,
) -> None:
    if not (st.session_state.get("running", False) or st.session_state.get("paused", False)):
        return

    reps = int(st.session_state.get("reps", 0))
    score = int(st.session_state.get("score", 0))

    if exercise and (reps > 0 or score > 0):
        signature = (name, condition, exercise["id"], reps, score)
        if st.session_state.get("saved_signature") != signature:
            tracker.save_session(
                user_name=name,
                age=age,
                condition=condition,
                exercise_id=exercise["id"],
                exercise_name=exercise["name"],
                reps=reps,
                score=score,
            )
            st.session_state["saved_signature"] = signature
            st.session_state["feedback"] = f"Session saved! {reps} reps at {score}% accuracy."
            st.session_state["feedback_level"] = "success"
            st.session_state["toast_message"] = f"✅ Session saved — {reps} reps, {score}% accuracy"
            st.session_state["toast_icon"] = "✅"
        else:
            st.session_state["feedback"] = "This session is already saved."
            st.session_state["feedback_level"] = "info"
    else:
        st.session_state["feedback"] = "No completed reps detected yet — nothing was saved."
        st.session_state["feedback_level"] = "warning"

    release_session_resources()
    st.session_state.update(
        {
            "running": False,
            "paused": False,
            "pause_started_at": None,
            "active_exercise_id": None,
            "active_condition": None,
        }
    )


def reset_session(
    message: str = "Session reset. Select an exercise and press Start.",
    level: str = "info",
) -> None:
    release_session_resources()
    st.session_state.update(
        {
            "running": False,
            "paused": False,
            "session_started_at": None,
            "paused_seconds": 0.0,
            "pause_started_at": None,
            "reps": 0,
            "score": 0,
            "stage": "ready",
            "feedback": message,
            "feedback_level": level,
            "last_frame_rgb": None,
            "active_exercise_id": None,
            "active_condition": None,
            "saved_signature": None,
        }
    )


def motivation_hint(score: int, running: bool, paused: bool, reps: int) -> str:
    if paused:
        return "Session paused. Press Resume when ready."
    if running and reps == 0:
        return "Get into position — the AI is watching for your movement."
    if running and score >= 88:
        return "You're on fire! Keep that form."
    if running and score >= 75:
        return "Keep going 💪 — consistency is key."
    if running:
        return "Small corrections now prevent pain later."
    return "Press Start Session when you are ready."


# ─── Live fragments ────────────────────────────────────────────────────────────

@st.fragment(run_every=0.1)
def live_camera_fragment(exercise: dict | None, feedback_engine: FeedbackEngine) -> None:
    frame_slot = st.empty()
    caption_slot = st.empty()

    if not exercise:
        frame_slot.info("Select an exercise from the Patient Profile panel to begin.")
        return

    running = bool(st.session_state.get("running", False))
    paused = bool(st.session_state.get("paused", False))

    if not running:
        last_frame = st.session_state.get("last_frame_rgb")
        if last_frame is not None:
            frame_slot.image(last_frame, channels="RGB", use_container_width=True)
            caption_slot.caption("Session complete — press Start Session for another round.")
        else:
            frame_slot.info("📷 Press **Start Session** to open the live camera feed.")
        return

    if paused:
        last_frame = st.session_state.get("last_frame_rgb")
        if last_frame is not None:
            frame_slot.image(last_frame, channels="RGB", use_container_width=True)
        else:
            frame_slot.info("Session paused.")
        caption_slot.caption("⏸ Session paused — press Resume to continue.")
        return

    cap = st.session_state.get("camera_capture")
    detector = st.session_state.get("pose_detector")
    evaluator = st.session_state.get("evaluator")

    if cap is None or detector is None or evaluator is None:
        frame_slot.error("Camera is not ready. Press Start Session again.")
        return

    # Drain stale buffer frames (grab without decode)
    for _ in range(2):
        cap.grab()

    ok, frame = cap.read()
    if not ok or frame is None:
        fail_session("Lost connection to the webcam. Press Start Session to reconnect.")
        frame_slot.error("⚠️ Webcam disconnected. Press Start Session to reconnect.")
        return

    # Mirror the frame so it feels natural
    frame = cv2.flip(frame, 1)

    results = detector.process(frame)
    landmarks = detector.landmarks(results)
    annotated = detector.draw(frame, results)
    metrics = evaluator.evaluate(exercise["id"], landmarks)
    feedback = feedback_engine.generate(exercise["id"], metrics)
    feedback_level = feedback_engine.feedback_level(metrics)

    # Overlay HUD on the frame
    annotated = _draw_hud(annotated, metrics, exercise)

    rgb_frame = frame_to_rgb(annotated)
    st.session_state["reps"] = metrics["reps"]
    st.session_state["score"] = metrics["score"]
    st.session_state["stage"] = metrics["stage"]
    st.session_state["feedback"] = feedback
    st.session_state["feedback_level"] = feedback_level
    st.session_state["last_frame_rgb"] = rgb_frame

    frame_slot.image(rgb_frame, channels="RGB", use_container_width=True)

    cam_id = st.session_state.get("camera_active_id", st.session_state.get("camera_index", 0))
    pose_status = "🟢 Pose detected" if metrics.get("pose_detected") else "🔴 No pose"
    caption_slot.caption(f"Camera {cam_id} · {pose_status} · {feedback_engine.status_label(metrics.get('score', 0))}")


def _draw_hud(frame, metrics: dict, exercise: dict) -> object:
    """Draw a heads-up display overlay on the camera frame."""
    h, w = frame.shape[:2]
    reps = metrics.get("reps", 0)
    goal = int(exercise.get("goal_reps", 10))
    score = metrics.get("score", 0)
    stage = metrics.get("stage", "ready")
    pose_detected = metrics.get("pose_detected", False)

    # Semi-transparent top bar
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (w, 70), (15, 23, 42), -1)
    cv2.addWeighted(overlay, 0.72, frame, 0.28, 0, frame)

    # Reps counter
    rep_text = f"REPS  {reps}/{goal}"
    cv2.putText(frame, rep_text, (18, 44), cv2.FONT_HERSHEY_DUPLEX, 1.1, (255, 255, 255), 2, cv2.LINE_AA)

    # Score
    score_color = (34, 197, 94) if score >= 75 else (245, 158, 11) if score >= 50 else (239, 68, 68)
    score_text = f"SCORE  {score}%"
    cv2.putText(frame, score_text, (w // 2 - 80, 44), cv2.FONT_HERSHEY_DUPLEX, 1.1, score_color, 2, cv2.LINE_AA)

    # Stage badge (top right)
    stage_label = stage.upper()
    (tw, th), _ = cv2.getTextSize(stage_label, cv2.FONT_HERSHEY_SIMPLEX, 0.65, 2)
    cv2.putText(frame, stage_label, (w - tw - 18, 44), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (125, 211, 252), 2, cv2.LINE_AA)

    # Pose detection indicator (bottom left)
    if not pose_detected:
        cv2.rectangle(frame, (0, h - 44), (w, h), (239, 68, 68, 180), -1)
        cv2.putText(
            frame,
            "  No pose detected — step back so your full body is visible",
            (10, h - 14),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.58,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )

    # Rep completion flash
    if reps > 0 and reps == goal:
        cv2.rectangle(frame, (0, 0), (w, h), (34, 197, 94), 6)
        cv2.putText(
            frame,
            f"  GOAL REACHED!  {reps} REPS",
            (w // 2 - 160, h // 2),
            cv2.FONT_HERSHEY_DUPLEX,
            1.2,
            (34, 197, 94),
            3,
            cv2.LINE_AA,
        )

    return frame


@st.fragment(run_every=0.15)
def live_status_fragment(exercise: dict | None) -> None:
    score = int(st.session_state.get("score", 0))
    reps = int(st.session_state.get("reps", 0))
    goal = int(exercise.get("goal_reps", 10)) if exercise else 10
    elapsed_seconds = session_elapsed_seconds()
    hint = motivation_hint(
        score=score,
        running=bool(st.session_state.get("running", False)),
        paused=bool(st.session_state.get("paused", False)),
        reps=reps,
    )

    feedback_box(
        st.session_state.get("feedback", ""),
        st.session_state.get("feedback_level", "info"),
        hint=hint,
    )

    with st.container(border=True):
        st.markdown('<div class="panel-title">Live Progress</div>', unsafe_allow_html=True)
        render_progress_metrics(
            reps=reps,
            goal=goal,
            score=score,
            elapsed_seconds=elapsed_seconds,
            paused=bool(st.session_state.get("paused", False)),
        )


# ─── Main app ─────────────────────────────────────────────────────────────────

def main() -> None:
    init_state()
    engine = exercise_engine()
    tracker = progress_tracker()
    feedback_engine = FeedbackEngine()

    # Show toast notifications
    toast_msg = st.session_state.pop("toast_message", None)
    if toast_msg:
        st.toast(toast_msg)

    render_header()

    # ── Patient profile ──────────────────────────────────────────────────────
    with st.container(border=True):
        name, age, injury, condition, exercise = patient_panel(engine)

    st.session_state["patient_name"] = safe_text(name, "Demo Patient")
    st.session_state["age"] = age
    st.session_state["injury"] = injury

    # Reset if exercise changed mid-session
    if (st.session_state.get("running") or st.session_state.get("paused")) and exercise:
        active_id = st.session_state.get("active_exercise_id")
        if active_id and exercise["id"] != active_id:
            reset_session("Exercise changed — session reset.", level="info")

    # ── Exercise banner ──────────────────────────────────────────────────────
    session_status = (
        "Paused"
        if st.session_state.get("paused")
        else "Live"
        if st.session_state.get("running")
        else "Ready"
    )
    exercise_banner(condition, exercise, session_status=session_status)

    # ── Session controls ─────────────────────────────────────────────────────
    with st.container(border=True):
        st.markdown('<div class="panel-title">Session Controls</div>', unsafe_allow_html=True)
        start_pressed, pause_pressed, stop_pressed, reset_pressed = render_session_controls(
            is_running=bool(st.session_state.get("running", False)),
            is_paused=bool(st.session_state.get("paused", False)),
            camera_allowed=bool(st.session_state.get("camera_allowed", True)),
        )

    # Handle button presses — order matters
    if reset_pressed:
        reset_session()
        st.rerun()
    elif stop_pressed:
        stop_and_save_session(tracker, name, age, condition, exercise)
        st.rerun()
    elif pause_pressed:
        toggle_pause_session()
        st.rerun()
    elif start_pressed:
        if st.session_state.get("paused", False):
            toggle_pause_session()
        else:
            success = start_session(exercise, condition)
            if not success:
                st.rerun()
        st.rerun()

    # ── Main layout ──────────────────────────────────────────────────────────
    left_col, right_col = st.columns([1.65, 1.0], gap="large")

    with left_col:
        with st.container(border=True):
            st.markdown('<div class="panel-title">📷 Live Camera Feed</div>', unsafe_allow_html=True)
            live_camera_fragment(exercise, feedback_engine)

    with right_col:
        with st.container(border=True):
            reference = reference_gif_for(exercise, condition)
            reference_card(reference, exercise, condition)
        with st.container(border=True):
            exercise_card(exercise)

    # ── Live status (feedback + metrics) ────────────────────────────────────
    live_status_fragment(exercise)

    # ── Session history ──────────────────────────────────────────────────────
    with st.expander("📊 Session History", expanded=False):
        history = tracker.history(st.session_state["patient_name"])
        render_history(history)


if __name__ == "__main__":
    main()
