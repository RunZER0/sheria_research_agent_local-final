const messages = document.getElementById("messages");
const steps = document.getElementById("steps");
const sources = document.getElementById("sources");
const guard = document.getElementById("guard");
const form = document.getElementById("composer");
const promptBox = document.getElementById("prompt");
const sendButton = document.getElementById("send");
const clearButton = document.getElementById("clear");
const kenyaMode = document.getElementById("kenyaMode");
const strictMode = document.getElementById("strictMode");
const health = document.getElementById("health");
const currentStateSummary = document.getElementById("current-state-summary");
const currentNextAction = document.getElementById("current-next-action");

let sessionId = crypto.randomUUID();
let currentAssistantBody = null;

init();

async function init() {
  try {
    const res = await fetch("/health");
    const data = await res.json();
    health.textContent = data.ok
      ? `${data.model} · thinking ${data.thinking}`
      : "not ready";
  } catch {
    health.textContent = "backend unavailable";
  }
}

clearButton.addEventListener("click", () => {
  messages.innerHTML = "";
  steps.innerHTML = "";
  sources.innerHTML = "";
  guard.textContent = "No run yet.";
  sessionId = crypto.randomUUID();
  addMessage("system", "View cleared. New local session started.");
  if (currentStateSummary) currentStateSummary.textContent = "Idle.";
  if (currentNextAction) currentNextAction.textContent = "Next: —";
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = promptBox.value.trim();
  if (!text) return;

  promptBox.value = "";
  sendButton.disabled = true;
  steps.innerHTML = "";
  sources.innerHTML = "";
  guard.textContent = "Running...";

  addMessage("user", text);
  currentAssistantBody = addMessage("assistant", "");

  try {
    await runResearch(text);
  } catch (error) {
    addStep("Client error", String(error));
  } finally {
    sendButton.disabled = false;
    currentAssistantBody = null;
  }
});

function addMessage(role, body) {
  const article = document.createElement("article");
  article.className = `message ${role}`;

  const roleEl = document.createElement("div");
  roleEl.className = "role";
  roleEl.textContent = role;

  const bodyEl = document.createElement("div");
  bodyEl.className = "body";
  bodyEl.textContent = body;

  article.append(roleEl, bodyEl);
  messages.appendChild(article);
  messages.scrollTop = messages.scrollHeight;
  return bodyEl;
}

async function runResearch(text) {
  const res = await fetch("/api/chat", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({
      message: text,
      session_id: sessionId,
      kenya_legal_mode: kenyaMode.checked,
      strict_mode: strictMode.checked
    })
  });

  if (!res.ok || !res.body) {
    throw new Error(`Request failed: ${res.status}`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const {value, done} = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, {stream: true});
    const parts = buffer.split("\n\n");
    buffer = parts.pop();

    for (const part of parts) {
      const line = part.split("\n").find((item) => item.startsWith("data: "));
      if (!line) continue;
      const event = JSON.parse(line.slice(6));
      handleEvent(event);
    }
  }
}

function handleEvent(event) {
  // update current agent state if provided
  if (currentStateSummary && event.state_summary) {
    currentStateSummary.textContent = event.state_summary;
  }
  if (currentNextAction && event.next_action !== undefined) {
    currentNextAction.textContent = event.next_action ? `Next: ${event.next_action}` : "";
  }
  // Answer tokens
  if (event.type === "answer_token") {
    if (currentAssistantBody) {
      currentAssistantBody.textContent += event.payload && event.payload.token ? event.payload.token : String(event.payload);
      messages.scrollTop = messages.scrollHeight;
    }
    return;
  }

  // Replaced / repaired full answer
  if (event.type === "answer_replaced") {
    if (currentAssistantBody) {
      currentAssistantBody.textContent = event.payload && event.payload.answer ? event.payload.answer : String(event.payload);
      messages.scrollTop = messages.scrollHeight;
    }
    return;
  }

  // Plan ready
  if (event.type === "plan_ready") {
    addEventStep(event);
    // show formatted plan in details
    addStep("Research plan", formatPlan(event.payload));
    return;
  }

  // Searching
  if (event.type === "searching") {
    addEventStep(event);
    return;
  }

  // Source discovered or selected
  if (event.type === "source_found" || event.type === "source_selected") {
    addEventStep(event);
    appendSource(event.payload);
    return;
  }

  // Source rejected: show in workstream with reason
  if (event.type === "source_rejected") {
    addEventStep(event);
    return;
  }

  // Reading, evidence, verifying, repairing, etc.
  if (
    event.type === "reading_source" ||
    event.type === "evidence_created" ||
    event.type === "answering" ||
    event.type === "verifying" ||
    event.type === "repairing"
  ) {
    addEventStep(event);
    return;
  }

  // Verification result
  if (event.type === "verification_result") {
    addEventStep(event);
    const p = event.payload || {};
    guard.textContent = `Status: ${p.status || "unknown"} — passed: ${p.passed === true}`;
    return;
  }

  // Errors and run lifecycle
  if (event.type === "error") {
    addEventStep(event);
    guard.textContent = String(event.payload || event.summary || "Error");
    return;
  }

  if (event.type === "run_started" || event.type === "run_finished") {
    addEventStep(event);
    return;
  }

  // Fallback: generic step render
  addEventStep(event);
}

function addEventStep(event) {
  const seq = String(event.sequence || 0).padStart(3, "0");
  const title = `${seq} ${event.title || event.type}`;
  const detail = event.state_summary || event.summary || (event.payload ? JSON.stringify(event.payload) : "");
  const next = event.next_action || "";
  const combined = next ? `${detail}\nNext: ${next}` : detail;
  const isError = event.type === "error";
  addStep(title, combined, isError ? "step-error" : "");
}

function appendSource(item) {
  // accept either single item or array
  if (!item) return;
  const it = Array.isArray(item) ? item : [item];
  for (const s of it) {
    const li = document.createElement("li");
    const title = document.createElement("div");
    title.className = "source-title";
    const idPart = s.source_id ? s.source_id : s.id ? s.id : "";
    const quality = s.quality_label || (s.payload && s.payload.quality_label) || "";
    const authority = s.authority_level || (s.payload && s.payload.authority_level) || "";
    title.textContent = `${idPart} ${s.title || s.url || ""} ${quality ? `— ${quality}` : ""} ${authority ? `(${authority})` : ""}`;

    const url = document.createElement("span");
    url.className = "source-url";
    if (s.url) {
      const link = document.createElement("a");
      link.href = s.url;
      link.target = "_blank";
      link.rel = "noreferrer";
      link.textContent = s.url;
      url.appendChild(link);
    } else if (s.url === undefined && s.payload && s.payload.url) {
      const link = document.createElement("a");
      link.href = s.payload.url;
      link.target = "_blank";
      link.rel = "noreferrer";
      link.textContent = s.payload.url;
      url.appendChild(link);
    }

    li.append(title, url);
    sources.appendChild(li);
  }
}

function addStep(title, detail, extraClass = "") {
  const li = document.createElement("li");
  if (extraClass) li.classList.add(extraClass);
  const strong = document.createElement("div");
  strong.className = "step-title";
  strong.textContent = title;
  const small = document.createElement("span");
  small.className = "step-detail";
  small.textContent = detail;
  li.append(strong, small);
  steps.appendChild(li);
  steps.scrollTop = steps.scrollHeight;
}

function renderSources(items) {
  sources.innerHTML = "";
  for (const item of items) {
    const li = document.createElement("li");

    const title = document.createElement("div");
    title.className = "source-title";
    title.textContent = `${item.id || ""} ${item.title || item.url}`;

    const url = document.createElement("span");
    url.className = "source-url";
    const link = document.createElement("a");
    link.href = item.url;
    link.target = "_blank";
    link.rel = "noreferrer";
    link.textContent = item.url;
    url.appendChild(link);

    li.append(title, url);
    sources.appendChild(li);
  }
}

function formatPlan(plan) {
  const queries = (plan.queries || []).map((q) => `- ${q}`).join("\n");
  const mustVerify = (plan.must_verify || []).map((q) => `- ${q}`).join("\n");
  return `${plan.goal || "No goal returned."}\n\nQueries:\n${queries}\n\nMust verify:\n${mustVerify}`;
}
