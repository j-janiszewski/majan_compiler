// Runs the Python compiler in Pyodide and turns its WAT into a wasm binary.
// Receives {id, source}; answers with {type: "compiling" | "result" | "failed", id}.
import initWabt from "./wabt.js";

const PYODIDE_URL = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.mjs";

const COMPILE_TO_JSON = `
import json
from compiler import compile_source

def compile_to_json(source):
    result = compile_source(source)
    return json.dumps({
        "ast": result.ast,
        "llvm": result.llvm_ir,
        "wat": result.wat,
        "errors": [{"line": e.line, "message": e.message} for e in result.errors],
    })

compile_to_json
`;

let toolsReady; // a promise, created by the first compilation

async function load() {
  const compilerZip = fetch("./compiler.zip").then((response) => {
    if (!response.ok) throw new Error(`compiler.zip: HTTP ${response.status}`);
    return response.arrayBuffer();
  });
  const pyodideReady = import(PYODIDE_URL).then(({ loadPyodide }) => loadPyodide());
  const [archive, pyodide, wabt] = await Promise.all([compilerZip, pyodideReady, initWabt()]);
  pyodide.unpackArchive(archive, "zip");
  return { compileToJson: pyodide.runPython(COMPILE_TO_JSON), wabt };
}

function toWasm(wabt, wat) {
  const module = wabt.parseWat("program.wat", wat);
  try {
    module.validate();
    return module.toBinary({}).buffer;
  } finally {
    module.destroy();
  }
}

self.onmessage = async ({ data: { id, source } }) => {
  let tools;
  try {
    toolsReady ??= load();
    tools = await toolsReady;
  } catch (error) {
    console.error(error);
    postMessage({
      type: "failed",
      id,
      message: "The compiler could not be downloaded. Check your connection and run again.",
    });
    return;
  }
  postMessage({ type: "compiling", id });
  try {
    const result = JSON.parse(tools.compileToJson(source));
    if (result.wat) result.wasm = toWasm(tools.wabt, result.wat);
    postMessage({ type: "result", id, result });
  } catch (error) {
    console.error(error);
    postMessage({
      type: "failed",
      id,
      message: "The compiler itself crashed on this program. The browser console has the details.",
    });
  }
};
