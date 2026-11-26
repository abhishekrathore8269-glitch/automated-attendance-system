// =====================================================================
// Automated Attendance System for Rural Schools - Client Application
// =====================================================================

let isOfflineMode = false;
let currentClass = "CLS-8A";
let currentDate = "2026-08-31";
let enrolledStudents = [];
let attendanceRecords = [];
let pendingOfflineQueue = [];
let dailyChartInstance = null;
let monthlyChartInstance = null;

// Initialize on DOM load
// Attach the signed-in user's bearer token to all protected API requests.
const nativeFetch = window.fetch.bind(window);
window.fetch = (input, init = {}) => {
  const url = typeof input === "string" ? input : input.url;
  const headers = new Headers(init.headers || (input instanceof Request ? input.headers : undefined));
  const token = localStorage.getItem("attendance_access_token");
  if (url && url.startsWith("/api/") && !url.startsWith("/api/auth/login") && token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  return nativeFetch(input, { ...init, headers }).then(response => {
    if (response.status === 401 && token && url && url.startsWith("/api/") && !url.startsWith("/api/auth/login")) {
      localStorage.removeItem("attendance_access_token");
      location.reload();
    }
    return response;
  });
};

function showLoginScreen() {
  const overlay = document.getElementById("login-overlay");
  if (overlay) {
    overlay.classList.remove("hidden");
    overlay.style.display = "flex";
    overlay.setAttribute("aria-hidden", "false");
  }
}

function clearLoginToken() {
  localStorage.removeItem("attendance_access_token");
}

function loadApplication() {
  // Never expose the dashboard unless a token exists.
  if (!localStorage.getItem("attendance_access_token")) {
    showLoginScreen();
    return;
  }

  const dateInput = document.getElementById("session-date");
  if (dateInput && dateInput.dataset.initialized !== "true") {
    const now = new Date();
    const localDate = new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
    dateInput.value = localDate;
    dateInput.dataset.initialized = "true";
  }

  const overlay = document.getElementById("login-overlay");
  if (overlay) {
    overlay.classList.add("hidden");
    overlay.style.display = "none";
    overlay.setAttribute("aria-hidden", "true");
  }

  // Show teacher-management navigation only to authenticated administrators.
  fetch("/api/auth/me", { cache: "no-store" })
    .then(response => response.ok ? response.json() : null)
    .then(profile => {
      const teacherTab = document.getElementById("btn-tab-teachers");
      if (teacherTab) teacherTab.classList.toggle("hidden", profile?.role !== "Admin");
    })
    .catch(error => console.error("Unable to check administrator role:", error));

  loadSessionData();
  checkOfflinePending();
  initAnalyticsCharts();
  loadAIRiskData();
  loadNotificationsLog();
  loadStudentsGrid();
}

async function handleLogin(event) {
  event.preventDefault();
  const error = document.getElementById("login-error");
  const button = document.getElementById("login-submit");
  error.classList.add("hidden");
  button.disabled = true;
  button.textContent = "Signing in…";
  try {
    const response = await nativeFetch("/api/auth/login", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        username: document.getElementById("login-username").value.trim(),
        password: document.getElementById("login-password").value
      })
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Sign in failed");
    if (!result.access_token) throw new Error("The server did not return an access token.");
    localStorage.setItem("attendance_access_token", result.access_token);
    const profile = document.querySelector("header .border-l .font-semibold");
    if (profile) profile.textContent = result.user?.name || result.user?.username || "Signed in";
    loadApplication();
  } catch (err) {
    error.textContent = err.message || "Unable to sign in.";
    error.classList.remove("hidden");
  } finally {
    button.disabled = false;
    button.textContent = "Sign in";
  }
}

function logout() {
  clearLoginToken();
  // The query flag makes logout deterministic even if the browser cached old JS.
  location.replace("/?logout=1");
}

async function validateExistingSession() {
  const params = new URLSearchParams(window.location.search);
  if (params.get("logout") === "1") {
    clearLoginToken();
    showLoginScreen();
    history.replaceState({}, document.title, window.location.pathname);
    return;
  }

  const token = localStorage.getItem("attendance_access_token");
  if (!token) {
    showLoginScreen();
    return;
  }

  try {
    const response = await window.fetch("/api/auth/me", { cache: "no-store" });
    if (response.ok) {
      loadApplication();
    } else {
      clearLoginToken();
      showLoginScreen();
    }
  } catch (error) {
    // Fail closed: keep the login screen visible if session validation fails.
    clearLoginToken();
    showLoginScreen();
    console.error("Could not validate saved login session:", error);
  }
}

document.addEventListener("DOMContentLoaded", () => {
  showLoginScreen();
  validateExistingSession();
});

// Tab Switching
function switchTab(tabId) {
  document.querySelectorAll(".tab-content").forEach(el => el.classList.remove("active"));
  document.querySelectorAll(".nav-tab").forEach(el => {
    el.classList.remove("border-amber-400", "text-amber-300", "font-semibold");
    el.classList.add("border-transparent", "text-indigo-200");
  });

  const targetTab = document.getElementById(tabId);
  if (targetTab) targetTab.classList.add("active");

  const activeBtn = document.getElementById(`btn-${tabId}`);
  if (activeBtn) {
    activeBtn.classList.remove("border-transparent", "text-indigo-200");
    activeBtn.classList.add("border-amber-400", "text-amber-300", "font-semibold");
  }

  if (tabId === "tab-dashboard") {
    loadAnalyticsDashboard();
  } else if (tabId === "tab-ai-risk") {
    loadAIRiskData();
  } else if (tabId === "tab-notifications") {
    loadNotificationsLog();
  } else if (tabId === "tab-students") {
    loadStudentsGrid();
  } else if (tabId === "tab-teachers") {
    loadTeachersList();
  }
}

// Network Simulation (Online vs Offline)
function toggleNetworkMode() {
  isOfflineMode = !isOfflineMode;
  const badge = document.getElementById("connectivity-status");
  const text = document.getElementById("connectivity-text");
  const btn = document.getElementById("toggle-network-btn");
  const banner = document.getElementById("offline-alert-banner");

  if (isOfflineMode) {
    badge.className = "flex items-center space-x-2 bg-amber-800/80 border border-amber-500/50 px-3 py-1.5 rounded-full text-xs font-medium offline-badge";
    text.innerText = "Offline Mode (Edge SQLite)";
    btn.innerHTML = `<i class="fa-solid fa-wifi"></i> <span>Restore Online</span>`;
    banner.classList.remove("hidden");
    showToast("Internet disconnected. Operating in Offline SQLite mode.", "amber");
  } else {
    badge.className = "flex items-center space-x-2 bg-emerald-800/80 border border-emerald-500/50 px-3 py-1.5 rounded-full text-xs font-medium";
    text.innerText = "Online Mode";
    btn.innerHTML = `<i class="fa-solid fa-tower-broadcast"></i> <span>Simulate Offline</span>`;
    banner.classList.add("hidden");
    showToast("Internet restored! Central server connected.", "emerald");
  }
}

// Toast Alert
function showToast(msg, color = "indigo") {
  const toast = document.getElementById("toast");
  const msgEl = document.getElementById("toast-message");
  const icon = document.getElementById("toast-icon");

  msgEl.innerText = msg;
  if (color === "emerald") {
    icon.className = "fa-solid fa-circle-check text-emerald-400 text-base";
  } else if (color === "amber") {
    icon.className = "fa-solid fa-triangle-exclamation text-amber-400 text-base";
  } else if (color === "rose") {
    icon.className = "fa-solid fa-circle-xmark text-rose-400 text-base";
  } else {
    icon.className = "fa-solid fa-info-circle text-indigo-400 text-base";
  }

  toast.classList.remove("hidden");
  setTimeout(() => {
    toast.classList.add("hidden");
  }, 4000);
}

// Fetch Session Roster Data
async function loadSessionData() {
  currentClass = document.getElementById("select-class").value;
  currentDate = document.getElementById("session-date").value;

  const classSel = document.getElementById("select-class");
  const classNameText = classSel.options[classSel.selectedIndex].text.toUpperCase();
  document.getElementById("summary-header-text").innerText = classNameText;
  document.getElementById("summary-date-display").innerText = new Date(currentDate).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });

  try {
    // 1. Fetch Students
    const sRes = await fetch(`/api/students?class_id=${currentClass}`);
    enrolledStudents = await sRes.json();

    // 2. Fetch Attendance Records for this Date & Class
    const aRes = await fetch(`/api/attendance?class_id=${currentClass}&target_date=${currentDate}`);
    attendanceRecords = await aRes.json();

    // 3. Render Roster Table
    renderRoster();
    updateSummaryStats();
    populateModalDropdowns();
  } catch (err) {
    console.error("Error loading session:", err);
  }
}

function renderRoster() {
  const tbody = document.getElementById("roster-table-body");
  tbody.innerHTML = "";

  const recordMap = {};
  attendanceRecords.forEach(r => {
    recordMap[r.student_id] = r;
  });

  enrolledStudents.forEach(s => {
    const rec = recordMap[s.student_id];
    const status = rec ? rec.status : "Present";
    const timeStr = rec ? rec.time.slice(0, 5) : "--:--";
    const method = rec ? rec.attendance_method : "Manual";
    const syncStatus = rec ? rec.sync_status : (isOfflineMode ? "Pending" : "Synced");

    const tr = document.createElement("tr");
    tr.className = "hover:bg-slate-50 transition border-b border-slate-100";

    const syncBadge = (syncStatus === "Synced")
      ? `<span class="bg-emerald-100 text-emerald-800 text-xs px-2 py-0.5 rounded-full font-semibold"><i class="fa-solid fa-check"></i> Synced</span>`
      : `<span class="bg-amber-100 text-amber-800 text-xs px-2 py-0.5 rounded-full font-semibold"><i class="fa-solid fa-clock"></i> Pending</span>`;

    const statusBadge = (status === "Present")
      ? `<span class="bg-emerald-50 text-emerald-700 font-bold px-2.5 py-1 rounded-lg text-xs border border-emerald-200">Present</span>`
      : (status === "Absent")
      ? `<span class="bg-rose-50 text-rose-700 font-bold px-2.5 py-1 rounded-lg text-xs border border-rose-200">Absent</span>`
      : `<span class="bg-amber-50 text-amber-700 font-bold px-2.5 py-1 rounded-lg text-xs border border-amber-200">Late</span>`;

    tr.innerHTML = `
      <td class="py-3 px-4 font-mono font-bold text-slate-500">${s.roll_number}</td>
      <td class="py-3 px-4">
        <div class="flex items-center space-x-3">
          <img src="${s.photo || '/static/photos/ST101.jpg'}" class="w-8 h-8 rounded-full border border-slate-200 object-cover" onerror="this.src='/static/photos/ST101.jpg'">
          <div>
            <div class="font-bold text-slate-800">${s.name}</div>
            <div class="text-xs text-slate-400">${s.parent_phone}</div>
          </div>
        </div>
      </td>
      <td class="py-3 px-4 font-mono text-xs text-slate-600">${s.student_id}</td>
      <td class="py-3 px-4 text-xs font-mono text-slate-500">${timeStr}</td>
      <td class="py-3 px-4 text-xs">
        <span class="inline-flex items-center gap-1 font-medium text-slate-600">
          <i class="${method === 'QR Code' ? 'fa-solid fa-qrcode text-indigo-500' : method === 'Face Recognition' ? 'fa-solid fa-camera text-violet-500' : 'fa-solid fa-pen text-slate-400'}"></i>
          ${method}
        </span>
      </td>
      <td class="py-3 px-4 text-center">${syncBadge}</td>
      <td class="py-3 px-4 text-center">${statusBadge}</td>
      <td class="py-3 px-4 text-right">
        <div class="inline-flex rounded-lg border border-slate-200 p-0.5 bg-slate-50">
          <button onclick="updateStudentStatus('${s.student_id}', 'Present')" class="px-2 py-1 text-xs font-semibold rounded ${status === 'Present' ? 'bg-emerald-600 text-white shadow-sm' : 'text-slate-600 hover:text-emerald-700'}">P</button>
          <button onclick="updateStudentStatus('${s.student_id}', 'Absent')" class="px-2 py-1 text-xs font-semibold rounded ${status === 'Absent' ? 'bg-rose-600 text-white shadow-sm' : 'text-slate-600 hover:text-rose-700'}">A</button>
          <button onclick="updateStudentStatus('${s.student_id}', 'Late')" class="px-2 py-1 text-xs font-semibold rounded ${status === 'Late' ? 'bg-amber-500 text-white shadow-sm' : 'text-slate-600 hover:text-amber-700'}">L</button>
        </div>
      </td>
    `;
    tbody.appendChild(tr);
  });
}

function updateSummaryStats() {
  const total = enrolledStudents.length;
  const recordMap = {};
  attendanceRecords.forEach(r => recordMap[r.student_id] = r.status);

  let present = 0;
  let absent = 0;

  enrolledStudents.forEach(s => {
    const st = recordMap[s.student_id] || "Present";
    if (st === "Present" || st === "Late") present++;
    else absent++;
  });

  const pct = total > 0 ? ((present / total) * 100).toFixed(1) : 0.0;

  document.getElementById("stat-total").innerText = total;
  document.getElementById("stat-present").innerText = present;
  document.getElementById("stat-absent").innerText = absent;
  document.getElementById("stat-percentage").innerText = `${pct}%`;
}

// Individual Status Change (Supports Offline Edge SQLite)
async function updateStudentStatus(studentId, newStatus) {
  const recTime = new Date().toTimeString().slice(0, 8);

  if (isOfflineMode) {
    // Save to Edge SQLite offline endpoint
    try {
      const res = await fetch(`/api/sync/offline-record?student_id=${studentId}&class_id=${currentClass}&date_str=${currentDate}&time_str=${recTime}&status=${newStatus}&method=Manual`, {
        method: "POST"
      });
      await res.json();
      checkOfflinePending();
      // Update local view
      upsertLocalAttendance(studentId, newStatus, "Manual", "Pending");
      showToast(`Saved locally to Edge SQLite (Pending Sync)`, "amber");
    } catch (e) {
      console.error(e);
    }
  } else {
    // Normal Online save
    try {
      const res = await fetch("/api/attendance/record", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          student_id: studentId,
          class_id: currentClass,
          date: currentDate,
          status: newStatus,
          attendance_method: "Manual",
          sync_status: "Synced"
        })
      });
      const data = await res.json();
      upsertLocalAttendance(studentId, newStatus, "Manual", "Synced");
      showToast(`Attendance updated: ${newStatus}`, "emerald");
    } catch (e) {
      console.error(e);
    }
  }
}

function upsertLocalAttendance(studentId, status, method, syncStatus) {
  const idx = attendanceRecords.findIndex(r => r.student_id === studentId);
  const updatedItem = {
    attendance_id: `ATT-LOC-${studentId}`,
    student_id: studentId,
    class_id: currentClass,
    date: currentDate,
    time: new Date().toTimeString().slice(0, 8),
    status: status,
    attendance_method: method,
    sync_status: syncStatus
  };

  if (idx >= 0) attendanceRecords[idx] = updatedItem;
  else attendanceRecords.push(updatedItem);

  renderRoster();
  updateSummaryStats();
}

function markAllStatus(newStatus) {
  enrolledStudents.forEach(s => {
    updateStudentStatus(s.student_id, newStatus);
  });
  showToast(`Marked all students as ${newStatus}`, "indigo");
}

async function saveAllRoster() {
  const batchRecords = enrolledStudents.map(s => {
    const rec = attendanceRecords.find(r => r.student_id === s.student_id);
    return {
      student_id: s.student_id,
      status: rec ? rec.status : "Present",
      attendance_method: rec ? rec.attendance_method : "Manual"
    };
  });

  try {
    const res = await fetch("/api/attendance/batch", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        class_id: currentClass,
        date: currentDate,
        records: batchRecords
      })
    });
    await res.json();
    showToast("Full roster saved and synchronized with central server!", "emerald");
    loadSessionData();
  } catch (e) {
    showToast("Error saving roster", "rose");
  }
}

// =====================================================================
// QR CODE SCANNING & MODAL
// =====================================================================
function openQRModal() {
  document.getElementById("modal-qr").classList.remove("hidden");
}

function closeQRModal() {
  document.getElementById("modal-qr").classList.add("hidden");
}

function populateModalDropdowns() {
  const qrSelect = document.getElementById("qr-quick-student-select");
  const faceSelect = document.getElementById("face-quick-student-select");
  if (!qrSelect || !faceSelect) return;

  qrSelect.innerHTML = enrolledStudents.map(s => `<option value="${s.student_id}">${s.roll_number} - ${s.name} (${s.student_id})</option>`).join("");
  faceSelect.innerHTML = enrolledStudents.map(s => `<option value="${s.student_id}">${s.roll_number} - ${s.name} (${s.student_id})</option>`).join("");
}

async function submitQRScan() {
  let studentId = document.getElementById("qr-input-manual").value.trim();
  if (!studentId) {
    studentId = document.getElementById("qr-quick-student-select").value;
  }

  if (isOfflineMode) {
    await updateStudentStatus(studentId, "Present");
    closeQRModal();
    return;
  }

  try {
    const res = await fetch("/api/attendance/scan-qr", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        qr_content: studentId,
        class_id: currentClass,
        date: currentDate,
        status: "Present"
      })
    });
    const result = await res.json();
    if (res.ok) {
      showToast(`QR Verified: ${result.student.name} marked Present ✓`, "emerald");
      closeQRModal();
      loadSessionData();
    } else {
      showToast(result.detail || "Student QR not recognized", "rose");
    }
  } catch (e) {
    showToast("QR Scan processing error", "rose");
  }
}

// =====================================================================
// FACE RECOGNITION ATTENDANCE
// =====================================================================
function openFaceModal() {
  document.getElementById("modal-face").classList.remove("hidden");
}

function closeFaceModal() {
  document.getElementById("modal-face").classList.add("hidden");
}

async function submitFaceRecognition() {
  const studentId = document.getElementById("face-quick-student-select").value;
  const dummyB64 = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==";

  try {
    const res = await fetch("/api/attendance/scan-face", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        image_base64: dummyB64,
        class_id: currentClass,
        date: currentDate
      })
    });
    const result = await res.json();
    if (result.success) {
      showToast(`Face Verified: ${result.student.name} (${result.confidence}%)`, "emerald");
      closeFaceModal();
      loadSessionData();
    } else {
      showToast(result.message || "Face could not be verified", "amber");
    }
  } catch (e) {
    showToast("Face verification failed", "rose");
  }
}

// =====================================================================
// OFFLINE SYNC ENGINE
// =====================================================================
async function checkOfflinePending() {
  try {
    const res = await fetch("/api/sync/offline-pending");
    const data = await res.json();
    const count = data.count || 0;
    document.getElementById("pending-count").innerText = count;
  } catch (e) {}
}

async function triggerSync() {
  showToast("Connecting to Central Server & Synchronizing...", "indigo");
  try {
    const res = await fetch("/api/sync/trigger-offline-sync", { method: "POST" });
    const data = await res.json();
    checkOfflinePending();
    loadSessionData();
    showToast(data.message || "All records synchronized successfully!", "emerald");
  } catch (e) {
    showToast("Synchronization failed", "rose");
  }
}

// =====================================================================
// ANALYTICS & CHARTS (Chart.js)
// =====================================================================
function initAnalyticsCharts() {
  const ctxDaily = document.getElementById("dailyTrendChart");
  const ctxMonthly = document.getElementById("monthlyTrendChart");
  if (!ctxDaily || !ctxMonthly) return;

  dailyChartInstance = new Chart(ctxDaily, {
    type: "line",
    data: {
      labels: [],
      datasets: [{
        label: "Attendance Rate (%)",
        data: [],
        borderColor: "#4f46e5",
        backgroundColor: "rgba(79, 70, 229, 0.1)",
        tension: 0.3,
        fill: true,
        pointRadius: 4
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        y: { min: 50, max: 100 }
      }
    }
  });

  monthlyChartInstance = new Chart(ctxMonthly, {
    type: "bar",
    data: {
      labels: ["June 2026", "July 2026", "August 2026"],
      datasets: [{
        label: "Class Average (%)",
        data: [89.4, 88.1, 87.5],
        backgroundColor: ["#10b981", "#3b82f6", "#6366f1"],
        borderRadius: 8
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        y: { min: 50, max: 100 }
      }
    }
  });
}

async function loadAnalyticsDashboard() {
  try {
    const res = await fetch(`/api/analytics/trends?class_id=${currentClass}`);
    const data = await res.json();

    if (dailyChartInstance && data.daily_trend) {
      dailyChartInstance.data.labels = data.daily_trend.labels;
      dailyChartInstance.data.datasets[0].data = data.daily_trend.data;
      dailyChartInstance.update();
    }

    if (monthlyChartInstance && data.monthly_trend) {
      monthlyChartInstance.data.labels = data.monthly_trend.labels;
      monthlyChartInstance.data.datasets[0].data = data.monthly_trend.data;
      monthlyChartInstance.update();
    }

    // Load low attendance table
    const lowRes = await fetch(`/api/analytics/low-attendance?class_id=${currentClass}`);
    const lowList = await lowRes.json();
    const tbody = document.getElementById("low-attendance-tbody");
    tbody.innerHTML = "";

    document.getElementById("analytics-low-count").innerText = lowList.length;

    lowList.forEach(s => {
      const tr = document.createElement("tr");
      tr.className = "border-b border-slate-100 hover:bg-slate-50";
      tr.innerHTML = `
        <td class="py-2.5 px-4 font-bold text-slate-800">${s.name}</td>
        <td class="py-2.5 px-4 font-mono text-xs text-slate-500">${s.roll_number}</td>
        <td class="py-2.5 px-4 text-xs">${s.parent_phone}</td>
        <td class="py-2.5 px-4 font-bold text-rose-600">${s.attendance_percentage}%</td>
        <td class="py-2.5 px-4 font-mono text-xs">${s.absent_days} days</td>
        <td class="py-2.5 px-4">
          <span class="bg-rose-100 text-rose-800 text-xs font-bold px-2 py-0.5 rounded">${s.risk_category}</span>
        </td>
        <td class="py-2.5 px-4 text-right">
          <button onclick="sendParentAlertDirect('${s.student_id}')" class="text-xs bg-rose-50 text-rose-700 hover:bg-rose-100 font-semibold px-2.5 py-1 rounded border border-rose-200">
            Send SMS
          </button>
        </td>
      `;
      tbody.appendChild(tr);
    });
  } catch (e) {
    console.error("Error loading analytics:", e);
  }
}

function exportCSV() {
  window.open(`/api/attendance/export?class_id=${currentClass}`, "_blank");
}

// =====================================================================
// AI ATTENDANCE RISK PREDICTION
// =====================================================================
async function loadAIRiskData() {
  try {
    const res = await fetch(`/api/ml/risk-overview/${currentClass}`);
    const data = await res.json();
    const tbody = document.getElementById("ai-risk-table-body");
    tbody.innerHTML = "";

    data.students.forEach(s => {
      const tr = document.createElement("tr");
      tr.className = "border-b border-slate-100 hover:bg-slate-50";

      const riskBadge = s.risk_level === "HIGH"
        ? `<span class="bg-rose-100 text-rose-800 text-xs font-black px-2.5 py-1 rounded-full border border-rose-300">HIGH RISK</span>`
        : s.risk_level === "MEDIUM"
        ? `<span class="bg-amber-100 text-amber-800 text-xs font-bold px-2.5 py-1 rounded-full border border-amber-300">MEDIUM</span>`
        : `<span class="bg-emerald-100 text-emerald-800 text-xs font-semibold px-2.5 py-1 rounded-full border border-emerald-300">LOW</span>`;

      const trendIcon = s.trend === "Decreasing"
        ? `<span class="text-rose-600 font-bold flex items-center gap-1"><i class="fa-solid fa-arrow-trend-down"></i> Decreasing</span>`
        : s.trend === "Improving"
        ? `<span class="text-emerald-600 font-bold flex items-center gap-1"><i class="fa-solid fa-arrow-trend-up"></i> Improving</span>`
        : `<span class="text-slate-500 font-medium">Stable</span>`;

      tr.innerHTML = `
        <td class="py-2.5 px-4">
          <div class="font-bold text-slate-800">${s.student_name}</div>
          <div class="text-xs text-slate-400 font-mono">${s.student_id}</div>
        </td>
        <td class="py-2.5 px-4 font-bold ${s.overall_attendance_pct < 75 ? 'text-rose-600' : 'text-slate-700'}">${s.overall_attendance_pct}%</td>
        <td class="py-2.5 px-4 font-mono text-xs">${s.m1 || '--'}%</td>
        <td class="py-2.5 px-4 font-mono text-xs">${s.m2 || '--'}%</td>
        <td class="py-2.5 px-4 font-mono text-xs">${s.m3 || '--'}%</td>
        <td class="py-2.5 px-4 text-xs">${trendIcon}</td>
        <td class="py-2.5 px-4 text-center">${riskBadge}</td>
        <td class="py-2.5 px-4 text-xs text-slate-600">${s.recommendation}</td>
      `;
      tbody.appendChild(tr);
    });
  } catch (e) {
    console.error("Error loading AI risk:", e);
  }
}

function refreshAIRisk() {
  showToast("Re-evaluating attendance trajectory with Scikit-learn...", "indigo");
  loadAIRiskData();
}

async function runSimulation() {
  const m1 = parseFloat(document.getElementById("sim-m1").value);
  const m2 = parseFloat(document.getElementById("sim-m2").value);
  const m3 = parseFloat(document.getElementById("sim-m3").value);

  try {
    const res = await fetch("/api/ml/simulate-trajectory", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        student_name: "Simulated Student",
        month1_pct: m1,
        month2_pct: m2,
        month3_pct: m3
      })
    });
    const result = await res.json();
    const box = document.getElementById("sim-result-box");
    box.classList.remove("hidden");

    box.innerHTML = `
      <div class="flex justify-between items-center pb-2 border-b border-slate-200">
        <div>
          <span class="text-xs font-bold uppercase tracking-wider text-slate-500">ML Prediction Result</span>
          <h4 class="text-base font-bold text-slate-800">Risk Assessment: <span class="${result.risk_level === 'HIGH' ? 'text-rose-600' : result.risk_level === 'MEDIUM' ? 'text-amber-600' : 'text-emerald-600'}">${result.risk_level} RISK</span></h4>
        </div>
        <div class="text-xs font-semibold text-slate-500">Confidence: ${result.confidence_pct}%</div>
      </div>
      <div class="grid grid-cols-3 gap-2 text-center my-2 text-xs">
        <div class="bg-white p-2 rounded border">June: <b>${result.m1}%</b></div>
        <div class="bg-white p-2 rounded border">July: <b>${result.m2}%</b></div>
        <div class="bg-white p-2 rounded border">August: <b>${result.m3}%</b></div>
      </div>
      <p class="text-xs text-slate-600 mt-2"><b>Trend:</b> ${result.trend} (Slope: ${result.slope})</p>
      <p class="text-xs text-slate-600 mt-1"><b>Guidance:</b> ${result.recommendation}</p>
    `;
    showToast(`Simulation complete: ${result.risk_level} Risk`, "indigo");
  } catch (e) {
    showToast("Simulation error", "rose");
  }
}

// =====================================================================
// PARENT NOTIFICATIONS
// =====================================================================
async function loadNotificationsLog() {
  try {
    const res = await fetch("/api/notifications");
    const list = await res.json();
    const tbody = document.getElementById("notifications-log-tbody");
    tbody.innerHTML = "";

    list.forEach(n => {
      const tr = document.createElement("tr");
      tr.className = "border-b border-slate-100 hover:bg-slate-50 text-xs";
      const timeStr = new Date(n.sent_at).toLocaleTimeString();

      tr.innerHTML = `
        <td class="py-2.5 px-4 font-bold text-slate-800">${n.student_name}</td>
        <td class="py-2.5 px-4 font-mono text-slate-500">${n.parent_phone}</td>
        <td class="py-2.5 px-4"><span class="bg-indigo-50 text-indigo-700 px-2 py-0.5 rounded font-semibold">${n.channel}</span></td>
        <td class="py-2.5 px-4 text-slate-600 font-mono text-[11px] max-w-xs truncate">${n.message.replace(/\n/g, ' ')}</td>
        <td class="py-2.5 px-4 font-mono text-slate-400">${timeStr}</td>
        <td class="py-2.5 px-4 text-center">
          <span class="bg-emerald-100 text-emerald-800 text-[11px] font-bold px-2 py-0.5 rounded-full"><i class="fa-solid fa-check"></i> ${n.status}</span>
        </td>
      `;
      tbody.appendChild(tr);
    });
  } catch (e) {
    console.error("Error loading notifications:", e);
  }
}

async function sendBatchAbsenceAlerts() {
  try {
    const res = await fetch(`/api/notifications/notify-absentees?class_id=${currentClass}&target_date=${currentDate}`, {
      method: "POST"
    });
    const result = await res.json();
    showToast(result.message || "Dispatched absence alerts to all parents!", "emerald");
    loadNotificationsLog();
  } catch (e) {
    showToast("Error dispatching alerts", "rose");
  }
}

async function sendParentAlertDirect(studentId) {
  try {
    const student = enrolledStudents.find(s => s.student_id === studentId);
    if (!student) return;

    const res = await fetch("/api/notifications/send", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        student_id: studentId,
        parent_phone: student.parent_phone,
        channel: "SMS"
      })
    });
    await res.json();
    showToast(`SMS sent to parent of ${student.name}`, "emerald");
    loadNotificationsLog();
  } catch (e) {
    showToast("Error sending notification", "rose");
  }
}

// =====================================================================
// TEACHER MANAGEMENT (ADMIN)
// =====================================================================
async function loadTeachersList() {
  const tbody = document.getElementById("teachers-table-body");
  if (!tbody) return;
  tbody.innerHTML = '<tr><td colspan="4" class="py-4 text-slate-400">Loading teachers...</td></tr>';
  try {
    const response = await fetch("/api/teachers", { cache: "no-store" });
    const teachers = await response.json();
    if (!response.ok) throw new Error(teachers.detail || "Unable to load teachers");
    if (!Array.isArray(teachers) || teachers.length === 0) {
      tbody.innerHTML = '<tr><td colspan="4" class="py-4 text-slate-400">No teachers have been added yet.</td></tr>';
      return;
    }
    tbody.innerHTML = "";
    teachers.forEach(teacher => {
      const row = document.createElement("tr");
      row.className = "border-b border-slate-100";
      [teacher.name, teacher.email, teacher.subject || "—", teacher.teacher_id].forEach(value => {
        const cell = document.createElement("td");
        cell.className = "py-3 pr-3 text-slate-700";
        cell.textContent = value || "—";
        row.appendChild(cell);
      });
      tbody.appendChild(row);
    });
  } catch (error) {
    tbody.innerHTML = `<tr><td colspan="4" class="py-4 text-rose-600">${error.message}</td></tr>`;
  }
}

async function submitNewTeacher(event) {
  event.preventDefault();
  const form = document.getElementById("add-teacher-form");
  const button = document.getElementById("add-teacher-submit");
  const message = document.getElementById("add-teacher-message");
  const teacher = {
    name: document.getElementById("new-teacher-name").value.trim(),
    email: document.getElementById("new-teacher-email").value.trim(),
    phone: document.getElementById("new-teacher-phone").value.trim() || null,
    subject: document.getElementById("new-teacher-subject").value.trim() || null,
    username: document.getElementById("new-teacher-username").value.trim(),
    password: document.getElementById("new-teacher-password").value
  };
  button.disabled = true;
  button.textContent = "Creating...";
  message.textContent = "";
  message.className = "text-xs";
  try {
    const response = await fetch("/api/teachers", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(teacher)
    });
    const result = await response.json();
    if (!response.ok) {
      const detail = Array.isArray(result.detail) ? result.detail.map(item => item.msg).join(", ") : result.detail;
      throw new Error(detail || "Unable to create teacher");
    }
    form.reset();
    message.textContent = `Created ${result.name} successfully. Teacher ID: ${result.teacher_id}`;
    message.classList.add("text-emerald-700");
    await loadTeachersList();
  } catch (error) {
    message.textContent = error.message || "Unable to create teacher";
    message.classList.add("text-rose-600");
  } finally {
    button.disabled = false;
    button.textContent = "Create Teacher Account";
  }
}

// =====================================================================
// STUDENT DIRECTORY & QR BADGES
// =====================================================================
async function loadStudentsGrid() {
  try {
    const res = await fetch(`/api/students?class_id=${currentClass}`);
    const students = await res.json();
    const grid = document.getElementById("students-grid");
    grid.innerHTML = "";

    students.forEach(s => {
      const card = document.createElement("div");
      card.className = "bg-white p-4 rounded-xl border border-slate-200 shadow-sm flex flex-col justify-between";
      card.innerHTML = `
        <div>
          <div class="flex items-center space-x-3 mb-3">
            <img src="${s.photo || '/static/photos/ST101.jpg'}" class="w-12 h-12 rounded-xl object-cover border border-slate-200" onerror="this.src='/static/photos/ST101.jpg'">
            <div>
              <h4 class="font-bold text-slate-800 text-sm">${s.name}</h4>
              <p class="text-xs text-slate-400">Roll No: <b>${s.roll_number}</b> • ${s.class_id}</p>
              <p class="text-xs text-indigo-600 font-mono">${s.student_id}</p>
            </div>
          </div>
          <div class="bg-slate-50 p-2.5 rounded-lg border border-slate-100 text-xs text-slate-600 mb-3 space-y-1">
            <div><i class="fa-solid fa-phone text-slate-400 mr-1.5"></i> ${s.parent_phone}</div>
            <div><i class="fa-solid fa-school text-slate-400 mr-1.5"></i> Section ${s.section}</div>
          </div>
        </div>
        <div class="pt-3 border-t border-slate-100 flex items-center justify-between">
          <div class="flex items-center space-x-2">
            <img src="/api/students/${s.student_id}/qr" class="w-10 h-10 border border-slate-200 rounded p-0.5 bg-white shadow-xs" title="Digital QR Code">
            <span class="text-[11px] text-slate-400 font-medium">Official QR</span>
          </div>
          <a href="/api/students/${s.student_id}/qr" download="${s.student_id}_qr.png" class="text-xs bg-indigo-50 hover:bg-indigo-100 text-indigo-700 font-semibold px-2.5 py-1.5 rounded-lg border border-indigo-200 flex items-center gap-1 transition">
            <i class="fa-solid fa-download"></i> Save QR
          </a>
        </div>
      `;
      grid.appendChild(card);
    });
  } catch (e) {
    console.error("Error loading students grid:", e);
  }
}

async function openAddStudentModal() {
  const modal = document.getElementById("modal-add-student");
  const classSelect = document.getElementById("new-student-class");
  modal.classList.remove("hidden");

  try {
    const response = await fetch("/api/classes");
    const classes = await response.json();
    if (!response.ok) throw new Error(classes.detail || "Unable to load classes");

    classSelect.innerHTML = classes.map(schoolClass =>
      `<option value="${schoolClass.class_id}" data-section="${schoolClass.section}">${schoolClass.class_name} - Section ${schoolClass.section}</option>`
    ).join("");
    classSelect.value = currentClass;
  } catch (error) {
    closeAddStudentModal();
    showToast(error.message || "Unable to load classes", "rose");
  }
}

function closeAddStudentModal() {
  document.getElementById("modal-add-student").classList.add("hidden");
}

async function submitNewStudent(event) {
  event.preventDefault();

  const form = document.getElementById("add-student-form");
  const classSelect = document.getElementById("new-student-class");
  const selectedClass = classSelect.selectedOptions[0];
  const submitButton = document.getElementById("add-student-submit");
  const student = {
    name: document.getElementById("new-student-name").value.trim(),
    roll_number: document.getElementById("new-student-roll").value.trim(),
    class_id: classSelect.value,
    section: selectedClass ? selectedClass.dataset.section : "",
    parent_phone: document.getElementById("new-student-phone").value.trim()
  };

  submitButton.disabled = true;
  try {
    const response = await fetch("/api/students", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(student)
    });
    const result = await response.json();
    if (!response.ok) {
      const detail = Array.isArray(result.detail) ? result.detail.map(item => item.msg).join(", ") : result.detail;
      throw new Error(detail || "Unable to add student");
    }

    document.getElementById("select-class").value = student.class_id;
    currentClass = student.class_id;
    form.reset();
    closeAddStudentModal();
    await Promise.all([loadSessionData(), loadStudentsGrid()]);
    showToast(`${result.name} added to the student roster`, "emerald");
  } catch (error) {
    showToast(error.message || "Unable to add student", "rose");
  } finally {
    submitButton.disabled = false;
  }
}
