document.addEventListener("DOMContentLoaded", () => {
  const registerForm = document.getElementById("registerForm");
  const registerMessage = document.getElementById("registerMessage");

  if (!registerForm || !registerMessage) {
    return;
  }

  const setMessage = (message, isError = false) => {
    registerMessage.textContent = message;
    registerMessage.className = isError
      ? "mt-5 rounded-2xl border border-rose-400/30 bg-rose-400/10 px-4 py-3 text-sm text-rose-100"
      : "mt-5 rounded-2xl border border-emerald-400/30 bg-emerald-400/10 px-4 py-3 text-sm text-emerald-100";
  };

  registerForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    setMessage("Creating account...");

    const payload = Object.fromEntries(new FormData(registerForm).entries());

    try {
      const response = await fetch("/api/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || "Registration failed");
      }

      setMessage(data.message || "Registration successful");
      registerForm.reset();
      window.setTimeout(() => {
        window.location.href = "/";
      }, 1000);
    } catch (error) {
      setMessage(error.message, true);
    }
  });
});
