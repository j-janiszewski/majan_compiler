from .common import CompileError, Instruction, ProgramMemory, Types, write_conversion

NUMERIC_TYPES = (Types.Int, Types.Float)


class BinOp(Instruction):
    # Bools are compared as unsigned, because a signed i1 "true" is -1.
    comparison_llvm_operators = {
        Types.Int: {"==": "eq", "<": "slt", ">": "sgt", "<=": "sle", ">=": "sge"},
        Types.Bool: {"==": "eq", "<": "ult", ">": "ugt", "<=": "ule", ">=": "uge"},
        Types.Float: {"==": "oeq", "<": "olt", ">": "ogt", "<=": "ole", ">=": "oge"},
    }

    math_llvm_operators = {"+": "add", "-": "sub", "*": "mul", "/": "div"}

    def __init__(self, line_no, left, op, right):
        super().__init__(line_no, left, right)
        self.type = "binop"
        self.op = op

    def __str__(self, indent_level=0):
        return super().__str__(indent_level, f"({self.op})")

    def check_semantics(self, scope):
        left_type = self.left.check_semantics(scope)
        right_type = self.right.check_semantics(scope)
        if self.op in ("and", "or", "xor"):
            self.__check_operands(left_type, right_type, (Types.Bool,))
            return Types.Bool
        if self.op in self.math_llvm_operators:
            if self.op == "+" and left_type is right_type is Types.String:
                return Types.String
            self.__check_operands(left_type, right_type, NUMERIC_TYPES)
            return Types.Int if left_type is right_type is Types.Int else Types.Float
        self.__check_operands(left_type, right_type, (*NUMERIC_TYPES, Types.Bool))
        if left_type is not right_type:
            raise CompileError(
                self.line_no,
                "You can only compare values of the same type, "
                f"not {left_type.value} and {right_type.value}",
            )
        return Types.Bool

    def __check_operands(self, left_type, right_type, allowed_types):
        for side, operand_type in (("left", left_type), ("right", right_type)):
            if operand_type not in allowed_types:
                raise CompileError(
                    self.line_no,
                    f"{operand_type.value} on the {side} side of '{self.op}' is not allowed",
                )

    def write_code(self, output_lines: list):
        if self.op in ("and", "or"):
            return self.__write_code_short_circuit(output_lines)
        left_type, left = self.left.write_code(output_lines)
        right_type, right = self.right.write_code(output_lines)
        if self.op in self.math_llvm_operators:
            return self.__write_code_arithmetic_operation(
                output_lines, left_type, left, right_type, right
            )
        register = ProgramMemory.new_register()
        if self.op == "xor":
            output_lines.append(f"{register} = xor i1 {left}, {right}")
        else:
            instruction = "fcmp" if left_type is Types.Float else "icmp"
            operation = self.comparison_llvm_operators[left_type][self.op]
            output_lines.append(
                f"{register} = {instruction} {operation} {left_type.llvm} {left}, {right}"
            )
        return Types.Bool, register

    def __write_code_arithmetic_operation(
        self, output_lines, left_type, left, right_type, right
    ):
        result_type = left_type
        if left_type is not right_type:
            result_type = Types.Float
            left = write_conversion(output_lines, left_type, result_type, left)
            right = write_conversion(output_lines, right_type, result_type, right)
        register = ProgramMemory.new_register()
        if result_type is Types.String:
            code = f"call i8* @rt.concat(i8* {left}, i8* {right})"
        elif result_type is Types.Int and self.op == "/":
            code = f"call i32 @rt.divide(i32 {left}, i32 {right})"
        else:
            prefix = "f" if result_type is Types.Float else ""
            operation = prefix + self.math_llvm_operators[self.op]
            code = f"{operation} {result_type.llvm} {left}, {right}"
        output_lines.append(f"{register} = {code}")
        return result_type, register

    def __write_code_short_circuit(self, output_lines: list):
        left_label = ProgramMemory.new_label()
        right_label = ProgramMemory.new_label()
        right_end_label = ProgramMemory.new_label()
        end_label = ProgramMemory.new_label()

        # Operands may contain labels of their own. phi needs the block each value
        # comes from, so both operands end in a block whose label we know.
        _, left = self.left.write_code(output_lines)
        self.write_llvm_goto_label(output_lines, left_label)
        self.write_llvm_label(output_lines, left_label)
        if self.op == "and":
            self.write_llvm_if(output_lines, left, right_label, end_label)
        else:
            self.write_llvm_if(output_lines, left, end_label, right_label)

        self.write_llvm_label(output_lines, right_label)
        _, right = self.right.write_code(output_lines)
        self.write_llvm_goto_label(output_lines, right_end_label)
        self.write_llvm_label(output_lines, right_end_label)
        self.write_llvm_goto_label(output_lines, end_label)

        self.write_llvm_label(output_lines, end_label)
        register = ProgramMemory.new_register()
        short_circuit_value = 0 if self.op == "and" else 1
        output_lines.append(
            f"{register} = phi i1 [{short_circuit_value}, %{left_label}], "
            f"[{right}, %{right_end_label}]"
        )
        return Types.Bool, register


class UnOp(Instruction):
    def __init__(self, line_no, left, op) -> None:
        super().__init__(line_no, left)
        self.type = "unop"
        self.op = op

    def __str__(self, indent_level=0):
        return super().__str__(indent_level, f"({self.op})")

    def check_semantics(self, scope):
        operand_type = self.left.check_semantics(scope)
        allowed_types = (Types.Bool,) if self.op == "!" else NUMERIC_TYPES
        if operand_type not in allowed_types:
            raise CompileError(
                self.line_no, f"'{self.op}' is not allowed for {operand_type.value}"
            )
        return operand_type

    def write_code(self, output_lines: list):
        operand_type, operand = self.left.write_code(output_lines)
        if self.op == "+":
            return operand_type, operand
        register = ProgramMemory.new_register()
        if self.op == "!":
            code = f"xor i1 {operand}, 1"
        elif operand_type is Types.Float:
            code = f"fneg double {operand}"
        else:
            code = f"sub i32 0, {operand}"
        output_lines.append(f"{register} = {code}")
        return operand_type, register


class Length(Instruction):
    def __init__(self, line_no, value) -> None:
        super().__init__(line_no, value)
        self.type = "length"

    def check_semantics(self, scope):
        value_type = self.left.check_semantics(scope)
        if value_type is not Types.String:
            raise CompileError(
                self.line_no, f"length accepts only strings, not {value_type.value}"
            )
        return Types.Int

    def write_code(self, output_lines):
        _, value = self.left.write_code(output_lines)
        length = ProgramMemory.new_register()
        output_lines.append(f"{length} = call i64 @strlen(i8* {value})")
        result = ProgramMemory.new_register()
        output_lines.append(f"{result} = trunc i64 {length} to i32")
        return Types.Int, result
