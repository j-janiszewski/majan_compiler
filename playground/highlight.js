// Splits MAJAN source into coloured spans. Must agree with parser_lexer.py.

const TOKENS =
  /(?<comment>#.*)|(?<string>"[^"]*"?)|(?<number>\b[0-9]+(?:\.[0-9]+)?)|(?<word>[a-zA-Z_][a-zA-Z_0-9]*)/g;

const TYPES = new Set(["int", "float", "bool", "string"]);
const KEYWORDS = new Set([
  "if", "else", "while", "write", "read", "true", "false",
  "and", "or", "xor", "length", "function", "return",
]);

function tokenClass({ comment, string, number, word }) {
  if (comment) return "comment";
  if (string) return "string";
  if (number) return "number";
  if (TYPES.has(word)) return "type";
  if (KEYWORDS.has(word)) return "keyword";
  return null;
}

/** Return a DocumentFragment showing the same text with colours. */
export function highlight(source) {
  const fragment = document.createDocumentFragment();
  let position = 0;
  for (const match of source.matchAll(TOKENS)) {
    const className = tokenClass(match.groups);
    if (!className) continue;
    fragment.append(source.slice(position, match.index));
    const span = document.createElement("span");
    span.className = `token-${className}`;
    span.textContent = match[0];
    fragment.append(span);
    position = match.index + match[0].length;
  }
  // The final new line keeps the last, empty line visible.
  fragment.append(`${source.slice(position)}\n`);
  return fragment;
}
