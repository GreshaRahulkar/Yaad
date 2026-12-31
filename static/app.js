(() => {
  const THEME_KEY = "yaad_theme";
  const body = document.body;

  // State
  let activeCategory = "all";
  let activePersonId = null;
  let allMemories = [];
  let people = [];
  let counts = { all: 0, photo: 0, video: 0, link: 0, note: 0, pdf: 0, voice: 0 };
  let stagedFiles = [];
  let askPhotoFile = null;
  let activeModalMemory = null;
  let chatMessages = [];

  // Elements
  const themeToggleBtn = document.getElementById("themeToggleBtn");
  const themeIcon = document.getElementById("themeIcon");
  const themeLabel = document.getElementById("themeLabel");
  const statusDot = document.getElementById("statusDot");
  const statusText = document.getElementById("statusText");
  const userAvatar = document.getElementById("userAvatar");
  const userName = document.getElementById("userName");
  const logoutBtn = document.getElementById("logoutBtn");
  const totalSavedMeta = document.getElementById("totalSavedMeta");

  const captureDropzone = document.getElementById("captureDropzone");
  const memoryTextInput = document.getElementById("memoryTextInput");
  const memoryFileInput = document.getElementById("memoryFileInput");
  const chooseFileBtn = document.getElementById("chooseFileBtn");
  const saveMemoryBtn = document.getElementById("saveMemoryBtn");
  const stagedFilesList = document.getElementById("stagedFilesList");

  const categoryTabs = document.getElementById("categoryTabs");
  const memoriesContainer = document.getElementById("memoriesContainer");

  const askBody = document.getElementById("askBody");
  const askEmptyState = document.getElementById("askEmptyState");
  const clearChatBtn = document.getElementById("clearChatBtn");
  const askForm = document.getElementById("askForm");
  const askQuestionInput = document.getElementById("askQuestionInput");
  const askAttachBtn = document.getElementById("askAttachBtn");
  const askPhotoInput = document.getElementById("askPhotoInput");
  const askAttachmentBar = document.getElementById("askAttachmentBar");
  const askAttachmentName = document.getElementById("askAttachmentName");
  const clearAskPhotoBtn = document.getElementById("clearAskPhotoBtn");
  const askSubmitBtn = document.getElementById("askSubmitBtn");

  const memoryModal = document.getElementById("memoryModal");
  const closeModalBtn = document.getElementById("closeModalBtn");
  const cancelModalBtn = document.getElementById("cancelModalBtn");
  const saveModalBtn = document.getElementById("saveModalBtn");
  const deleteMemoryBtn = document.getElementById("deleteMemoryBtn");
  const modalBadge = document.getElementById("modalBadge");
  const modalMeta = document.getElementById("modalMeta");
  const modalMedia = document.getElementById("modalMedia");
  const modalTitleInput = document.getElementById("modalTitleInput");
  const modalLinkWrap = document.getElementById("modalLinkWrap");
  const modalLink = document.getElementById("modalLink");
  const modalContentInput = document.getElementById("modalContentInput");
  const modalTagsInput = document.getElementById("modalTagsInput");

  const toastEl = document.getElementById("toast");
  let toastTimer = null;

  // Helpers
  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function showToast(msg, isError = false) {
    toastEl.textContent = msg;
    toastEl.classList.toggle("error", isError);
    toastEl.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove("show"), 3200);
  }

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

  async function apiFetch(url, options = {}) {
    const res = await fetch(url, options);
    if (res.status === 401) {
      window.location.href = "/auth";
      throw new Error("Unauthorized");
    }
    return res;
  }

  function updateStatusUI(geminiInfo) {
    const total = counts.all || 0;
    totalSavedMeta.textContent = `${total} saved`;
    const available = geminiInfo && geminiInfo.available;
    statusDot.classList.toggle("offline", !available);
    const label = available ? "Gemini ready" : (geminiInfo?.label || "BM25 mode");
    statusText.textContent = `${label} · ${total} saved`;
  }

  // Logout
  logoutBtn.addEventListener("click", async () => {
    await fetch("/api/auth/logout", { method: "POST" });
    window.location.href = "/auth";
  });

  // Load initial data
  let lastGeminiInfo = null;
  async function loadAll() {
    try {
      const [statusRes, memRes, peopleRes, chatRes] = await Promise.all([
        apiFetch("/api/status"),
        apiFetch("/api/memories?category=all"),
        apiFetch("/api/people"),
        apiFetch("/api/chat"),
      ]);

      const statusData = await statusRes.json();
      const memData = await memRes.json();
      const peopleData = await peopleRes.json();
      const chatData = await chatRes.json();

      if (statusData.user) {
        const displayName = statusData.user.name || statusData.user.email || "User";
        userName.textContent = displayName;
        userAvatar.textContent = displayName.charAt(0).toUpperCase();
      }

      counts = memData.counts || counts;
      allMemories = memData.memories || [];
      people = peopleData.people || [];
      chatMessages = chatData.messages || [];
      lastGeminiInfo = statusData.gemini || null;

      updateStatusUI(lastGeminiInfo);
      renderMemories();
      renderChat();
    } catch (err) {
      console.error("Failed to load dashboard:", err);
    }
  }

  // Multi-file staging
  function fileKey(file) {
    return `${file.name}::${file.size}::${file.lastModified}`;
  }

  function renderStagedFiles() {
    if (stagedFiles.length === 0) {
      stagedFilesList.innerHTML = "";
      stagedFilesList.classList.add("hidden");
      memoryFileInput.value = "";
      return;
    }

    stagedFilesList.classList.remove("hidden");
    const chipsHtml = stagedFiles
      .map(
        (file, idx) => `
      <div class="staged-file">
        <span class="staged-file-label" title="${escapeHtml(file.name)}">${escapeHtml(file.name)}</span>
        <button type="button" data-remove-file="${idx}" title="Remove file">×</button>
      </div>
    `
      )
      .join("");

    const clearAllHtml =
      stagedFiles.length > 1
        ? `<button type="button" class="staged-clear-all" data-clear-all-files="1">Clear all (${stagedFiles.length})</button>`
        : "";

    stagedFilesList.innerHTML = chipsHtml + clearAllHtml;
  }

  function addStagedFiles(fileList) {
    const incoming = Array.from(fileList || []);
    if (incoming.length === 0) return;
    const existingKeys = new Set(stagedFiles.map(fileKey));
    let added = 0;
    for (const file of incoming) {
      const key = fileKey(file);
      if (!existingKeys.has(key)) {
        stagedFiles.push(file);
        existingKeys.add(key);
        added++;
      }
    }
    memoryFileInput.value = "";
    renderStagedFiles();
    if (added > 1) {
      showToast(`${added} files ready to save.`);
    }
  }

  function clearStagedFiles() {
    stagedFiles = [];
    renderStagedFiles();
  }

  stagedFilesList.addEventListener("click", (e) => {
    const removeBtn = e.target.closest("[data-remove-file]");
    if (removeBtn) {
      const idx = Number(removeBtn.dataset.removeFile);
      stagedFiles.splice(idx, 1);
      renderStagedFiles();
      return;
    }
    if (e.target.closest("[data-clear-all-files]")) {
      clearStagedFiles();
    }
  });

  chooseFileBtn.addEventListener("click", () => memoryFileInput.click());
  memoryFileInput.addEventListener("change", () => {
    if (memoryFileInput.files && memoryFileInput.files.length > 0) {
      addStagedFiles(memoryFileInput.files);
    }
  });

  // Drag & drop (supports multiple files)
  ["dragenter", "dragover"].forEach((evt) => {
    captureDropzone.addEventListener(evt, (e) => {
      e.preventDefault();
      captureDropzone.classList.add("drag-over");
    });
  });
  ["dragleave", "drop"].forEach((evt) => {
    captureDropzone.addEventListener(evt, (e) => {
      e.preventDefault();
      captureDropzone.classList.remove("drag-over");
    });
  });
  captureDropzone.addEventListener("drop", (e) => {
    if (e.dataTransfer?.files?.length) {
      addStagedFiles(e.dataTransfer.files);
    }
  });

  // Save memory (text note/link, single file, or multiple files)
  async function saveMemory(categoryOverride = "") {
    const text = memoryTextInput.value.trim();
    if (!text && stagedFiles.length === 0) {
      showToast("Write a note, paste a link, or choose file(s) first.", true);
      return;
    }

    saveMemoryBtn.disabled = true;
    const prevText = saveMemoryBtn.textContent;

    try {
      if (stagedFiles.length === 0) {
        saveMemoryBtn.textContent = "Saving...";
        const fd = new FormData();
        fd.append("text", text);
        if (categoryOverride) fd.append("category_override", categoryOverride);

        const res = await apiFetch("/api/memories", { method: "POST", body: fd });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          showToast(data.detail || "Could not save memory.", true);
          return;
        }
        memoryTextInput.value = "";
        counts = data.counts || counts;
        allMemories.unshift(data.memory);
        updateStatusUI(lastGeminiInfo);
        renderMemories();
        showToast(`Saved ${data.memory.category.toUpperCase()} to Yaad.`);
        return;
      }

      const filesToUpload = [...stagedFiles];
      let savedCount = 0;
      let totalFaces = 0;
      const failedNames = [];

      for (let i = 0; i < filesToUpload.length; i++) {
        const file = filesToUpload[i];
        saveMemoryBtn.textContent =
          filesToUpload.length > 1 ? `Saving ${i + 1}/${filesToUpload.length}...` : "Saving...";

        const fd = new FormData();
        fd.append("text", text);
        if (categoryOverride) fd.append("category_override", categoryOverride);
        fd.append("file", file);

        try {
          const res = await apiFetch("/api/memories", { method: "POST", body: fd });
          const data = await res.json().catch(() => ({}));
          if (!res.ok) {
            failedNames.push(file.name);
            continue;
          }
          savedCount++;
          counts = data.counts || counts;
          allMemories.unshift(data.memory);
          if (data.memory.category === "photo" && data.faces_found > 0) {
            totalFaces += data.faces_found;
          }
          updateStatusUI(lastGeminiInfo);
          renderMemories();
        } catch {
          failedNames.push(file.name);
        }
      }

      if (totalFaces > 0) {
        try {
          const pRes = await apiFetch("/api/people");
          const pData = await pRes.json();
          people = pData.people || [];
          renderMemories();
        } catch {
          // Ignore refresh error
        }
      }

      if (failedNames.length === 0) {
        memoryTextInput.value = "";
        clearStagedFiles();
        showToast(
          savedCount === 1
            ? "Saved 1 item to Yaad."
            : `Saved ${savedCount} items to Yaad.`
        );
      } else {
        stagedFiles = filesToUpload.filter((f) => failedNames.includes(f.name));
        renderStagedFiles();
        showToast(
          `Saved ${savedCount} item(s). Failed: ${failedNames.join(", ")}`,
          true
        );
      }
    } finally {
      saveMemoryBtn.disabled = false;
      saveMemoryBtn.textContent = prevText;
    }
  }

  saveMemoryBtn.addEventListener("click", () => saveMemory());
  memoryTextInput.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
      e.preventDefault();
      saveMemory();
    }
  });

  // Quick "+ Add" button inside a section
  function triggerQuickAdd(cat) {
    if (cat === "note" || cat === "link") {
      memoryTextInput.focus();
      memoryTextInput.placeholder =
        cat === "link"
          ? "Paste a link (https://...) here and press Save..."
          : "Write your quick note here and press Ctrl+Enter...";
      return;
    }
    const acceptMap = {
      photo: "image/*",
      video: "video/*",
      pdf: "application/pdf",
      voice: "audio/*",
    };
    memoryFileInput.setAttribute("accept", acceptMap[cat] || "");
    memoryFileInput.click();
    setTimeout(() => memoryFileInput.removeAttribute("accept"), 1000);
  }

  // Category tabs
  categoryTabs.addEventListener("click", (e) => {
    const btn = e.target.closest(".tab-pill");
    if (!btn) return;
    activeCategory = btn.dataset.category;
    activePersonId = null;
    categoryTabs.querySelectorAll(".tab-pill").forEach((el) => {
      el.classList.toggle("active", el === btn);
    });
    renderMemories();
  });

  // Scan photos for faces
  async function runFaceScan(btn) {
    if (btn) {
      btn.disabled = true;
      btn.textContent = "Scanning...";
    }
    try {
      const res = await apiFetch("/api/people/scan", { method: "POST" });
      const data = await res.json();
      people = data.people || [];
      const memRes = await apiFetch("/api/memories?category=all");
      const memData = await memRes.json();
      allMemories = memData.memories || allMemories;
      renderMemories();
      showToast(
        `Scanned ${data.scanned_photos || 0} photos · found ${data.faces_detected || 0} faces.`
      );
    } catch {
      showToast("Face scan failed.", true);
    }
  }

  async function renamePerson(person) {
    const next = window.prompt("Name this person:", person.name === "Untitled" ? "" : person.name);
    if (next === null) return;
    const trimmed = next.trim() || "Untitled";
    try {
      const res = await apiFetch(`/api/people/${person.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: trimmed }),
      });
      if (!res.ok) throw new Error();
      person.name = trimmed;
      allMemories.forEach((m) => {
        (m.people || []).forEach((p) => {
          if (p.id === person.id) p.name = trimmed;
        });
        m.people_names = (m.people || []).map((p) => p.name);
      });
      renderMemories();
      showToast(`Renamed to "${trimmed}".`);
    } catch {
      showToast("Could not rename person.", true);
    }
  }

  // Rendering memories
  const SECTION_META = [
    { key: "photo", badge: "PHOTO", label: "Photos" },
    { key: "video", badge: "VIDEO", label: "Videos" },
    { key: "link", badge: "LINK", label: "Links" },
    { key: "note", badge: "NOTE", label: "Notes" },
    { key: "pdf", badge: "PDF", label: "PDFs" },
    { key: "voice", badge: "VOICE", label: "Voice" },
  ];

  function renderMemoryCard(mem) {
    const badgeClass = `badge-${mem.category}`;
    const badgeText = mem.category.toUpperCase();
    let bodyHtml = "";

    if (mem.category === "photo" && mem.file_url) {
      bodyHtml = `<div class="memory-thumb"><img src="${escapeHtml(mem.file_url)}" alt="${escapeHtml(mem.title)}" loading="lazy" /></div>`;
    } else if (mem.category === "video" && mem.file_url) {
      bodyHtml = `<div class="memory-thumb"><video src="${escapeHtml(mem.file_url)}" muted preload="metadata"></video></div>`;
    } else if (mem.category === "voice" && mem.file_url) {
      const snippet = mem.summary || mem.content || "Voice note";
      bodyHtml = `<div class="memory-snippet">${escapeHtml(snippet)}</div>`;
    } else {
      const snippet = mem.summary || mem.content || mem.source_url || "";
      bodyHtml = `<div class="memory-snippet">${escapeHtml(snippet)}</div>`;
    }

    return `
      <div class="memory-card" data-memory-id="${mem.id}">
        <div class="memory-card-top">
          <span class="memory-card-title" title="${escapeHtml(mem.title)}">${escapeHtml(mem.title)}</span>
          <span class="badge ${badgeClass}">${badgeText}</span>
        </div>
        ${bodyHtml}
      </div>
    `;
  }

  function renderMemories() {
    const sectionsToRender =
      activeCategory === "all"
        ? SECTION_META.filter((s) => {
            if (s.key === "photo") return true; // Keep Photos section prominent like screenshot
            return allMemories.some((m) => m.category === s.key);
          })
        : SECTION_META.filter((s) => s.key === activeCategory);

    if (sectionsToRender.length === 0) {
      memoriesContainer.innerHTML = `<div class="empty-state">Nothing saved here yet.</div>`;
      return;
    }

    const html = sectionsToRender
      .map((sec) => {
        let items = allMemories.filter((m) => m.category === sec.key);
        if (sec.key === "photo" && activePersonId !== null) {
          items = items.filter((m) => (m.people || []).some((p) => p.id === activePersonId));
        }

        let peopleHtml = "";
        if (sec.key === "photo") {
          const avatarsHtml =
            people.length === 0
              ? `<p class="people-hint">Click "Scan photos" or save a photo with faces to group people automatically.</p>`
              : `<div class="people-row">
                  ${people
                    .map(
                      (p) => `
                    <div class="person-chip ${activePersonId === p.id ? "active" : ""}" data-person-id="${p.id}" title="Click to filter · Double-click to rename">
                      <div class="person-avatar-wrap">
                        <img src="${escapeHtml(p.avatar_url)}" alt="${escapeHtml(p.name)}" />
                      </div>
                      <span class="person-name" data-rename-id="${p.id}">${escapeHtml(p.name)}</span>
                      <span class="person-count">${p.count}</span>
                    </div>
                  `
                    )
                    .join("")}
                </div>`;

          const filterChip =
            activePersonId !== null
              ? `<button type="button" class="mini-pill-btn" data-clear-person="1">Show all</button>`
              : "";

          peopleHtml = `
            <div class="people-block">
              <div class="people-header">
                <span class="people-title">People (${people.length})</span>
                <div class="capture-actions">
                  ${filterChip}
                  <button type="button" class="mini-pill-btn" data-scan-photos="1">Scan photos</button>
                </div>
              </div>
              ${avatarsHtml}
            </div>
          `;
        }

        const isGrid = sec.key === "photo" || sec.key === "video";
        const itemsHtml =
          items.length === 0
            ? `<div class="empty-state" style="padding:14px 8px;">No ${sec.label.toLowerCase()} saved yet.</div>`
            : `<div class="${isGrid ? "photo-grid" : "memory-list"}">${items.map(renderMemoryCard).join("")}</div>`;

        return `
          <div class="section-box">
            <div class="section-box-header">
              <div class="section-title-group">
                <span class="badge badge-${sec.key}">${sec.badge}</span>
                <span class="section-title">${sec.label}</span>
                <span class="section-count">(${items.length})</span>
              </div>
              <button type="button" class="mini-pill-btn" data-quick-add="${sec.key}">+ Add</button>
            </div>
            ${peopleHtml}
            ${itemsHtml}
          </div>
        `;
      })
      .join("");

    memoriesContainer.innerHTML = html;
  }

  // Event delegation on memories container
  memoriesContainer.addEventListener("click", (e) => {
    const scanBtn = e.target.closest("[data-scan-photos]");
    if (scanBtn) {
      runFaceScan(scanBtn);
      return;
    }

    const addBtn = e.target.closest("[data-quick-add]");
    if (addBtn) {
      triggerQuickAdd(addBtn.dataset.quickAdd);
      return;
    }

    if (e.target.closest("[data-clear-person]")) {
      activePersonId = null;
      renderMemories();
      return;
    }

    const renameSpan = e.target.closest("[data-rename-id]");
    if (renameSpan && e.detail === 2) {
      const pid = Number(renameSpan.dataset.renameId);
      const person = people.find((p) => p.id === pid);
      if (person) renamePerson(person);
      return;
    }

    const personChip = e.target.closest("[data-person-id]");
    if (personChip) {
      const pid = Number(personChip.dataset.personId);
      activePersonId = activePersonId === pid ? null : pid;
      renderMemories();
      return;
    }

    const card = e.target.closest("[data-memory-id]");
    if (card) {
      const mid = Number(card.dataset.memoryId);
      const mem = allMemories.find((m) => m.id === mid);
      if (mem) openMemoryModal(mem);
    }
  });

  // Memory Detail Modal
  function openMemoryModal(mem) {
    activeModalMemory = mem;
    modalBadge.className = `badge badge-${mem.category}`;
    modalBadge.textContent = mem.category.toUpperCase();
    modalMeta.textContent = `Indexed by ${mem.indexed_by || "local"} · ${(mem.created_at || "").slice(0, 16)}`;
    modalTitleInput.value = mem.title || "";
    modalContentInput.value = mem.content || mem.summary || "";
    modalTagsInput.value = mem.tags || "";

    if (mem.source_url) {
      modalLinkWrap.classList.remove("hidden");
      modalLink.href = mem.source_url;
      modalLink.textContent = mem.source_url;
    } else {
      modalLinkWrap.classList.add("hidden");
    }

    modalMedia.innerHTML = "";
    if (mem.category === "photo" && mem.file_url) {
      modalMedia.classList.remove("hidden");
      modalMedia.innerHTML = `<img src="${escapeHtml(mem.file_url)}" alt="${escapeHtml(mem.title)}" />`;
    } else if (mem.category === "video" && mem.file_url) {
      modalMedia.classList.remove("hidden");
      modalMedia.innerHTML = `<video src="${escapeHtml(mem.file_url)}" controls></video>`;
    } else if (mem.category === "voice" && mem.file_url) {
      modalMedia.classList.remove("hidden");
      modalMedia.innerHTML = `<audio src="${escapeHtml(mem.file_url)}" controls></audio>`;
    } else if (mem.category === "pdf" && mem.file_url) {
      modalMedia.classList.remove("hidden");
      modalMedia.innerHTML = `<div style="padding:18px;text-align:center;"><a href="${escapeHtml(mem.file_url)}" target="_blank" rel="noopener noreferrer" class="btn-outline" style="text-decoration:none;">Open PDF document ↗</a></div>`;
    } else {
      modalMedia.classList.add("hidden");
    }

    memoryModal.classList.remove("hidden");
  }

  function closeModal() {
    memoryModal.classList.add("hidden");
    activeModalMemory = null;
  }

  closeModalBtn.addEventListener("click", closeModal);
  cancelModalBtn.addEventListener("click", closeModal);
  memoryModal.addEventListener("click", (e) => {
    if (e.target === memoryModal) closeModal();
  });

  saveModalBtn.addEventListener("click", async () => {
    if (!activeModalMemory) return;
    saveModalBtn.disabled = true;
    try {
      const res = await apiFetch(`/api/memories/${activeModalMemory.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: modalTitleInput.value.trim(),
          content: modalContentInput.value,
          tags: modalTagsInput.value.trim(),
        }),
      });
      if (!res.ok) throw new Error();
      const data = await res.json();
      const idx = allMemories.findIndex((m) => m.id === activeModalMemory.id);
      if (idx !== -1) allMemories[idx] = data.memory;
      renderMemories();
      closeModal();
      showToast("Memory updated.");
    } catch {
      showToast("Could not update memory.", true);
    } finally {
      saveModalBtn.disabled = false;
    }
  });

  deleteMemoryBtn.addEventListener("click", async () => {
    if (!activeModalMemory) return;
    if (!window.confirm("Delete this memory permanently?")) return;
    deleteMemoryBtn.disabled = true;
    try {
      const res = await apiFetch(`/api/memories/${activeModalMemory.id}`, { method: "DELETE" });
      if (!res.ok) throw new Error();
      const data = await res.json();
      allMemories = allMemories.filter((m) => m.id !== activeModalMemory.id);
      counts = data.counts || counts;
      const pRes = await apiFetch("/api/people");
      const pData = await pRes.json();
      people = pData.people || [];
      updateStatusUI(lastGeminiInfo);
      renderMemories();
      closeModal();
      showToast("Memory deleted.");
    } catch {
      showToast("Could not delete memory.", true);
    } finally {
      deleteMemoryBtn.disabled = false;
    }
  });

  // =========================================================================
  // Ask Yaad Chat
  // =========================================================================

  function renderChat() {
    const hasMessages = chatMessages.length > 0;
    clearChatBtn.classList.toggle("hidden", !hasMessages);
    if (!hasMessages) {
      askBody.innerHTML = "";
      askBody.appendChild(askEmptyState);
      askEmptyState.classList.remove("hidden");
      return;
    }

    askEmptyState.classList.add("hidden");
    const html = chatMessages
      .map((msg) => {
        const sourcesHtml =
          msg.role === "assistant" && Array.isArray(msg.sources) && msg.sources.length > 0
            ? `<div class="chat-sources">
                ${msg.sources
                  .map(
                    (s) => `
                  <button type="button" class="source-chip" data-open-source="${s.id}">
                    <span class="badge badge-${escapeHtml(s.category)}" style="padding:1px 6px;font-size:9px;">${escapeHtml(s.category)}</span>
                    <span>${escapeHtml(s.title)}</span>
                  </button>
                `
                  )
                  .join("")}
              </div>`
            : "";

        const attachHtml = msg.attachment_name
          ? `<span class="chat-attachment-note">📎 ${escapeHtml(msg.attachment_name)}</span>`
          : "";

        return `
          <div class="chat-msg ${msg.role}">
            ${attachHtml}
            <div class="chat-bubble ${msg.pending ? "thinking-dots" : ""}">${escapeHtml(msg.content)}</div>
            ${sourcesHtml}
          </div>
        `;
      })
      .join("");

    askBody.innerHTML = html;
    askBody.scrollTop = askBody.scrollHeight;
  }

  askBody.addEventListener("click", (e) => {
    const suggestion = e.target.closest(".suggestion-chip");
    if (suggestion) {
      askQuestionInput.value = suggestion.dataset.q || "";
      submitQuestion();
      return;
    }

    const srcBtn = e.target.closest("[data-open-source]");
    if (srcBtn) {
      const mid = Number(srcBtn.dataset.openSource);
      const mem = allMemories.find((m) => m.id === mid);
      if (mem) openMemoryModal(mem);
    }
  });

  function setAskPhoto(file) {
    askPhotoFile = file;
    if (file) {
      askAttachmentName.textContent = file.name;
      askAttachmentBar.classList.remove("hidden");
    } else {
      askPhotoInput.value = "";
      askAttachmentBar.classList.add("hidden");
    }
  }

  askAttachBtn.addEventListener("click", () => askPhotoInput.click());
  askPhotoInput.addEventListener("change", () => {
    if (askPhotoInput.files && askPhotoInput.files[0]) {
      setAskPhoto(askPhotoInput.files[0]);
    }
  });
  clearAskPhotoBtn.addEventListener("click", () => setAskPhoto(null));

  clearChatBtn.addEventListener("click", async () => {
    await apiFetch("/api/chat", { method: "DELETE" });
    chatMessages = [];
    renderChat();
  });

  async function submitQuestion() {
    const q = askQuestionInput.value.trim();
    if (!q && !askPhotoFile) return;

    const fd = new FormData();
    fd.append("question", q);
    if (askPhotoFile) fd.append("photo", askPhotoFile);

    const attachedName = askPhotoFile ? askPhotoFile.name : null;
    askQuestionInput.value = "";
    setAskPhoto(null);

    chatMessages.push({
      role: "user",
      content: q || "What is in this photo?",
      attachment_name: attachedName,
    });
    const thinkingIndex = chatMessages.length;
    chatMessages.push({
      role: "assistant",
      content: "Searching your memories with Gemini...",
      pending: true,
    });
    renderChat();
    askSubmitBtn.disabled = true;

    try {
      const res = await apiFetch("/api/ask", { method: "POST", body: fd });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        chatMessages[thinkingIndex] = {
          role: "assistant",
          content: data.detail || "Sorry, something went wrong while searching your memories.",
          sources: [],
        };
      } else {
        chatMessages[thinkingIndex] = data.assistant_message;
      }
      renderChat();
    } catch {
      chatMessages[thinkingIndex] = {
        role: "assistant",
        content: "Could not reach the server. Please try again.",
        sources: [],
      };
      renderChat();
    } finally {
      askSubmitBtn.disabled = false;
      askQuestionInput.focus();
    }
  }

  askForm.addEventListener("submit", (e) => {
    e.preventDefault();
    submitQuestion();
  });

  // Boot
  loadAll();
})();
