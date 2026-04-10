document.addEventListener("DOMContentLoaded", () => {
  const searchForm = document.getElementById("searchPatientForm");
  const addRecordForm = document.getElementById("addRecordForm");
  const patientSearchMessage = document.getElementById("patientSearchMessage");
  const addRecordMessage = document.getElementById("addRecordMessage");
  const doctorResults = document.getElementById("doctorResults");

  let currentPatientId = "";

  if (searchForm && patientSearchMessage && doctorResults) {
    searchForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const query = document.getElementById("patientQuery")?.value?.trim();

      if (!query) {
        patientSearchMessage.textContent = "Enter a patient ID, email, or name.";
        return;
      }

      patientSearchMessage.textContent = "Searching patient...";

      try {
        const response = await fetch("/search-patient", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ query }),
        });

        const data = await response.json();

        if (!response.ok) {
          throw new Error(data.error || "Search failed");
        }

        currentPatientId = data.patient?._id || "";
        if (document.getElementById("recordPatientId") && currentPatientId) {
          document.getElementById("recordPatientId").value = currentPatientId;
        }

        patientSearchMessage.textContent = `Loaded patient ${data.patient?.full_name || data.patient?.email || currentPatientId}`;
        doctorResults.innerHTML = renderRecords(data.medical_records || []);
      } catch (error) {
        patientSearchMessage.textContent = error.message;
        doctorResults.textContent = "No patient loaded yet.";
      }
    });
  }

  if (addRecordForm && addRecordMessage) {
    addRecordForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const patientId = document.getElementById("recordPatientId")?.value?.trim();

      if (!patientId) {
        addRecordMessage.textContent = "Patient ID is required.";
        return;
      }

      const payload = {
        diagnosis: document.getElementById("diagnosis")?.value || "",
        prescription: document.getElementById("prescription")?.value || "",
        notes: document.getElementById("notes")?.value || "",
      };

      try {
        const response = await fetch(`/add-record/${patientId}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });

        const data = await response.json();

        if (!response.ok) {
          throw new Error(data.error || "Record creation failed");
        }

        addRecordMessage.textContent = data.message || "Medical record created.";
        addRecordForm.reset();
      } catch (error) {
        addRecordMessage.textContent = error.message;
      }
    });
  }

  function renderRecords(records) {
    if (!records.length) {
      return '<div class="rounded-2xl border border-white/10 bg-slate-950/50 px-4 py-3">No records found.</div>';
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
