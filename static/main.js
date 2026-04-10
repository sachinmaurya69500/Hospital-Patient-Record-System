document.addEventListener("DOMContentLoaded", () => {
  const loginForm = document.getElementById("loginForm");
  const loginMessage = document.getElementById("loginMessage");

  if (!loginForm || !loginMessage) {
    return;
  }

  const setMessage = (message, isError = false) => {
    loginMessage.textContent = message;
    loginMessage.className = isError
      ? "mt-5 rounded-2xl border border-rose-400/30 bg-rose-400/10 px-4 py-3 text-sm text-rose-100"
      : "mt-5 rounded-2xl border border-emerald-400/30 bg-emerald-400/10 px-4 py-3 text-sm text-emerald-100";
  };

  loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    setMessage("Sending login request...");

    const payload = Object.fromEntries(new FormData(loginForm).entries());

    try {
      const response = await fetch("/api/login", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(payload),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || "Login request failed");
      }

      if (data.otp_required) {
        setMessage(data.message || "OTP required");

        const otp = window.prompt("Enter the OTP sent to the registered email address:");
        if (!otp) {
          setMessage("OTP verification cancelled.", true);
          return;
        }

        const verifyResponse = await fetch("/api/verify-otp", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ otp }),
        });

        const verifyData = await verifyResponse.json();

        if (!verifyResponse.ok) {
          throw new Error(verifyData.error || "OTP verification failed");
        }

        setMessage(verifyData.message || "Login successful");
        loginForm.reset();
        return;
      }

      setMessage(data.message || "Login successful");
      loginForm.reset();
    } catch (error) {
      setMessage(error.message, true);
    }
  });
});
