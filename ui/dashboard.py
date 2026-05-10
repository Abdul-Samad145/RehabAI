from __future__ import annotations

from html import escape

import cv2
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from utils.helpers import camera_index as default_camera_index


def inject_styles() -> None:
    st.markdown(
        """
        <style>
        .main {
            background: linear-gradient(180deg, #f6fbff 0%, #eef5f9 100%);
        }
        .block-container {
            padding-top: 1.05rem;
            padding-bottom: 2rem;
            max-width: 1520px;
        }
        html, body, [class*="css"] {
            font-family: Inter, "Segoe UI", -apple-system, BlinkMacSystemFont, sans-serif;
        }
        [data-testid="stMetricValue"] {
            font-size: 1.7rem;
            color: #0f172a;
        }
        [data-testid="stMetricLabel"] {
            font-size: 0.88rem;
            color: #475569;
        }
        [data-testid="stButton"] button {
            border-radius: 999px;
            border: 1px solid rgba(148, 163, 184, 0.24);
            font-weight: 700;
            padding-top: 0.62rem;
            padding-bottom: 0.62rem;
        }
        [data-testid="stButton"] button[kind="primary"] {
            background: linear-gradient(180deg, #0f766e 0%, #115e59 100%);
            border-color: #0f766e;
        }
        [data-testid="stButton"] button[kind="primary"]:hover {
            background: linear-gradient(180deg, #115e59 0%, #0f766e 100%);
        }
        [data-testid="stTextInput"] input,
        [data-testid="stNumberInput"] input,
        [data-testid="stSelectbox"] div[role="combobox"] {
            border-radius: 12px;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] {
            border: 1px solid rgba(148, 163, 184, 0.24);
            border-radius: 18px;
            background: #ffffff;
            box-shadow: 0 14px 32px rgba(15, 23, 42, 0.07);
        }
        .rehab-banner {
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            gap: 1rem;
            padding: 1rem 1.1rem;
            margin-bottom: 0.9rem;
            border: 1px solid rgba(148, 163, 184, 0.18);
            border-radius: 18px;
            background: linear-gradient(180deg, #ffffff 0%, #f8fbff 100%);
            box-shadow: 0 12px 28px rgba(15, 23, 42, 0.06);
        }
        .rehab-kicker {
            font-size: 0.78rem;
            text-transform: uppercase;
            color: #0f766e;
            font-weight: 800;
        }
        .rehab-title {
            margin: 0.15rem 0 0.25rem;
            font-size: 1.45rem;
            line-height: 1.25;
            color: #0f172a;
            font-weight: 800;
        }
        .rehab-meta {
            color: #475569;
            font-size: 0.95rem;
            line-height: 1.45;
        }
        .rehab-chip {
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
            border-radius: 999px;
            padding: 0.45rem 0.78rem;
            font-size: 0.8rem;
            font-weight: 800;
            white-space: nowrap;
        }
        .rehab-chip-ready { background: #eff6ff; color: #1d4ed8; }
        .rehab-chip-live  { background: #ecfdf3; color: #166534; animation: livePulse 1.8s ease-in-out infinite; }
        .rehab-chip-paused { background: #fffbeb; color: #b45309; }
        .rehab-chip-idle  { background: #f8fafc; color: #334155; }
        @keyframes livePulse {
            0%, 100% { box-shadow: 0 0 0 0 rgba(22, 163, 74, 0.4); }
            50%       { box-shadow: 0 0 0 6px rgba(22, 163, 74, 0); }
        }
        .panel-title {
            font-size: 1rem;
            font-weight: 800;
            color: #0f172a;
            margin: 0 0 0.45rem;
        }
        .panel-subtle {
            color: #64748b;
            font-size: 0.92rem;
            line-height: 1.45;
        }
        .exercise-card {
            padding: 0.2rem 0;
        }
        .exercise-name {
            font-size: 1.05rem;
            font-weight: 800;
            color: #0f172a;
            margin-bottom: 0.25rem;
        }
        .exercise-meta {
            color: #475569;
            font-size: 0.92rem;
            line-height: 1.45;
        }
        .exercise-safety {
            margin-top: 0.65rem;
            padding-top: 0.65rem;
            border-top: 1px solid rgba(148, 163, 184, 0.18);
        }
        .feedback {
            border-left: 5px solid #2563eb;
            border-radius: 18px;
            padding: 1rem 1.1rem;
            font-weight: 600;
            box-shadow: 0 12px 28px rgba(15, 23, 42, 0.05);
            margin-bottom: 0.75rem;
        }
        .feedback-title {
            font-size: 0.78rem;
            text-transform: uppercase;
            margin-bottom: 0.32rem;
            opacity: 0.9;
        }
        .feedback-text {
            font-size: 1rem;
            line-height: 1.45;
        }
        .feedback-hint {
            margin-top: 0.42rem;
            font-size: 0.92rem;
            font-weight: 700;
            opacity: 0.92;
        }
        .feedback-info    { border-left-color: #2563eb; background: #eff6ff; color: #172554; }
        .feedback-success { border-left-color: #16a34a; background: #f0fdf4; color: #14532d; }
        .feedback-warning { border-left-color: #d97706; background: #fffbeb; color: #78350f; }
        .feedback-error   { border-left-color: #dc2626; background: #fef2f2; color: #7f1d1d; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def format_duration(seconds: int | float | None) -> str:
    total = max(0, int(seconds or 0))
    minutes, secs = divmod(total, 60)
    return f"{minutes:02d}:{secs:02d}"


def body_region_label(condition: str | None) -> str:
    condition = (condition or "").lower()
    if "knee" in condition:
        return "Knee Rehabilitation"
    if "shoulder" in condition:
        return "Shoulder Rehabilitation"
    if "back" in condition:
        return "Back Rehabilitation"
    if "surgery" in condition:
        return "Post-Surgery Rehabilitation"
    return "Rehabilitation"


def render_camera_settings() -> None:
    st.caption("Camera access")
    camera_allowed = bool(st.session_state.get("camera_allowed", True))
    permission_chosen = bool(st.session_state.get("camera_permission_chosen", True))

    if camera_allowed:
        st.success("✅ Camera access is enabled.")
    else:
        st.warning("⚠️ Camera access is blocked. Click Allow to enable.")

    allow_col, block_col = st.columns(2)
    if allow_col.button(
        "Allow",
        type="primary",
        key="settings_camera_allow",
        use_container_width=True,
    ):
        st.session_state["camera_allowed"] = True
        st.session_state["camera_permission_chosen"] = True
        st.session_state["feedback"] = "Camera access enabled. Press Start Session."
        st.session_state["feedback_level"] = "success"
        st.rerun()

    if block_col.button(
        "Block",
        key="settings_camera_block",
        use_container_width=True,
    ):
        st.session_state["camera_allowed"] = False
        st.session_state["camera_permission_chosen"] = True
        st.session_state["feedback"] = "Camera blocked. Click Allow in Settings to re-enable."
        st.session_state["feedback_level"] = "warning"
        st.rerun()

    st.divider()
    st.caption("Camera index (0 = built-in webcam, 1+ = external)")
    current_camera_index = int(st.session_state.get("camera_index", default_camera_index()))
    if current_camera_index not in range(5):
        st.session_state["camera_index"] = 0

    st.selectbox(
        "Camera index",
        options=[0, 1, 2, 3, 4],
        index=current_camera_index,
        key="camera_index",
        help="0 = built-in webcam. Try 1 or 2 if the default doesn't work.",
    )


def render_header() -> None:
    title_col, settings_col = st.columns([1, 0.22])
    with title_col:
        st.title("🏥 RehabAI")
        st.caption("AI-powered physiotherapy coach — real-time pose analysis & rep counting")
    with settings_col:
        with st.popover("⚙️ Settings", use_container_width=True):
            render_camera_settings()


def patient_panel(engine) -> tuple[str, int, str, str, dict | None]:
    st.markdown('<div class="panel-title">Patient Profile</div>', unsafe_allow_html=True)
    col1, col2 = st.columns([2, 1])
    name = col1.text_input("Patient name", value=st.session_state.get("patient_name", "Demo Patient"))
    age = col2.number_input("Age", min_value=5, max_value=100, value=int(st.session_state.get("age", 28)))
    injury = st.text_input(
        "Body area or symptom",
        value=st.session_state.get("injury", "knee pain"),
        placeholder="e.g. knee pain, shoulder injury, back pain, post-surgery",
    )

    condition, plan = engine.get_plan(injury)
    st.caption(f"🎯 Detected focus: **{body_region_label(condition)}**")

    if not plan:
        st.warning("No exercise plan found. Try describing the body area more specifically.")
        st.session_state["selected_exercise_id"] = None
        return name, int(age), injury, condition, None

    labels = {f"{item['name']} — {item['difficulty']}": item for item in plan}
    preferred_id = st.session_state.get("selected_exercise_id")
    default_index = next((i for i, item in enumerate(plan) if item["id"] == preferred_id), 0)
    selected_label = st.selectbox("Exercise", options=list(labels.keys()), index=default_index)
    selected = labels.get(selected_label)
    st.session_state["selected_exercise_id"] = selected["id"] if selected else None
    return name, int(age), injury, condition, selected


def exercise_banner(condition: str | None, exercise: dict | None, session_status: str = "Ready") -> None:
    region = body_region_label(condition)
    if exercise:
        title = f"{region} — {exercise['name']}"
        meta = (
            f"Target joint: {exercise['target_joint']}  ·  "
            f"{exercise['difficulty']}  ·  "
            f"Goal: {int(exercise.get('goal_reps', 10))} reps"
        )
    else:
        title = region
        meta = "Select an exercise to begin."

    chip_class = "rehab-chip-idle"
    chip_icon = "⚪"
    if session_status.lower() == "live":
        chip_class = "rehab-chip-live"
        chip_icon = "🟢"
    elif session_status.lower() == "paused":
        chip_class = "rehab-chip-paused"
        chip_icon = "⏸"
    elif session_status.lower() == "ready":
        chip_class = "rehab-chip-ready"
        chip_icon = "🔵"

    st.markdown(
        f"""
        <div class="rehab-banner">
          <div>
            <div class="rehab-kicker">{escape(region)}</div>
            <div class="rehab-title">{escape(title)}</div>
            <div class="rehab-meta">{escape(meta)}</div>
          </div>
          <div class="rehab-chip {chip_class}">{chip_icon} {escape(session_status)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def exercise_card(exercise: dict | None) -> None:
    st.markdown('<div class="panel-title">Exercise Details</div>', unsafe_allow_html=True)
    if not exercise:
        st.info("No exercise selected.")
        return

    difficulty_color = {
        "Beginner": "#16a34a",
        "Intermediate": "#d97706",
        "Advanced": "#dc2626",
    }.get(exercise.get("difficulty", "Beginner"), "#475569")

    st.markdown(
        f"""
        <div class="exercise-card">
          <div class="exercise-name">{escape(exercise['name'])}</div>
          <div class="exercise-meta">{escape(exercise['description'])}</div>
          <div class="exercise-meta" style="margin-top: 0.65rem;">
            <strong>Target:</strong> {escape(str(exercise['target_joint']))}<br>
            <strong>Difficulty:</strong>
              <span style="color:{difficulty_color}; font-weight:800;">
                {escape(str(exercise['difficulty']))}
              </span><br>
            <strong>Goal:</strong> {int(exercise.get('goal_reps', 10))} reps
          </div>
          <div class="exercise-meta exercise-safety">
            ⚠️ <strong>Safety:</strong> {escape(exercise['safety_notes'])}
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def reference_card(reference: dict | None, exercise: dict | None, condition: str | None) -> None:
    st.markdown('<div class="panel-title">Reference Movement</div>', unsafe_allow_html=True)
    if not reference:
        st.info("No reference movement found.")
        return

    st.image(reference["url"], use_container_width=True)
    details = reference.get("label", "Reference movement")
    if exercise:
        st.markdown(
            f"""
            <div class="panel-subtle">
              <strong>{escape(details)}</strong><br>
              Matched to {escape(body_region_label(condition))}
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f'<div class="panel-subtle"><strong>{escape(details)}</strong></div>',
            unsafe_allow_html=True,
        )


def feedback_box(text: str, level: str = "info", hint: str | None = None) -> None:
    allowed_levels = {"info", "success", "warning", "error"}
    style = level if level in allowed_levels else "info"
    titles = {
        "info": "💬 Coach Guidance",
        "success": "✅ Good Posture",
        "warning": "⚠️ Form Correction",
        "error": "🔴 Reposition",
    }
    title = titles.get(style, "💬 Coach Guidance")
    hint_html = f'<div class="feedback-hint">{escape(hint)}</div>' if hint else ""

    st.markdown(
        f"""
        <div class="feedback feedback-{style}">
          <div class="feedback-title">{escape(title)}</div>
          <div class="feedback-text">{escape(text)}</div>
          {hint_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_session_controls(
    is_running: bool,
    is_paused: bool,
    camera_allowed: bool,
) -> tuple[bool, bool, bool, bool]:
    start_col, pause_col, stop_col, reset_col = st.columns([1.25, 1.0, 1.1, 0.8])

    # Start button: only disabled when actively running (not paused)
    start_disabled = is_running and not is_paused
    start_label = "▶ Resume Session" if is_paused else "▶ Start Session"

    start = start_col.button(
        start_label,
        type="primary",
        disabled=start_disabled,
        use_container_width=True,
    )
    pause = pause_col.button(
        "⏸ Pause",
        disabled=not is_running or is_paused,
        use_container_width=True,
    )
    stop = stop_col.button(
        "⏹ Stop & Save",
        disabled=not is_running and not is_paused,
        use_container_width=True,
    )
    reset = reset_col.button(
        "↺ Reset",
        use_container_width=True,
    )

    return start, pause, stop, reset


def render_progress_metrics(
    reps: int,
    goal: int,
    score: int,
    elapsed_seconds: int,
    paused: bool = False,
) -> None:
    goal = max(1, int(goal))
    reps = max(0, int(reps))
    score = max(0, min(100, int(score)))
    progress = min(1.0, reps / goal)

    metric_cols = st.columns(3)
    metric_cols[0].metric("Reps Completed", f"{reps} / {goal}")
    metric_cols[1].metric("Accuracy Score", f"{score}%")
    metric_cols[2].metric("Session Time", format_duration(elapsed_seconds))

    st.progress(progress, text=f"{reps}/{goal} reps — {int(progress * 100)}% of goal")

    if paused:
        st.caption("⏸ Session paused")
    elif reps >= goal:
        st.success(f"🎉 Goal reached! {reps} reps completed.")


def render_history(history: pd.DataFrame) -> None:
    st.markdown('<div class="panel-title">Session History</div>', unsafe_allow_html=True)
    if history.empty:
        st.caption("No saved sessions yet. Complete a session and press Stop & Save.")
        return

    display_cols = ["timestamp", "exercise_name", "reps", "score", "condition"]
    available = [c for c in display_cols if c in history.columns]
    table = history[available].copy()
    table.columns = [c.replace("_", " ").title() for c in available]
    st.dataframe(table, use_container_width=True, hide_index=True)

    if len(history) >= 2:
        chart_data = history.sort_values("timestamp").tail(15)
        fig, ax = plt.subplots(figsize=(6, 2.8))
        ax.fill_between(
            range(len(chart_data)),
            chart_data["score"].values,
            alpha=0.18,
            color="#0f766e",
        )
        ax.plot(
            range(len(chart_data)),
            chart_data["score"].values,
            marker="o",
            color="#0f766e",
            linewidth=2.2,
            markersize=5,
        )
        ax.set_ylim(0, 100)
        ax.set_ylabel("Accuracy %", fontsize=9)
        ax.set_xlabel("Session", fontsize=9)
        ax.set_xticks(range(len(chart_data)))
        ax.set_xticklabels(
            [t[:10] for t in chart_data["timestamp"].values],
            rotation=35,
            fontsize=7,
        )
        ax.grid(True, alpha=0.2, linestyle="--")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        fig.tight_layout()
        st.pyplot(fig, clear_figure=True)


def frame_to_rgb(frame):
    return cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
