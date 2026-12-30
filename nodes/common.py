from enum import Enum


class Types(Enum):
    Int = "int"
    Float = "float"
    Bool = "bool"
    String = "string"

    @property
    def llvm(self):
        return LLVM_TYPES[self]


LLVM_TYPES = {
    Types.Int: "i32",
    Types.Float: "double",
    Types.Bool: "i1",
    Types.String: "i8*",
}

# Value of a variable that has not been assigned yet.
DEFAULT_VALUES = {
    Types.Int: "0",
    Types.Float: "0.0",
    Types.Bool: "0",
    Types.String: "getelementptr inbounds ([1 x i8], [1 x i8]* @.empty, i32 0, i32 0)",
}


class CompileError(Exception):
    def __init__(self, line, message) -> None:
        super().__init__(message)
        self.line = line
        self.message = message

    def __str__(self):
        return f"ERROR (line {self.line}): {self.message}"


class ProgramMemory(object):
    """State of code generation. Must be reset before each compilation.

    User names are prefixed in the IR (`@g.x`, `%v.x`, `%p.x`, `@fn.x`), so they
    can't clash with registers (`%t1`), labels (`%l1`) or C functions.
    """

    @classmethod
    def reset(cls):
        cls.register_count = 0
        cls.label_count = 0
        cls.string_count = 0
        cls.global_lines = []
        cls.function_lines = []
        cls.functions = {}  # name -> Function node
        cls.global_vars = {}  # name -> (type, pointer)
        cls.local_vars = None  # same, or None outside functions

    @classmethod
    def new_register(cls):
        cls.register_count += 1
        return f"%t{cls.register_count}"

    @classmethod
    def new_label(cls):
        cls.label_count += 1
        return f"l{cls.label_count}"

    @classmethod
    def find_variable(cls, name):
        if cls.local_vars is not None and name in cls.local_vars:
            return cls.local_vars[name]
        return cls.global_vars[name]


class Scope:
    """Names visible to the semantic checks: local variables > global variables."""

    def __init__(self, parent=None) -> None:
        self.parent = parent
        self.variables = {}  # name -> type
        self.functions = parent.functions if parent else {}  # name -> Function node
        self.block_depth = 0  # how many if/while blocks we are in
        self.errors = parent.errors if parent else []

    def find_variable(self, name):
        if name in self.variables:
            return self.variables[name]
        return self.parent.find_variable(name) if self.parent else None

    def declare_variable(self, name, variable_type, line_no):
        if name in self.variables:
            raise CompileError(line_no, f"Variable '{name}' is already defined")
        self.variables[name] = variable_type


def write_conversion(output_lines, from_type, to_type, operand):
    """Convert int to float where needed; the semantic checks allow nothing else."""
    if from_type is Types.Int and to_type is Types.Float:
        register = ProgramMemory.new_register()
        output_lines.append(f"{register} = sitofp i32 {operand} to double")
        return register
    return operand


def can_convert(from_type, to_type):
    return from_type is to_type or (from_type is Types.Int and to_type is Types.Float)


class Node:
    """Every node has two methods:

    check_semantics(scope) returns the type (None for statements) or raises CompileError.
    Call it through check_type(scope), which also stores the type in value_type.
    write_code(output_lines) appends LLVM IR; expressions return (type, operand),
    where the operand is a register or a constant.
    """

    def __init__(self, line_no, left=None, right=None) -> None:
        self.left = left
        self.right = right
        self.line_no = line_no
        self.value_type = None

    def check_type(self, scope):
        self.value_type = self.check_semantics(scope)
        return self.value_type

    def __str__(self, indent_level=0, additional_info=None):
        indentation = " " * 4 * indent_level
        node_as_text = f"{indentation}{self.type} node"
        if additional_info:
            node_as_text += additional_info
        if self.left:
            left_str = self.left.__str__(indent_level + 1)
            node_as_text += f"\n{indentation}Left node:\n{left_str}"
        if self.right:
            right_str = self.right.__str__(indent_level + 1)
            node_as_text += f"\n{indentation}Right node:\n{right_str}"
        return node_as_text


class Instruction(Node):
    def write_llvm_if(self, output_lines: list, val, first_case_label, second_case_label):
        output_lines.append(
            f"br i1 {val}, label %{first_case_label}, label %{second_case_label}"
        )

    def write_llvm_goto_label(self, output_lines: list, label):
        output_lines.append(f"br label %{label}")

    def write_llvm_label(self, output_lines: list, label):
        output_lines.append(f"{label}:")


class Instructions(Node):
    def __init__(self, line_no) -> None:
        super().__init__(line_no)
        self.type = "instructions"
        self.instructions = []

    def __str__(self, indent_level=0):
        indentation = " " * 4 * indent_level
        node_as_text = f"{indentation}Instructions node:"
        for i, inst in enumerate(self.instructions):
            node_as_text += f"\n{indentation}{i}:\n{inst.__str__(indent_level + 1)}"
        return node_as_text

    def check_semantics(self, scope):
        for node in self.instructions:
            try:
                node.check_type(scope)
            except CompileError as error:
                # Keep going, so one run reports the errors of all instructions.
                scope.errors.append(error)

    def check_block_semantics(self, scope):
        scope.block_depth += 1
        self.check_semantics(scope)
        scope.block_depth -= 1

    def write_code(self, output_lines: list):
        for node in self.instructions:
            node.write_code(output_lines)


# Comments around helper code in LLVM IR and WAT; the playground folds what is between them.
HELPERS_START = "--- Helper code, the same for every program ---"
HELPERS_END = "--- End of helper code ---"

# Constants and helper functions used by the generated code.
LLVM_RUNTIME = r"""@.empty = private constant [1 x i8] c"\00"
@.true = private constant [5 x i8] c"True\00"
@.false = private constant [6 x i8] c"False\00"
@.write_int = private constant [4 x i8] c"%d\0A\00"
@.write_float = private constant [4 x i8] c"%f\0A\00"
@.nan = private constant [4 x i8] c"nan\00"
@.write_string = private constant [4 x i8] c"%s\0A\00"
@.read_int = private constant [3 x i8] c"%d\00"
@.read_float = private constant [4 x i8] c"%lf\00"
@.read_string = private constant [6 x i8] c"%255s\00"
@.division_by_zero = private constant [33 x i8] c"Runtime error: division by zero\0A\00"

declare i32 @printf(i8*, ...)
declare i32 @dprintf(i32, i8*, ...)
declare i32 @scanf(i8*, ...)
declare i8* @malloc(i64)
declare i64 @strlen(i8*)
declare i8* @strcpy(i8*, i8*)
declare i8* @strcat(i8*, i8*)
declare void @exit(i32)

define private i32 @rt.divide(i32 %a, i32 %b) {
  %is_zero = icmp eq i32 %b, 0
  br i1 %is_zero, label %zero, label %nonzero
zero:
  %printed = call i32 (i32, i8*, ...) @dprintf(i32 2, i8* getelementptr inbounds ([33 x i8], [33 x i8]* @.division_by_zero, i32 0, i32 0))
  call void @exit(i32 1)
  unreachable
nonzero:
  ; The smallest int divided by -1 overflows, so negate instead of dividing.
  %is_minus_one = icmp eq i32 %b, -1
  br i1 %is_minus_one, label %negate, label %divide
negate:
  %negated = sub i32 0, %a
  ret i32 %negated
divide:
  %quotient = sdiv i32 %a, %b
  ret i32 %quotient
}

define private void @rt.write_float(double %value) {
  ; On some systems printf shows the sign of nan, so print it ourselves.
  %is_nan = fcmp uno double %value, %value
  br i1 %is_nan, label %nan, label %number
nan:
  %nan_printed = call i32 (i8*, ...) @printf(i8* getelementptr inbounds ([4 x i8], [4 x i8]* @.write_string, i32 0, i32 0), i8* getelementptr inbounds ([4 x i8], [4 x i8]* @.nan, i32 0, i32 0))
  ret void
number:
  %number_printed = call i32 (i8*, ...) @printf(i8* getelementptr inbounds ([4 x i8], [4 x i8]* @.write_float, i32 0, i32 0), double %value)
  ret void
}

; Strings are never freed.
define private i8* @rt.concat(i8* %a, i8* %b) {
  %a_length = call i64 @strlen(i8* %a)
  %b_length = call i64 @strlen(i8* %b)
  %length = add i64 %a_length, %b_length
  %size = add i64 %length, 1
  %result = call i8* @malloc(i64 %size)
  %copied = call i8* @strcpy(i8* %result, i8* %a)
  %joined = call i8* @strcat(i8* %result, i8* %b)
  ret i8* %result
}

define private i8* @rt.read_string() {
  %result = call i8* @malloc(i64 256)
  store i8 0, i8* %result
  %count = call i32 (i8*, ...) @scanf(i8* getelementptr inbounds ([6 x i8], [6 x i8]* @.read_string, i32 0, i32 0), i8* %result)
  ret i8* %result
}
"""


class AST:
    def __init__(self, root: Instructions) -> None:
        self.root = root

    def __str__(self):
        return str(self.root)

    def check_semantic_errors(self):
        scope = Scope()
        self.root.check_semantics(scope)
        return scope.errors

    def create_llvm_ir(self):
        """Return the LLVM IR; the program must have passed the semantic checks."""
        ProgramMemory.reset()
        main_lines = []
        self.root.write_code(main_lines)
        return "\n".join(
            [f"; {HELPERS_START}", LLVM_RUNTIME + f"; {HELPERS_END}", ""]
            + ProgramMemory.global_lines
            + [""]
            + ProgramMemory.function_lines
            + ["define i32 @main() {"]
            + main_lines
            + ["ret i32 0", "}", ""]
        )
