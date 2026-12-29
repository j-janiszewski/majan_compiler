import math

from .common import (
    DEFAULT_VALUES,
    CompileError,
    Instruction,
    Node,
    ProgramMemory,
    Types,
    can_convert,
    write_conversion,
)


class Init(Node):
    def __init__(self, line_no, variable_type, variables) -> None:
        super().__init__(line_no)
        self.variable_type = variable_type
        self.variables = variables
        self.type = "init"

    def __str__(self, indent_level=0):
        names = ", ".join(variable.name for variable in self.variables)
        return super().__str__(
            indent_level, f"(type: {self.variable_type.value}, names: {names})"
        )

    def check_semantics(self, scope):
        if scope.block_depth > 0:
            raise CompileError(
                self.line_no, "Variables cannot be declared inside if or while"
            )
        for variable in self.variables:
            scope.declare_variable(variable.name, self.variable_type, variable.line_no)

    def write_code(self, output_lines):
        llvm_type = self.variable_type.llvm
        default = DEFAULT_VALUES[self.variable_type]
        for variable in self.variables:
            if ProgramMemory.local_vars is None:
                pointer = f"@g.{variable.name}"
                ProgramMemory.global_vars[variable.name] = (self.variable_type, pointer)
                ProgramMemory.global_lines.append(
                    f"{pointer} = private global {llvm_type} {default}"
                )
            else:
                pointer = f"%v.{variable.name}"
                ProgramMemory.local_vars[variable.name] = (self.variable_type, pointer)
                output_lines.append(f"{pointer} = alloca {llvm_type}")
                output_lines.append(
                    f"store {llvm_type} {default}, {llvm_type}* {pointer}"
                )


class Assign(Instruction):
    def __init__(self, line_no, left, right) -> None:
        super().__init__(line_no, left, right)
        self.type = "assign"

    def check_semantics(self, scope):
        variable_type = self.left.check_semantics(scope)
        value_type = self.right.check_semantics(scope)
        if not can_convert(value_type, variable_type):
            raise CompileError(
                self.line_no,
                f"Cannot assign {value_type.value} to variable "
                f"'{self.left.name}' of type {variable_type.value}",
            )

    def write_code(self, output_lines):
        value_type, value = self.right.write_code(output_lines)
        variable_type, pointer = ProgramMemory.find_variable(self.left.name)
        value = write_conversion(output_lines, value_type, variable_type, value)
        output_lines.append(
            f"store {variable_type.llvm} {value}, {variable_type.llvm}* {pointer}"
        )


class Variable(Node):
    def __init__(self, line_no, name, variable_type=None) -> None:
        super().__init__(line_no)
        self.name = name
        self.variable_type = variable_type  # only set for function parameters
        self.type = "variable"

    def __str__(self, indent_level=0) -> str:
        return super().__str__(indent_level, f"(name: {self.name})")

    def check_semantics(self, scope):
        variable_type = scope.find_variable(self.name)
        if variable_type is None:
            raise CompileError(self.line_no, f"Undeclared variable '{self.name}'")
        return variable_type

    def write_code(self, output_lines):
        variable_type, pointer = ProgramMemory.find_variable(self.name)
        register = ProgramMemory.new_register()
        output_lines.append(
            f"{register} = load {variable_type.llvm}, {variable_type.llvm}* {pointer}"
        )
        return variable_type, register


class Value(Node):
    def __init__(self, line_no, value, value_type) -> None:
        super().__init__(line_no)
        self.type = "value"
        self.value = value
        self.value_type = value_type

    def check_semantics(self, scope):
        return self.value_type

    def __str__(self, indent_level=0) -> str:
        return super().__str__(
            indent_level, f"(value: {self.value}, type: {self.value_type.value})"
        )

    def write_code(self, output_lines):
        return self.value_type, str(self.value)


class IntValue(Value):
    def __init__(self, line_no, value):
        super().__init__(line_no, value, Types.Int)

    def check_semantics(self, scope):
        if not -(2**31) <= self.value < 2**31:
            raise CompileError(
                self.line_no, f"Integer {self.value} does not fit in 32 bits"
            )
        return self.value_type


class FloatValue(Value):
    def __init__(self, line_no, value):
        super().__init__(line_no, value, Types.Float)

    def check_semantics(self, scope):
        if math.isinf(self.value):
            raise CompileError(self.line_no, "Float value is too large")
        return self.value_type

    def write_code(self, output_lines):
        # Python prints 1e+20, but LLVM requires a decimal point: 1.0e+20.
        text = repr(self.value)
        if "." not in text:
            text = text.replace("e", ".0e")
        return self.value_type, text


class BoolValue(Value):
    def __init__(self, line_no, value):
        super().__init__(line_no, value, Types.Bool)


class StringValue(Value):
    def __init__(self, line_no, value):
        super().__init__(line_no, value, Types.String)

    def write_code(self, output_lines):
        ProgramMemory.string_count += 1
        name = f"@.str{ProgramMemory.string_count}"
        data = self.value.encode("utf-8")
        size = len(data) + 1
        text = "".join(
            chr(byte) if 32 <= byte < 127 and chr(byte) not in '"\\' else f"\\{byte:02X}"
            for byte in data
        )
        ProgramMemory.global_lines.append(
            f'{name} = private constant [{size} x i8] c"{text}\\00"'
        )
        return (
            self.value_type,
            f"getelementptr inbounds ([{size} x i8], [{size} x i8]* {name}, i32 0, i32 0)",
        )
