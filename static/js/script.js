/**
 * AI Cold Email Writer — client-side logic.
 *
 * Responsibilities:
 *  - Manage the tone/length chip selectors (act like radio groups).
 *  - Submit the form data to /api/generate and render the result.
 *  - Handle loading / error states.
 *  - Provide copy-to-clipboard, download-as-text, and follow-up actions.
 */

document.addEventListener("DOMContentLoaded", () => {
  // ---- Element references -------------------------------------------------
  const form = document.getElementById("email-form");
  const generateBtn = document.getElementById("generate-btn");
  const generateBtnLabel = document.getElementById("generate-btn-label");
  const errorMessage = document.getElementById("error-message");

  const envelopeFlap = document.getElementById("envelope-flap");
  const loadingState = document.getElementById("loading-state");
  const letter = document.getElementById("letter");

  const postmarkTone = document.getElementById("postmark-tone");
  const letterSubject = document.getElementById("letter-subject");
  const letterBody = document.getElementById("letter-body");
  const letterPs = document.getElementById("letter-ps");

  const copyBtn = document.getElementById("copy-btn");
  const downloadBtn = document.getElementById("download-btn");
  const followupBtn = document.getElementById("followup-btn");

  const toneGroup = document.getElementById("tone-group");
  const lengthGroup = document.getElementById("length-group");
  const languageSelect = document.getElementById("language");
  // Keeps track of the last successfully generated email so the
  // copy/download/follow-up buttons can reuse it without re-parsing the DOM.
  let lastResult = null;
  let lastRequestData = null;

  // ---- Chip group behaviour (acts like a set of radio buttons) -----------
  function setupChipGroup(group) {
    const chips = Array.from(group.querySelectorAll(".chip"));
    chips.forEach((chip) => {
      chip.addEventListener("click", () => {
        chips.forEach((c) => {
          c.classList.remove("active");
          c.setAttribute("aria-checked", "false");
        });
        chip.classList.add("active");
        chip.setAttribute("aria-checked", "true");
      });
    });
  }

  function getActiveChipValue(group) {
    const active = group.querySelector(".chip.active");
    return active ? active.dataset.value : null;
  }

  setupChipGroup(toneGroup);
  setupChipGroup(lengthGroup);

  // ---- UI state helpers -----------------------------------------------------
  function showLoading() {
    envelopeFlap.hidden = true;
    letter.hidden = true;
    loadingState.hidden = false;
  }

  function showLetter() {
    envelopeFlap.hidden = true;
    loadingState.hidden = true;
    letter.hidden = false;
  }

  function showEmptyState() {
    loadingState.hidden = true;
    letter.hidden = true;
    envelopeFlap.hidden = false;
  }

  function setError(message) {
    if (!message) {
      errorMessage.hidden = true;
      errorMessage.textContent = "";
      return;
    }
    errorMessage.hidden = false;
    errorMessage.textContent = message;
  }

  function setGeneratingState(isGenerating) {
    generateBtn.disabled = isGenerating;
    generateBtnLabel.textContent = isGenerating ? "Sealing…" : "Generate email";
  }

  // ---- Building the request payload from form fields ----------------------
  function collectFormData(isFollowup = false) {
    const formData = new FormData(form);
    const data = Object.fromEntries(formData.entries());
    data.tone = getActiveChipValue(toneGroup) || "professional";
    data.length = getActiveChipValue(lengthGroup) || "medium";
    data.language = languageSelect ? languageSelect.value : "English";
    data.is_followup = isFollowup;
    return data;
  }

  // ---- Rendering a successful result --------------------------------------
  function renderResult(result, tone) {
    lastResult = result;
    postmarkTone.textContent = tone.toUpperCase();
    letterSubject.textContent = result.subject || "(no subject)";
    letterBody.textContent = result.body || "";

    if (result.ps_line) {
      letterPs.hidden = false;
      letterPs.textContent = `P.S. ${result.ps_line}`;
    } else {
      letterPs.hidden = true;
      letterPs.textContent = "";
    }

    showLetter();
  }

  // ---- Core API call --------------------------------------------------------
  async function generateEmail(data) {
    setError(null);
    setGeneratingState(true);
    showLoading();

    try {
      const response = await fetch("/api/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data),
      });

      const payload = await response.json();

      if (!response.ok) {
        throw new Error(payload.error || "Something went wrong. Please try again.");
      }

      lastRequestData = data;
      renderResult(payload, data.tone);
    } catch (err) {
      setError(err.message);
      showEmptyState();
    } finally {
      setGeneratingState(false);
    }
  }

  // ---- Form submit handler --------------------------------------------------
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    setError(null);

    // Basic required-field validation before hitting the network.
    const requiredIds = ["sender_name", "recipient_name", "value_prop"];
    const missing = requiredIds.filter((id) => !document.getElementById(id).value.trim());

    if (missing.length > 0) {
      setError("Please fill in all required fields (marked with *).");
      return;
    }

    const data = collectFormData(false);
    generateEmail(data);
  });

  // ---- Follow-up button: reuses the last request's context -----------------
  followupBtn.addEventListener("click", () => {
    if (!lastRequestData) return;
    const followupData = { ...lastRequestData, is_followup: true };
    generateEmail(followupData);
  });

  // ---- Copy to clipboard -----------------------------------------------------
  copyBtn.addEventListener("click", async () => {
    if (!lastResult) return;
    const fullText = `Subject: ${lastResult.subject}\n\n${lastResult.body}${
      lastResult.ps_line ? `\n\nP.S. ${lastResult.ps_line}` : ""
    }`;

    try {
      await navigator.clipboard.writeText(fullText);
      copyBtn.textContent = "Copied!";
      copyBtn.classList.add("copied");
      setTimeout(() => {
        copyBtn.textContent = "Copy";
        copyBtn.classList.remove("copied");
      }, 1800);
    } catch (err) {
      setError("Could not copy to clipboard. Please select and copy the text manually.");
    }
  });

  // ---- Download as a .txt file -----------------------------------------------
  downloadBtn.addEventListener("click", () => {
    if (!lastResult) return;
    const fullText = `Subject: ${lastResult.subject}\n\n${lastResult.body}${
      lastResult.ps_line ? `\n\nP.S. ${lastResult.ps_line}` : ""
    }`;

    const blob = new Blob([fullText], { type: "text/plain" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "cold-email.txt";
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  });
});
