""" Example of usage:
python compile.py <program-to-compile>
"""
import sys

from compiler import compile_source


def main():
    if len(sys.argv) != 2:
        print("Usage: python compile.py <program-to-compile>", file=sys.stderr)
        return 2
    try:
        with open(sys.argv[1], "r", encoding="utf-8") as f:
            source = f.read()
    except (OSError, UnicodeDecodeError) as error:
        print(f"Cannot read {sys.argv[1]}: {error}", file=sys.stderr)
        return 2

    result = compile_source(source)
    if result.errors:
        for error in result.errors:
            print(error, file=sys.stderr)
        return 1

    print(result.ast)
    with open("output.ll", "w", encoding="utf-8") as f:
        f.write(result.llvm_ir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
