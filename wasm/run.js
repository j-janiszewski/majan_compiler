// Run a WAT file written by compile.py: node wasm/run.js output.wat < input
import { readFileSync, writeSync } from "node:fs";
import initWabt from "wabt";
import { MajanRuntimeError, runProgram } from "./runtime.js";

const FLUSH_SIZE = 65536;

if (process.argv.length !== 3) {
  console.error("Usage: node wasm/run.js <file.wat>");
  process.exit(2);
}
const path = process.argv[2];

const wabt = await initWabt();
const module = wabt.parseWat(path, readFileSync(path, "utf8"));
module.validate();
const wasm = module.toBinary({}).buffer;
module.destroy();

let chunks = [];
let size = 0;

function flush() {
  const bytes = Buffer.concat(chunks);
  for (let written = 0; written < bytes.length; ) {
    written += writeSync(1, bytes, written);
  }
  chunks = [];
  size = 0;
}

try {
  await runProgram(wasm, readFileSync(0), (bytes) => {
    chunks.push(bytes);
    size += bytes.length;
    if (size >= FLUSH_SIZE) flush();
  });
  flush();
} catch (error) {
  if (!(error instanceof MajanRuntimeError)) throw error;
  flush();
  console.error(`Runtime error: ${error.message}`);
  process.exitCode = 1;
}
