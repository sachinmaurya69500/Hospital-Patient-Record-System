document.addEventListener("DOMContentLoaded", () => {
  const loadButton = document.getElementById("loadPortalButton");
  const portalMessage = document.getElementById("portalMessage");
  const portalRecords = document.getElementById("portalRecords");

  if (!loadButton || !portalMessage || !portalRecords) {
    return;
  }

  loadButton.addEventListener("click", async () => {
    portalMessage.textContent = "Loading your records...";
    portalRecords.innerHTML = "";

    try {
      const response = await fetch("/my-health-portal");
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || "Unable to load portal");
      }

      portalMessage.textContent = `Welcome ${data.patient?.full_name || data.patient?.email || "patient"}.`;
      portalRecords.innerHTML = renderRecords(data.medical_records || []);
    } catch (error) {
      portalMessage.textContent = error.message;
      portalRecords.innerHTML = "";
    }
  });

  function renderRecords(records) {
    if (!records.length) {
      return '<div class="rounded-2xl border border-white/10 bg-slate-950/50 px-4 py-3 text-slate-300">No records available.</div>';
    }

    return records
      .map(
        (record) => `
          <article class="rounded-2xl border border-white/10 bg-slate-950/50 px-4 py-4">
            <p class="text-xs uppercase tracking-[0.25em] text-slate-500">${record.created_at || ""}</p>
            <p class="mt-2 font-medium text-white">Diagnosis: ${escapeHtml(record.diagnosis || "")}</p>
            <p class="mt-1 text-slate-300">Prescription: ${escapeHtml(record.prescription || "")}</p>
            <p class="mt-1 text-slate-400">Notes: ${escapeHtml(record.notes || "")}</p>
          </article>
        `,
      )
      .join("");
  }

  function escapeHtml(value) {
    return value
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }
});
