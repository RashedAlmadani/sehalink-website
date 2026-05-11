/**
 * Dedicated sign-up page (register.html) — two-step flow.
 */
const RP_API = window.location.origin;

function toggleRpPw(id) {
  const input = document.getElementById(id);
  if (!input) return;
  input.type = input.type === "password" ? "text" : "password";
}

function registerPageNext() {
  const err = document.getElementById("registerPageError");
  err.classList.add("hidden");
  const pw = document.getElementById("rpPassword").value;
  const pw2 = document.getElementById("rpPassword2").value;
  const email = document.getElementById("rpEmail").value.trim().toLowerCase();
  if (!email) {
    err.textContent = "Please enter your email.";
    err.classList.remove("hidden");
    return;
  }
  if (pw.length < 8) {
    err.textContent = "Password must be at least 8 characters.";
    err.classList.remove("hidden");
    return;
  }
  if (!/[A-Z]/.test(pw)) {
    err.textContent = "Password must contain at least one uppercase letter.";
    err.classList.remove("hidden");
    return;
  }
  if (!/\d/.test(pw)) {
    err.textContent = "Password must contain at least one digit.";
    err.classList.remove("hidden");
    return;
  }
  if (pw !== pw2) {
    err.textContent = "Password and confirmation do not match.";
    err.classList.remove("hidden");
    return;
  }
  document.getElementById("registerStep1").classList.add("hidden");
  document.getElementById("registerStep2").classList.remove("hidden");
  document.getElementById("regStepLabel1").classList.remove("active");
  document.getElementById("regStepLabel2").classList.add("active");
  document.getElementById("rpEid").focus();
}

function registerPageBack() {
  document.getElementById("registerPageError").classList.add("hidden");
  document.getElementById("registerStep2").classList.add("hidden");
  document.getElementById("registerStep1").classList.remove("hidden");
  document.getElementById("regStepLabel2").classList.remove("active");
  document.getElementById("regStepLabel1").classList.add("active");
}

function normalizeEmiratesDigits(value) {
  return String(value || "").replace(/\D/g, "");
}

document.getElementById("registerPageForm")?.addEventListener("submit", async e => {
  e.preventDefault();
  const err = document.getElementById("registerPageError");
  const btn = document.getElementById("rpSubmitBtn");
  err.classList.add("hidden");

  const email = document.getElementById("rpEmail").value.trim().toLowerCase();
  const password = document.getElementById("rpPassword").value;
  const password_confirm = document.getElementById("rpPassword2").value;
  const full_name = document.getElementById("rpName").value.trim();
  const phone = document.getElementById("rpPhone").value.trim();
  const eidDigits = normalizeEmiratesDigits(document.getElementById("rpEid").value);
  const dob = document.getElementById("rpDob").value.trim();

  if (password !== password_confirm) {
    err.textContent = "Password and confirmation do not match. Go back to step 1 to fix.";
    err.classList.remove("hidden");
    return;
  }
  if (eidDigits.length !== 15 || !eidDigits.startsWith("784")) {
    err.textContent = "Emirates ID must be 15 digits starting with 784.";
    err.classList.remove("hidden");
    return;
  }
  if (!full_name || !phone) {
    err.textContent = "Full name and mobile number are required.";
    err.classList.remove("hidden");
    return;
  }

  btn.disabled = true;
  btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Creating…';

  try {
    const res = await fetch(`${RP_API}/api/register`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        email,
        password,
        password_confirm,
        full_name,
        phone,
        emirates_id: eidDigits,
        date_of_birth: dob || undefined
      })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Registration failed.");
    localStorage.setItem("sehalink_token", data.token);
    localStorage.setItem("sehalink_user", JSON.stringify(data.user));
    window.location.href = "index.html?welcome=1";
  } catch (ex) {
    err.textContent = ex.message || "Something went wrong.";
    err.classList.remove("hidden");
  } finally {
    btn.disabled = false;
    btn.innerHTML = "<span>Create account</span>";
  }
});
