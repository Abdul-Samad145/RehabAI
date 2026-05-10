/**
 * Patient Intake Form - RehabAI
 */

const SERVER_URL = window.location.origin;
let exercisesData = {};

// ─── Initialize ────────────────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
  console.log("🏥 Patient form initializing...");
  
  const form = document.getElementById("patientForm");
  const bodyAreaInput = document.getElementById("bodyArea");
  const exerciseSelect = document.getElementById("exercise");
  const painSlider = document.getElementById("painLevel");
  const painValue = document.getElementById("painLevelValue");
  
  // Load exercises from server
  loadExercises();
  
  // Body area change handler
  bodyAreaInput.addEventListener("change", handleBodyAreaChange);
  
  // Exercise selection handler
  exerciseSelect.addEventListener("change", handleExerciseChange);
  
  // Pain slider handler
  painSlider.addEventListener("input", (e) => {
    painValue.textContent = e.target.value;
  });
  
  // Form submission
  form.addEventListener("submit", handleSubmit);
  
  console.log("✅ Patient form ready");
});

// ─── Load Exercises ────────────────────────────────────────────────────────────
async function loadExercises() {
  try {
    const response = await fetch(`${SERVER_URL}/api/exercises?injury=knee pain`);
    const data = await response.json();
    exercisesData = data;
    console.log("✅ Exercises loaded:", data);
    
    // Populate dropdown with default loaded exercises
    const exerciseSelect = document.getElementById("exercise");
    exerciseSelect.innerHTML = '<option value="">Select an exercise</option>';
    data.exercises.forEach(ex => {
      const option = document.createElement("option");
      option.value = ex.id;
      option.textContent = `${ex.name} — ${ex.difficulty}`;
      exerciseSelect.appendChild(option);
    });
  } catch (error) {
    console.error("❌ Failed to load exercises:", error);
  }
}

// ─── Body Area Change ──────────────────────────────────────────────────────────
async function handleBodyAreaChange(e) {
  const injury = e.target.value.trim();
  if (!injury) return;
  
  console.log("🔍 Detecting condition for:", injury);
  
  try {
    const response = await fetch(`${SERVER_URL}/api/exercises?injury=${encodeURIComponent(injury)}`);
    const data = await response.json();
    exercisesData = data;
    
    // Show detected focus
    const detectedFocus = document.getElementById("detectedFocus");
    detectedFocus.innerHTML = `🎯 Detected focus: <strong>${getConditionLabel(data.condition)}</strong>`;
    detectedFocus.classList.add("show");
    
    // Populate exercise dropdown
    const exerciseSelect = document.getElementById("exercise");
    exerciseSelect.innerHTML = '<option value="">Select an exercise</option>';
    
    data.exercises.forEach(ex => {
      const option = document.createElement("option");
      option.value = ex.id;
      option.textContent = `${ex.name} — ${ex.difficulty}`;
      exerciseSelect.appendChild(option);
    });
    
    console.log("✅ Exercises updated for condition:", data.condition);
  } catch (error) {
    console.error("❌ Failed to detect condition:", error);
  }
}

// ─── Exercise Change ───────────────────────────────────────────────────────────
function handleExerciseChange(e) {
  const exerciseId = e.target.value;
  if (!exerciseId) {
    document.getElementById("exerciseDetails").classList.remove("show");
    return;
  }
  
  const exercise = exercisesData.exercises.find(ex => ex.id === exerciseId);
  if (!exercise) return;
  
  const detailsDiv = document.getElementById("exerciseDetails");
  detailsDiv.innerHTML = `
    <strong>${exercise.name}</strong>
    <p>${exercise.description}</p>
    <p><strong>Target:</strong> ${exercise.target_joint} | <strong>Goal:</strong> ${exercise.goal_reps} reps</p>
    <p><strong>⚠️ Safety:</strong> ${exercise.safety_notes}</p>
  `;
  detailsDiv.classList.add("show");
  
  console.log("✅ Exercise selected:", exercise.name);
}

// ─── Form Submission ───────────────────────────────────────────────────────────
function handleSubmit(e) {
  e.preventDefault();
  
  const formData = new FormData(e.target);
  const data = {
    patientName: formData.get("patientName"),
    age: parseInt(formData.get("age")),
    gender: formData.get("gender"),
    bodyArea: formData.get("bodyArea"),
    exerciseId: formData.get("exercise"),
    painLevel: parseInt(formData.get("painLevel")),
    notes: formData.get("notes"),
    condition: exercisesData.condition,
  };
  
  console.log("📋 Form submitted:", data);
  
  // Validate
  if (!data.exerciseId) {
    alert("Please select an exercise");
    return;
  }
  
  // Store in sessionStorage
  sessionStorage.setItem("patientData", JSON.stringify(data));
  
  // Redirect to main app
  window.location.href = "/";
}

// ─── Helpers ───────────────────────────────────────────────────────────────────
function debounce(func, wait) {
  let timeout;
  return function executedFunction(...args) {
    const later = () => {
      clearTimeout(timeout);
      func(...args);
    };
    clearTimeout(timeout);
    timeout = setTimeout(later, wait);
  };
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
