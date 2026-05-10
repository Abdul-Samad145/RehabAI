# RehabAI - AI Physiotherapy & Rehabilitation Coach

RehabAI is a demo-ready hackathon project that uses webcam pose tracking to guide rehabilitation exercises in real time. It recommends exercises from a rule-based condition engine, evaluates movement with joint-angle logic, counts repetitions, scores performance, and stores recovery progress.

## Features

- Patient input for name, age, and injury description
- Rule-based injury classification: knee pain, shoulder injury, back pain, post-surgery recovery
- Personalized exercise recommendations from `config/exercises.json`
- OpenCV webcam feed with MediaPipe Pose skeleton overlay
- Joint-angle evaluation for squats, step-ups, arm raises, wall push-ups, posture drills, and recovery movements
- Live repetition counting, scoring, and correction messages
- SQLite progress tracking with history table and Matplotlib improvement chart
- Modular production-style architecture

## System Flow

```text
User Input -> Exercise Engine -> Pose Detection -> Evaluation Engine -> Feedback Engine -> Progress Tracker
```

## Project Structure

```text
RehabAI/
  app.py
  requirements.txt
  README.md
  config/
    exercises.json
  core/
    pose_detector.py
    exercise_engine.py
    evaluator.py
    feedback_engine.py
    tracker.py
  utils/
    angle_utils.py
    helpers.py
  data/
    sessions.db
  ui/
    dashboard.py
```

## Setup

Python 3.10+ is required.

```bash
cd RehabAI
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

On macOS/Linux:

```bash
cd RehabAI
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

If your webcam is not camera `0`, set:

```bash
set REHABAI_CAMERA_INDEX=1
streamlit run app.py
```

On first camera use, RehabAI downloads the official lightweight MediaPipe pose landmarker model to `data/pose_landmarker_lite.task`. Keep that file in place for offline demos.

## Demo Script

1. Enter a patient name and injury such as `knee pain after running`.
2. RehabAI classifies the condition and recommends exercises.
3. Select `Assisted Squat`.
4. Click `Start / Resume Session`.
5. Stand in the camera view and perform controlled squats.
6. Watch the live skeleton overlay, repetition counter, score, and AI correction messages.
7. Click `Stop & Save Session` to store the recovery data.
8. Review the progress table and score chart.

## Safety Note

This project is a hackathon prototype and does not replace professional medical advice. Patients should follow clinician guidance, especially after surgery or when pain increases.
