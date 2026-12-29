// Input and output for compiled MAJAN programs. Works in Node and in browsers.
// Output must match the LLVM backend, which uses C's printf and scanf.

export class MajanRuntimeError extends Error {}

/** Format a number like C's printf("%f"): exact, with ties rounded to even. */
export function formatFloat(value) {
  if (Number.isNaN(value)) return "nan";
  const bits = new DataView(new ArrayBuffer(8));
  bits.setFloat64(0, value);
  const raw = bits.getBigUint64(0);
  const sign = raw >> 63n ? "-" : "";
  if (!Number.isFinite(value)) return `${sign}inf`;

  // The absolute value is exactly mantissa * 2^exponent.
  const biasedExponent = Number((raw >> 52n) & 0x7ffn);
  const fraction = raw & 0xfffffffffffffn;
  const mantissa = biasedExponent === 0 ? fraction : fraction | (1n << 52n);
  const exponent = Math.max(biasedExponent, 1) - 1075;

  let millionths = mantissa * 1000000n;
  if (exponent >= 0) {
    millionths <<= BigInt(exponent);
  } else {
    const shift = BigInt(-exponent);
    const half = 1n << (shift - 1n);
    const remainder = millionths & ((1n << shift) - 1n);
    millionths >>= shift;
    if (remainder > half || (remainder === half && millionths & 1n)) millionths += 1n;
  }
  const digits = millionths.toString().padStart(7, "0");
  return `${sign}${digits.slice(0, -6)}.${digits.slice(-6)}`;
}

/** Splits input like C's scanf; hexadecimal floats, inf and nan are not supported. */
class InputReader {
  constructor(input) {
    this.bytes = typeof input === "string" ? new TextEncoder().encode(input) : input;
    // One character per byte, so positions in the text and in the bytes agree.
    this.text = new TextDecoder("latin1").decode(this.bytes);
    this.position = 0;
  }

  /** Skip whitespace, then return the text matching a sticky regex, or null. */
  match(regex) {
    const whitespace = /[ \t\n\v\f\r]*/y;
    whitespace.lastIndex = this.position;
    whitespace.test(this.text);
    regex.lastIndex = this.position = whitespace.lastIndex;
    const match = regex.exec(this.text);
    if (!match) return null;
    this.position = regex.lastIndex;
    return match[0];
  }

  readInt(oldValue) {
    const text = this.match(/[+-]?[0-9]+/y);
    if (text === null) return oldValue;
    // C reads a 64-bit number, limited to its range, and keeps the low 32 bits.
    let value = BigInt(text.replace("+", ""));
    if (value > 2n ** 63n - 1n) value = 2n ** 63n - 1n;
    if (value < -(2n ** 63n)) value = -(2n ** 63n);
    return Number(BigInt.asIntN(32, value));
  }

  readFloat(oldValue) {
    const text = this.match(/[+-]?([0-9]+\.?[0-9]*|\.[0-9]+)([eE][+-]?[0-9]+)?/y);
    return text === null ? oldValue : Number(text);
  }

  readWord(maxBytes) {
    const text = this.match(/[^ \t\n\v\f\r]+/y);
    if (text === null) return new Uint8Array();
    const start = this.position - text.length;
    this.position = Math.min(this.position, start + maxBytes);
    return this.bytes.subarray(start, this.position);
  }
}

/**
 * Run a compiled program until it ends.
 * input: string or Uint8Array with everything the program can read.
 * onOutput: called with a Uint8Array of UTF-8 bytes for every `write`.
 * Throws MajanRuntimeError if the program stops with an error.
 */
export async function runProgram(wasm, input, onOutput) {
  const reader = new InputReader(input);
  const encoder = new TextEncoder();
  const writeLine = (text) => onOutput(encoder.encode(`${text}\n`));
  let memory;

  const majan = {
    write_int: writeLine,
    write_float: (value) => writeLine(formatFloat(value)),
    write_bool: (value) => writeLine(value ? "True" : "False"),
    write_string: (start) => {
      const bytes = new Uint8Array(memory.buffer);
      const line = bytes.slice(start, bytes.indexOf(0, start) + 1);
      line[line.length - 1] = 10; // replace the final zero with a new line
      onOutput(line);
    },
    read_int: (oldValue) => reader.readInt(oldValue),
    read_float: (oldValue) => reader.readFloat(oldValue),
    read_string: (start) => {
      const word = reader.readWord(255);
      const bytes = new Uint8Array(memory.buffer);
      bytes.set(word, start);
      bytes[start + word.length] = 0;
    },
    division_by_zero: () => {
      throw new MajanRuntimeError("division by zero");
    },
    out_of_memory: () => {
      throw new MajanRuntimeError("out of memory");
    },
  };

  const { instance } = await WebAssembly.instantiate(wasm, { majan });
  memory = instance.exports.memory;
  try {
    instance.exports.main();
  } catch (error) {
    // The engine's own error when functions call each other too deeply.
    if (error instanceof RangeError) throw new MajanRuntimeError("stack overflow");
    throw error;
  }
}
