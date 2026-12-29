""" Example of usage:
python compile.py <program-to-compile> [--target llvm|wat]
"""
import argparse
import sys

from compiler import compile_source


def main():
    parser = argparse.ArgumentParser(description="Compile a MAJAN program.")
    parser.add_argument("program", help="path to the source file")
    parser.add_argument(
        "--target", choices=("llvm", "wat"), default="llvm",
        help="write LLVM IR to output.ll (default) or WebAssembly text to output.wat",
    )
    args = parser.parse_args()
    try:
        with open(args.program, "r", encoding="utf-8") as f:
            source = f.read()
    except (OSError, UnicodeDecodeError) as error:
        print(f"Cannot read {args.program}: {error}", file=sys.stderr)
        return 2

    result = compile_source(source)
    if result.errors:
        for error in result.errors:
            print(error, file=sys.stderr)
        return 1

    print(result.ast)
    if args.target == "wat":
        filename, code = "output.wat", result.wat
    else:
        filename, code = "output.ll", result.llvm_ir
    with open(filename, "w", encoding="utf-8") as f:
        f.write(code)
    return 0


if __name__ == "__main__":
    sys.exit(main())
