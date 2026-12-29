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

function renderEditor() {
  // The final new line keeps the last, empty line visible.
  $("highlight").replaceChildren(...highlight(source.value), "\n");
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
});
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

// Tabs

function selectTab(selected) {
  for (const tab of tabs) {
    const isSelected = tab === selected;
    tab.setAttribute("aria-selected", isSelected);
    tab.tabIndex = isSelected ? 0 : -1;
    $(tab.getAttribute("aria-controls")).hidden = !isSelected;
  }
}

for (const [index, tab] of tabs.entries()) {
  tab.addEventListener("click", () => selectTab(tab));
  tab.addEventListener("keydown", (event) => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (!step) return;
    const next = tabs[(index + step + tabs.length) % tabs.length];
    selectTab(next);
    next.focus();
  });
}

// Compiling and running

let compileWorker = null; // kept between runs, because Pyodide loads slowly
let runWorker = null; // a new one for each run
let runTimer = null;

function setStatus(text, isError = false) {
  status.textContent = text;
  status.classList.toggle("error", isError);
}

function setButton(state) {
  runButton.disabled = state === "compiling";
  runButton.textContent = state === "running" ? "Stop" : "Run";
  runButton.classList.toggle("stop", state === "running");
}

function finish(text, isError = false) {
  clearTimeout(runTimer);
  runWorker?.terminate();
  runWorker = null;
  setStatus(text, isError);
  setButton("idle");
}

function startCompiling() {
  output.textContent = "";
  errorList.replaceChildren();
  errorList.hidden = true;
  for (const id of ["panel-ast", "panel-llvm", "panel-wat"]) $(id).textContent = "";
  errorLines = new Set();
  renderEditor();
  setButton("compiling");
  // On narrow screens the results are below the editor, usually out of sight.
  if (matchMedia("(max-width: 50rem)").matches) results.scrollIntoView();

  if (!compileWorker) {
    // Said here, because the worker cannot answer before it has downloaded wabt.
    setStatus("Downloading the compiler (about 6 MB, first run only)…");
    compileWorker = new Worker("./compile-worker.js", { type: "module" });
    compileWorker.onmessage = ({ data }) => {
      if (data.type === "status") setStatus(data.text);
      if (data.type === "result") showCompiled(data.result);
      if (data.type === "failed") compilerFailed(data.message);
    };
    compileWorker.onerror = () => compilerFailed("The compiler could not be started. Try again.");
  }
  compileWorker.postMessage(source.value);
}

function compilerFailed(message) {
  // Start again with a fresh worker next time.
  compileWorker.terminate();
  compileWorker = null;
  selectTab(tabs[0]);
  finish(message, true);
}

function showCompiled({ ast, llvm, wat, wasm, errors }) {
  $("panel-ast").textContent = ast;
  $("panel-llvm").textContent = llvm;
  $("panel-wat").textContent = wat;
  if (errors.length > 0) {
    showErrors(errors);
    return;
  }
  startRunning(wasm);
}

function showErrors(errors) {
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
  errorLines = new Set(errors.map(({ line }) => line));
  renderEditor();
  selectTab(tabs[0]);
  finish(`Not compiled: ${errors.length} ${errors.length === 1 ? "error" : "errors"}.`, true);
}

function startRunning(wasm) {
  setStatus("Running…");
  setButton("running");
  runWorker = new Worker("./run-worker.js", { type: "module" });
  runWorker.onmessage = ({ data }) => {
    if (data.type === "started") {
      runTimer = setTimeout(
        () => finish(`Stopped after ${RUN_TIMEOUT / 1000} seconds. Is there an infinite loop?`, true),
        RUN_TIMEOUT,
      );
    }
    if (data.type === "output") output.append(data.text);
    if (data.type === "done") {
      if (data.error) finish(data.error, true);
      else finish(output.textContent ? "Finished." : "Finished. The program printed nothing.");
    }
  };
  runWorker.onerror = () => finish("The program could not be started. Try again.", true);
  runWorker.postMessage({ wasm, input: input.value });
}

runButton.addEventListener("click", () => {
  if (runWorker) finish("Stopped.");
  else startCompiling();
});
document.addEventListener("keydown", (event) => {
  if (event.key !== "Enter" || !(event.ctrlKey || event.metaKey)) return;
  event.preventDefault();
  if (!runButton.disabled && !runWorker) startCompiling();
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
  exampleSelect.replaceChildren(...examples.map(({ title }, index) => new Option(title, index)));

  let current = null;
  const show = (example) => {
    if (current) Object.assign(current, { source: source.value, input: input.value });
    current = example;
    source.value = example.source;
    input.value = example.input;
    source.scrollTo(0, 0);
    errorLines = new Set();
    renderEditor();
  };
  exampleSelect.addEventListener("change", () => show(examples[exampleSelect.value]));
  exampleSelect.value = 0; // some browsers restore the old choice after a reload
  show(examples[0]);
}

renderEditor();
try {
  await loadExamples();
} catch (error) {
  console.error(error);
  setStatus("The examples could not be loaded, but you can write your own program.", true);
}
if (!status.textContent) {
  setStatus("Press Run. The first run downloads the compiler (about 6 MB).");
}
runButton.disabled = false;
