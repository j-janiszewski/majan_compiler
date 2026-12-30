"""Second code generator: walks the checked AST and emits WebAssembly text (WAT).

WebAssembly is a stack machine: an expression leaves its value on the stack and
an operator takes its operands from there. Ints and bools are i32, floats are f64.
A string is an i32 address of zero-terminated UTF-8 bytes in memory.

The imported functions are implemented in wasm/runtime.js.
"""
from nodes import HELPERS_END, HELPERS_START, Types

WASM_TYPES = {
    Types.Int: "i32",
    Types.Float: "f64",
    Types.Bool: "i32",
    Types.String: "i32",
}

ARITHMETIC = {"+": "add", "-": "sub", "*": "mul", "/": "div"}

COMPARISONS = {
    Types.Int: {"==": "eq", "<": "lt_s", ">": "gt_s", "<=": "le_s", ">=": "ge_s"},
    Types.Bool: {"==": "eq", "<": "lt_u", ">": "gt_u", "<=": "le_u", ">=": "ge_u"},
    Types.Float: {"==": "eq", "<": "lt", ">": "gt", "<=": "le", ">=": "ge"},
}

PAGE_SIZE = 65536
MAX_PAGES = 16384  # 1 GiB

IMPORTS = """\
  (import "majan" "write_int" (func $rt.write_int (param i32)))
  (import "majan" "write_float" (func $rt.write_float (param f64)))
  (import "majan" "write_bool" (func $rt.write_bool (param i32)))
  (import "majan" "write_string" (func $rt.write_string (param i32)))
  ;; These two get the old value and return it if the input is not a number.
  (import "majan" "read_int" (func $rt.read_int (param i32) (result i32)))
  (import "majan" "read_float" (func $rt.read_float (param f64) (result f64)))
  ;; Fills a 256-byte buffer.
  (import "majan" "read_string" (func $rt.read_string_into (param i32)))
  ;; These two never return.
  (import "majan" "division_by_zero" (func $rt.division_by_zero))
  (import "majan" "out_of_memory" (func $rt.out_of_memory))
"""

RUNTIME = """\
  (func $rt.divide (param $a i32) (param $b i32) (result i32)
    (if (i32.eqz (local.get $b)) (then (call $rt.division_by_zero)))
    ;; The smallest int divided by -1 overflows, so negate instead of dividing.
    (if (result i32) (i32.eq (local.get $b) (i32.const -1))
      (then (i32.sub (i32.const 0) (local.get $a)))
      (else (i32.div_s (local.get $a) (local.get $b)))))

  ;; Memory is never freed.
  (func $rt.allocate (param $size i32) (result i32)
    (local $start i32)
    (local $available i32)
    (local.set $start (global.get $rt.heap))
    (local.set $available (i32.mul (memory.size) (i32.const 65536)))
    (global.set $rt.heap (i32.add (local.get $start) (local.get $size)))
    (if (i32.gt_u (global.get $rt.heap) (local.get $available))
      (then
        (if (i32.eq (i32.const -1)
              (memory.grow (i32.add (i32.const 1)
                (i32.div_u
                  (i32.sub (global.get $rt.heap) (local.get $available))
                  (i32.const 65536)))))
          (then (call $rt.out_of_memory)))))
    (local.get $start))

  (func $rt.length (param $string i32) (result i32)
    (local $end i32)
    (local.set $end (local.get $string))
    (block $done
      (loop $next
        (br_if $done (i32.eqz (i32.load8_u (local.get $end))))
        (local.set $end (i32.add (local.get $end) (i32.const 1)))
        (br $next)))
    (i32.sub (local.get $end) (local.get $string)))

  (func $rt.concat (param $a i32) (param $b i32) (result i32)
    (local $a_length i32)
    (local $b_size i32)
    (local $result i32)
    (local.set $a_length (call $rt.length (local.get $a)))
    (local.set $b_size (i32.add (call $rt.length (local.get $b)) (i32.const 1)))
    (local.set $result
      (call $rt.allocate (i32.add (local.get $a_length) (local.get $b_size))))
    (memory.copy (local.get $result) (local.get $a) (local.get $a_length))
    (memory.copy
      (i32.add (local.get $result) (local.get $a_length))
      (local.get $b) (local.get $b_size))
    (local.get $result))

  (func $rt.read_string (result i32)
    (local $result i32)
    (local.set $result (call $rt.allocate (i32.const 256)))
    (call $rt.read_string_into (local.get $result))
    (local.get $result))
"""


def mark_helpers(code):
    return [f"  ;; {HELPERS_START}", code + f"  ;; {HELPERS_END}"]


def create_wat(root):
    """Return a WAT module; the program must have passed the semantic checks."""
    return WasmGenerator().create_module(root)


class WasmGenerator:
    def __init__(self) -> None:
        self.global_lines = []
        self.function_lines = []
        self.data_lines = []
        self.data_end = 1  # address 0 holds a zero byte: the empty string
        self.functions = {}  # name -> Function node
        self.locals = None  # names of the local variables, or None in main code
        self.local_lines = []
        self.lines = []  # code of the current function
        self.depth = 2
        self.label_count = 0

    def create_module(self, root):
        self.write(root)
        pages = -(-self.data_end // PAGE_SIZE)
        return "\n".join(
            [
                "(module",
                *mark_helpers(IMPORTS),
                f'  (memory (export "memory") {pages} {MAX_PAGES})',
                *self.data_lines,
                f"  (global $rt.heap (mut i32) (i32.const {self.data_end}))",
                *self.global_lines,
                "",
                *mark_helpers(RUNTIME),
                "",
                *self.function_lines,
                '  (func (export "main")',
                *self.lines,
                "  )",
                ")",
                "",
            ]
        )

    def emit(self, code):
        self.lines.append("  " * self.depth + code)

    def write(self, node):
        """Call the method for this node's class, for example write_BinOp."""
        getattr(self, f"write_{type(node).__name__}")(node)

    def write_as(self, node, target_type):
        """Write an expression, converting int to float where needed."""
        self.write(node)
        if node.value_type is Types.Int and target_type is Types.Float:
            self.emit("f64.convert_i32_s")

    def write_block(self, instructions):
        self.depth += 1
        self.write(instructions)
        self.depth -= 1

    def variable(self, name):
        if self.locals is not None and name in self.locals:
            return "local", f"$v.{name}"
        return "global", f"$g.{name}"

    # Statements

    def write_Instructions(self, node):
        for instruction in node.instructions:
            self.write(instruction)
            if instruction.value_type is not None:
                self.emit("drop")  # an expression used as a statement

    def write_Init(self, node):
        wasm_type = WASM_TYPES[node.variable_type]
        for variable in node.variables:
            if self.locals is None:
                self.global_lines.append(
                    f"  (global $g.{variable.name} (mut {wasm_type}) ({wasm_type}.const 0))"
                )
            else:
                # Locals start as 0, which is also the address of the empty string.
                self.locals.add(variable.name)
                self.local_lines.append(f"    (local $v.{variable.name} {wasm_type})")

    def write_Assign(self, node):
        self.write_as(node.right, node.left.value_type)
        kind, name = self.variable(node.left.name)
        self.emit(f"{kind}.set {name}")

    def write_If(self, node):
        self.write(node.condition)
        self.emit("if")
        self.write_block(node.left)
        if node.right:
            self.emit("else")
            self.write_block(node.right)
        self.emit("end")

    def write_While(self, node):
        self.label_count += 1
        done, loop = f"$done{self.label_count}", f"$loop{self.label_count}"
        self.emit(f"block {done}")
        self.emit(f"loop {loop}")
        self.depth += 1
        self.write(node.condition)
        self.emit("i32.eqz")
        self.emit(f"br_if {done}")
        self.write(node.left)
        self.emit(f"br {loop}")
        self.depth -= 1
        self.emit("end")
        self.emit("end")

    def write_Write(self, node):
        self.write(node.left)
        self.emit(f"call $rt.write_{node.left.value_type.value}")

    def write_Read(self, node):
        variable_type = node.left.value_type
        if variable_type is not Types.String:
            self.write(node.left)
        self.emit(f"call $rt.read_{variable_type.value}")
        kind, name = self.variable(node.left.name)
        self.emit(f"{kind}.set {name}")

    def write_Function(self, node):
        self.functions[node.name] = node
        main_lines, self.lines = self.lines, []
        self.local_lines = []
        self.locals = {param.name for param in node.params}

        self.write(node.left)
        self.write_as(node.right.left, node.return_type)

        params = "".join(
            f" (param $v.{param.name} {WASM_TYPES[param.variable_type]})"
            for param in node.params
        )
        result = WASM_TYPES[node.return_type]
        self.function_lines += [
            f"  (func $fn.{node.name}{params} (result {result})",
            *self.local_lines,
            *self.lines,
            "  )",
            "",
        ]
        self.locals = None
        self.lines = main_lines

    # Expressions

    def write_Variable(self, node):
        kind, name = self.variable(node.name)
        self.emit(f"{kind}.get {name}")

    def write_IntValue(self, node):
        self.emit(f"i32.const {node.value}")

    write_BoolValue = write_IntValue

    def write_FloatValue(self, node):
        self.emit(f"f64.const {node.value!r}")

    def write_StringValue(self, node):
        if not node.value:
            self.emit("i32.const 0")
            return
        data = node.value.encode("utf-8")
        text = "".join(
            chr(byte) if 32 <= byte < 127 and chr(byte) not in '"\\' else f"\\{byte:02x}"
            for byte in data
        )
        self.data_lines.append(f'  (data (i32.const {self.data_end}) "{text}\\00")')
        self.emit(f"i32.const {self.data_end}")
        self.data_end += len(data) + 1

    def write_Call(self, node):
        for argument, param in zip(node.arguments, self.functions[node.name].params):
            self.write_as(argument, param.variable_type)
        self.emit(f"call $fn.{node.name}")

    def write_Length(self, node):
        self.write(node.left)
        self.emit("call $rt.length")

    def write_UnOp(self, node):
        if node.op == "-" and node.value_type is Types.Int:
            self.emit("i32.const 0")
        self.write(node.left)
        if node.op == "!":
            self.emit("i32.eqz")
        elif node.op == "-":
            self.emit("i32.sub" if node.value_type is Types.Int else "f64.neg")

    def write_BinOp(self, node):
        if node.op in ("and", "or"):
            self.write_short_circuit(node)
        elif node.op in ARITHMETIC:
            self.write_as(node.left, node.value_type)
            self.write_as(node.right, node.value_type)
            if node.value_type is Types.String:
                self.emit("call $rt.concat")
            elif node.value_type is Types.Int and node.op == "/":
                self.emit("call $rt.divide")
            else:
                self.emit(f"{WASM_TYPES[node.value_type]}.{ARITHMETIC[node.op]}")
        else:
            self.write(node.left)
            self.write(node.right)
            if node.op == "xor":
                self.emit("i32.xor")
            else:
                operand_type = node.left.value_type
                operation = COMPARISONS[operand_type][node.op]
                self.emit(f"{WASM_TYPES[operand_type]}.{operation}")

    def write_short_circuit(self, node):
        self.write(node.left)
        self.emit("if (result i32)")
        self.depth += 1
        if node.op == "and":
            self.write(node.right)
        else:
            self.emit("i32.const 1")
        self.depth -= 1
        self.emit("else")
        self.depth += 1
        if node.op == "and":
            self.emit("i32.const 0")
        else:
            self.write(node.right)
        self.depth -= 1
        self.emit("end")
