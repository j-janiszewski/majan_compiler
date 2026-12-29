"""Collect the playground into dist/, ready for any static web server.

python playground/build.py
python -m http.server --directory dist
"""
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

PLAYGROUND = Path(__file__).resolve().parent
ROOT = PLAYGROUND.parent
DIST = ROOT / "dist"
NODE_MODULES = ROOT / "node_modules"
WABT = NODE_MODULES / "wabt"

PAGE_FILES = (
    "index.html", "style.css", "manual.css", "main.js", "highlight.js",
    "compile-worker.js", "run-worker.js",
)
COMPILER_FILES = ("compiler.py", "parser_lexer.py", "wasm_backend.py", "nodes/*.py", "ply/*.py")


def read_examples():
    """The title is the comment on the first line; example.in holds the input."""
    examples = []
    for path in sorted((PLAYGROUND / "examples").glob("*.mj")):
        source = path.read_text(encoding="utf-8")
        input_path = path.with_suffix(".in")
        examples.append({
            "title": source.splitlines()[0].lstrip("# "),
            "source": source,
            "input": input_path.read_text(encoding="utf-8") if input_path.exists() else "",
        })
    return examples


def main():
    for package in ("wabt", "marked"):
        if not (NODE_MODULES / package).exists():
            sys.exit(f"{package} is missing. Run `npm install` first.")
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()

    for name in PAGE_FILES:
        shutil.copy(PLAYGROUND / name, DIST)
    shutil.copy(ROOT / "wasm" / "runtime.js", DIST)

    # wabt is published as a classic script, but our workers are modules.
    wabt = (WABT / "index.js").read_text(encoding="utf-8")
    (DIST / "wabt.js").write_text(wabt + "\nexport default WabtModule;\n", encoding="utf-8")
    shutil.copy(WABT / "LICENSE", DIST / "wabt-LICENSE.txt")

    with zipfile.ZipFile(DIST / "compiler.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for pattern in COMPILER_FILES:
            for path in sorted(ROOT.glob(pattern)):
                archive.write(path, path.relative_to(ROOT))

    subprocess.run(
        ["node", PLAYGROUND / "render-manual.js",
         ROOT / "manual.md", PLAYGROUND / "manual.html", DIST / "manual.html"],
        check=True,
    )

    (DIST / "examples.json").write_text(json.dumps(read_examples()), encoding="utf-8")
    print(f"Built {DIST}")


if __name__ == "__main__":
    main()
