"""Compile MAJAN source code without touching files or printing anything."""
from dataclasses import dataclass, field

from nodes import AST, CompileError
from parser_lexer import parse
from wasm_backend import create_wat


@dataclass
class CompileResult:
    ast: str = ""
    llvm_ir: str = ""  # empty if there are errors
    wat: str = ""  # WebAssembly text; empty if there are errors
    errors: list[CompileError] = field(default_factory=list)


def compile_source(source: str) -> CompileResult:
    root, errors = parse(source)
    if errors:
        return CompileResult(errors=errors)
    ast = AST(root)
    errors = ast.check_semantic_errors()
    if errors:
        return CompileResult(ast=str(ast), errors=errors)
    return CompileResult(
        ast=str(ast), llvm_ir=ast.create_llvm_ir(), wat=create_wat(root)
    )
