
# MAJAN language compiler

Project for the course "Formal languages and compilers" at Warsaw University of Technology 2023. The project was to create a new programming language describing the allowed instructions and syntax rules and then implement a compiler that compiles source code in that language into LLVM code. Description of the **MAJAN** language can be found in *instruction.pdf*. 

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

## Tests

The tests need Python (checked with 3.11) and clang:
```
python -m unittest discover -t . -s tests
```

## Authors

Jan Janiszewski and Maciej Zalewski
