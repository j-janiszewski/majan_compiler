
# MAJAN language compiler

Project for the course "Formal languages and compilers" at Warsaw University of Technology 2023. The project was to create a new programming language describing the allowed instructions and syntax rules and then implement a compiler that compiles source code in that language into LLVM code. Description of the **MAJAN** language can be found in [manual.md](manual.md). 

## How to use it


In order to compile your source file to LLVM code following command should be executed:
```
python compile.py <path_to_your_source_file>
```
In the same directory where compile.py is located file named output.ll should appear. If the program contains errors, they are printed with their line numbers and the file is not written.

To build and run the compiled program:
```
clang -Wno-override-module output.ll -o program && ./program
```

### WebAssembly

The compiler can also write WebAssembly text to output.wat. Running it needs [Node.js](https://nodejs.org) and one package, installed with `npm install`:
```
python compile.py <path_to_your_source_file> --target wat
node wasm/run.js output.wat
```
The program gets its input only after all of it has been typed, so finish the input with Ctrl+D or use a file: `node wasm/run.js output.wat < input.txt`.

Both versions of a program print the same output. The code generators are in *nodes/* (LLVM) and *wasm_backend.py* (WebAssembly); *wasm/runtime.js* implements `read` and `write` for the latter.

## Tests

The tests run every program through both backends. They need Python (checked with 3.11), clang, Node.js (checked with 26) and `npm install`:
```
python -m unittest discover -t . -s tests
```

## Authors

Jan Janiszewski and Maciej Zalewski
