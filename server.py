"""
Flask server for RehabAI - serves custom HTML/CSS and provides REST/WebSocket API
"""
from __future__ import annotations

import base64
import json
import time
from pathlib import Path

import cv2
import numpy as np
from flask import Flask, jsonify, render_template, request, send_from_directory
from flask_cors import CORS
from flask_socketio import SocketIO, emit

from core.evaluator import ExerciseEvaluator
from core.exercise_engine import ExerciseEngine
from core.feedback_engine import FeedbackEngine
from core.pose_detector import PoseDetector
from core.tracker import ProgressTracker
from assets.gifs.gifs import reference_gif_for
from utils.helpers import CONFIG_DIR, DATA_DIR, ensure_directories

ensure_directories()

app = Flask(__name__, static_folder=".", template_folder=".")
app.config["SECRET_KEY"] = "rehabai-secret-2024"
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

# Global singletons
exercise_engine = ExerciseEngine(CONFIG_DIR / "exercises.json")
progress_tracker = ProgressTracker(DATA_DIR / "sessions.db")
feedback_engine = FeedbackEngine()

# Session state (in production, use Redis or similar)
sessions = {}


@app.route("/")
def index():
    """Serve the main HTML page"""
    return send_from_directory(".", "index.html")


@app.route("/intake")
def intake():
    """Serve the patient intake form"""
    return send_from_directory(".", "patient-form.html")


@app.route("/style.css")
def styles():
    """Serve the CSS file"""
    return send_from_directory(".", "style.css")


@app.route("/app.js")
def app_js():
    """Serve the JavaScript file"""
    return send_from_directory(".", "app.js")


@app.route("/patient-form.css")
def patient_form_css():
    """Serve the patient form CSS"""
    return send_from_directory(".", "patient-form.css")


@app.route("/patient-form.js")
def patient_form_js():
    """Serve the patient form JS"""
    return send_from_directory(".", "patient-form.js")


@app.route("/assets/js/<path:filename>")
def assets_js(filename):
    """Serve JS assets"""
    return send_from_directory("assets/js", filename)


@app.route("/api/exercises", methods=["GET"])
def get_exercises():
    """Get exercise plan for a given injury/condition"""
    injury = request.args.get("injury", "knee pain")
    condition, plan = exercise_engine.get_plan(injury)
    return jsonify({"condition": condition, "exercises": plan})


@app.route("/api/exercise/<exercise_id>", methods=["GET"])
def get_exercise(exercise_id):
    """Get details for a specific exercise"""
    try:
        exercise = exercise_engine.find_exercise(exercise_id)
        return jsonify(exercise)
    except KeyError:
        return jsonify({"error": "Exercise not found"}), 404


@app.route("/api/exercise/<exercise_id>/gif", methods=["GET"])
def get_exercise_gif(exercise_id):
    """Get reference GIF for an exercise"""
    try:
        exercise = exercise_engine.find_exercise(exercise_id)
        gif_data = reference_gif_for(exercise)
        if gif_data and "url" in gif_data:
            return jsonify({"url": gif_data["url"]})
        else:
            return jsonify({"url": "https://upload.wikimedia.org/wikipedia/commons/0/05/Knee_extension-CDC_strength_training_for_older_adults.gif"})
    except KeyError:
        return jsonify({"error": "Exercise not found"}), 404


@app.route("/api/history", methods=["GET"])
def get_history():
    """Get session history for a user"""
    user_name = request.args.get("user", None)
    history = progress_tracker.history(user_name)
    return jsonify(history.to_dict(orient="records"))


@app.route("/api/session/save", methods=["POST"])
def save_session():
    """Save a completed session"""
    data = request.json
    progress_tracker.save_session(
        user_name=data["user_name"],
        age=data["age"],
        condition=data["condition"],
        exercise_id=data["exercise_id"],
        exercise_name=data["exercise_name"],
        reps=data["reps"],
        score=data["score"],
    )
    return jsonify({"status": "saved"})


# ─── WebSocket events for real-time pose tracking ─────────────────────────────


@socketio.on("connect")
def handle_connect():
    """Client connected"""
    print(f"Client connected: {request.sid}")
    emit("connected", {"sid": request.sid})


@socketio.on("disconnect")
def handle_disconnect():
    """Client disconnected - clean up resources"""
    sid = request.sid
    print(f"Client disconnected: {sid}")
    if sid in sessions:
        session = sessions[sid]
        if "detector" in session:
            try:
                session["detector"].close()
            except Exception:
                pass
        del sessions[sid]


@socketio.on("start_session")
def handle_start_session(data):
    """Initialize pose detector and evaluator for a session"""
    sid = request.sid
    exercise_id = data.get("exercise_id")
    
    if not exercise_id:
        emit("error", {"message": "No exercise_id provided"})
        return
    
    try:
        detector = PoseDetector()
        evaluator = ExerciseEvaluator()
        
        sessions[sid] = {
            "detector": detector,
            "evaluator": evaluator,
            "exercise_id": exercise_id,
            "started_at": time.time(),
            "paused_seconds": 0.0,
            "pause_started_at": None,
        }
        
        emit("session_started", {"exercise_id": exercise_id})
        print(f"Session started for {sid}: {exercise_id}")
    except Exception as e:
        emit("error", {"message": f"Failed to start session: {str(e)}"})


@socketio.on("stop_session")
def handle_stop_session():
    """Stop and clean up session"""
    sid = request.sid
    if sid in sessions:
        session = sessions[sid]
        if "detector" in session:
            try:
                session["detector"].close()
            except Exception:
                pass
        sessions.pop(sid, None)
        emit("session_stopped", {})
        print(f"Session stopped for {sid}")
    else:
        emit("session_stopped", {})


@socketio.on("process_frame")
def handle_process_frame(data):
    """Process a video frame and return pose analysis"""
    sid = request.sid
    
    if sid not in sessions:
        emit("error", {"message": "No active session. Call start_session first."})
        return
    
    session = sessions[sid]
    detector = session["detector"]
    evaluator = session["evaluator"]
    exercise_id = session["exercise_id"]
    
    try:
        # Decode base64 image
        img_data = data["frame"].split(",")[1] if "," in data["frame"] else data["frame"]
        img_bytes = base64.b64decode(img_data)
        nparr = np.frombuffer(img_bytes, np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if frame is None:
            emit("error", {"message": "Failed to decode frame"})
            return
        
        # Process pose
        results = detector.process(frame)
        landmarks = detector.landmarks(results)
        
        # Evaluate exercise
        metrics = evaluator.evaluate(exercise_id, landmarks)
        feedback = feedback_engine.generate(exercise_id, metrics)
        feedback_level = feedback_engine.feedback_level(metrics)
        
        # Draw skeleton on frame
        annotated = detector.draw(frame, results)
        
        # Encode annotated frame back to base64
        _, buffer = cv2.imencode(".jpg", annotated, [cv2.IMWRITE_JPEG_QUALITY, 85])
        annotated_b64 = base64.b64encode(buffer).decode("utf-8")
        
        # Send results back
        emit("frame_processed", {
            "frame": f"data:image/jpeg;base64,{annotated_b64}",
            "metrics": metrics,
            "feedback": feedback,
            "feedback_level": feedback_level,
        })
        
    except Exception as e:
        emit("error", {"message": f"Frame processing error: {str(e)}"})


if __name__ == "__main__":
    print("=" * 60)
    print("RehabAI Server Starting...")
    print("=" * 60)
    print("Open your browser to: http://localhost:5000")
    print("=" * 60)
    socketio.run(app, host="0.0.0.0", port=5000, debug=True, allow_unsafe_werkzeug=True)
