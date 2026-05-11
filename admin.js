/**
 * admin.js — SehaLink Admin Panel JavaScript
 * -------------------------------------------
 * Handles:
 *   - Admin login / logout
 *   - Dashboard overview stats
 *   - Doctors management (list, delete)
 *   - Appointments management (list, filter, status update)
 *   - Users listing
 *   - Add doctor form
 */

// Dynamically detect the API base URL — works on localhost AND any live/proxy domain
const ADMIN_API = window.location.origin;

// ── Admin Auth ─────────────────────────────────────────────────────────────────

function getAdminToken() { return localStorage.getItem("sehalink_token"); }
function getAdminUser()  { return JSON.parse(localStorage.getItem("sehalink_user") || "null"); }

async function adminLogin(e) {
  e.preventDefault();
  const btn   = document.getElementById("adminLoginBtn");
  const error = document.getElementById("adminLoginError");
  const email = document.getElementById("adminEmail").value;
  const pw    = document.getElementById("adminPassword").value;

  btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Signing in...';
  btn.disabled  = true;
  error.classList.add("hidden");

  try {
    const res  = await fetch(`${ADMIN_API}/api/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password: pw })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Login failed.");
    if (data.user.role !== "admin") throw new Error("Access denied. Admin credentials required.");

    localStorage.setItem("sehalink_token", data.token);
    localStorage.setItem("sehalink_user", JSON.stringify(data.user));

    document.getElementById("adminLoginGate").style.display = "none";
    document.getElementById("adminDashboard").classList.remove("hidden");
    document.getElementById("adminNameDisplay").textContent = data.user.name.split(" ")[0];
    document.getElementById("adminWelcomeName").textContent = data.user.name;

    loadAdminDashboard();
  } catch (err) {
    error.textContent = err.message;
    error.classList.remove("hidden");
  } finally {
    btn.innerHTML = '<i class="fa-solid fa-right-to-bracket"></i> Sign In to Admin Panel';
    btn.disabled  = false;
  }
}

async function adminLogout() {
  const token = getAdminToken();
  if (token) {
    try {
      await fetch(`${ADMIN_API}/api/logout`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` }
      });
    } catch {
      /* continue clearing local session */
    }
  }
  localStorage.removeItem("sehalink_token");
  localStorage.removeItem("sehalink_user");
  window.location.reload();
}

// Check if already logged in as admin on page load
document.addEventListener("DOMContentLoaded", () => {
  const user = getAdminUser();
  if (user && user.role === "admin" && getAdminToken()) {
    document.getElementById("adminLoginGate").style.display = "none";
    document.getElementById("adminDashboard").classList.remove("hidden");
    document.getElementById("adminNameDisplay").textContent = user.name.split(" ")[0];
    document.getElementById("adminWelcomeName").textContent = user.name;
    loadAdminDashboard();
  }
});

// ── Navigation ─────────────────────────────────────────────────────────────────

function showAdminPage(page) {
  document.querySelectorAll(".admin-page").forEach(p => p.classList.remove("active"));
  document.querySelectorAll(".admin-nav-item").forEach(n => n.classList.remove("active"));

  const pageEl = document.getElementById(`page-${page}`);
  if (pageEl) pageEl.classList.add("active");

  document.querySelectorAll(".admin-nav-item").forEach(n => {
    if (n.getAttribute("onclick")?.includes(`'${page}'`)) n.classList.add("active");
  });

  // Load data for the page
  if (page === "overview")    loadOverviewData();
  if (page === "doctors")     loadAdminDoctors();
  if (page === "appointments") loadAdminAppointments();
  if (page === "users")       loadAdminUsers();
  if (page === "add-doctor")  loadSpecialtiesForAdmin();
  if (page === "slots")       prepareSlotsAdminPage();
  if (page === "activity")    loadAdminActivity();
}

function loadAdminDashboard() {
  loadOverviewData();
  loadSpecialtiesForAdmin();
}

// ── Overview ───────────────────────────────────────────────────────────────────

async function loadOverviewData() {
  const token = getAdminToken();
  try {
    const [usersRes, doctorsRes, apptsRes] = await Promise.all([
      fetch(`${ADMIN_API}/api/admin/users`, { headers: { Authorization: `Bearer ${token}` } }),
      fetch(`${ADMIN_API}/api/doctors`),
      fetch(`${ADMIN_API}/api/admin/appointments`, { headers: { Authorization: `Bearer ${token}` } })
    ]);
    const users   = await usersRes.json();
    const doctors = await doctorsRes.json();
    const appts   = await apptsRes.json();
    adminAllAppointments = appts;

    document.getElementById("statUsers").textContent        = Array.isArray(users) ? users.length : "—";
    document.getElementById("statDoctors").textContent      = Array.isArray(doctors) ? doctors.length : "—";
    document.getElementById("statAppointments").textContent = Array.isArray(appts) ? appts.length : "—";

    // Recent appointments (last 5)
    const tbody = document.getElementById("recentAppointmentsBody");
    if (tbody && Array.isArray(appts)) {
      const recent = appts.slice(0, 5);
      tbody.innerHTML = recent.length ? recent.map(a => `
        <tr>
          <td><strong>${escapeHtml(a.patient_name || "")}</strong><br/><small style="color:var(--gray-400);">#${a.patient_id || "—"}</small></td>
          <td><small>${escapeHtml(a.patient_email || "—")}</small><br/><small>${escapeHtml(a.patient_phone || "—")}</small></td>
          <td>${escapeHtml(a.doctor_name || "")}</td>
          <td>${escapeHtml(a.specialty || "")}</td>
          <td>${formatAdminDate(a.slot_date)}</td>
          <td>${escapeHtml(a.slot_time || "")}</td>
          <td><small>${a.fee_before_insurance_aed != null ? `${formatAED(a.patient_estimated_pay_aed)} · ${escapeHtml((a.insurance_name || "").slice(0, 22))}${(a.insurance_name || "").length > 22 ? "…" : ""}` : "—"}</small></td>
          <td><span class="status-pill ${a.status}">${capitalize(a.status)}</span></td>
        </tr>
      `).join("") : '<tr><td colspan="8" style="text-align:center; color:var(--gray-400); padding:20px;">No appointments yet.</td></tr>';
    }
  } catch (err) {
    console.error("Overview load error:", err);
  }
}

// ── Doctors ────────────────────────────────────────────────────────────────────

async function loadAdminDoctors() {
  const tbody = document.getElementById("adminDoctorsBody");
  if (!tbody) return;
  tbody.innerHTML = '<tr><td colspan="7" style="text-align:center; color:var(--gray-400); padding:20px;"><i class="fa-solid fa-spinner fa-spin"></i> Loading...</td></tr>';

  try {
    const res     = await fetch(`${ADMIN_API}/api/doctors`);
    const doctors = await res.json();

    tbody.innerHTML = doctors.length ? doctors.map(d => `
      <tr>
        <td><strong>${d.full_name}</strong></td>
        <td><small style="color:var(--gray-500);">${escapeHtml(d.hospital || "—")}</small></td>
        <td>${d.specialty_name}</td>
        <td>${d.experience_years} yrs</td>
        <td><i class="fa-solid fa-star" style="color:#f59e0b;"></i> ${d.rating.toFixed(1)}</td>
        <td>${typeof formatAED === "function" ? formatAED(d.consultation_fee) : `AED ${d.consultation_fee}`}</td>
        <td>
          <button type="button" class="admin-action-btn" style="margin-right:6px;" onclick="openEditDoctorPanel(${d.id})">
            <i class="fa-solid fa-pen"></i> Edit
          </button>
          <button type="button" class="admin-action-btn danger" onclick="adminDeleteDoctor(${d.id}, '${escapeHtml(d.full_name)}')">
            <i class="fa-solid fa-trash"></i> Remove
          </button>
        </td>
      </tr>
    `).join("") : '<tr><td colspan="7" style="text-align:center; color:var(--gray-400); padding:20px;">No doctors found.</td></tr>';
  } catch {
    tbody.innerHTML = '<tr><td colspan="7" style="text-align:center; color:var(--red); padding:20px;">Failed to load doctors.</td></tr>';
  }
}

async function openEditDoctorPanel(doctorId) {
  const panel = document.getElementById("editDoctorPanel");
  const err = document.getElementById("editDoctorError");
  const specSel = document.getElementById("editDoctorSpecialty");
  if (!panel || !specSel) return;
  err?.classList.add("hidden");
  panel.classList.remove("hidden");
  specSel.innerHTML = "";
  try {
    const [docRes, specRes] = await Promise.all([
      fetch(`${ADMIN_API}/api/doctors/${doctorId}`),
      fetch(`${ADMIN_API}/api/specialties`)
    ]);
    const d = await docRes.json();
    const specs = await specRes.json();
    if (!docRes.ok) throw new Error(d.error || "Failed to load doctor.");
    specs.forEach(s => {
      const o = document.createElement("option");
      o.value = s.id;
      o.textContent = s.name;
      if (String(s.id) === String(d.specialty_id)) o.selected = true;
      specSel.appendChild(o);
    });
    document.getElementById("editDoctorId").value = d.id;
    document.getElementById("editDoctorName").value = d.full_name || "";
    document.getElementById("editDoctorExp").value = d.experience_years ?? 5;
    document.getElementById("editDoctorFee").value = d.consultation_fee ?? 250;
    const hIn = document.getElementById("editDoctorHospital");
    if (hIn) hIn.value = d.hospital || "";
    document.getElementById("editDoctorDays").value = d.available_days || "Mon,Tue,Wed,Thu";
    document.getElementById("editDoctorBio").value = d.bio || "";
    panel.scrollIntoView({ behavior: "smooth", block: "nearest" });
  } catch (e) {
    showToast(e.message || "Could not load doctor", true);
    panel.classList.add("hidden");
  }
}

function closeEditDoctorPanel() {
  document.getElementById("editDoctorPanel")?.classList.add("hidden");
}

async function adminSaveDoctorEdit() {
  const id = document.getElementById("editDoctorId")?.value;
  const err = document.getElementById("editDoctorError");
  const btn = document.getElementById("editDoctorSaveBtn");
  err?.classList.add("hidden");
  btn.disabled = true;
  try {
    const res = await fetch(`${ADMIN_API}/api/admin/doctors/${id}`, {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${getAdminToken()}`
      },
      body: JSON.stringify({
        full_name: document.getElementById("editDoctorName").value,
        specialty_id: parseInt(document.getElementById("editDoctorSpecialty").value, 10),
        bio: document.getElementById("editDoctorBio").value,
        experience_years: parseInt(document.getElementById("editDoctorExp").value, 10),
        consultation_fee: parseInt(document.getElementById("editDoctorFee").value, 10),
        available_days: document.getElementById("editDoctorDays").value,
        hospital: document.getElementById("editDoctorHospital")?.value || ""
      })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Save failed.");
    showToast("Doctor updated.");
    closeEditDoctorPanel();
    loadAdminDoctors();
  } catch (e) {
    err.textContent = e.message;
    err.classList.remove("hidden");
  } finally {
    btn.disabled = false;
  }
}

async function adminDeleteDoctor(doctorId, name) {
  if (!confirm(`Remove Dr. ${name} from the platform? This cannot be undone.`)) return;
  try {
    const res = await fetch(`${ADMIN_API}/api/admin/doctors/${doctorId}`, {
      method: "DELETE",
      headers: { Authorization: `Bearer ${getAdminToken()}` }
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error);
    showToast(`${name} removed successfully.`);
    loadAdminDoctors();
  } catch (err) {
    showToast(err.message, true);
  }
}

// ── Appointments ───────────────────────────────────────────────────────────────

async function loadAdminAppointments() {
  const tbody = document.getElementById("adminAppointmentsBody");
  if (!tbody) return;
  tbody.innerHTML = '<tr><td colspan="13" style="text-align:center; color:var(--gray-400); padding:20px;"><i class="fa-solid fa-spinner fa-spin"></i> Loading...</td></tr>';

  try {
    const res  = await fetch(`${ADMIN_API}/api/admin/appointments`, {
      headers: { Authorization: `Bearer ${getAdminToken()}` }
    });
    adminAllAppointments = await res.json();
    renderAdminAppointments(adminAllAppointments);
  } catch {
    tbody.innerHTML = '<tr><td colspan="13" style="text-align:center; color:var(--red); padding:20px;">Failed to load appointments.</td></tr>';
  }
}

function filterAdminAppointments() {
  const status = document.getElementById("apptStatusFilter")?.value || "";
  const filtered = status
    ? adminAllAppointments.filter(a => a.status === status)
    : adminAllAppointments;
  renderAdminAppointments(filtered);
}

function renderAdminAppointments(appts) {
  const tbody = document.getElementById("adminAppointmentsBody");
  if (!tbody) return;
  tbody.innerHTML = appts.length ? appts.map(a => `
    <tr>
      <td>#${a.id}</td>
      <td><strong>${escapeHtml(a.patient_name || "")}</strong><br/><small style="color:var(--gray-400);">user #${a.patient_id || "—"}</small></td>
      <td><small>${escapeHtml(a.patient_email || "—")}</small><br/><small>${escapeHtml(a.patient_phone || "—")}</small></td>
      <td>${escapeHtml(a.doctor_name || "")}</td>
      <td><small style="color:var(--gray-500);">${escapeHtml(a.doctor_hospital || "—")}</small></td>
      <td>${escapeHtml(a.specialty || "")}</td>
      <td>${formatAdminDate(a.slot_date)}</td>
      <td>${escapeHtml(a.slot_time || "")}</td>
      <td><small title="${escapeHtml(a.booking_notes || "")}">${escapeHtml((a.booking_notes || "").slice(0, 40))}${(a.booking_notes || "").length > 40 ? "…" : ""}</small></td>
      <td><small>${escapeHtml(a.insurance_name || "—")}</small></td>
      <td><small>${a.fee_before_insurance_aed != null ? `${formatAED(a.fee_before_insurance_aed)} → <strong>${formatAED(a.patient_estimated_pay_aed)}</strong> patient` : "—"}</small></td>
      <td><span class="status-pill ${a.status}">${capitalize(a.status)}</span></td>
      <td>
        ${a.status === "confirmed" ? `
          <button class="admin-action-btn success" onclick="updateApptStatus(${a.id}, 'completed')">
            <i class="fa-solid fa-check"></i> Complete
          </button>
          <button class="admin-action-btn danger" onclick="updateApptStatus(${a.id}, 'cancelled')">
            <i class="fa-solid fa-xmark"></i> Cancel
          </button>
        ` : "—"}
      </td>
    </tr>
  `).join("") : '<tr><td colspan="13" style="text-align:center; color:var(--gray-400); padding:20px;">No appointments found.</td></tr>';
}

async function updateApptStatus(apptId, status) {
  try {
    const res = await fetch(`${ADMIN_API}/api/admin/appointments/${apptId}/status`, {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${getAdminToken()}`
      },
      body: JSON.stringify({ status })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error);
    showToast(`Appointment marked as ${status}.`);
    loadAdminAppointments();
  } catch (err) {
    showToast(err.message, true);
  }
}

// ── Users ──────────────────────────────────────────────────────────────────────

async function loadAdminUsers() {
  const tbody = document.getElementById("adminUsersBody");
  if (!tbody) return;
  tbody.innerHTML = '<tr><td colspan="6" style="text-align:center; color:var(--gray-400); padding:20px;"><i class="fa-solid fa-spinner fa-spin"></i> Loading...</td></tr>';

  try {
    const res   = await fetch(`${ADMIN_API}/api/admin/users`, {
      headers: { Authorization: `Bearer ${getAdminToken()}` }
    });
    const users = await res.json();

    tbody.innerHTML = users.length ? users.map(u => `
      <tr>
        <td>${u.id}</td>
        <td><strong>${u.full_name}</strong></td>
        <td>${u.email}</td>
        <td>${u.phone || "—"}</td>
        <td><span class="status-pill ${u.role}">${capitalize(u.role)}</span></td>
        <td>${formatAdminDate(u.created_at?.split("T")[0] || u.created_at)}</td>
      </tr>
    `).join("") : '<tr><td colspan="6" style="text-align:center; color:var(--gray-400); padding:20px;">No users found.</td></tr>';
  } catch {
    tbody.innerHTML = '<tr><td colspan="6" style="text-align:center; color:var(--red); padding:20px;">Failed to load users.</td></tr>';
  }
}

// ── Add Doctor ─────────────────────────────────────────────────────────────────

async function loadSpecialtiesForAdmin() {
  const sel = document.getElementById("newDoctorSpecialty");
  if (!sel || sel.options.length > 1) return;
  try {
    const res  = await fetch(`${ADMIN_API}/api/specialties`);
    const data = await res.json();
    data.forEach(s => {
      const opt = document.createElement("option");
      opt.value = s.id;
      opt.textContent = s.name;
      sel.appendChild(opt);
    });
  } catch {}
}

function isoTodayAdmin() {
  const d = new Date();
  const z = n => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${z(d.getMonth() + 1)}-${z(d.getDate())}`;
}

async function prepareSlotsAdminPage() {
  const sel = document.getElementById("slotDoctorSelect");
  const dateIn = document.getElementById("slotDateInput");
  if (!sel || !dateIn) return;
  if (!dateIn.value) dateIn.value = isoTodayAdmin();
  if (sel.options.length <= 1) {
    try {
      const res = await fetch(`${ADMIN_API}/api/doctors`);
      const doctors = await res.json();
      sel.innerHTML = '<option value="">Select doctor…</option>';
      doctors.forEach(d => {
        const o = document.createElement("option");
        o.value = d.id;
        o.textContent = d.full_name;
        sel.appendChild(o);
      });
    } catch {
      sel.innerHTML = '<option value="">Could not load doctors</option>';
    }
  }
  loadAdminSlotsForDoctor();
}

async function loadAdminSlotsForDoctor() {
  const tbody = document.getElementById("adminSlotsBody");
  const errEl = document.getElementById("slotAdminError");
  const sel = document.getElementById("slotDoctorSelect");
  const dateIn = document.getElementById("slotDateInput");
  if (!tbody || !sel || !dateIn) return;
  errEl?.classList.add("hidden");
  const doctorId = sel.value;
  const dateStr = dateIn.value;
  if (!doctorId || !dateStr) {
    tbody.innerHTML = '<tr><td colspan="4" style="text-align:center; color:var(--gray-400); padding:20px;">Pick a doctor and date.</td></tr>';
    return;
  }
  tbody.innerHTML = '<tr><td colspan="4" style="text-align:center; color:var(--gray-400); padding:20px;"><i class="fa-solid fa-spinner fa-spin"></i> Loading…</td></tr>';
  try {
    const res = await fetch(
      `${ADMIN_API}/api/admin/doctors/${doctorId}/slots?date=${encodeURIComponent(dateStr)}`,
      { headers: { Authorization: `Bearer ${getAdminToken()}` } }
    );
    const rows = await res.json();
    if (!res.ok) throw new Error(rows.error || "Failed to load slots.");
    tbody.innerHTML = rows.length
      ? rows.map(r => {
        const booked = !!r.appointment_id;
        const notes = r.booking_notes ? String(r.booking_notes) : "";
        const notesHtml = notes
          ? `<br/><small title="${escapeHtml(notes)}">Notes: ${escapeHtml(notes.slice(0, 48))}${notes.length > 48 ? "…" : ""}</small>`
          : "";
        const patientCell = booked
          ? `<div><strong>${escapeHtml(r.patient_name || "—")}</strong></div><small style="color:var(--gray-500);">ID #${r.patient_id || "—"}</small><br/><small>${escapeHtml(r.patient_email || "")}</small><br/><small>${escapeHtml(r.patient_phone || "—")}</small>${notesHtml}`
          : "—";
        return `
        <tr>
          <td><strong>${escapeHtml(r.slot_time)}</strong></td>
          <td>${booked ? '<span class="status-pill confirmed">Booked</span>' : (r.is_booked ? '<span class="status-pill pending">Held</span>' : '<span class="status-pill" style="background:#ecfdf5;color:#065f46;">Free</span>')}</td>
          <td style="max-width:220px;">${patientCell}</td>
          <td>
            ${!booked ? `<button type="button" class="admin-action-btn danger" onclick="adminDeleteSlot(${r.id})"><i class="fa-solid fa-trash"></i></button>` : "—"}
          </td>
        </tr>`;
      }).join("")
      : '<tr><td colspan="4" style="text-align:center; color:var(--gray-400); padding:20px;">No slots for this day.</td></tr>';
  } catch (e) {
    tbody.innerHTML = '<tr><td colspan="4" style="text-align:center; color:var(--red); padding:20px;">Failed to load.</td></tr>';
    if (errEl) {
      errEl.textContent = e.message || "Error";
      errEl.classList.remove("hidden");
    }
  }
}

async function adminAddSlot(e) {
  e.preventDefault();
  const sel = document.getElementById("slotDoctorSelect");
  const dateIn = document.getElementById("slotDateInput");
  const timeEl = document.getElementById("newSlotTime");
  const btn = document.getElementById("adminAddSlotBtn");
  const doctorId = sel?.value;
  if (!doctorId) {
    showToast("Select a doctor first.", true);
    return;
  }
  btn.disabled = true;
  try {
    const res = await fetch(`${ADMIN_API}/api/admin/doctors/${doctorId}/slots`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${getAdminToken()}`
      },
      body: JSON.stringify({ slot_date: dateIn.value, slot_time: timeEl.value.trim() })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Failed");
    timeEl.value = "";
    showToast("Slot added.");
    loadAdminSlotsForDoctor();
  } catch (err) {
    showToast(err.message, true);
  } finally {
    btn.disabled = false;
  }
}

async function adminDeleteSlot(slotId) {
  if (!confirm("Remove this empty time slot?")) return;
  try {
    const res = await fetch(`${ADMIN_API}/api/admin/slots/${slotId}`, {
      method: "DELETE",
      headers: { Authorization: `Bearer ${getAdminToken()}` }
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Failed");
    showToast("Slot removed.");
    loadAdminSlotsForDoctor();
  } catch (err) {
    showToast(err.message, true);
  }
}

async function adminAddDoctor(e) {
  e.preventDefault();
  const btn     = document.getElementById("addDoctorBtn");
  const error   = document.getElementById("addDoctorError");
  const success = document.getElementById("addDoctorSuccess");

  const name    = document.getElementById("newDoctorName").value;
  const specId  = document.getElementById("newDoctorSpecialty").value;
  const exp     = document.getElementById("newDoctorExp").value;
  const fee     = document.getElementById("newDoctorFee").value;
  const days    = document.getElementById("newDoctorDays").value;
  const bio     = document.getElementById("newDoctorBio").value;

  error.classList.add("hidden");
  success.classList.add("hidden");
  btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Adding...';
  btn.disabled  = true;

  try {
    const res  = await fetch(`${ADMIN_API}/api/admin/doctors`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${getAdminToken()}`
      },
      body: JSON.stringify({
        full_name: name,
        specialty_id: parseInt(specId),
        bio,
        experience_years: parseInt(exp),
        consultation_fee: parseInt(fee),
        available_days: days,
        hospital: document.getElementById("newDoctorHospital")?.value || ""
      })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Failed to add doctor.");

    success.textContent = `✓ ${data.message}`;
    success.classList.remove("hidden");
    e.target.reset();
    showToast(`${name} added successfully!`);
  } catch (err) {
    error.textContent = err.message;
    error.classList.remove("hidden");
  } finally {
    btn.innerHTML = '<i class="fa-solid fa-plus"></i> Add Doctor';
    btn.disabled  = false;
  }
}

// ── Activity log ───────────────────────────────────────────────────────────────

async function loadAdminActivity() {
  const tbody = document.getElementById("adminActivityBody");
  if (!tbody) return;
  tbody.innerHTML = '<tr><td colspan="4" style="text-align:center; color:var(--gray-400); padding:20px;"><i class="fa-solid fa-spinner fa-spin"></i> Loading…</td></tr>';
  try {
    const res = await fetch(`${ADMIN_API}/api/admin/activity`, {
      headers: { Authorization: `Bearer ${getAdminToken()}` }
    });
    const rows = await res.json();
    if (!res.ok) throw new Error(rows.error || "Failed to load activity.");
    tbody.innerHTML = rows.length
      ? rows.map(r => `
        <tr>
          <td style="white-space:nowrap;"><small>${escapeHtml(r.created_at || "")}</small></td>
          <td><span class="status-pill ${r.admin_name ? "confirmed" : "pending"}">${escapeHtml(r.action || "")}</span></td>
          <td>${
            r.admin_name
              ? `<strong>${escapeHtml(r.admin_name)}</strong><br/><small style="color:var(--gray-500);">${escapeHtml(r.admin_email || "")}</small>`
              : "<em style=\"color:var(--gray-500);\">Patient / system</em>"
          }</td>
          <td style="max-width:460px; font-size:0.8rem; word-break:break-word;">${escapeHtml(r.detail || "")}</td>
        </tr>
      `).join("")
      : '<tr><td colspan="4" style="text-align:center; color:var(--gray-400); padding:20px;">No events logged yet.</td></tr>';
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="4" style="text-align:center; color:var(--red); padding:20px;">${escapeHtml(e.message)}</td></tr>`;
  }
}

// ── Utility ────────────────────────────────────────────────────────────────────

function formatAdminDate(dateStr) {
  if (!dateStr) return "—";
  const d = new Date(dateStr + (dateStr.includes("T") ? "" : "T00:00:00"));
  return d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

function capitalize(str) {
  return str ? str.charAt(0).toUpperCase() + str.slice(1) : "";
}

function escapeHtml(str) {
  return String(str).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
}

function togglePassword(inputId) {
  const input = document.getElementById(inputId);
  if (!input) return;
  input.type = input.type === "password" ? "text" : "password";
}

function toggleUserDropdown() {
  document.getElementById("userDropdown")?.classList.toggle("open");
}

function showToast(message, isError = false) {
  const toast = document.getElementById("toast");
  const msg   = document.getElementById("toastMessage");
  const icon  = toast?.querySelector(".toast-icon");
  if (!toast || !msg) return;
  msg.textContent = message;
  if (icon) {
    icon.className = `fa-solid ${isError ? "fa-circle-xmark" : "fa-circle-check"} toast-icon`;
    icon.style.color = isError ? "#ef4444" : "#10b981";
  }
  toast.classList.add("show");
  setTimeout(() => toast.classList.remove("show"), 3500);
}
