# MAJAN language compiler

MAJAN is a small programming language with its own compiler, written in Python with [PLY](https://github.com/dabeaz/ply). It compiles to LLVM IR for native programs and to WebAssembly for the browser.

- **[Playground](https://j-janiszewski.github.io/majan_compiler/)**: write and run programs in your browser
- **[Language manual](manual.md)**

```
function int factorial(int n)
{
    int result;
    result = 1;
    if (n > 1) {
        result = n * factorial(n - 1);
    }
    return result;
}

write(factorial(5));
```

The project started in the course "Formal languages and compilers" at Warsaw University of Technology in 2023.

## How to use it

### Native programs

This needs Python and clang:
```
python compile.py <path_to_your_source_file>
clang -Wno-override-module output.ll -o program && ./program
```
The first command writes LLVM IR to output.ll in the current directory. If the program contains errors, they are printed with their line numbers and the file is not written.

### WebAssembly

This also needs [Node.js](https://nodejs.org) and the packages installed by `npm install`:
```
python compile.py <path_to_your_source_file> --target wat
node wasm/run.js output.wat
```
The program gets its input only after all of it has been typed, so finish the input with Ctrl+D or use a file: `node wasm/run.js output.wat < input.txt`.

### Playground

After `npm install`, build the page and serve it locally:
```
python playground/build.py
python -m http.server --directory dist
```
Then open http://localhost:8000. The compiler itself runs in the browser with [Pyodide](https://pyodide.org), so no server code is needed. Pyodide is downloaded from a CDN on the first run.

## How it works

```
source → parser → semantic checks → AST ─┬→ LLVM IR → clang → native program
                                         └→ WAT → wabt → WebAssembly
```

| Path | Contents |
|---|---|
| `parser_lexer.py` | Tokens and grammar |
| `nodes/` | AST, semantic checks and LLVM IR generation |
| `wasm_backend.py` | WebAssembly generation |
| `wasm/` | `read` and `write` for WebAssembly, and a runner for Node.js |
| `compiler.py`, `compile.py` | `compile_source()` and the command line |
| `playground/` | The web page and its build script |

## Tests

The tests run valid programs, including every example in the manual, through both backends and expect the same output. They need clang, Node.js and `npm install`:
```
python -m unittest discover -t . -s tests
```

Every push to `master` runs the tests on GitHub and, if they pass, publishes the playground.

## Authors

Jan Janiszewski and Maciej Zalewski
