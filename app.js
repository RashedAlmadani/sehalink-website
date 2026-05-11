/**
 * app.js — SehaLink Frontend JavaScript
 * ----------------------------------------
 * Handles:
 *   - Auth (login, register, logout, JWT storage)
 *   - Specialties & Doctors listing with filters
 *   - Doctor profile modal & time slot booking
 *   - My Appointments modal
 *   - AI Chat Widget
 *   - Toast notifications
 *   - Navbar scroll effect
 */

// Dynamically detect the API base URL — works on localhost AND any live/proxy domain
const API = window.location.origin;
const AI_API = window.location.origin;

/** Consultation fees are stored as whole AED (UAE Dirhams). */
function formatAED(amount) {
  if (amount === null || amount === undefined || amount === "") return "AED —";
  const n = Number(amount);
  if (Number.isNaN(n)) return "AED —";
  return `AED ${n.toLocaleString("en-AE")}`;
}

// ── State ──────────────────────────────────────────────────────────────────────
let allDoctors = [];
let allSpecialties = [];
let displayedCount = 0;
const PAGE_SIZE = 9;
let selectedSlotId = null;
let currentDoctorId = null;
let allSlotsForDoctor = [];
let selectedDate = null;
let adminAllAppointments = [];
let currentBookingDoctorFee = null;
let insuranceProvidersList = [];

// ── Auth Helpers ───────────────────────────────────────────────────────────────

function getToken() { return localStorage.getItem("sehalink_token"); }
function getUser()  { return JSON.parse(localStorage.getItem("sehalink_user") || "null"); }

function setAuth(token, user) {
  localStorage.setItem("sehalink_token", token);
  localStorage.setItem("sehalink_user", JSON.stringify(user));
  updateNavAuth();
}

function clearAuth() {
  localStorage.removeItem("sehalink_token");
  localStorage.removeItem("sehalink_user");
  updateNavAuth();
}

function updateNavAuth() {
  const user = getUser();
  const authButtons = document.getElementById("authButtons");
  const userMenu    = document.getElementById("userMenu");
  const nameDisplay = document.getElementById("userNameDisplay");
  const mobileGuest = document.getElementById("mobileMenuGuest");
  const mobileUser  = document.getElementById("mobileMenuUser");

  if (!authButtons) return;

  if (user) {
    authButtons.classList.add("hidden");
    userMenu.classList.remove("hidden");
    if (nameDisplay) nameDisplay.textContent = user.name.split(" ")[0];
    if (mobileGuest) mobileGuest.classList.add("hidden");
    if (mobileUser)  mobileUser.classList.remove("hidden");
  } else {
    authButtons.classList.remove("hidden");
    userMenu.classList.add("hidden");
    if (mobileGuest) mobileGuest.classList.remove("hidden");
    if (mobileUser)  mobileUser.classList.add("hidden");
  }
}

function toggleUserDropdown() {
  document.getElementById("userDropdown")?.classList.toggle("open");
}

document.addEventListener("click", (e) => {
  const menu = document.getElementById("userDropdown");
  if (menu && !e.target.closest(".user-menu")) menu.classList.remove("open");
});

async function logout() {
  const token = getToken();
  if (token) {
    try {
      await fetch(`${API}/api/logout`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` }
      });
    } catch {
      /* still clear client session */
    }
  }
  clearAuth();
  showToast("You have been logged out.");
  closeModal("appointmentsModal");
}

// ── Modal Helpers ──────────────────────────────────────────────────────────────

function openModal(id) {
  document.getElementById(id)?.classList.add("open");
  document.body.style.overflow = "hidden";
}

function closeModal(id) {
  document.getElementById(id)?.classList.remove("open");
  document.body.style.overflow = "";
}

function closeModalOnOverlay(e, id) {
  if (e.target === document.getElementById(id)) closeModal(id);
}

function switchModal(from, to) {
  closeModal(from);
  setTimeout(() => openModal(to), 150);
}

function togglePassword(inputId) {
  const input = document.getElementById(inputId);
  if (!input) return;
  input.type = input.type === "password" ? "text" : "password";
}

// ── Toast ──────────────────────────────────────────────────────────────────────

function showToast(message, isError = false) {
  const toast = document.getElementById("toast");
  const msg   = document.getElementById("toastMessage");
  const icon  = toast?.querySelector(".toast-icon");
  if (!toast || !msg) return;
  msg.textContent = message;
  if (icon) icon.className = `fa-solid ${isError ? "fa-circle-xmark" : "fa-circle-check"} toast-icon`;
  if (icon) icon.style.color = isError ? "#ef4444" : "#10b981";
  toast.classList.add("show");
  setTimeout(() => toast.classList.remove("show"), 3500);
}

// ── Navbar Scroll ──────────────────────────────────────────────────────────────

window.addEventListener("scroll", () => {
  const navbar = document.getElementById("navbar");
  if (navbar) navbar.classList.toggle("scrolled", window.scrollY > 20);
});

// ── Mobile Menu ────────────────────────────────────────────────────────────────

function toggleMobileMenu() {
  const menu = document.getElementById("mobileMenu");
  if (menu) menu.style.display = menu.style.display === "flex" ? "none" : "flex";
}
function closeMobileMenu() {
  const menu = document.getElementById("mobileMenu");
  if (menu) menu.style.display = "none";
}

// ── Auth Forms ─────────────────────────────────────────────────────────────────

async function handleLogin(e) {
  e.preventDefault();
  const btn   = document.getElementById("loginBtn");
  const error = document.getElementById("loginError");
  const email = document.getElementById("loginEmail").value.trim().toLowerCase();
  const pw    = document.getElementById("loginPassword").value;

  btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Logging in...';
  btn.disabled  = true;
  error.classList.add("hidden");

  try {
    const res  = await fetch(`${API}/api/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password: pw })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Login failed.");
    setAuth(data.token, data.user);
    closeModal("loginModal");
    showToast(`Welcome back, ${data.user.name.split(" ")[0]}!`);
    document.getElementById("loginForm").reset();
  } catch (err) {
    error.textContent = err.message;
    error.classList.remove("hidden");
  } finally {
    btn.innerHTML = "<span>Log In</span>";
    btn.disabled  = false;
  }
}

// ── Specialties ────────────────────────────────────────────────────────────────

async function loadSpecialties() {
  try {
    const res  = await fetch(`${API}/api/specialties`);
    allSpecialties = await res.json();
    renderSpecialties();
    populateSpecialtyFilter();
    populateAdminSpecialtySelect();
  } catch {
    const grid = document.getElementById("specialtiesGrid");
    if (grid) grid.innerHTML = '<p class="no-results">Could not load specialties.</p>';
  }
}

function renderSpecialties() {
  const grid = document.getElementById("specialtiesGrid");
  if (!grid) return;
  grid.innerHTML = allSpecialties.map(s => `
    <div class="specialty-card" onclick="filterBySpecialty(${s.id})" id="spec-${s.id}">
      <div class="specialty-icon"><i class="fa-solid ${s.icon}"></i></div>
      <div class="specialty-name">${s.name}</div>
      <div class="specialty-desc">${s.description || ""}</div>
    </div>
  `).join("");
}

function filterBySpecialty(id) {
  // Toggle active state on card
  document.querySelectorAll(".specialty-card").forEach(c => c.classList.remove("active"));
  const card = document.getElementById(`spec-${id}`);

  const filter = document.getElementById("specialtyFilter");
  if (filter) {
    if (filter.value == id) {
      filter.value = "";
      filterDoctors();
      return;
    }
    filter.value = id;
    if (card) card.classList.add("active");
  }

  filterDoctors();
  document.getElementById("doctors")?.scrollIntoView({ behavior: "smooth" });
}

function populateSpecialtyFilter() {
  const sel = document.getElementById("specialtyFilter");
  if (!sel) return;
  sel.innerHTML = '<option value="">All Specialties</option>';
  allSpecialties.forEach(s => {
    const opt = document.createElement("option");
    opt.value = s.id;
    opt.textContent = s.name;
    sel.appendChild(opt);
  });
}

function populateAdminSpecialtySelect() {
  const sel = document.getElementById("newDoctorSpecialty");
  if (!sel) return;
  sel.innerHTML = '<option value="">Select specialty...</option>';
  allSpecialties.forEach(s => {
    const opt = document.createElement("option");
    opt.value = s.id;
    opt.textContent = s.name;
    sel.appendChild(opt);
  });
}

// ── Doctors ────────────────────────────────────────────────────────────────────

async function loadDoctors() {
  try {
    const res = await fetch(`${API}/api/doctors`);
    allDoctors = await res.json();
    displayedCount = 0;
    renderDoctors(allDoctors.slice(0, PAGE_SIZE));
    displayedCount = Math.min(PAGE_SIZE, allDoctors.length);
    updateLoadMoreBtn(allDoctors.length);
  } catch {
    const grid = document.getElementById("doctorsGrid");
    if (grid) grid.innerHTML = '<p class="no-results">Could not load doctors. Make sure the backend is running.</p>';
  }
}

function renderDoctors(doctors, append = false) {
  const grid = document.getElementById("doctorsGrid");
  if (!grid) return;

  if (!append) grid.innerHTML = "";

  if (doctors.length === 0 && !append) {
    grid.innerHTML = '<p class="no-results"><i class="fa-solid fa-search" style="font-size:2rem; display:block; margin-bottom:12px;"></i>No doctors found matching your search.</p>';
    return;
  }

  doctors.forEach(d => {
    const card = document.createElement("div");
    card.className = "doctor-card";
    card.onclick = () => openDoctorModal(d.id);
    card.innerHTML = `
      <div class="doctor-card-top">
        <div class="doctor-avatar"><i class="fa-solid fa-user-doctor"></i></div>
        <div class="doctor-info">
          <div class="doctor-name">${d.full_name}</div>
          <div class="doctor-specialty">
            <i class="fa-solid ${d.specialty_icon || "fa-stethoscope"}"></i>
            ${d.specialty_name}
          </div>
          ${d.hospital ? `<div class="doctor-hospital"><i class="fa-solid fa-hospital"></i> ${escapeHtml(d.hospital)}</div>` : ""}
          <div class="doctor-rating">
            <i class="fa-solid fa-star"></i>
            ${d.rating.toFixed(1)} · ${d.experience_years} yrs exp
          </div>
        </div>
      </div>
      <p class="doctor-bio">${d.bio || "Experienced specialist dedicated to patient care."}</p>
      <div class="doctor-meta">
        <div class="doctor-meta-item"><i class="fa-solid fa-briefcase"></i>${d.experience_years} Years</div>
        <div class="doctor-meta-item"><i class="fa-solid fa-calendar-days"></i>${d.available_days || "Mon–Thu"}</div>
      </div>
      <div class="doctor-card-footer">
        <div class="doctor-fee">${formatAED(d.consultation_fee)} <span>/ visit</span></div>
        <button class="btn-book" onclick="event.stopPropagation(); openDoctorModal(${d.id})">Book Now</button>
      </div>
    `;
    grid.appendChild(card);
  });
}

function filterDoctors() {
  const search      = document.getElementById("doctorSearchInput")?.value.toLowerCase() || "";
  const specialtyId = document.getElementById("specialtyFilter")?.value || "";
  const sort        = document.getElementById("sortFilter")?.value || "rating";

  let filtered = allDoctors.filter(d => {
    const matchSearch = !search ||
      d.full_name.toLowerCase().includes(search) ||
      d.specialty_name.toLowerCase().includes(search) ||
      (d.hospital && String(d.hospital).toLowerCase().includes(search));
    const matchSpec = !specialtyId || String(d.specialty_id) === String(specialtyId);
    return matchSearch && matchSpec;
  });

  if (sort === "rating")      filtered.sort((a,b) => b.rating - a.rating);
  if (sort === "experience")  filtered.sort((a,b) => b.experience_years - a.experience_years);
  if (sort === "fee_asc")     filtered.sort((a,b) => a.consultation_fee - b.consultation_fee);
  if (sort === "fee_desc")    filtered.sort((a,b) => b.consultation_fee - a.consultation_fee);

  displayedCount = Math.min(PAGE_SIZE, filtered.length);
  renderDoctors(filtered.slice(0, PAGE_SIZE));
  updateLoadMoreBtn(filtered.length, filtered);
}

function loadMoreDoctors() {
  const search      = document.getElementById("doctorSearchInput")?.value.toLowerCase() || "";
  const specialtyId = document.getElementById("specialtyFilter")?.value || "";
  const sort        = document.getElementById("sortFilter")?.value || "rating";

  let filtered = allDoctors.filter(d => {
    const matchSearch = !search ||
      d.full_name.toLowerCase().includes(search) ||
      d.specialty_name.toLowerCase().includes(search) ||
      (d.hospital && String(d.hospital).toLowerCase().includes(search));
    const matchSpec = !specialtyId || String(d.specialty_id) === String(specialtyId);
    return matchSearch && matchSpec;
  });

  if (sort === "rating")      filtered.sort((a,b) => b.rating - a.rating);
  if (sort === "experience")  filtered.sort((a,b) => b.experience_years - a.experience_years);
  if (sort === "fee_asc")     filtered.sort((a,b) => a.consultation_fee - b.consultation_fee);
  if (sort === "fee_desc")    filtered.sort((a,b) => b.consultation_fee - a.consultation_fee);

  const next = filtered.slice(displayedCount, displayedCount + PAGE_SIZE);
  renderDoctors(next, true);
  displayedCount += next.length;
  updateLoadMoreBtn(filtered.length, filtered);
}

function updateLoadMoreBtn(total, filtered) {
  const btn = document.getElementById("loadMoreBtn");
  if (!btn) return;
  btn.style.display = displayedCount < total ? "inline-flex" : "none";
}

// ── Search Handlers ────────────────────────────────────────────────────────────

function handleNavSearch() {
  const val = document.getElementById("navSearchInput")?.value;
  if (!val) return;
  const doctorInput = document.getElementById("doctorSearchInput");
  if (doctorInput) doctorInput.value = val;
  filterDoctors();
  document.getElementById("doctors")?.scrollIntoView({ behavior: "smooth" });
}

function handleHeroSearch() {
  const val = document.getElementById("heroSearchInput")?.value;
  if (!val) return;
  const doctorInput = document.getElementById("doctorSearchInput");
  if (doctorInput) doctorInput.value = val;
  filterDoctors();
  document.getElementById("doctors")?.scrollIntoView({ behavior: "smooth" });
}

document.getElementById("navSearchInput")?.addEventListener("keydown", e => {
  if (e.key === "Enter") handleNavSearch();
});
document.getElementById("heroSearchInput")?.addEventListener("keydown", e => {
  if (e.key === "Enter") handleHeroSearch();
});

// ── Autocomplete Suggestions ───────────────────────────────────────────────────

function buildSuggestions(query) {
  if (!query || query.length < 1) return [];
  const q = query.toLowerCase();
  const suggestions = [];

  // Match specialties first
  allSpecialties.forEach(s => {
    if (s.name.toLowerCase().includes(q)) {
      suggestions.push({ type: "specialty", label: s.name, icon: s.icon, id: s.id });
    }
  });

  // Match doctors
  allDoctors.forEach(d => {
    if (
      d.full_name.toLowerCase().includes(q) ||
      d.specialty_name.toLowerCase().includes(q) ||
      (d.hospital && d.hospital.toLowerCase().includes(q))
    ) {
      suggestions.push({
        type: "doctor",
        label: d.full_name,
        sublabel: d.specialty_name,
        icon: d.specialty_icon || "fa-user-doctor",
        doctorId: d.id,
        specialtyId: d.specialty_id
      });
    }
  });

  // Deduplicate and limit to 8
  return suggestions.slice(0, 8);
}

function showSuggestions(inputEl, dropdownEl, query) {
  const items = buildSuggestions(query);
  if (!items.length || !query) {
    dropdownEl.style.display = "none";
    return;
  }
  dropdownEl.innerHTML = items.map((item, i) => {
    if (item.type === "specialty") {
      return `<div class="autocomplete-item" data-index="${i}" onclick="selectSuggestion('specialty', ${item.id}, '${item.label}', '${inputEl.id}', '${dropdownEl.id}')">
        <span class="autocomplete-icon specialty-icon-sm"><i class="fa-solid ${item.icon}"></i></span>
        <span class="autocomplete-label">${item.label}</span>
        <span class="autocomplete-type">Specialty</span>
      </div>`;
    } else {
      return `<div class="autocomplete-item" data-index="${i}" onclick="selectSuggestion('doctor', ${item.doctorId}, '${item.label}', '${inputEl.id}', '${dropdownEl.id}')">
        <span class="autocomplete-icon"><i class="fa-solid fa-user-doctor"></i></span>
        <span class="autocomplete-label">${item.label} <small>${item.sublabel}</small></span>
        <span class="autocomplete-type">Doctor</span>
      </div>`;
    }
  }).join("");
  dropdownEl.style.display = "block";
}

function selectSuggestion(type, id, label, inputId, dropdownId) {
  const inputEl = document.getElementById(inputId);
  const dropdownEl = document.getElementById(dropdownId);
  if (dropdownEl) dropdownEl.style.display = "none";

  if (type === "specialty") {
    // Filter by specialty
    const specialtyFilter = document.getElementById("specialtyFilter");
    const doctorInput = document.getElementById("doctorSearchInput");
    if (specialtyFilter) specialtyFilter.value = String(id);
    if (doctorInput) doctorInput.value = "";
    if (inputEl) inputEl.value = label;
    filterDoctors();
    document.getElementById("doctors")?.scrollIntoView({ behavior: "smooth" });
  } else {
    // Filter by doctor name
    const doctorInput = document.getElementById("doctorSearchInput");
    if (doctorInput) doctorInput.value = label;
    if (inputEl) inputEl.value = label;
    filterDoctors();
    document.getElementById("doctors")?.scrollIntoView({ behavior: "smooth" });
  }
}

function initAutocomplete(inputId, dropdownId) {
  const inputEl = document.getElementById(inputId);
  const dropdownEl = document.getElementById(dropdownId);
  if (!inputEl || !dropdownEl) return;

  inputEl.addEventListener("input", () => {
    showSuggestions(inputEl, dropdownEl, inputEl.value.trim());
  });

  inputEl.addEventListener("keydown", e => {
    if (e.key === "Escape") dropdownEl.style.display = "none";
    if (e.key === "ArrowDown") {
      const first = dropdownEl.querySelector(".autocomplete-item");
      if (first) first.focus();
    }
  });

  // Close dropdown when clicking outside
  document.addEventListener("click", e => {
    if (!inputEl.contains(e.target) && !dropdownEl.contains(e.target)) {
      dropdownEl.style.display = "none";
    }
  });
}

// ── Doctor Profile Modal ───────────────────────────────────────────────────────

function isoDateLocal(d) {
  const z = n => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${z(d.getMonth() + 1)}-${z(d.getDate())}`;
}

function isoTodayLocal() {
  return isoDateLocal(new Date());
}

function isoPlusDaysLocal(days) {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return isoDateLocal(d);
}

async function openDoctorModal(doctorId) {
  currentDoctorId = doctorId;
  selectedSlotId  = null;
  selectedDate    = null;
  currentBookingDoctorFee = null;
  insuranceProvidersList = [];
  openModal("doctorModal");

  const content = document.getElementById("doctorModalContent");
  content.innerHTML = '<div class="loading-spinner"><i class="fa-solid fa-spinner fa-spin"></i> Loading doctor profile...</div>';

  try {
    const [docRes, datesRes, insRes] = await Promise.all([
      fetch(`${API}/api/doctors/${doctorId}`),
      fetch(`${API}/api/doctors/${doctorId}/availability-dates`),
      fetch(`${API}/api/insurance-providers`)
    ]);
    const doc = await docRes.json();
    if (!docRes.ok) throw new Error();
    const availabilityDates = await datesRes.json();
    const insJson = insRes.ok ? await insRes.json() : [];
    insuranceProvidersList = Array.isArray(insJson) ? insJson : [];
    currentBookingDoctorFee = doc.consultation_fee;

    const today = isoTodayLocal();
    const maxPick = isoPlusDaysLocal(120);
    let initialDate = availabilityDates.find(d => d >= today) || today;

    const insOptions = insuranceProvidersList.length
      ? insuranceProvidersList.map(p => `
          <option value="${p.id}">${escapeHtml(p.name)} — demo: ${p.patient_copay_percent}% patient share</option>
        `).join("")
      : `<option value="" disabled>No insurers in database — restart the server after migrations</option>`;

    content.innerHTML = `
      <div class="doctor-modal-header">
        <div class="doctor-modal-avatar"><i class="fa-solid fa-user-doctor"></i></div>
        <div>
          <div class="doctor-modal-name">${escapeHtml(doc.full_name)}</div>
          <div class="doctor-specialty" style="display:inline-flex; margin-bottom:8px;">
            <i class="fa-solid ${doc.specialty_icon || "fa-stethoscope"}"></i> ${escapeHtml(doc.specialty_name || "")}
          </div>
          ${doc.hospital ? `<div class="doctor-modal-hospital"><i class="fa-solid fa-hospital"></i> ${escapeHtml(doc.hospital)}</div>` : ""}
          <div class="doctor-modal-meta">
            <div class="doctor-modal-meta-item"><i class="fa-solid fa-star" style="color:#f59e0b;"></i> ${Number(doc.rating).toFixed(1)} Rating</div>
            <div class="doctor-modal-meta-item"><i class="fa-solid fa-briefcase"></i> ${doc.experience_years} Years Exp.</div>
            <div class="doctor-modal-meta-item"><i class="fa-solid fa-coins"></i> ${formatAED(doc.consultation_fee)} / visit</div>
            <div class="doctor-modal-meta-item"><i class="fa-solid fa-calendar-days"></i> ${escapeHtml(doc.available_days || "Mon–Thu")}</div>
          </div>
        </div>
      </div>
      <p class="doctor-modal-bio">${escapeHtml(doc.bio || "Experienced specialist dedicated to providing quality patient care.")}</p>
      <div class="slots-section">
        <h3><i class="fa-solid fa-calendar-days" style="color:var(--primary);"></i> Book an appointment</h3>
        <p class="booking-flow-hint">Choose a date and time, select your UAE insurer, review the estimated price, then confirm.</p>
        ${!Array.isArray(availabilityDates) || availabilityDates.length === 0 ? `
          <p style="color:var(--gray-400); font-size:0.88rem;">No upcoming schedule in the system for this doctor yet.</p>
        ` : `
          <div class="booking-date-row">
            <label for="bookingDatePicker">Select date</label>
            <input type="date" id="bookingDatePicker" min="${today}" max="${maxPick}" value="${initialDate}" />
          </div>
          <div class="slots-grid" id="slotsGrid">
            <div class="loading-spinner" style="padding:12px;"><i class="fa-solid fa-spinner fa-spin"></i> Loading times…</div>
          </div>
          <div class="booking-notes">
            <label>Notes for Doctor <span class="optional">(optional)</span></label>
            <textarea id="bookingNotes" placeholder="Describe your symptoms or reason for visit..."></textarea>
          </div>
          <div class="booking-insurance-block" id="bookingInsuranceBlock">
            <div class="form-group" style="margin-bottom:10px;">
              <label for="bookingInsuranceSelect">Insurance provider <span style="color:var(--red);">*</span></label>
              <select id="bookingInsuranceSelect" class="booking-insurance-select">
                <option value="">Select your insurer…</option>
                ${insOptions}
              </select>
            </div>
            <div id="bookingPriceBreakdown" class="booking-price-breakdown" aria-live="polite"></div>
            <p class="booking-insurance-note">Demo estimate: “patient share” is the portion we assume you pay out of pocket for this visit; real claims depend on your plan.</p>
          </div>
          <button type="button" class="btn-primary full-width" id="confirmBookingBtn" onclick="confirmBooking(${doctorId})" disabled>
            <i class="fa-solid fa-calendar-check"></i> Confirm booking
          </button>
        `}
      </div>
    `;

    document.getElementById("bookingInsuranceSelect")?.addEventListener("change", updateBookingPricePanel);

    const picker = document.getElementById("bookingDatePicker");
    if (picker) {
      selectedDate = picker.value;
      picker.addEventListener("change", () => {
        selectedDate = picker.value;
        selectedSlotId = null;
        const ins = document.getElementById("bookingInsuranceSelect");
        if (ins) ins.value = "";
        updateBookingPricePanel();
        loadSlotsForBookingDate(doctorId, picker.value);
      });
      await loadSlotsForBookingDate(doctorId, picker.value);
    }
    updateBookingPricePanel();
  } catch {
    content.innerHTML = '<p class="no-results">Could not load doctor profile.</p>';
  }
}

async function loadSlotsForBookingDate(doctorId, dateStr) {
  const grid = document.getElementById("slotsGrid");
  if (!grid || !dateStr) return;
  grid.innerHTML = '<div class="loading-spinner" style="padding:12px;"><i class="fa-solid fa-spinner fa-spin"></i> Loading times…</div>';
  try {
    const res = await fetch(`${API}/api/doctors/${doctorId}/slots?date=${encodeURIComponent(dateStr)}`);
    const slots = await res.json();
    if (!res.ok) throw new Error();
    allSlotsForDoctor = slots;
    if (!slots.length) {
      grid.innerHTML = '<p style="color:var(--gray-400); font-size:0.88rem;">No time slots on this day. Try another date.</p>';
      updateBookingPricePanel();
      return;
    }
    grid.innerHTML = renderSlotButtons(slots);
    updateBookingPricePanel();
  } catch {
    grid.innerHTML = '<p class="no-results">Could not load time slots.</p>';
    updateBookingPricePanel();
  }
}

function renderSlotButtons(slots) {
  if (!slots.length) return '<p style="color:var(--gray-400); font-size:0.85rem;">No slots available for this date.</p>';
  return slots.map(s => `
    <button class="slot-btn ${s.is_booked ? "booked" : ""}"
      ${s.is_booked ? "disabled" : `onclick="selectSlot(${s.id}, this)"`}>
      ${s.slot_time}
    </button>
  `).join("");
}

function updateBookingPricePanel() {
  const sel = document.getElementById("bookingInsuranceSelect");
  const panel = document.getElementById("bookingPriceBreakdown");
  const btn = document.getElementById("confirmBookingBtn");
  if (!sel || !panel) return;

  const id = sel.value ? parseInt(sel.value, 10) : 0;
  if (!selectedSlotId || !id || currentBookingDoctorFee == null) {
    panel.innerHTML = "";
    if (btn) btn.disabled = true;
    return;
  }

  const prov = insuranceProvidersList.find(x => Number(x.id) === id);
  if (!prov) {
    if (btn) btn.disabled = true;
    return;
  }

  const before = Math.max(0, Number(currentBookingDoctorFee));
  const pct = Math.max(0, Math.min(100, Number(prov.patient_copay_percent)));
  const patient = Math.round(before * pct / 100);
  const cover = before - patient;

  panel.innerHTML = `
    <div class="booking-price-title"><i class="fa-solid fa-receipt"></i> Estimated consultation cost</div>
    <div class="booking-price-rows">
      <div class="booking-price-row"><span>Price before insurance</span><strong>${formatAED(before)}</strong></div>
      <div class="booking-price-row booking-price-muted"><span>Est. paid by insurance</span><span>${formatAED(cover)}</span></div>
      <div class="booking-price-row booking-price-highlight"><span>Your estimated share</span><strong>${formatAED(patient)}</strong></div>
    </div>
  `;
  if (btn) btn.disabled = false;
}

function selectSlot(slotId, btn) {
  if (!btn) return;
  selectedSlotId = slotId;
  document.querySelectorAll(".slot-btn").forEach(b => b.classList.remove("selected"));
  btn.classList.add("selected");
  updateBookingPricePanel();
}

async function confirmBooking(doctorId) {
  if (!getToken()) {
    closeModal("doctorModal");
    openModal("loginModal");
    showToast("Please log in to book an appointment.", true);
    return;
  }
  if (!selectedSlotId) {
    showToast("Please select a time slot.", true);
    return;
  }

  const insRaw = document.getElementById("bookingInsuranceSelect")?.value;
  const insVal = insRaw ? parseInt(insRaw, 10) : NaN;
  if (!Number.isFinite(insVal) || insVal < 1) {
    showToast("Please select your insurance provider to see pricing, then confirm.", true);
    return;
  }

  const btn   = document.getElementById("confirmBookingBtn");
  const notes = document.getElementById("bookingNotes")?.value || "";
  if (!btn) return;

  btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Booking...';
  btn.disabled  = true;

  try {
    const res  = await fetch(`${API}/api/appointments`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Authorization": `Bearer ${getToken()}`
      },
      body: JSON.stringify({
        doctor_id: doctorId,
        slot_id: selectedSlotId,
        notes,
        insurance_provider_id: insVal
      })
    });
    let data = {};
    try {
      data = await res.json();
    } catch {
      data = {};
    }
    if (!res.ok) throw new Error(data.error || `Booking failed (${res.status}).`);

    closeModal("doctorModal");
    showConfirmation(data.appointment);
  } catch (err) {
    showToast(err.message, true);
    btn.innerHTML = '<i class="fa-solid fa-calendar-check"></i> Confirm booking';
    updateBookingPricePanel();
  }
}

function showConfirmation(appt) {
  const details = document.getElementById("confirmationDetails");
  if (details) {
    const hasPrice = appt.fee_before_insurance_aed != null && appt.fee_before_insurance_aed !== "";
    const priceHtml = hasPrice ? `
      <div class="confirmation-price-block">
        <div class="confirmation-row"><span>Insurance</span><span>${escapeHtml(appt.insurance_name || "—")}</span></div>
        <div class="confirmation-row"><span>Price before insurance</span><span>${formatAED(appt.fee_before_insurance_aed)}</span></div>
        <div class="confirmation-row"><span>Est. insurance pays</span><span>${formatAED(appt.insurance_estimated_cover_aed)}</span></div>
        <div class="confirmation-row"><span>Your estimated share</span><span><strong>${formatAED(appt.patient_estimated_pay_aed)}</strong></span></div>
      </div>
    ` : "";
    details.innerHTML = `
      <div class="confirmation-row"><span>Doctor</span><span>${escapeHtml(appt.doctor_name || "")}</span></div>
      <div class="confirmation-row"><span>Specialty</span><span>${escapeHtml(appt.specialty || "")}</span></div>
      <div class="confirmation-row"><span>Date</span><span>${formatDate(appt.slot_date)}</span></div>
      <div class="confirmation-row"><span>Time</span><span>${escapeHtml(String(appt.slot_time || ""))}</span></div>
      ${priceHtml}
      <div class="confirmation-row"><span>Status</span><span style="color:var(--green); font-weight:700;">✓ Confirmed</span></div>
      <div class="confirmation-row"><span>Booking Ref</span><span>#SL-${String(appt.id).padStart(5,"0")}</span></div>
    `;
  }
  openModal("confirmationModal");
}

// ── My Appointments ────────────────────────────────────────────────────────────

async function openMyAppointments() {
  if (!getToken()) {
    openModal("loginModal");
    return;
  }
  openModal("appointmentsModal");
  const content = document.getElementById("appointmentsContent");
  content.innerHTML = '<div class="loading-spinner"><i class="fa-solid fa-spinner fa-spin"></i> Loading appointments...</div>';

  try {
    const res  = await fetch(`${API}/api/appointments`, {
      headers: { "Authorization": `Bearer ${getToken()}` }
    });
    const data = await res.json();

    if (!data.length) {
      content.innerHTML = `
        <div class="empty-state">
          <i class="fa-solid fa-calendar-xmark"></i>
          <p>You have no appointments yet.</p>
          <button class="btn-primary" style="margin-top:16px;" onclick="closeModal('appointmentsModal')">
            Browse Doctors
          </button>
        </div>
      `;
      return;
    }

    content.innerHTML = `<div class="appt-list">${data.map(a => `
      <div class="appt-item">
        <div class="appt-item-icon"><i class="fa-solid fa-user-doctor"></i></div>
        <div class="appt-item-info">
          <div class="appt-item-doctor">${escapeHtml(a.doctor_name || "")}</div>
          <div class="appt-item-detail">
            ${escapeHtml(a.specialty || "")} · ${formatDate(a.slot_date)} at ${escapeHtml(String(a.slot_time || ""))}
          </div>
          ${a.fee_before_insurance_aed != null && a.fee_before_insurance_aed !== "" ? `
            <div class="appt-item-pricing">
              Before insurance ${formatAED(a.fee_before_insurance_aed)} · Your est. share <strong>${formatAED(a.patient_estimated_pay_aed)}</strong>
              ${a.insurance_name ? `<span class="appt-ins-chip">${escapeHtml(a.insurance_name)}</span>` : ""}
            </div>
          ` : ""}
        </div>
        <span class="appt-badge ${a.status}">${capitalize(a.status)}</span>
        ${a.status === "confirmed" ? `
          <button class="appt-cancel-btn" onclick="cancelAppointment(${a.id}, this)">
            Cancel
          </button>
        ` : ""}
      </div>
    `).join("")}</div>`;
  } catch {
    content.innerHTML = '<p class="no-results">Could not load appointments.</p>';
  }
}

async function cancelAppointment(apptId, btn) {
  if (!confirm("Are you sure you want to cancel this appointment?")) return;
  btn.disabled  = true;
  btn.textContent = "Cancelling...";

  try {
    const res = await fetch(`${API}/api/appointments/${apptId}/cancel`, {
      method: "PUT",
      headers: { "Authorization": `Bearer ${getToken()}` }
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error);
    showToast("Appointment cancelled.");
    openMyAppointments();
  } catch (err) {
    showToast(err.message, true);
    btn.disabled  = false;
    btn.textContent = "Cancel";
  }
}

// ── AI Chat Widget ─────────────────────────────────────────────────────────────

function toggleAIChat() {
  const box = document.getElementById("aiChatBox");
  if (box) box.classList.toggle("open");
}

function aiInputKeydown(e) {
  if (e.key === "Enter") sendAIMessage();
}

function getAISessionId() {
  let sid = localStorage.getItem("sehalink_ai_session");
  if (!sid) {
    sid = "s-" + Math.random().toString(36).slice(2) + Date.now().toString(36);
    localStorage.setItem("sehalink_ai_session", sid);
  }
  return sid;
}

async function sendAIMessage() {
  const input = document.getElementById("aiInput");
  const msgs  = document.getElementById("aiMessages");
  if (!input || !msgs) return;

  const message = input.value.trim();
  if (!message) return;

  // Add user message
  msgs.innerHTML += `
    <div class="ai-msg user">
      <div class="ai-msg-bubble">${escapeHtml(message)}</div>
      <div class="ai-msg-avatar" style="background:linear-gradient(135deg,var(--primary),var(--primary-light)); color:white;">
        <i class="fa-solid fa-user"></i>
      </div>
    </div>
  `;
  input.value = "";
  scrollAIMessages();

  // Typing indicator
  const typingId = "typing-" + Date.now();
  msgs.innerHTML += `
    <div class="ai-msg bot" id="${typingId}">
      <div class="ai-msg-avatar"><i class="fa-solid fa-robot"></i></div>
      <div class="ai-msg-bubble ai-typing">
        <span></span><span></span><span></span>
      </div>
    </div>
  `;
  scrollAIMessages();

  try {
    const headers = { "Content-Type": "application/json" };
    const tok = getToken();
    if (tok) headers["Authorization"] = `Bearer ${tok}`;
    const aiSession = getAISessionId();
    const res  = await fetch(`${AI_API}/api/ai/chat`, {
      method: "POST",
      headers,
      body: JSON.stringify({ message, session_id: aiSession })
    });
    const data = await res.json();
    if (data.session_id) localStorage.setItem("sehalink_ai_session", data.session_id);

    document.getElementById(typingId)?.remove();

    let replyHtml = markdownToHtml(data.reply || "I'm not sure how to help with that.");
    if (data.specialist) {
      const specId = allSpecialties.find(s => s.name === data.specialist)?.id;
      replyHtml += `<br/><span class="ai-specialist-link" onclick="closeAIAndFilter(${specId || ""})">
        <i class="fa-solid fa-search"></i> View ${data.specialist} Doctors
      </span>`;
    }

    msgs.innerHTML += `
      <div class="ai-msg bot">
        <div class="ai-msg-avatar"><i class="fa-solid fa-robot"></i></div>
        <div class="ai-msg-bubble">${replyHtml}</div>
      </div>
    `;
    scrollAIMessages();
  } catch {
    document.getElementById(typingId)?.remove();
    msgs.innerHTML += `
      <div class="ai-msg bot">
        <div class="ai-msg-avatar"><i class="fa-solid fa-robot"></i></div>
        <div class="ai-msg-bubble">Sorry, I'm having trouble connecting. Please make sure the backend server is running.</div>
      </div>
    `;
    scrollAIMessages();
  }
}

function closeAIAndFilter(specId) {
  toggleAIChat();
  if (specId) {
    const sel = document.getElementById("specialtyFilter");
    if (sel) sel.value = specId;
    filterDoctors();
  }
  document.getElementById("doctors")?.scrollIntoView({ behavior: "smooth" });
}

function scrollAIMessages() {
  const msgs = document.getElementById("aiMessages");
  if (msgs) msgs.scrollTop = msgs.scrollHeight;
}

// ── Utility Helpers ────────────────────────────────────────────────────────────

function formatDate(dateStr) {
  if (!dateStr) return "";
  const d = new Date(dateStr + "T00:00:00");
  return d.toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric" });
}

function capitalize(str) {
  return str ? str.charAt(0).toUpperCase() + str.slice(1) : "";
}

function escapeHtml(str) {
  return str.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
}

function markdownToHtml(text) {
  return text
    .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
    .replace(/_(.*?)_/g, "<em>$1</em>")
    .replace(/\n/g, "<br/>");
}

// ── Init ───────────────────────────────────────────────────────────────────────

document.addEventListener("DOMContentLoaded", () => {
  updateNavAuth();
  const qs = new URLSearchParams(window.location.search);
  if (qs.get("welcome") === "1") {
    const u = getUser();
    if (u?.name) showToast(`Welcome to SehaLink, ${u.name.split(" ")[0]}!`);
    window.history.replaceState({}, "", window.location.pathname + window.location.hash);
  }
  if (document.getElementById("specialtiesGrid")) loadSpecialties();
  if (document.getElementById("doctorsGrid"))     loadDoctors();

  // Initialize autocomplete on all search inputs
  // Note: autocomplete needs data loaded first, so we call after a short delay
  // to ensure allDoctors and allSpecialties are populated
  setTimeout(() => {
    initAutocomplete("navSearchInput",    "navSearchDropdown");
    initAutocomplete("heroSearchInput",   "heroSearchDropdown");
    initAutocomplete("doctorSearchInput", "doctorSearchDropdown");
  }, 1500);
});
