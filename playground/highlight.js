// Splits MAJAN source into coloured parts. Must agree with parser_lexer.py.

const TOKENS =
  /(?<comment>#.*)|(?<string>"[^"]*"?)|(?<number>\b[0-9]+(?:\.[0-9]+)?)|(?<word>[a-zA-Z_][a-zA-Z_0-9]*)/g;

const TYPES = new Set(["int", "float", "bool", "string"]);
const KEYWORDS = new Set([
  "if", "else", "while", "write", "read", "true", "false",
  "and", "or", "xor", "length", "function", "return",
]);

function tokenClass({ comment, string, number, word }) {
  if (comment) return "token-comment";
  if (string) return "token-string";
  if (number) return "token-number";
  if (TYPES.has(word)) return "token-type";
  if (KEYWORDS.has(word)) return "token-keyword";
  return null;
}

/** Yield {text, className} parts that join back into the source; className can be null. */
export function* tokenize(source) {
  let position = 0;
  for (const match of source.matchAll(TOKENS)) {
    const className = tokenClass(match.groups);
    if (!className) continue;
    yield { text: source.slice(position, match.index), className: null };
    yield { text: match[0], className };
    position = match.index + match[0].length;
  }
  yield { text: source.slice(position), className: null };
}
