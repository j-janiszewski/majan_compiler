// Runs one compiled program. The page terminates this worker to stop it.
// Receives {wasm, input}; answers with {type: "started" | "output" | "done"}.
import { MajanRuntimeError, runProgram } from "./runtime.js";

const MAX_OUTPUT = 500_000; // bytes
// Output waiting here is lost when the page stops the worker, so the first writes are
// sent at once. Programs that print a lot are then sent in batches to stay fast.
const IMMEDIATE_WRITES = 1000;
const FLUSH_INTERVAL = 50; // ms

class OutputLimitError extends Error {}

self.onmessage = async ({ data: { wasm, input } }) => {
  const decoder = new TextDecoder();
  let text = "";
  let size = 0;
  let writes = 0;
  let lastFlush = performance.now();

  const flush = () => {
    if (text) postMessage({ type: "output", text });
    text = "";
    lastFlush = performance.now();
  };

  let error = null;
  postMessage({ type: "started" });
  try {
    await runProgram(wasm, input, (bytes) => {
      size += bytes.length;
      if (size > MAX_OUTPUT) throw new OutputLimitError();
      text += decoder.decode(bytes, { stream: true });
      writes += 1;
      if (writes <= IMMEDIATE_WRITES || performance.now() - lastFlush > FLUSH_INTERVAL) flush();
    });
  } catch (caught) {
    if (caught instanceof OutputLimitError) {
      error = "Stopped: the program printed more than 500 kB.";
    } else if (caught instanceof MajanRuntimeError) {
      error = `Runtime error: ${caught.message}`;
    } else {
      console.error(caught);
      error = `The program crashed: ${caught.message}`;
    }
  }
  flush();
  postMessage({ type: "done", error });
};
