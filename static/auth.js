(() => {
  const THEME_KEY = "yaad_theme";
  const body = document.body;
  const themeToggleBtn = document.getElementById("themeToggleBtn");
  const themeIcon = document.getElementById("themeIcon");
  const themeLabel = document.getElementById("themeLabel");

  function applyTheme(theme) {
    const isLight = theme === "light";
    body.classList.toggle("theme-light", isLight);
    themeIcon.textContent = isLight ? "🌙" : "☀";
    themeLabel.textContent = isLight ? "Dark" : "Light";
    localStorage.setItem(THEME_KEY, theme);
  }

  applyTheme(localStorage.getItem(THEME_KEY) || "dark");
  themeToggleBtn.addEventListener("click", () => {
    applyTheme(body.classList.contains("theme-light") ? "dark" : "light");
  });

  // Auth mode switching
  let mode = "login";
  const tabLogin = document.getElementById("tabLogin");
  const tabRegister = document.getElementById("tabRegister");
  const nameFieldWrap = document.getElementById("nameFieldWrap");
  const confirmWrap = document.getElementById("confirmWrap");
  const nameInput = document.getElementById("nameInput");
  const emailInput = document.getElementById("emailInput");
  const passwordInput = document.getElementById("passwordInput");
  const confirmInput = document.getElementById("confirmInput");
  const authSubmitBtn = document.getElementById("authSubmitBtn");
  const authError = document.getElementById("authError");
  const pwToggleBtn = document.getElementById("pwToggleBtn");
  const authForm = document.getElementById("authForm");

  function showError(msg) {
    authError.textContent = msg;
    authError.classList.toggle("show", Boolean(msg));
  }

  function setMode(nextMode) {
    mode = nextMode;
    const isRegister = mode === "register";
    tabLogin.classList.toggle("active", !isRegister);
    tabRegister.classList.toggle("active", isRegister);
    nameFieldWrap.classList.toggle("hidden", !isRegister);
    confirmWrap.classList.toggle("hidden", !isRegister);
    passwordInput.setAttribute("autocomplete", isRegister ? "new-password" : "current-password");
    authSubmitBtn.textContent = isRegister ? "Create account" : "Sign in to Yaad";
    showError("");
  }

  tabLogin.addEventListener("click", () => setMode("login"));
  tabRegister.addEventListener("click", () => setMode("register"));

  pwToggleBtn.addEventListener("click", () => {
    const isPw = passwordInput.type === "password";
    passwordInput.type = isPw ? "text" : "password";
    pwToggleBtn.textContent = isPw ? "Hide" : "Show";
  });

  authForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    showError("");

    const email = emailInput.value.trim();
    const password = passwordInput.value;

    if (!email || !password) {
      showError("Please enter your email and password.");
      return;
    }

    let endpoint = "/api/auth/login";
    let payload = { email, password };

    if (mode === "register") {
      const name = nameInput.value.trim();
      const confirm = confirmInput.value;
      if (name.length < 2) {
        showError("Please enter your full name (at least 2 characters).");
        return;
      }
      if (password.length < 6) {
        showError("Password must be at least 6 characters.");
        return;
      }
      if (password !== confirm) {
        showError("Passwords do not match.");
        return;
      }
      endpoint = "/api/auth/register";
      payload = { name, email, password };
    }

    authSubmitBtn.disabled = true;
    const prevLabel = authSubmitBtn.textContent;
    authSubmitBtn.textContent = mode === "register" ? "Creating account..." : "Signing in...";

    try {
      const res = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        showError(data.detail || "Authentication failed. Please try again.");
        authSubmitBtn.disabled = false;
        authSubmitBtn.textContent = prevLabel;
        return;
      }
      window.location.href = "/";
    } catch {
      showError("Could not reach the Yaad server. Please check that it is running.");
      authSubmitBtn.disabled = false;
      authSubmitBtn.textContent = prevLabel;
    }
  });
})();
