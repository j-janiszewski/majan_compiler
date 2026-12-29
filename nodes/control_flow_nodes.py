from .common import (
    CompileError,
    Instruction,
    ProgramMemory,
    Scope,
    Types,
    can_convert,
    write_conversion,
)


def check_condition(instruction, name, scope):
    condition_type = instruction.condition.check_semantics(scope)
    if condition_type is not Types.Bool:
        raise CompileError(
            instruction.line_no,
            f"Condition of {name} must be bool, not {condition_type.value}",
        )


class While(Instruction):
    def __init__(self, line_no, condition, left) -> None:
        super().__init__(line_no, left)
        self.condition = condition
        self.type = "while"

    def __str__(self, indent_level=0):
        indentation = " " * 4 * indent_level
        node_as_text = f"{indentation}{self.type} node"
        node_as_text += f"\n{indentation}Condition:"
        node_as_text += f"\n{self.condition.__str__(indent_level+1)}"
        node_as_text += f"\n{indentation}Loop body:"
        node_as_text += f"\n{self.left.__str__(indent_level+1)}"
        return node_as_text

    def check_semantics(self, scope):
        check_condition(self, "while", scope)
        self.left.check_block_semantics(scope)

    def write_code(self, output_lines: list):
        cond_label = ProgramMemory.new_label()
        loop_label = ProgramMemory.new_label()
        end_label = ProgramMemory.new_label()
        self.write_llvm_goto_label(output_lines, cond_label)
        self.write_llvm_label(output_lines, cond_label)
        _, condition = self.condition.write_code(output_lines)
        self.write_llvm_if(output_lines, condition, loop_label, end_label)
        self.write_llvm_label(output_lines, loop_label)
        self.left.write_code(output_lines)
        self.write_llvm_goto_label(output_lines, cond_label)
        self.write_llvm_label(output_lines, end_label)


class If(Instruction):
    def __init__(self, line_no, condition, left, right=None) -> None:
        super().__init__(line_no, left, right)
        self.condition = condition
        self.type = "if"

    def __str__(self, indent_level=0):
        indentation = " " * 4 * indent_level
        node_as_text = f"{indentation}{self.type} node"
        node_as_text += f"\n{indentation}Condition:"
        node_as_text += f"\n{self.condition.__str__(indent_level+1)}"
        node_as_text += f"\n{indentation}If branch:"
        node_as_text += f"\n{self.left.__str__(indent_level+1)}"
        if self.right:
            node_as_text += f"\n{indentation}Else branch:"
            node_as_text += f"\n{self.right.__str__(indent_level+1)}"
        return node_as_text

    def check_semantics(self, scope):
        check_condition(self, "if", scope)
        self.left.check_block_semantics(scope)
        if self.right:
            self.right.check_block_semantics(scope)

    def write_code(self, output_lines: list):
        _, condition = self.condition.write_code(output_lines)
        then_label = ProgramMemory.new_label()
        end_label = ProgramMemory.new_label()
        else_label = ProgramMemory.new_label() if self.right else end_label
        self.write_llvm_if(output_lines, condition, then_label, else_label)
        self.write_llvm_label(output_lines, then_label)
        self.left.write_code(output_lines)
        self.write_llvm_goto_label(output_lines, end_label)
        if self.right:
            self.write_llvm_label(output_lines, else_label)
            self.right.write_code(output_lines)
            self.write_llvm_goto_label(output_lines, end_label)
        self.write_llvm_label(output_lines, end_label)


class Function(Instruction):
    def __init__(self, line_no, name, return_type, params, body, return_node) -> None:
        super().__init__(line_no, body, return_node)
        self.name = name
        self.return_type = return_type
        self.params = params
        self.type = "function"

    def __str__(self, indent_level=0):
        indentation = " " * 4 * indent_level
        params = ", ".join(f"{p.variable_type.value} {p.name}" for p in self.params)
        node_as_text = f"{indentation}{self.type} node"
        node_as_text += f"({self.return_type.value} {self.name}({params}))"
        node_as_text += f"\n{indentation}Body:"
        node_as_text += f"\n{self.left.__str__(indent_level+1)}"
        node_as_text += f"\n{self.right.__str__(indent_level+1)}"
        return node_as_text

    def check_semantics(self, scope):
        if scope.parent or scope.block_depth > 0:
            raise CompileError(
                self.line_no,
                "Functions cannot be declared inside functions, if or while",
            )
        if self.name in scope.functions:
            raise CompileError(
                self.line_no, f"Function '{self.name}' is already defined"
            )
        scope.functions[self.name] = self
        local_scope = Scope(scope)
        for param in self.params:
            local_scope.declare_variable(param.name, param.variable_type, param.line_no)
        self.left.check_semantics(local_scope)
        return_type = self.right.check_semantics(local_scope)
        if not can_convert(return_type, self.return_type):
            raise CompileError(
                self.right.line_no,
                f"Function '{self.name}' must return {self.return_type.value}, "
                f"not {return_type.value}",
            )

    def write_code(self, output_lines: list):
        ProgramMemory.functions[self.name] = self
        ProgramMemory.local_vars = {}
        lines = ProgramMemory.function_lines
        params = ", ".join(f"{p.variable_type.llvm} %p.{p.name}" for p in self.params)
        lines.append(f"define private {self.return_type.llvm} @fn.{self.name}({params}) {{")
        for param in self.params:
            llvm_type = param.variable_type.llvm
            pointer = f"%v.{param.name}"
            ProgramMemory.local_vars[param.name] = (param.variable_type, pointer)
            lines.append(f"{pointer} = alloca {llvm_type}")
            lines.append(f"store {llvm_type} %p.{param.name}, {llvm_type}* {pointer}")
        self.left.write_code(lines)
        value_type, value = self.right.write_code(lines)
        value = write_conversion(lines, value_type, self.return_type, value)
        lines.append(f"ret {self.return_type.llvm} {value}")
        lines.append("}\n")
        ProgramMemory.local_vars = None


class Return(Instruction):
    """The value a function returns; the function itself writes the `ret`."""

    def __init__(self, line_no, value) -> None:
        super().__init__(line_no, value)
        self.type = "return"

    def check_semantics(self, scope):
        return self.left.check_semantics(scope)

    def write_code(self, output_lines: list):
        return self.left.write_code(output_lines)


class Call(Instruction):
    def __init__(self, line_no, name, arguments) -> None:
        super().__init__(line_no)
        self.name = name
        self.arguments = arguments
        self.type = "function call"

    def __str__(self, indent_level=0):
        node_as_text = super().__str__(indent_level, f"(name: {self.name})")
        for argument in self.arguments:
            node_as_text += f"\n{' ' * 4 * indent_level}Argument:"
            node_as_text += f"\n{argument.__str__(indent_level + 1)}"
        return node_as_text

    def check_semantics(self, scope):
        if scope.find_variable(self.name):
            raise CompileError(
                self.line_no, f"'{self.name}' is a variable, so it cannot be called"
            )
        if self.name not in scope.functions:
            raise CompileError(self.line_no, f"Undeclared function '{self.name}'")
        function = scope.functions[self.name]
        if len(self.arguments) != len(function.params):
            raise CompileError(
                self.line_no,
                f"Function '{self.name}' takes {len(function.params)} argument(s), "
                f"but got {len(self.arguments)}",
            )
        for argument, param in zip(self.arguments, function.params):
            argument_type = argument.check_semantics(scope)
            if not can_convert(argument_type, param.variable_type):
                raise CompileError(
                    self.line_no,
                    f"Argument '{param.name}' of function '{self.name}' must be "
                    f"{param.variable_type.value}, not {argument_type.value}",
                )
        return function.return_type

    def write_code(self, output_lines: list):
        function = ProgramMemory.functions[self.name]
        arguments = []
        for argument, param in zip(self.arguments, function.params):
            value_type, value = argument.write_code(output_lines)
            value = write_conversion(
                output_lines, value_type, param.variable_type, value
            )
            arguments.append(f"{param.variable_type.llvm} {value}")
        register = ProgramMemory.new_register()
        output_lines.append(
            f"{register} = call {function.return_type.llvm} "
            f"@fn.{self.name}({', '.join(arguments)})"
        )
        return function.return_type, register
