// Authentication JavaScript
class AuthManager {
  constructor() {
    this.init();
  }

  init() {
    this.setupEventListeners();
    this.checkAuthState();
  }

  setupEventListeners() {
    // Tab switching
    const loginTab = document.getElementById("login-tab");
    const signupTab = document.getElementById("signup-tab");

    if (loginTab)
      loginTab.addEventListener("click", () => this.switchTab("login"));
    if (signupTab)
      signupTab.addEventListener("click", () => this.switchTab("signup"));

    // Form submissions
    const loginForm = document.getElementById("login-form");
    const signupForm = document.getElementById("signup-form");

    if (loginForm)
      loginForm.addEventListener("submit", (e) => this.handleLogin(e));
    if (signupForm)
      signupForm.addEventListener("submit", (e) => this.handleSignup(e));

    // Password toggles
    this.setupPasswordToggles();
  }

  switchTab(tab) {
    // Update tab buttons
    const loginTab = document.getElementById("login-tab");
    const signupTab = document.getElementById("signup-tab");

    if (loginTab) loginTab.classList.toggle("active", tab === "login");
    if (signupTab) signupTab.classList.toggle("active", tab === "signup");

    // Update forms
    const loginForm = document.getElementById("login-form");
    const signupForm = document.getElementById("signup-form");

    if (loginForm) loginForm.classList.toggle("active", tab === "login");
    if (signupForm) signupForm.classList.toggle("active", tab === "signup");

    // Clear form errors
    this.clearAllErrors();
  }

  setupPasswordToggles() {
    const passwordToggles = document.querySelectorAll(".password-toggle");
    passwordToggles.forEach((toggle) => {
      toggle.addEventListener("click", (e) => {
        e.preventDefault();
        const input = toggle.parentElement.querySelector("input");
        const icon = toggle.querySelector("i");

        if (input.type === "password") {
          input.type = "text";
          icon.classList.remove("fa-eye");
          icon.classList.add("fa-eye-slash");
        } else {
          input.type = "password";
          icon.classList.remove("fa-eye-slash");
          icon.classList.add("fa-eye");
        }
      });
    });
  }

  validatePassword(password) {
    return password.length >= 12 && password.length <= 256;
  }

  validateUsername(username) {
    return username.length >= 3 && username.length <= 32 && /^[a-zA-Z0-9_]+$/.test(username);
  }

  showError(fieldId, message) {
    const errorElement = document.getElementById(fieldId);
    if (errorElement) {
      errorElement.textContent = message;
    }
  }

  clearError(fieldId) {
    const errorElement = document.getElementById(fieldId);
    if (errorElement) {
      errorElement.textContent = "";
    }
  }

  clearAllErrors() {
    const errorElements = document.querySelectorAll(".error-message");
    errorElements.forEach((element) => (element.textContent = ""));
  }

  async handleLogin(e) {
    e.preventDefault();
    this.clearAllErrors();

    const username = document.getElementById("login-username").value.trim();
    const password = document.getElementById("login-password").value;

    let isValid = true;

    if (!username || !password) {
      this.showError("login-password-error", "Enter your username and password");
      isValid = false;
    }

    if (isValid) {
      try {
        const response = await apiFetch("/api/login", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ username, password }),
          credentials: "include",
        });

        const data = await response.json();

        if (response.ok) {
          window.location.href = "chat.html";
        } else {
          this.showError("login-password-error", data.error || "Login failed");
        }
      } catch (error) {
        console.error("Login error:", error);
        this.showError(
          "login-password-error",
          "Network error. Please try again."
        );
      }
    }
  }

  async handleSignup(e) {
    e.preventDefault();
    this.clearAllErrors();

    const username = document.getElementById("signup-username").value.trim();
    const name = document.getElementById("signup-name").value.trim();
    const password = document.getElementById("signup-password").value;
    const confirmPassword = document.getElementById(
      "signup-confirm-password"
    ).value;

    let isValid = true;

    // Validate username
    if (!username) {
      this.showError("signup-username-error", "Username is required");
      isValid = false;
    } else if (!this.validateUsername(username)) {
      this.showError(
        "signup-username-error",
        "Username must be 3 to 32 letters, numbers, or underscores"
      );
      isValid = false;
    }

    // Validate name
    if (!name) {
      this.showError("signup-name-error", "Full name is required");
      isValid = false;
    } else if (name.length < 2) {
      this.showError("signup-name-error", "Name must be at least 2 characters");
      isValid = false;
    }

    // Validate password
    if (!password) {
      this.showError("signup-password-error", "Password is required");
      isValid = false;
    } else if (!this.validatePassword(password)) {
      this.showError(
        "signup-password-error",
        "Password must contain 12 to 256 characters"
      );
      isValid = false;
    }

    // Validate confirm password
    if (!confirmPassword) {
      this.showError(
        "signup-confirm-password-error",
        "Please confirm your password"
      );
      isValid = false;
    } else if (password !== confirmPassword) {
      this.showError("signup-confirm-password-error", "Passwords do not match");
      isValid = false;
    }

    if (isValid) {
      try {
        const response = await apiFetch("/api/register", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            username,
            full_name: name,
            password,
          }),
          credentials: "include",
        });

        const data = await response.json();

        if (response.ok) {
          window.location.href = "chat.html";
        } else {
          // Show appropriate error message
          if (data.error?.includes("Username already exists")) {
            this.showError("signup-username-error", data.error);
          } else {
            this.showError(
              "signup-password-error",
              data.error || "Registration failed"
            );
          }
        }
      } catch (error) {
        console.error("Registration error:", error);
        this.showError(
          "signup-password-error",
          "Network error. Please try again."
        );
      }
    }
  }

  async checkAuthState() {
    try {
      const response = await fetch("/api/check-auth");
      if (response.ok) window.location.replace("chat.html");
    } catch {
      // Keep the form available when the server cannot be reached.
    }
  }
}

// Initialize the authentication manager
const authManager = new AuthManager();
