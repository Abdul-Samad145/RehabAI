/**
 * RehabAI Frontend - WebSocket client for real-time pose tracking
 */

// ─── Configuration ─────────────────────────────────────────────────────────────
const SERVER_URL = window.location.origin;
const FRAME_RATE = 10; // frames per second to send to server

// ─── State ─────────────────────────────────────────────────────────────────────
let socket = null;
let videoStream = null;
let videoElement = null;
let canvasElement = null;
let ctx = null;
let isSessionActive = false;
let isPaused = false;
let frameInterval = null;
let sessionStartTime = null;
let pausedDuration = 0;
let pauseStartTime = null;

// Patient data
let patientData = null;

// Current metrics
let currentReps = 0;
let currentScore = 0;
let currentStage = "ready";
let goalReps = 10;
let currentExerciseId = null;
let currentExerciseName = "Assisted Squat";

// ─── DOM Elements ──────────────────────────────────────────────────────────────
const cameraStage = document.querySelector(".camera-stage");
const startBtn = document.querySelectorAll(".btn-green");
const pauseBtn = document.querySelectorAll(".btn-amber");
const stopBtn = document.querySelectorAll(".btn-red");
const resetBtn = document.querySelectorAll(".btn-neutral");

// HUD metrics (top of camera)
const hudStats = document.querySelectorAll(".hud-stat strong");
const repsDisplay = hudStats[0] || null;
const scoreDisplay = hudStats[1] || null;
const timerDisplay = hudStats[2] || null;

// Side panel metrics
const sideMetrics = document.querySelectorAll(".metrics-grid .metric-tile strong");
const sideRepsDisplay = sideMetrics[0] || null;
const sideScoreDisplay = sideMetrics[1] || null;
const sideTimerDisplay = sideMetrics[2] || null;

// Feedback overlay (bottom of camera)
const feedbackOverlay = document.getElementById("feedbackOverlay");
const feedbackIcon = document.getElementById("feedbackIcon");
const feedbackTitle = document.getElementById("feedbackTitle");
const feedbackCopy = document.getElementById("feedbackCopy");
const motivationText = document.getElementById("motivationText");

// ─── Initialize ────────────────────────────────────────────────────────────────
function init() {
  console.log("RehabAI initializing...");
  console.log("Server URL:", SERVER_URL);

  // Bootstrap stickman animator
  window.stickman = new StickmanAnimator("stickmanCanvas");
  window.stickman.play("posture_hold"); // default idle animation

  // Check if patient data exists
  const storedData = sessionStorage.getItem("patientData");
  if (!storedData) {
    console.log("No patient data found, redirecting to intake form...");
    window.location.href = "/intake";
    return;
  }
  
  patientData = JSON.parse(storedData);
  console.log("✅ Patient data loaded:", patientData);
  
  // Update UI with patient info
  updatePatientInfo();
  
  // Connect to WebSocket server
  socket = io(SERVER_URL);
  
  socket.on("connect", () => {
    console.log("✅ Connected to server, socket ID:", socket.id);
  });
  
  socket.on("disconnect", () => {
    console.log("❌ Disconnected from server");
    stopSession();
  });
  
  socket.on("connect_error", (error) => {
    console.error("❌ Connection error:", error);
    alert("Cannot connect to server. Make sure the Flask server is running.");
  });
  
  socket.on("error", (data) => {
    console.error("❌ Server error:", data.message);
    alert(`Error: ${data.message}`);
  });
  
  socket.on("session_started", (data) => {
    console.log("✅ Session started on server:", data);
    if (isSessionActive) {
      console.log("✅ Beginning frame capture");
      startFrameCapture();
      updateFeedback("Tracking started. Keep your movement controlled.", "success");
      updateMetrics();
    }
  });
  
  socket.on("frame_processed", (data) => {
    handleFrameResult(data);
  });
  
  // Attach button handlers
  console.log("🔘 Attaching button handlers...");
  startBtn.forEach(btn => {
    console.log("  - Start button:", btn);
    btn.addEventListener("click", handleStart);
  });
  pauseBtn.forEach(btn => btn.addEventListener("click", handlePause));
  stopBtn.forEach(btn => btn.addEventListener("click", handleStop));
  resetBtn.forEach(btn => btn.addEventListener("click", handleReset));
  
  // Create video and canvas elements
  setupVideoCanvas();
  
  // Start timer update
  setInterval(updateTimer, 100);
  
  console.log("✅ RehabAI ready");
  console.log("Click the green 'Start Session' button to begin");
}

function updatePatientInfo() {
  // Update exercise details in the side panel
  const exerciseNameEl = document.getElementById("exerciseName");
  
  // Set exercise for session
  if (patientData && patientData.exerciseId) {
    currentExerciseId = patientData.exerciseId;
    
    // Get human-readable name from stickman library if available
    if (window.STICKMAN_EXERCISES && window.STICKMAN_EXERCISES[currentExerciseId]) {
      const exData = window.STICKMAN_EXERCISES[currentExerciseId];
      currentExerciseName = exData.label;
      if (exerciseNameEl) exerciseNameEl.textContent = currentExerciseName;
    } else {
      currentExerciseName = currentExerciseId;
      if (exerciseNameEl) exerciseNameEl.textContent = currentExerciseName;
    }
  }

  // Animate the stickman for the selected exercise
  if (window.stickman) {
    window.stickman.play(currentExerciseId);
  }
}

function getConditionLabel(condition) {
  const labels = {
    "knee pain": "Knee Rehabilitation",
    "shoulder injury": "Shoulder Rehabilitation",
    "back pain": "Back Rehabilitation",
    "post-surgery recovery": "Post-Surgery Rehabilitation",
  };
  return labels[condition] || "Rehabilitation";
}

// ─── Video Setup ───────────────────────────────────────────────────────────────
function setupVideoCanvas() {
  // Create video element (hidden)
  videoElement = document.createElement("video");
  videoElement.autoplay = true;
  videoElement.playsInline = true;
  videoElement.style.display = "none";
  document.body.appendChild(videoElement);
  
  // Create canvas for display
  canvasElement = document.createElement("canvas");
  canvasElement.style.width = "100%";
  canvasElement.style.height = "100%";
  canvasElement.style.objectFit = "cover";
  canvasElement.style.borderRadius = "22px";
  ctx = canvasElement.getContext("2d");
}

// ─── Camera Access ─────────────────────────────────────────────────────────────
async function startCamera() {
  try {
    console.log("📷 Requesting camera access...");
    
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      throw new Error("Camera API not available. Ensure you are using HTTPS or localhost.");
    }
    
    videoStream = await navigator.mediaDevices.getUserMedia({
      video: true, // relaxed constraints to avoid device-specific errors
      audio: false
    });
    
    console.log("✅ Camera access granted");
    videoElement.srcObject = videoStream;
    
    // Wait for video to be ready
    await new Promise((resolve) => {
      videoElement.onloadedmetadata = () => {
        console.log(`📹 Video ready: ${videoElement.videoWidth}x${videoElement.videoHeight}`);
        canvasElement.width = videoElement.videoWidth;
        canvasElement.height = videoElement.videoHeight;
        resolve();
      };
    });
    
    // Replace SVG placeholder with canvas
    const svgPlaceholder = cameraStage.querySelector(".pose-scan");
    const scanLine = cameraStage.querySelector(".scan-line");
    const cameraBadge = cameraStage.querySelector(".camera-badge");
    const cameraStatus = cameraStage.querySelector(".camera-status");
    
    if (svgPlaceholder) svgPlaceholder.style.display = "none";
    if (scanLine) scanLine.style.display = "none";
    
    // Update badges
    if (cameraBadge) cameraBadge.textContent = "CAM 01 - Live";
    if (cameraStatus) cameraStatus.textContent = "Tracking active";
    
    cameraStage.appendChild(canvasElement);
    
    console.log("📷 Camera started successfully");
    return true;
  } catch (error) {
    console.error("❌ Camera error:", error);
    
    let errorMsg = "Could not access camera. ";
    if (error.name === "NotAllowedError") {
      errorMsg += "Please allow camera permissions in your browser settings.";
    } else if (error.name === "NotFoundError") {
      errorMsg += "No camera found. Please connect a webcam.";
    } else {
      errorMsg += error.message;
    }
    
    alert(errorMsg);
    updateFeedback(errorMsg, "error");
    return false;
  }
}

function stopCamera() {
  if (videoStream) {
    videoStream.getTracks().forEach(track => track.stop());
    videoStream = null;
  }
  if (canvasElement && canvasElement.parentNode) {
    canvasElement.parentNode.removeChild(canvasElement);
  }
  const svgPlaceholder = cameraStage.querySelector(".pose-scan");
  if (svgPlaceholder) {
    svgPlaceholder.style.display = "block";
  }
  console.log("📷 Camera stopped");
}

// ─── Session Control ───────────────────────────────────────────────────────────
async function handleStart() {
  console.log("🟢 Start button clicked");
  console.log("State:", { isSessionActive, isPaused });
  
  if (isPaused) {
    // Resume from pause
    console.log("▶️ Resuming from pause");
    isPaused = false;
    if (pauseStartTime) {
      pausedDuration += Date.now() - pauseStartTime;
      pauseStartTime = null;
    }
    startFrameCapture();
    updateFeedback("Tracking resumed. Keep going!", "success");
    return;
  }
  
  if (isSessionActive) {
    console.log("⚠️ Session already active");
    return;
  }
  
  console.log("🎬 Starting new session...");
  
  // Start new session
  const cameraOk = await startCamera();
  if (!cameraOk) {
    console.error("❌ Camera failed to start");
    return;
  }
  
  // Use exercise from patient data if available
  if (patientData && patientData.exerciseId) {
    currentExerciseId = patientData.exerciseId;
    if (window.STICKMAN_EXERCISES && window.STICKMAN_EXERCISES[currentExerciseId]) {
      currentExerciseName = window.STICKMAN_EXERCISES[currentExerciseId].label;
    } else {
      currentExerciseName = currentExerciseId;
    }
  } else if (!currentExerciseId) {
    currentExerciseId = "squat";
    currentExerciseName = "Assisted Squat";
  }
  goalReps = 10;
  
  console.log("📡 Emitting start_session to server...");
  socket.emit("start_session", { exercise_id: currentExerciseId });
  
  isSessionActive = true;
  sessionStartTime = Date.now();
  pausedDuration = 0;
  currentReps = 0;
  currentScore = 0;
  currentStage = "ready";
  
  updateFeedback("Warming up AI Pose Engine... please wait.", "info");
}

function handlePause() {
  if (!isSessionActive || isPaused) return;
  
  isPaused = true;
  pauseStartTime = Date.now();
  stopFrameCapture();
  updateFeedback("Session paused. Press Resume when ready.", "warning");
}

function handleStop() {
  if (!isSessionActive && !isPaused) return;
  
  stopSession();
  
  // Save session (use patient data)
  if (currentReps > 0 || currentScore > 0) {
    const saveData = {
      user_name: patientData ? patientData.patientName : "Demo Patient",
      age: patientData ? patientData.age : 28,
      condition: patientData ? patientData.condition : "knee pain",
      exercise_id: currentExerciseId,
      exercise_name: currentExerciseName,
      reps: currentReps,
      score: currentScore
    };
    
    fetch(`${SERVER_URL}/api/session/save`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(saveData)
    }).then(() => {
      updateFeedback(`Session saved! ${currentReps} reps at ${currentScore}% accuracy.`, "success");
    });
  } else {
    updateFeedback("No completed reps detected — nothing was saved.", "warning");
  }
}

function handleReset() {
  stopSession();
  currentReps = 0;
  currentScore = 0;
  currentStage = "ready";
  sessionStartTime = null;
  pausedDuration = 0;
  updateMetrics();
  updateFeedback("Session reset. Press Start to begin.", "info");
}

function stopSession() {
  isSessionActive = false;
  isPaused = false;
  stopFrameCapture();
  stopCamera();
  
  if (socket) {
    socket.emit("stop_session");
  }
}

// ─── Frame Capture & Processing ────────────────────────────────────────────────
function startFrameCapture() {
  if (frameInterval) {
    console.log("⚠️ Frame capture already running");
    return;
  }
  
  console.log(`🎥 Starting frame capture at ${FRAME_RATE} FPS`);
  
  frameInterval = setInterval(() => {
    if (!isPaused && videoElement && videoElement.readyState === videoElement.HAVE_ENOUGH_DATA) {
      captureAndSendFrame();
    }
  }, 1000 / FRAME_RATE);
}

function stopFrameCapture() {
  if (frameInterval) {
    console.log("⏹ Stopping frame capture");
    clearInterval(frameInterval);
    frameInterval = null;
  }
}

function captureAndSendFrame() {
  // Draw current video frame to canvas
  ctx.drawImage(videoElement, 0, 0, canvasElement.width, canvasElement.height);
  
  // Convert to base64
  const frameData = canvasElement.toDataURL("image/jpeg", 0.8);
  
  // Send to server for processing
  socket.emit("process_frame", { frame: frameData });
}

function handleFrameResult(data) {
  // Update canvas with annotated frame
  const img = new Image();
  img.onload = () => {
    ctx.drawImage(img, 0, 0, canvasElement.width, canvasElement.height);
  };
  img.src = data.frame;
  
  // Update metrics
  const metrics = data.metrics;
  currentReps = metrics.reps;
  currentScore = metrics.score;
  currentStage = metrics.stage;
  
  console.log(`📊 Metrics: ${currentReps} reps, ${currentScore}% score, stage: ${currentStage}`);
  
  updateMetrics();
  updateFeedback(data.feedback, data.feedback_level);
}

// ─── UI Updates ────────────────────────────────────────────────────────────────
function updateMetrics() {
  // HUD overlay
  if (repsDisplay) repsDisplay.textContent = `${currentReps} / ${goalReps}`;
  if (scoreDisplay) scoreDisplay.textContent = `${currentScore}%`;
  // Side panel
  if (sideRepsDisplay) sideRepsDisplay.textContent = `${currentReps} / ${goalReps}`;
  if (sideScoreDisplay) sideScoreDisplay.textContent = `${currentScore}%`;
}

function updateTimer() {
  if (!sessionStartTime) return;
  
  let elapsed = Date.now() - sessionStartTime - pausedDuration;
  if (isPaused && pauseStartTime) {
    elapsed = pauseStartTime - sessionStartTime - pausedDuration;
  }
  
  const seconds = Math.floor(elapsed / 1000);
  const minutes = Math.floor(seconds / 60);
  const secs = seconds % 60;
  const timeStr = `${String(minutes).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  
  if (timerDisplay) timerDisplay.textContent = timeStr;
  if (sideTimerDisplay) sideTimerDisplay.textContent = timeStr;
}

function updateFeedback(message, level) {
  if (!feedbackOverlay) return;
  
  // Update overlay class
  feedbackOverlay.className = `camera-feedback-overlay feedback-panel ${level}`;
  
  // Update icon
  const icons = { info: "i", success: "\u2713", warning: "!", error: "\u2716" };
  if (feedbackIcon) feedbackIcon.textContent = icons[level] || icons.info;
  
  // Update title
  const titles = { info: "Coach Guidance", success: "Good Posture", warning: "Form Correction", error: "Reposition" };
  if (feedbackTitle) feedbackTitle.textContent = titles[level] || titles.info;
  
  // Update message
  if (feedbackCopy) feedbackCopy.textContent = message;
  
  // Update motivation
  if (motivationText) {
    let motivation = "Press Start when ready.";
    if (isPaused) {
      motivation = "Paused. Press Resume.";
    } else if (isSessionActive) {
      if (currentScore >= 88) motivation = "On fire!";
      else if (currentScore >= 75) motivation = "Keep going!";
      else motivation = "Stay focused.";
    }
    motivationText.textContent = motivation;
  }
}

// ─── Start App ─────────────────────────────────────────────────────────────────
if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", init);
} else {
  init();
}
