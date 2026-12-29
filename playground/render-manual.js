// Turn manual.md into a page: node render-manual.js <manual.md> <template> <output>
// A `majan` block may be followed by an `input` and an `output` block.
import { readFileSync, writeFileSync } from "node:fs";
import { Marked } from "marked";
import { tokenize } from "./highlight.js";

const LABELS = { input: "Input", output: "Output" };

const escapeHtml = (text) =>
  text.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

const slug = (text) => text.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");

function highlightHtml(source) {
  return [...tokenize(source)]
    .map(({ text, className }) =>
      className ? `<span class="${className}">${escapeHtml(text)}</span>` : escapeHtml(text))
    .join("");
}

const [manualPath, templatePath, outputPath] = process.argv.slice(2);
const marked = new Marked({
  renderer: {
    heading({ tokens, depth, text }) {
      return `<h${depth} id="${slug(text)}">${this.parser.parseInline(tokens)}</h${depth}>\n`;
    },
    code({ text, lang, input }) {
      if (lang !== "majan") {
        const label = LABELS[lang] ? `<p class="code-label">${LABELS[lang]}</p>` : "";
        return `${label}<pre>${escapeHtml(text)}</pre>\n`;
      }
      const link = new URLSearchParams({ code: `${text}\n`, input });
      return `<div class="example"><pre>${highlightHtml(text)}</pre>` +
        `<a href="./#${escapeHtml(link.toString())}">Try it</a></div>\n`;
    },
  },
});

const tokens = marked.lexer(readFileSync(manualPath, "utf8"));
const blocks = tokens.filter((token) => token.type !== "space");
for (const [index, block] of blocks.entries()) {
  if (block.type !== "code") continue;
  const next = blocks[index + 1];
  block.input = next?.type === "code" && next.lang === "input" ? `${next.text}\n` : "";
}

const contents = tokens
  .filter((token) => token.type === "heading" && token.depth > 1)
  .map(({ text, depth }) =>
    `<li class="level-${depth}"><a href="#${slug(text)}">${escapeHtml(text)}</a></li>`)
  .join("\n");

const page = readFileSync(templatePath, "utf8")
  .replace("{{contents}}", () => contents)
  .replace("{{manual}}", () => marked.parser(tokens));
writeFileSync(outputPath, page);
