
"use strict";

/* ==========================================
   DOCUMIND AI - APPLICATION
========================================== */

const $ = (id) => document.getElementById(id);

let documents = [];
let conversations = [];

let currentConversationId = null;
let isSending = false;
let isSummarizing = false;

let selectedUploadFile = null;
let isUploading = false;

// AI SUGGESTED QUESTIONS
let isLoadingSuggestedQuestions = false;
let suggestedQuestionsRequest = 0;
let suggestedQuestionsCache = new Map();

const MAX_UPLOAD_SIZE = 10 * 1024 * 1024;

const messages = $("messages");
const chatForm = $("chat-form");
const questionInput = $("question");
const sendButton = $("send-button");
const conversationList = $("conversation-list");
const documentSelect = $("document-select");

const viewDetails = {
    dashboard: {
        title: "Your document workspace.",
        description: "Manage your PDFs, explore insights, and ask questions."
    },
    chat: {
        title: "Chat with your documents.",
        description: "Ask questions and get answers grounded in your PDFs."
    },
    summary: {
        title: "Understand documents faster.",
        description: "Generate summaries and discover important information."
    }
};

const summaryTitles = {
    complete: "Complete Summary",
    short: "Short Summary",
    detailed: "Detailed Summary",
    key_points: "Important Key Points",
    definitions: "Important Definitions",
    topics: "Topic-wise Summary"
};

/* ==========================================
   NAVIGATION
========================================== */

function showView(viewName) {
    if (!viewDetails[viewName]) return;

    document.querySelectorAll(".workspace-view").forEach((view) => {
        view.hidden = view.id !== `${viewName}-view`;
    });

    document.querySelectorAll(".workspace-nav-button").forEach((button) => {
        const active = button.dataset.view === viewName;

        button.classList.toggle("active", active);

        if (active) {
            button.setAttribute("aria-current", "page");
        } else {
            button.removeAttribute("aria-current");
        }
    });

    const title = $("page-title");
    const description = $("page-description");

    if (title) title.textContent = viewDetails[viewName].title;

    if (description) {
        description.textContent = viewDetails[viewName].description;
    }

    if (viewName === "chat") {
        setTimeout(() => questionInput?.focus(), 100);
    }

    window.scrollTo({ top: 0, behavior: "smooth" });
}

function initializeNavigation() {
    document.querySelectorAll("[data-view]").forEach((button) => {
        button.addEventListener("click", () => {
            showView(button.dataset.view);
        });
    });

    document.querySelectorAll("[data-go-view]").forEach((button) => {
        button.addEventListener("click", () => {
            showView(button.dataset.goView);
        });
    });

    showView("dashboard");
}

/* ==========================================
   NOTIFICATIONS
========================================== */

function notify(message, type = "info") {
    const status = $("upload-status");

    if (!status) {
        console.log(message);
        return;
    }

    status.textContent = message;
    status.className = `alert alert-${type} mt-3`;
    status.classList.remove("d-none");
}

function hideNotification() {
    $("upload-status")?.classList.add("d-none");
}

/* ==========================================
   MARKDOWN DISPLAY
========================================== */

function renderMarkdown(container, text) {
    const cleanedText = String(text || "")
        .replace(/\\([*_`])/g, "$1")
        .replace(/\r\n/g, "\n")
        .replace(/\n{3,}/g, "\n\n")
        .trim();

    if (
        typeof marked !== "undefined" &&
        typeof DOMPurify !== "undefined"
    ) {
        container.innerHTML = DOMPurify.sanitize(
            marked.parse(cleanedText)
        );
    } else {
        container.textContent = cleanedText;
        console.error("Markdown libraries are not loaded.");
    }
}

/* ==========================================
   WELCOME SCREEN
========================================== */

function showWelcome() {
    if (!messages) return;

    messages.replaceChildren();

    const welcome = document.createElement("div");
    welcome.className = "welcome-message";

    const icon = document.createElement("div");
    icon.className = "welcome-icon";
    icon.textContent = "✦";

    const heading = document.createElement("h3");
    heading.textContent = "Welcome to DOCUMIND AI";

    const paragraph = document.createElement("p");
    paragraph.textContent =
        "Upload a PDF and ask questions about its content.";

    const hint = document.createElement("p");
    hint.className = "welcome-hint";
    hint.textContent =
        "Your answers are generated using the uploaded documents.";

    welcome.append(icon, heading, paragraph, hint);
    messages.appendChild(welcome);
}

/* ==========================================
   SOURCE DISPLAY
========================================== */


// ==========================================
// GROUP PDF SOURCES
// ==========================================

function groupSources(sources = []) {

    const grouped = new Map();

    sources.forEach((source) => {

        const documentId = source.document_id;

        const filename =
            source.filename || source.file_name || "PDF";

        const pageNumber = Number(
            source.page_number ?? source.page
        );

        if (!documentId || !Number.isInteger(pageNumber) || pageNumber < 1) {
            return;
        }

        const key = documentId;

        if (!grouped.has(key)) {
            grouped.set(key, {
                documentId,
                filename,
                pages: new Set()
            });
        }

        grouped.get(key).pages.add(pageNumber);

    });

    return [...grouped.values()].map((source) => ({

        documentId: source.documentId,

        filename: source.filename,

        pages: [...source.pages].sort((a, b) => a - b)

    }));

}


// ==========================================
// RENDER CLICKABLE PDF SOURCES
// ==========================================

function renderSources(container, sources = []) {

    if (!Array.isArray(sources) || !sources.length) {
        return;
    }

    const groupedSources = groupSources(sources);

    if (!groupedSources.length) {
        return;
    }

    const sourceContainer = document.createElement("div");
    sourceContainer.className = "message-sources";

    const sourceTitle = document.createElement("span");
    sourceTitle.className = "source-heading";
    sourceTitle.textContent = "Sources";

    sourceContainer.appendChild(sourceTitle);

    groupedSources.forEach((source) => {

        source.pages.forEach((pageNumber) => {

            const link = document.createElement("a");

            link.className = "source-chip source-link";

            link.href =
                `/api/documents/${encodeURIComponent(source.documentId)}/file#page=${pageNumber}`;

            link.target = "_blank";

            link.rel = "noopener noreferrer";

            link.textContent =
                `${source.filename} · Page ${pageNumber}`;

            link.title =
                `Open ${source.filename} at page ${pageNumber}`;

            sourceContainer.appendChild(link);

        });

    });

    container.appendChild(sourceContainer);

}


/* ==========================================
   MESSAGE DISPLAY
========================================== */

function addMessage(role, text, sources = []) {
    if (!messages) return;

    messages.querySelector(".welcome-message")?.remove();

    const message = document.createElement("div");
    message.className = `message ${role}-message`;

    const content = document.createElement("div");
    content.className = "message-content";

    if (role === "assistant") {
        const cleanedText = String(text || "").replace(
            /【[^】]*\.pdf[^】]*】|\[[^\]\n]*\.pdf[^\]\n]*\]/gi,
            ""
        );

        renderMarkdown(content, cleanedText);
    } else {
        content.textContent = String(text || "");
    }

    message.appendChild(content);

    if (role === "assistant") {
        renderSources(message, sources);
    }

    messages.appendChild(message);
    messages.scrollTop = messages.scrollHeight;
}

/* ==========================================
   CHAT SENDING STATE
========================================== */

function setSending(sending) {
    isSending = sending;

    if (sendButton) {
        sendButton.disabled = sending;
        sendButton.textContent = sending ? "Thinking..." : "Send";
    }

    if (questionInput) {
        questionInput.disabled = sending;
    }
}

function showTyping() {
    if (!messages) return;

    const typing = document.createElement("div");
    typing.id = "typing-indicator";
    typing.className = "message message-assistant typing-indicator";
    typing.textContent = "DOCUMIND AI is thinking...";

    messages.appendChild(typing);
    messages.scrollTop = messages.scrollHeight;
}

function removeTyping() {
    $("typing-indicator")?.remove();
}

/* ==========================================
   API RESPONSE HANDLING
========================================== */

async function readJson(response) {
    const text = await response.text();

    let data;

    try {
        data = text ? JSON.parse(text) : {};
    } catch {
        throw new Error(
            "The server returned an invalid response. Check the Flask terminal."
        );
    }

    if (!response.ok) {
        throw new Error(
            data.error ||
            data.message ||
            `Request failed (${response.status}).`
        );
    }

    return data;
}

/* ==========================================
   DASHBOARD
========================================== */

function updateDashboardStats() {
    const documentCount = $("dashboard-doc-count");
    const chatCount = $("dashboard-chat-count");

    if (documentCount) {
        documentCount.textContent = String(documents.length);
    }

    if (chatCount) {
        chatCount.textContent = String(conversations.length);
    }

    renderRecentDocuments();
}

function renderRecentDocuments() {
    const container = $("recent-documents");
    if (!container) return;

    container.replaceChildren();

    if (!documents.length) {
        const empty = document.createElement("p");
        empty.className = "empty-state";
        empty.textContent =
            "No documents yet. Upload a PDF to get started.";

        container.appendChild(empty);
        return;
    }

    documents.slice(0, 5).forEach((doc) => {
        const id = doc.id || doc.document_id;
        const filename =
            doc.filename || doc.name || "Untitled PDF";

        const item = document.createElement("div");
        item.className = "recent-document-item";

        const fileIcon = document.createElement("div");
        fileIcon.className = "recent-document-icon";
        fileIcon.textContent = "PDF";

        const info = document.createElement("div");
        info.className = "recent-document-info";

        const name = document.createElement("strong");
        name.textContent = filename;
        name.title = filename;

        const subtitle = document.createElement("span");
        subtitle.textContent = "Uploaded document";

        info.append(name, subtitle);

        const actions = document.createElement("div");
        actions.className = "recent-document-actions";

        const chatButton = document.createElement("button");
        chatButton.type = "button";
        chatButton.className = "recent-action-button";
        chatButton.textContent = "Chat";

        chatButton.addEventListener("click", () => {
            if (documentSelect) {
                documentSelect.value = String(id);
                updateSummaryAvailability();
            }

            showView("chat");
            loadSuggestedQuestions();
        });

        const summaryButton = document.createElement("button");
        summaryButton.type = "button";
        summaryButton.className = "recent-action-button";
        summaryButton.textContent = "Summary";

        summaryButton.addEventListener("click", () => {
            if (documentSelect) {
                documentSelect.value = String(id);
                updateSummaryAvailability();
            }

            showView("summary");
        });

        actions.append(chatButton, summaryButton);
        item.append(fileIcon, info, actions);
        container.appendChild(item);
    });
}

/* ==========================================
   DOCUMENT MANAGEMENT
========================================== */

async function loadDocuments() {
    try {
        const response = await fetch("/api/documents/");
        const data = await readJson(response);

        documents = Array.isArray(data)
            ? data
            : (data.documents || []);

        renderDocuments();
        updateDashboardStats();

        // Update suggestions for the currently selected PDF.
        await loadSuggestedQuestions();

    } catch (error) {
        console.error("Loading documents failed:", error);

        if ($("document-list")) {
            $("document-list").textContent =
                "Unable to load documents.";
        }
    }
}

function renderDocuments() {
    if (documentSelect) {
        const previousValue = documentSelect.value;

        documentSelect.replaceChildren();

        const allOption = document.createElement("option");
        allOption.value = "";
        allOption.textContent = "Search all uploaded documents";

        documentSelect.appendChild(allOption);

        documents.forEach((doc) => {
            const option = document.createElement("option");

            option.value = String(
                doc.id || doc.document_id || ""
            );

            option.textContent =
                doc.filename || doc.name || "Untitled PDF";

            documentSelect.appendChild(option);
        });

        if (
            [...documentSelect.options].some(
                option => option.value === previousValue
            )
        ) {
            documentSelect.value = previousValue;
        }
    }

    const list = $("document-list");

    if (list) {
        list.replaceChildren();

        if (!documents.length) {
            const empty = document.createElement("p");
            empty.className = "empty-state";
            empty.textContent = "No PDFs uploaded yet.";
            list.appendChild(empty);
        } else {
            documents.forEach((doc) => {
                const id = doc.id || doc.document_id;

                const item = document.createElement("div");
                item.className = "document-item";

                const name = document.createElement("span");
                name.className = "document-name";
                name.textContent =
                    doc.filename || doc.name || "Untitled PDF";
                name.title = name.textContent;

                const remove = document.createElement("button");
                remove.type = "button";
                remove.className = "icon-button delete-document";
                remove.textContent = "×";
                remove.title = "Delete document";
                remove.setAttribute("aria-label", "Delete document");

                remove.addEventListener("click", () => {
                    deleteDocument(id);
                });

                item.append(name, remove);
                list.appendChild(item);
            });
        }
    }

    const count = $("doc-count");

    if (count) {
        count.textContent = String(documents.length);
    }

    updateSummaryAvailability();
}

/* ==========================================
   ENHANCED PDF UPLOAD
========================================== */

function formatFileSize(bytes) {
    if (bytes < 1024) {
        return `${bytes} bytes`;
    }

    if (bytes < 1024 * 1024) {
        return `${(bytes / 1024).toFixed(1)} KB`;
    }

    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function validatePDF(file) {
    if (!file) {
        return "Please select a PDF file.";
    }

    if (!file.name.toLowerCase().endsWith(".pdf")) {
        return "Only PDF files are supported.";
    }

    if (file.size === 0) {
        return "The selected PDF is empty.";
    }

    if (file.size > MAX_UPLOAD_SIZE) {
        return "File size exceeds the 10 MB limit.";
    }

    return null;
}

function selectUploadFile(file) {
    if (!file || isUploading) return;

    hideNotification();

    const error = validatePDF(file);

    if (error) {
        selectedUploadFile = null;

        $("upload-preview")?.classList.add("d-none");
        $("upload-progress-container")?.classList.add("d-none");

        const input = $("pdf-file");
        if (input) input.value = "";

        notify(error, "warning");
        return;
    }

    selectedUploadFile = file;

    const name = $("upload-file-name");
    const size = $("upload-file-size");

    if (name) {
        name.textContent = file.name;
        name.title = file.name;
    }

    if (size) {
        size.textContent = formatFileSize(file.size);
    }

    $("upload-preview")?.classList.remove("d-none");
    $("upload-progress-container")?.classList.add("d-none");
    $("upload-another")?.classList.add("d-none");
}

function clearUploadSelection() {
    if (isUploading) return;

    selectedUploadFile = null;

    const input = $("pdf-file");
    if (input) input.value = "";

    $("upload-preview")?.classList.add("d-none");
    $("upload-progress-container")?.classList.add("d-none");
    $("upload-another")?.classList.add("d-none");

    $("drop-zone")?.classList.remove("uploading");

    hideNotification();

    setUploadProgress(
        0,
        "Uploading PDF...",
        "Please wait while your document is uploaded."
    );
}

function setUploadProgress(percent, label, message) {
    const progress = Math.min(100, Math.max(0, percent));

    const fill = $("upload-progress-fill");
    const percentLabel = $("upload-progress-percent");
    const progressLabel = $("upload-progress-label");
    const progressMessage = $("upload-progress-message");
    const progressBar = $("upload-progress-bar");

    if (fill) {
        fill.style.width = `${progress}%`;
    }

    if (percentLabel) {
        percentLabel.textContent = `${progress}%`;
    }

    if (progressLabel) {
        progressLabel.textContent = label;
    }

    if (progressMessage) {
        progressMessage.textContent = message;
    }

    if (progressBar) {
        progressBar.setAttribute(
            "aria-valuenow",
            String(progress)
        );
    }
}

function setUploadInterfaceBusy(busy) {
    isUploading = busy;

    $("drop-zone")?.classList.toggle("uploading", busy);

    if ($("browse-pdf")) {
        $("browse-pdf").disabled = busy;
    }

    if ($("confirm-upload")) {
        $("confirm-upload").disabled = busy;
        $("confirm-upload").textContent =
            busy ? "Uploading..." : "Upload PDF";
    }

    if ($("remove-upload-file")) {
        $("remove-upload-file").disabled = busy;
    }

    if ($("pdf-file")) {
        $("pdf-file").disabled = busy;
    }
}

function uploadSelectedPDF() {
    if (!selectedUploadFile || isUploading) return;

    const file = selectedUploadFile;
    const error = validatePDF(file);

    if (error) {
        notify(error, "warning");
        return;
    }

    const formData = new FormData();
    formData.append("file", file);

    const xhr = new XMLHttpRequest();

    setUploadInterfaceBusy(true);

    $("upload-progress-container")?.classList.remove("d-none");
    $("upload-another")?.classList.add("d-none");

    setUploadProgress(
        0,
        "Uploading PDF...",
        "Please wait while your document is uploaded."
    );

    notify("Uploading your PDF...", "info");

    xhr.open("POST", "/api/documents/upload");
    xhr.timeout = 180000;

    xhr.upload.addEventListener("progress", (event) => {
        if (!event.lengthComputable) return;

        const percent = Math.round(
            (event.loaded / event.total) * 100
        );

        setUploadProgress(
            percent,
            percent >= 100 ? "Processing PDF..." : "Uploading PDF...",
            percent >= 100
                ? "Upload complete. The server is processing your document."
                : `${formatFileSize(event.loaded)} of ${formatFileSize(event.total)} uploaded.`
        );
    });

    xhr.addEventListener("load", async () => {
        let data = {};

        try {
            data = xhr.responseText
                ? JSON.parse(xhr.responseText)
                : {};
        } catch {
            finishUploadError(
                "The server returned an invalid response."
            );
            return;
        }

        if (xhr.status < 200 || xhr.status >= 300) {
            finishUploadError(
                data.error ||
                data.message ||
                `Upload failed (${xhr.status}).`
            );
            return;
        }

        selectedUploadFile = null;

        const input = $("pdf-file");
        if (input) input.value = "";

        $("upload-preview")?.classList.add("d-none");

        setUploadProgress(
            100,
            "Upload successful!",
            "Your PDF has been uploaded and processed."
        );

        notify(
            data.message || "PDF uploaded successfully.",
            "success"
        );

        setUploadInterfaceBusy(false);
        $("upload-another")?.classList.remove("d-none");

        const uploadedId =
            data.document?.document_id ||
            data.document?.id;

        await loadDocuments();

        if (uploadedId && documentSelect) {
            documentSelect.value = String(uploadedId);

            updateSummaryAvailability();

            await loadSuggestedQuestions();
        }
    });

    xhr.addEventListener("error", () => {
        finishUploadError(
            "Network error. Please check your connection and try again."
        );
    });

    xhr.addEventListener("timeout", () => {
        finishUploadError(
            "Upload timed out. Please try again."
        );
    });

    xhr.send(formData);
}

function finishUploadError(message) {
    console.error("PDF upload failed:", message);

    setUploadInterfaceBusy(false);

    setUploadProgress(
        0,
        "Upload failed",
        "Please check the error and try again."
    );

    notify(message, "danger");

    $("upload-another")?.classList.remove("d-none");
}

async function deleteDocument(documentId) {
    if (!documentId) {
        notify("Document ID is missing.", "danger");
        return;
    }

    if (!confirm("Are you sure you want to delete this PDF?")) {
        return;
    }

    try {
        const response = await fetch(
            `/api/documents/${encodeURIComponent(documentId)}`,
            { method: "DELETE" }
        );

        const data = await readJson(response);

        // Remove cached suggestions for the deleted PDF.
        suggestedQuestionsCache.delete(String(documentId));

        notify(data.message || "Document deleted.", "success");

        await loadDocuments();

    } catch (error) {
        console.error("Delete document failed:", error);
        notify(error.message || "Could not delete document.", "danger");
    }
}

/* ==========================================
   SMART SUMMARIZATION
========================================== */

function updateSummaryAvailability() {
    const button = $("generate-summary");

    if (!button) return;

    button.disabled = !documentSelect?.value || isSummarizing;
}

function setSummaryLoading(loading) {
    isSummarizing = loading;

    const button = $("generate-summary");
    const status = $("summary-status");

    if (button) {
        button.disabled = loading || !documentSelect?.value;

        button.textContent = loading
            ? "Generating Summary..."
            : "Generate Summary";
    }

    if (status && loading) {
        status.textContent =
            "Analyzing your PDF. This may take some time for long documents...";
        status.className = "small mt-3";
    }
}

function displaySummary(data) {
    const result = $("summary-result");
    const title = $("summary-title");
    const content = $("summary-content");

    const copyButton = $("copy-summary");
    const downloadButton = $("download-summary");

    if (!result || !title || !content) {
        console.error("Summary HTML elements are missing.");
        return;
    }

    const summaryTitle =
        summaryTitles[data.summary_type] || "Document Summary";

    title.textContent =
        `${summaryTitle} - ${data.filename || "PDF"}`;

    content.replaceChildren();

    renderMarkdown(
        content,
        data.summary || "No summary was returned."
    );

    const hasSummary = Boolean(
        data.summary && data.summary.trim()
    );

    if (copyButton) {
        copyButton.disabled = !hasSummary;
    }

    if (downloadButton) {
        downloadButton.disabled = !hasSummary;
    }

    result.classList.remove("d-none");
    $("summary-empty-state")?.classList.add("d-none");

    showView("summary");

    result.scrollIntoView({
        behavior: "smooth",
        block: "start"
    });
}

async function generateSummary() {
    if (isSummarizing) return;

    const documentId = documentSelect?.value;

    if (!documentId) {
        notify("Please select a PDF first.", "error");
        return;
    }

    const summaryType =
        $("summary-type")?.value || "complete";

    const summaryLength =
        $("summary-length")?.value || "medium";

    const selectedDocument = documents.find(
        doc => String(doc.id || doc.document_id) === String(documentId)
    );

    if (!selectedDocument) {
        notify("Selected document was not found.", "error");
        return;
    }

    $("summary-result")?.classList.add("d-none");
    $("summary-empty-state")?.classList.remove("d-none");

    if ($("copy-summary")) $("copy-summary").disabled = true;
    if ($("download-summary")) $("download-summary").disabled = true;

    const status = $("summary-status");

    if (status) {
        status.textContent = "";
    }

    setSummaryLoading(true);

    try {
        const response = await fetch(
            `/api/documents/${encodeURIComponent(documentId)}/summarize`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    summary_type: summaryType,
                    summary_length: summaryLength
                })
            }
        );

        const data = await readJson(response);

        displaySummary(data);

        if (status) {
            status.textContent = "Summary generated successfully!";
            status.className = "small mt-3 text-success";
        }

        notify("Summary generated successfully!", "success");

    } catch (error) {
        console.error("Summary generation error:", error);

        if (status) {
            status.textContent =
                error.message || "Could not generate summary.";

            status.className = "small mt-3 text-danger";
        }

        notify(
            error.message || "Could not generate summary.",
            "error"
        );

    } finally {
        setSummaryLoading(false);
    }
}

async function copySummary() {
    const content = $("summary-content");

    if (!content || !content.innerText.trim()) {
        notify("No summary available to copy.", "error");
        return;
    }

    try {
        await navigator.clipboard.writeText(
            content.innerText.trim()
        );

        notify("Summary copied successfully!", "success");

    } catch (error) {
        console.error("Copy error:", error);
        notify("Could not copy summary.", "error");
    }
}

function downloadSummary() {
    const content = $("summary-content");

    if (!content || !content.innerText.trim()) {
        notify("No summary available to download.", "error");
        return;
    }

    const title =
        $("summary-title")?.textContent || "Document Summary";

    const text = `${title}\n\n${content.innerText.trim()}`;

    const blob = new Blob(
        [text],
        { type: "text/plain;charset=utf-8" }
    );

    const url = URL.createObjectURL(blob);

    const link = document.createElement("a");

    link.href = url;
    link.download = "DOCUMIND_AI_Summary.txt";

    document.body.appendChild(link);
    link.click();
    link.remove();

    URL.revokeObjectURL(url);

    notify("Summary downloaded successfully!", "success");
}

/* ==========================================
   AI SUGGESTED QUESTIONS
========================================== */

async function loadSuggestedQuestions(forceRefresh = false) {
    const section = $("suggested-questions-section");
    const container = $("suggested-questions");
    const documentId = documentSelect?.value;

    if (!section || !container) return;

    // No PDF selected.
    if (!documentId) {
        suggestedQuestionsRequest++;
        isLoadingSuggestedQuestions = false;

        section.hidden = true;
        container.replaceChildren();

        return;
    }

    // Create a new request ID to prevent stale responses.
    const requestId = ++suggestedQuestionsRequest;

    // Use cached questions unless refresh is requested.
    if (
        !forceRefresh &&
        suggestedQuestionsCache.has(documentId)
    ) {
        renderSuggestedQuestions(
            suggestedQuestionsCache.get(documentId)
        );

        return;
    }

    isLoadingSuggestedQuestions = true;

    section.hidden = false;
    container.replaceChildren();

    const loading = document.createElement("p");
    loading.className = "suggested-questions-loading";
    loading.textContent = "✦ Generating questions from your PDF...";

    container.appendChild(loading);

    try {
        const response = await fetch(
            `/api/documents/${encodeURIComponent(documentId)}/suggested-questions`
        );

        const data = await readJson(response);

        // Ignore outdated requests.
        if (
            requestId !== suggestedQuestionsRequest ||
            documentSelect?.value !== documentId
        ) {
            return;
        }

        if (
            !Array.isArray(data.questions) ||
            !data.questions.length
        ) {
            throw new Error(
                "No suggested questions were generated."
            );
        }

        suggestedQuestionsCache.set(
            documentId,
            data.questions
        );

        renderSuggestedQuestions(data.questions);

    } catch (error) {
        console.error("Suggested questions error:", error);

        if (
            requestId !== suggestedQuestionsRequest ||
            documentSelect?.value !== documentId
        ) {
            return;
        }

        container.replaceChildren();

        const errorMessage = document.createElement("p");

        errorMessage.className = "suggested-questions-error";

        errorMessage.textContent =
            error.message ||
            "Could not generate suggested questions.";

        container.appendChild(errorMessage);

    } finally {
        if (requestId === suggestedQuestionsRequest) {
            isLoadingSuggestedQuestions = false;
        }
    }
}

/* ==========================================
   RENDER SUGGESTED QUESTIONS
========================================== */

function renderSuggestedQuestions(questions = []) {
    const section = $("suggested-questions-section");
    const container = $("suggested-questions");

    if (!section || !container) return;

    container.replaceChildren();

    if (!questions.length) {
        section.hidden = true;
        return;
    }

    questions.forEach((question, index) => {
        const button = document.createElement("button");

        button.type = "button";
        button.className = "suggested-question-button";
        button.textContent = question;

        button.setAttribute(
            "aria-label",
            `Ask suggested question ${index + 1}: ${question}`
        );

        button.addEventListener("click", () => {
            if (isSending || !questionInput) return;

            questionInput.value = question;

            showView("chat");

            chatForm?.requestSubmit();
        });

        container.appendChild(button);
    });

    section.hidden = false;
}

/* ==========================================
   REFRESH SUGGESTED QUESTIONS
========================================== */

async function refreshSuggestedQuestions() {
    const documentId = documentSelect?.value;

    if (!documentId) {
        notify(
            "Please select a PDF to generate suggested questions.",
            "warning"
        );

        return;
    }

    suggestedQuestionsCache.delete(documentId);

    await loadSuggestedQuestions(true);
}

/* ==========================================
   CHAT
========================================== */

async function sendQuestion(event) {
    event?.preventDefault();

    if (isSending) return;

    const question = questionInput?.value.trim();

    if (!question) {
        notify("Please enter a question.", "warning");
        return;
    }

    addMessage("user", question);
    questionInput.value = "";

    setSending(true);
    showTyping();

    try {
        const response = await fetch("/api/chat", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                question,
                document_id: documentSelect?.value || null,
                conversation_id: currentConversationId
            })
        });

        const data = await readJson(response);

        removeTyping();

        if (data.conversation_id) {
            currentConversationId = data.conversation_id;
        }

        addMessage(
            "assistant",
            data.answer || "No answer was returned.",
            data.sources || []
        );

        await loadConversations();

    } catch (error) {
        removeTyping();

        console.error("Chat request failed:", error);

        addMessage("assistant", `Sorry, ${error.message}`);

    } finally {
        setSending(false);
        questionInput?.focus();
    }
}

/* ==========================================
   CHAT HISTORY
========================================== */

async function loadConversations() {
    if (!conversationList) return;

    try {
        const response = await fetch("/api/conversations");
        const data = await readJson(response);

        conversations = data.conversations || [];

        conversationList.replaceChildren();

        if (!conversations.length) {
            const empty = document.createElement("p");
            empty.className = "empty-state";
            empty.textContent = "No previous conversations.";

            conversationList.appendChild(empty);
        } else {
            conversations.forEach((conversation) => {
                const item = document.createElement("div");
                item.className = "conversation-item";

                const openButton = document.createElement("button");
                openButton.type = "button";
                openButton.className = "conversation-open";
                openButton.textContent =
                    conversation.title || "New conversation";
                openButton.title = openButton.textContent;

                if (
                    String(conversation.id) ===
                    String(currentConversationId)
                ) {
                    openButton.classList.add("active");
                }

                openButton.addEventListener("click", () => {
                    openConversation(conversation.id);
                });

                const deleteButton = document.createElement("button");
                deleteButton.type = "button";
                deleteButton.className =
                    "icon-button delete-conversation";
                deleteButton.textContent = "×";
                deleteButton.title = "Delete conversation";
                deleteButton.setAttribute(
                    "aria-label",
                    "Delete conversation"
                );

                deleteButton.addEventListener("click", () => {
                    deleteConversation(conversation.id);
                });

                item.append(openButton, deleteButton);
                conversationList.appendChild(item);
            });
        }

        updateDashboardStats();

    } catch (error) {
        console.error("Loading chat history failed:", error);
        conversationList.textContent = "Unable to load chat history.";
    }
}

async function openConversation(conversationId) {
    if (!conversationId) return;

    try {
        const response = await fetch(
            `/api/conversations/${encodeURIComponent(conversationId)}`
        );

        const data = await readJson(response);
        const conversation = data.conversation;

        if (!conversation) {
            throw new Error("Conversation data was not found.");
        }

        currentConversationId = conversationId;
        showView("chat");

        messages.replaceChildren();

        const savedMessages = conversation.messages || [];

        if (!savedMessages.length) {
            showWelcome();
        } else {
            savedMessages.forEach((message) => {
                addMessage("user", message.question);

                addMessage(
                    "assistant",
                    message.answer,
                    message.sources || []
                );
            });
        }

        await loadConversations();

    } catch (error) {
        console.error("Opening conversation failed:", error);

        notify(
            error.message || "Could not open this conversation.",
            "danger"
        );
    }
}

async function deleteConversation(conversationId) {
    if (!confirm("Delete this conversation permanently?")) {
        return;
    }

    try {
        const response = await fetch(
            `/api/conversations/${encodeURIComponent(conversationId)}`,
            { method: "DELETE" }
        );

        const data = await readJson(response);

        if (
            String(currentConversationId) === String(conversationId)
        ) {
            startNewChat();
        }

        notify(data.message || "Conversation deleted.", "success");

        await loadConversations();

    } catch (error) {
        console.error("Deleting conversation failed:", error);

        notify(
            error.message || "Could not delete conversation.",
            "danger"
        );
    }
}

function startNewChat() {
    if (isSending) return;

    currentConversationId = null;

    showWelcome();
    showView("chat");

    if (questionInput) {
        questionInput.value = "";
        questionInput.focus();
    }

    loadConversations();
}

/* ==========================================
   THEME
========================================== */

function initializeTheme() {
    const savedTheme = localStorage.getItem("documind-theme");

    if (savedTheme === "dark") {
        document.body.classList.add("dark-mode");
    }

    updateThemeButton();

    $("theme-toggle")?.addEventListener("click", () => {
        document.body.classList.toggle("dark-mode");

        const dark = document.body.classList.contains("dark-mode");

        localStorage.setItem(
            "documind-theme",
            dark ? "dark" : "light"
        );

        updateThemeButton();
    });
}

function updateThemeButton() {
    const button = $("theme-toggle");

    if (!button) return;

    const dark = document.body.classList.contains("dark-mode");

    button.textContent = dark ? "☀️" : "🌙";

    button.setAttribute(
        "aria-label",
        dark ? "Switch to light mode" : "Switch to dark mode"
    );
}

/* ==========================================
   UPLOAD EVENTS
========================================== */

function initializeUploadEvents() {
    const pdfInput = $("pdf-file");
    const dropZone = $("drop-zone");
    const browseButton = $("browse-pdf");

    pdfInput?.addEventListener("change", (event) => {
        const file = event.target.files?.[0];

        if (file) {
            selectUploadFile(file);
        }
    });

    browseButton?.addEventListener("click", (event) => {
        event.stopPropagation();

        if (!isUploading) {
            pdfInput?.click();
        }
    });

    dropZone?.addEventListener("click", (event) => {
        if (
            event.target.closest("#browse-pdf") ||
            isUploading
        ) {
            return;
        }

        pdfInput?.click();
    });

    dropZone?.addEventListener("keydown", (event) => {
        if (
            (event.key === "Enter" || event.key === " ") &&
            event.target === dropZone
        ) {
            event.preventDefault();
            pdfInput?.click();
        }
    });

    dropZone?.addEventListener("dragover", (event) => {
        event.preventDefault();

        if (!isUploading) {
            dropZone.classList.add("drag-over");
        }
    });

    dropZone?.addEventListener("dragleave", (event) => {
        if (!dropZone.contains(event.relatedTarget)) {
            dropZone.classList.remove("drag-over");
        }
    });

    dropZone?.addEventListener("drop", (event) => {
        event.preventDefault();
        dropZone.classList.remove("drag-over");

        if (isUploading) return;

        const file = event.dataTransfer?.files?.[0];

        if (file) {
            selectUploadFile(file);
        }
    });

    $("remove-upload-file")?.addEventListener(
        "click",
        clearUploadSelection
    );

    $("confirm-upload")?.addEventListener(
        "click",
        uploadSelectedPDF
    );

    $("upload-another")?.addEventListener("click", () => {
        if (isUploading) return;

        clearUploadSelection();
        pdfInput?.click();
    });
}

/* ==========================================
   EVENT INITIALIZATION
========================================== */

function initializeApplicationEvents() {
    chatForm?.addEventListener("submit", sendQuestion);

    $("new-chat")?.addEventListener("click", startNewChat);
    $("clear-chat")?.addEventListener("click", startNewChat);

    $("generate-summary")?.addEventListener(
        "click",
        generateSummary
    );

    $("copy-summary")?.addEventListener("click", copySummary);
    $("download-summary")?.addEventListener("click", downloadSummary);

    $("refresh-suggested-questions")?.addEventListener(
        "click",
        refreshSuggestedQuestions
    );

    documentSelect?.addEventListener("change", () => {
        updateSummaryAvailability();

        $("summary-result")?.classList.add("d-none");
        $("summary-empty-state")?.classList.remove("d-none");

        if ($("copy-summary")) {
            $("copy-summary").disabled = true;
        }

        if ($("download-summary")) {
            $("download-summary").disabled = true;
        }

        const status = $("summary-status");

        if (status) {
            status.textContent = "";
            status.className = "small mt-3";
        }

        loadSuggestedQuestions();
    });
}

/* ==========================================
   APPLICATION START
========================================== */

document.addEventListener("DOMContentLoaded", () => {
    initializeNavigation();
    initializeTheme();
    initializeUploadEvents();
    initializeApplicationEvents();

    showWelcome();

    loadDocuments();
    loadConversations();

    updateSummaryAvailability();
});
