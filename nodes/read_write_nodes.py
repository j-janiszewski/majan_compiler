from .common import CompileError, Instruction, ProgramMemory, Types


class Write(Instruction):
    def __init__(self, line_no, value) -> None:
        super().__init__(line_no, value)
        self.type = "write"

    def check_semantics(self, scope):
        self.left.check_type(scope)

    def write_code(self, output_lines: list):
        value_type, value = self.left.write_code(output_lines)
        if value_type is Types.Float:
            output_lines.append(f"call void @rt.write_float(double {value})")
            return
        if value_type is Types.Bool:
            register = ProgramMemory.new_register()
            output_lines.append(
                f"{register} = select i1 {value}, "
                "i8* getelementptr inbounds ([5 x i8], [5 x i8]* @.true, i32 0, i32 0), "
                "i8* getelementptr inbounds ([6 x i8], [6 x i8]* @.false, i32 0, i32 0)"
            )
            value_type, value = Types.String, register
        output_lines.append(
            "call i32 (i8*, ...) @printf(i8* getelementptr inbounds "
            f"([4 x i8], [4 x i8]* @.write_{value_type.value}, i32 0, i32 0), "
            f"{value_type.llvm} {value})"
        )


class Read(Instruction):
    def __init__(self, line_no, value) -> None:
        super().__init__(line_no, value)
        self.type = "read"

    def check_semantics(self, scope):
        if self.left.check_type(scope) is Types.Bool:
            raise CompileError(self.line_no, "Reading to bool variable is not allowed")

    def write_code(self, output_lines: list):
        variable_type, pointer = ProgramMemory.find_variable(self.left.name)
        if variable_type is Types.String:
            register = ProgramMemory.new_register()
            output_lines.append(f"{register} = call i8* @rt.read_string()")
            output_lines.append(f"store i8* {register}, i8** {pointer}")
            return
        size = 3 if variable_type is Types.Int else 4
        output_lines.append(
            "call i32 (i8*, ...) @scanf(i8* getelementptr inbounds "
            f"([{size} x i8], [{size} x i8]* @.read_{variable_type.value}, i32 0, i32 0), "
            f"{variable_type.llvm}* {pointer})"
        )
