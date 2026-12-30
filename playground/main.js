import { tokenize } from "./highlight.js";

const RUN_TIMEOUT = 5000; // ms

const $ = (id) => document.getElementById(id);
const source = $("source");
const input = $("input");
const gutter = $("gutter");
const runButton = $("run");
const exampleSelect = $("example");
const status = $("status");
const output = $("output");
const errorList = $("errors");
const results = document.querySelector(".results");
const outputTab = $("tab-output");
const tabs = [...document.querySelectorAll('[role="tab"]')];

// Editor

let errorLines = new Set();

function highlight(text) {
  return [...tokenize(text)].map(({ text, className }) => {
    if (!className) return text;
    const span = document.createElement("span");
    span.className = className;
    span.textContent = text;
    return span;
  });
}

function usesRead(text) {
  return [...tokenize(text)].some(
    ({ text, className }) => className === "token-keyword" && text === "read",
  );
}

function renderEditor() {
  // The final new line keeps the last, empty line visible.
  $("highlight").replaceChildren(...highlight(source.value), "\n");
  $("input-area").hidden = !usesRead(source.value);
  gutter.replaceChildren(
    ...source.value.split("\n").map((_, index) => {
      const line = document.createElement("div");
      line.textContent = index + 1;
      if (errorLines.has(index + 1)) line.className = "error";
      return line;
    }),
  );
  syncScroll();
}

function syncScroll() {
  $("highlight").style.transform = `translate(${-source.scrollLeft}px, ${-source.scrollTop}px)`;
  gutter.scrollTop = source.scrollTop;
}

function goToLine(line) {
  const lines = source.value.split("\n");
  const start = lines.slice(0, line - 1).join("\n").length + (line > 1 ? 1 : 0);
  source.focus();
  source.setSelectionRange(start, start + lines[line - 1].length);
  const lineHeight = parseFloat(getComputedStyle(source).lineHeight);
  source.scrollTop = (line - 1) * lineHeight - source.clientHeight / 2;
  source.scrollLeft = 0;
}

let tabLeavesEditor = false;

source.addEventListener("input", () => {
  errorLines = new Set();
  renderEditor();
  renderStatus();
});
input.addEventListener("input", renderStatus);
source.addEventListener("scroll", syncScroll);
source.addEventListener("blur", () => (tabLeavesEditor = false));
source.addEventListener("keydown", (event) => {
  if (event.key === "Tab" && !event.shiftKey && !tabLeavesEditor) {
    event.preventDefault();
    // Deprecated, but the only way to insert text that undo knows about.
    document.execCommand("insertText", false, "    ");
  }
  tabLeavesEditor = event.key === "Escape";
});

// Compiler stages, shown as tabs

const EXPLANATIONS = {
  "tab-ast": "The parser turns the text into a tree, and the compiler checks it for mistakes.",
  "tab-llvm": "Code for native programs. clang turns it into machine code; this page does not run it.",
  "tab-wat": "Code for browsers, written as text (WAT). This is the version that runs here.",
  "tab-output": "Printed by the WebAssembly version, not by the LLVM IR.",
};

const ERRORS_EXPLANATION = "The compiler found mistakes, so nothing ran. Click one to go to its line.";

function renderExplanation() {
  const { stage } = results.dataset;
  const showsErrors = stage === outputTab.id && !errorList.hidden;
  $("explanation").textContent = showsErrors ? ERRORS_EXPLANATION : EXPLANATIONS[stage];
}

$("stage-source").addEventListener("click", () => source.focus());

function selectTab(selected) {
  results.dataset.stage = selected.id;
  renderExplanation();
  for (const tab of tabs) {
    const isSelected = tab === selected;
    tab.setAttribute("aria-selected", isSelected);
    tab.tabIndex = isSelected ? 0 : -1;
    $(tab.getAttribute("aria-controls")).hidden = !isSelected;
  }
  if (selected === outputTab) selected.classList.remove("unseen");
}

for (const [index, tab] of tabs.entries()) {
  tab.addEventListener("click", () => {
    selectTab(tab);
    showResultsOnPhone();
  });
  tab.addEventListener("keydown", (event) => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (!step) return;
    const next = tabs[(index + step + tabs.length) % tabs.length];
    selectTab(next);
    next.focus();
  });
}

// Results

/** On narrow screens the results are below the editor, usually out of sight. */
function showResultsOnPhone() {
  if (matchMedia("(max-width: 50rem)").matches) results.scrollIntoView();
}

const PLACEHOLDERS = {
  "panel-ast": "Press Run to see the syntax tree.",
  "panel-llvm": "Press Run to see the LLVM IR.",
  "panel-wat": "Press Run to see the WebAssembly text.",
  output: "Press Run to see what the program prints.",
};
const FIRST_STATUS = "The first run downloads the compiler (about 6 MB).";
const READY_MADE_STATUS = "Prepared in advance. Press Run to compile it yourself in the browser.";
const STALE_STATUS = "The program has changed. Press Run to update the results.";

let resultStatus = { text: "", isError: false };
let shownRun = null; // {source, input} that the shown results belong to

/** Show text in a panel, or a placeholder when there is no text. */
function setPanel(id, text, placeholder = "") {
  const panel = $(id);
  panel.textContent = text || placeholder;
  panel.classList.toggle("placeholder", !text);
}

// Written by the compiler; see HELPERS_START in nodes/common.py.
const HELPER_CODE = /^ *;+ --- Helper code.*\n([^]*?)^ *;+ --- End of helper code ---\n/gm;

const openHelpers = new Set(); // parts the visitor has opened, kept between runs

/** Show generated code with its helper parts folded. */
function setCodePanel(id, code, placeholder) {
  setPanel(id, code, placeholder);
  if (!code) return;

  const parts = [];
  let position = 0;
  for (const match of code.matchAll(HELPER_CODE)) {
    const helpers = match[1].trimEnd();
    const summary = document.createElement("summary");
    summary.textContent = `Helper code, the same for every program (${helpers.split("\n").length} lines)`;
    const details = document.createElement("details");
    const key = `${id} ${parts.length}`;
    details.open = openHelpers.has(key);
    details.addEventListener("toggle", () => {
      if (details.open) openHelpers.add(key);
      else openHelpers.delete(key);
    });
    details.append(summary, helpers);
    parts.push(code.slice(position, match.index), details);
    position = match.index + match[0].length;
  }
  $(id).replaceChildren(...parts, code.slice(position));
}

function setAllPlaceholders(text) {
  for (const id of Object.keys(PLACEHOLDERS)) setPanel(id, "", text ?? PLACEHOLDERS[id]);
}

function setStatus(text, isError = false) {
  resultStatus = { text, isError };
  renderStatus();
}

function renderStatus() {
  const isStale =
    shownRun !== null && (shownRun.source !== source.value || shownRun.input !== input.value);
  results.classList.toggle("stale", isStale);
  status.textContent = isStale ? STALE_STATUS : resultStatus.text;
  status.classList.toggle("error", !isStale && resultStatus.isError);
}

function clearResults() {
  errorList.replaceChildren();
  errorList.hidden = true;
  output.hidden = false;
  renderExplanation();
  errorLines = new Set();
  shownRun = null;
  outputTab.classList.remove("unseen");
  for (const tab of tabs) tab.classList.remove("missing");
  setAllPlaceholders();
}

// Compiling and running

let compileWorker = null; // kept between runs, because Pyodide loads slowly
let compilerReady = false;
let runWorker = null; // a new one for each run
let runTimer = null;
let runId = 0; // answers with an older id belong to a cancelled run
let currentRun = null;

/** state: "idle", "loading", "compiling" or "running" */
function setState(state) {
  const isBusy = state === "loading" || state === "compiling";
  // Not `disabled`, which would take the keyboard focus away.
  runButton.setAttribute("aria-disabled", isBusy);
  runButton.textContent = { loading: "Loading…", running: "Stop" }[state] ?? "Run";
  runButton.classList.toggle("stop", state === "running");
  results.classList.toggle("loading", state === "loading");
}

const isBusy = () => runButton.getAttribute("aria-disabled") === "true";

/** Stop whatever is going on, without reporting anything. */
function cancelRun() {
  runId += 1;
  clearTimeout(runTimer);
  runWorker?.terminate();
  runWorker = null;
  setState("idle");
}

function finish(text, isError = false) {
  const wasRunning = runWorker !== null;
  cancelRun();
  shownRun = currentRun;
  if (wasRunning && output.classList.contains("placeholder")) setPanel("output", "", "Nothing was printed.");
  setStatus(text, isError);
}

function startCompiling() {
  cancelRun();
  clearResults();
  renderEditor();
  currentRun = { source: source.value, input: input.value };

  if (!compileWorker) {
    compilerReady = false;
    compileWorker = new Worker("./compile-worker.js", { type: "module" });
    compileWorker.onmessage = ({ data }) => {
      if (data.type === "failed") {
        compilerFailed(data);
        return;
      }
      compilerReady = true;
      if (data.id !== runId) return;
      if (data.type === "compiling") showCompiling();
      if (data.type === "result") showCompiled(data.result);
    };
    compileWorker.onerror = () =>
      compilerFailed({ id: runId, message: "The compiler could not be started. Try again." });
  }
  if (compilerReady) {
    showCompiling();
  } else {
    const text = "Downloading the compiler (about 6 MB, first run only)…";
    setState("loading");
    setAllPlaceholders(text);
    setStatus(text);
  }
  compileWorker.postMessage({ id: runId, source: currentRun.source });
  showResultsOnPhone();
}

function showCompiling() {
  setState("compiling");
  setAllPlaceholders("Compiling…");
  setStatus("Compiling…");
}

function compilerFailed({ id, message }) {
  // Start again with a fresh worker next time.
  compileWorker?.terminate();
  compileWorker = null;
  if (id !== runId) return;
  setAllPlaceholders("Not generated, because the compiler did not finish.");
  selectTab(outputTab);
  setPanel("output", "", message);
  finish(message, true);
}

function showCompiled(result) {
  showStages(result);
  if (result.errors.length === 0) {
    startRunning(result.wasm);
    return;
  }
  selectTab(outputTab);
  finish(errorCount(result.errors), true);
}

const errorCount = ({ length }) => `Not compiled: ${length} ${length === 1 ? "error" : "errors"}.`;

/** Show everything the compiler returned: its three stages and the errors. */
function showStages({ ast, llvm, wat, errors }) {
  for (const [stage, text] of Object.entries({ ast, llvm, wat })) {
    setCodePanel(`panel-${stage}`, text, "Not generated, because the program has errors. They are listed under Output.");
    $(`tab-${stage}`).classList.toggle("missing", !text);
  }
  if (errors.length > 0) listErrors(errors);
}

function listErrors(errors) {
  errorList.replaceChildren(
    ...errors.map(({ line, message }) => {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = `Line ${line}: ${message}`;
      button.addEventListener("click", () => goToLine(line));
      const item = document.createElement("li");
      item.append(button);
      return item;
    }),
  );
  errorList.hidden = false;
  output.hidden = true;
  renderExplanation();
  errorLines = new Set(errors.map(({ line }) => line));
  renderEditor();
}

/** Results that build.py made for an unchanged example; see precompile() there. */
function showReadyMade({ source, input, result }) {
  showStages(result);
  if (result.output !== null) setPanel("output", result.output);
  shownRun = { source, input };
  setStatus(READY_MADE_STATUS);
}

function showOutput(text) {
  if (output.classList.contains("placeholder")) setPanel("output", text);
  else output.append(text);
  if ($("panel-output").hidden) outputTab.classList.add("unseen");
}

function startRunning(wasm) {
  setState("running");
  setPanel("output", "", "Running…");
  setStatus("Running…");
  runWorker = new Worker("./run-worker.js", { type: "module" });
  runWorker.onmessage = ({ data }) => {
    if (data.type === "started") {
      runTimer = setTimeout(
        () => finish(`Stopped after ${RUN_TIMEOUT / 1000} seconds. Is there an infinite loop?`, true),
        RUN_TIMEOUT,
      );
    }
    if (data.type === "output") showOutput(data.text);
    if (data.type === "done") {
      const isUnseen = outputTab.classList.contains("unseen");
      if (data.error) finish(data.error, true);
      else finish(isUnseen ? "Finished. See what it printed under Output." : "Finished.");
    }
  };
  runWorker.onerror = () => finish("The program could not be started. Try again.", true);
  runWorker.postMessage({ wasm, input: currentRun.input });
}

runButton.addEventListener("click", () => {
  if (isBusy()) return;
  if (runWorker) finish("Stopped.");
  else startCompiling();
});
document.addEventListener("keydown", (event) => {
  if (event.key !== "Enter" || !(event.ctrlKey || event.metaKey)) return;
  event.preventDefault();
  if (!isBusy() && !runWorker) startCompiling();
});

// Links that contain a program: #code=...&input=...

function programFromLink() {
  const params = new URLSearchParams(location.hash.slice(1));
  if (!params.has("code")) return null;
  return {
    title: "Program from the link",
    source: params.get("code"),
    input: params.get("input") ?? "",
  };
}

$("share").addEventListener("click", async () => {
  const url = new URL(location.href);
  url.hash = new URLSearchParams({ code: source.value, input: input.value });
  try {
    await navigator.clipboard.writeText(url);
    setStatus("Link copied. It contains the program and its input.");
  } catch {
    history.replaceState(null, "", url);
    setStatus("Copying was blocked, so the link is now in the address bar.");
  }
});

// The page is already open and only the part of the address after # changed.
addEventListener("hashchange", () => {
  if (programFromLink()) location.reload();
});

// Examples. Edits are kept when switching between them, until the page is reloaded.

async function loadExamples() {
  const linked = programFromLink();
  if (linked) {
    // Show it even if the examples fail to load.
    source.value = linked.source;
    input.value = linked.input;
    renderEditor();
  }
  const response = await fetch("./examples.json");
  if (!response.ok) throw new Error(`examples.json: HTTP ${response.status}`);
  const examples = await response.json();
  if (linked) examples.unshift(linked);
  // Keep the original text apart from the visitor's edits.
  for (const example of examples) example.original = { ...example };
  exampleSelect.replaceChildren(...examples.map(({ title }, index) => new Option(title, index)));

  let current = null;
  const show = (example) => {
    if (current) Object.assign(current, { source: source.value, input: input.value });
    current = example;
    source.value = example.source;
    input.value = example.input;
    source.scrollTo(0, 0);
    cancelRun();
    clearResults();
    renderEditor();
    const { original } = example;
    if (original.result && original.source === source.value && original.input === input.value) {
      showReadyMade(original);
    } else {
      setStatus(compilerReady ? "" : FIRST_STATUS);
    }
  };
  exampleSelect.addEventListener("change", () => show(examples[exampleSelect.value]));
  exampleSelect.value = 0; // some browsers restore the old choice after a reload
  show(examples[0]);
}

selectTab(outputTab);
clearResults();
renderEditor();
try {
  await loadExamples();
} catch (error) {
  console.error(error);
  setStatus("The examples could not be loaded, but you can write your own program.", true);
}
setState("idle");
