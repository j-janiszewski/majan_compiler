import ply.lex as lex
import ply.yacc as yacc
from nodes import (
    IntValue,
    FloatValue,
    BinOp,
    Variable,
    Instructions,
    Types,
    Init,
    BoolValue,
    Assign,
    Write,
    Read,
    StringValue,
    UnOp,
    Length,
    If,
    While,
    Function,
    Return,
    Call,
    CompileError,
)

tokens = (
    "FLOAT_VALUE",
    "INT_VALUE",
    "BOOL_VALUE",
    "PLUS",
    "MINUS",
    "TIMES",
    "DIVIDE",
    "COMMA",
    "ASSIGNMENT",
    "SEMICOLON",
    "ID",
    "IF",
    "ELSE",
    "WHILE",
    "INT",
    "FLOAT",
    "BOOL",
    "LPAREN",
    "RPAREN",
    "LCURLY",
    "RCURLY",
    "WRITE",
    "READ",
    "STRING",
    "STRING_VALUE",
    "NEG",
    "AND",
    "OR",
    "XOR",
    "LENGTH",
    "COMPARISON",
    "FUNCTION",
    "RETURN",
)


t_COMPARISON = r"(>=)|(<=)|(==)|(>)|(<)"
t_PLUS = r"\+"
t_MINUS = r"-"
t_TIMES = r"\*"
t_DIVIDE = r"/"
t_COMMA = r","
t_LPAREN = r"\("
t_RPAREN = r"\)"
t_SEMICOLON = r";"
t_ASSIGNMENT = r"="
t_NEG = r"!"
t_LCURLY = r"{"
t_RCURLY = r"}"


reserved = {
    "if": "IF",
    "else": "ELSE",
    "while": "WHILE",
    "int": "INT",
    "float": "FLOAT",
    "bool": "BOOL",
    "true": "BOOL_VALUE",
    "false": "BOOL_VALUE",
    "write": "WRITE",
    "read": "READ",
    "string": "STRING",
    "and": "AND",
    "or": "OR",
    "xor": "XOR",
    "length": "LENGTH",
    "function": "FUNCTION",
    "return": "RETURN",
}

# From the weakest to the strongest
precedence = (
    ("left", "OR"),
    ("left", "XOR"),
    ("left", "AND"),
    ("left", "COMPARISON"),
    ("left", "PLUS", "MINUS"),
    ("left", "TIMES", "DIVIDE"),
    ("right", "NEG", "SIGN"),
)

# fmt: off
def t_STRING_VALUE(t):
    r"\"([^\"]*)\""
    t.lexer.lineno += t.value.count("\n")
    t.value = t.value[1:-1]
    return t
# fmt: on


def t_ID(t):
    r"[a-zA-Z_][a-zA-Z_0-9]*"
    t.type = reserved.get(t.value, "ID")  # Check for reserved words
    if t.type == "BOOL_VALUE":
        if t.value == "true":
            t.value = 1
        else:
            t.value = 0
    return t


# Signs are not part of number tokens; the parser handles them as unary operators.
def t_FLOAT_VALUE(t):
    r"[0-9]+\.[0-9]+"
    t.value = float(t.value)
    return t


def t_INT_VALUE(t):
    r"[0-9]+"
    if len(t.value) > 1 and t.value[0] == "0":
        t.lexer.errors.append(
            CompileError(t.lineno, f"Integer {t.value} has a leading zero")
        )
    t.value = int(t.value)
    return t


def t_newline(t):
    r"\n+"
    t.lexer.lineno += len(t.value)


t_ignore_COMMENT = r"\#.*"
t_ignore = " \t\r"


def t_error(t):
    if t.value[0] == '"':
        message = "Text value is missing its closing quote"
    else:
        message = f"Illegal character '{t.value[0]}'"
    t.lexer.errors.append(CompileError(t.lexer.lineno, message))
    t.lexer.skip(1)


# Parser part

start = "program"

def p_program(p):
    "program : lines"
    p[0] = p[1]


def p_lines_empty(p):
    "lines :"
    p[0] = Instructions(p.lexer.lineno)


def p_lines_list(p):
    "lines : lines instruction"
    p[1].instructions.append(p[2])
    p[0] = p[1]


def p_instruction(p):
    """instruction : expression SEMICOLON
    | init SEMICOLON
    | write SEMICOLON
    | read SEMICOLON"""
    p[0] = p[1]


def p_instruction_if(p):
    """instruction : IF LPAREN expression RPAREN LCURLY lines RCURLY """
    p[0] = If(p.lineno(1), p[3], p[6])


def p_instruction_if_else(p):
    """instruction : IF LPAREN expression RPAREN LCURLY lines RCURLY ELSE LCURLY lines RCURLY """
    p[0] = If(p.lineno(1), p[3], p[6], p[10])


def p_instruction_while(p):
    """instruction : WHILE LPAREN expression RPAREN LCURLY lines RCURLY """
    p[0] = While(p.lineno(1), p[3], p[6])


def p_instruction_assignment(p):
    """instruction : ID ASSIGNMENT expression SEMICOLON"""
    p[0] = Assign(p.lineno(1), Variable(p.lineno(1), p[1]), p[3])


def p_instruction_function(p):
    """instruction : FUNCTION number_type ID LPAREN params RPAREN LCURLY lines return RCURLY"""
    p[0] = Function(p.lineno(1), p[3], p[2], p[5], p[8], p[9])


def p_return(p):
    """return : RETURN expression SEMICOLON"""
    p[0] = Return(p.lineno(1), p[2])


def p_empty_list(p):
    """params :
    arguments :"""
    p[0] = []


def p_params(p):
    """params : param_list"""
    p[0] = p[1]


def p_param_list(p):
    """param_list : param
    | param_list COMMA param"""
    p[0] = [p[1]] if len(p) == 2 else p[1] + [p[3]]


def p_param(p):
    """param : number_type ID"""
    p[0] = Variable(p.lineno(2), p[2], p[1])


def p_arguments(p):
    """arguments : argument_list"""
    p[0] = p[1]


def p_argument_list(p):
    """argument_list : expression
    | argument_list COMMA expression"""
    p[0] = [p[1]] if len(p) == 2 else p[1] + [p[3]]


def p_expression_function_call(p):
    "expression : ID LPAREN arguments RPAREN"
    p[0] = Call(p.lineno(1), p[1], p[3])


def p_expression_binop(p):
    """expression : expression PLUS expression
    | expression MINUS expression
    | expression TIMES expression
    | expression DIVIDE expression
    | expression AND expression
    | expression OR expression
    | expression XOR expression
    | expression COMPARISON expression"""

    p[0] = BinOp(p.lineno(2), p[1], p[2], p[3])


def p_expression_negation(p):
    "expression : NEG expression"
    p[0] = UnOp(p.lineno(1), p[2], p[1])


def p_expression_sign(p):
    """expression : PLUS expression %prec SIGN
    | MINUS expression %prec SIGN"""
    if p[1] == "-" and isinstance(p[2], (IntValue, FloatValue)):
        # A plain negative number. Also makes the smallest int, -2147483648, valid.
        p[0] = type(p[2])(p.lineno(1), -p[2].value)
    else:
        p[0] = UnOp(p.lineno(1), p[2], p[1])


def p_expression_groupop(p):
    "expression : LPAREN expression RPAREN"
    p[0] = p[2]


def p_expression_variable(p):
    "expression : ID"
    p[0] = Variable(p.lineno(1), p[1])


def p_expression_int_value(p):
    "expression : INT_VALUE"
    p[0] = IntValue(p.lineno(1), p[1])


def p_expression_float_value(p):
    "expression : FLOAT_VALUE"
    p[0] = FloatValue(p.lineno(1), p[1])


def p_expression_bool_value(p):
    "expression : BOOL_VALUE"
    p[0] = BoolValue(p.lineno(1), p[1])


def p_expression_string_value(p):
    "expression : STRING_VALUE"
    p[0] = StringValue(p.lineno(1), p[1])


def p_expression_length(p):
    "expression : LENGTH LPAREN expression RPAREN"
    p[0] = Length(p.lineno(1), p[3])


def p_number_type(p):
    """number_type : INT
    | FLOAT"""
    p[0] = Types(p[1])
    p.set_lineno(0, p.lineno(1))


def p_type(p):
    """type : number_type
    | BOOL
    | STRING"""
    p[0] = Types(p[1])
    p.set_lineno(0, p.lineno(1))


def p_init(p):
    "init : type ids"
    p[0] = Init(p.lineno(1), p[1], p[2])


def p_ids(p):
    """ids : ID
    | ids COMMA ID"""
    if len(p) == 2:
        p[0] = [Variable(p.lineno(1), p[1])]
    else:
        p[0] = p[1] + [Variable(p.lineno(3), p[3])]


def p_write(p):
    "write : WRITE LPAREN expression RPAREN"
    p[0] = Write(p.lineno(1), p[3])


def p_read(p):
    "read : READ LPAREN ID RPAREN"
    p[0] = Read(p.lineno(1), Variable(p.lineno(3), p[3]))


def p_error(p):
    if p is None:
        raise CompileError(None, "Unexpected end of program")  # parse() adds the line
    if p.type == "STRING_VALUE":
        text = f'"{p.value}"'
    elif p.type == "BOOL_VALUE":
        text = "true" if p.value else "false"
    else:
        text = p.value
    raise CompileError(p.lineno, f"Syntax error at '{text}'")


# Build the lexer
lexer = lex.lex()

parser = yacc.yacc()


def parse(source):
    """Return the root node (None after a syntax error) and a list of errors."""
    source_lexer = lexer.clone()
    source_lexer.lineno = 1
    source_lexer.errors = []
    root = None
    try:
        root = parser.parse(source, lexer=source_lexer)
    except CompileError as error:
        if error.line is None:
            error.line = source.rstrip().count("\n") + 1
        source_lexer.errors.append(error)
    return root, source_lexer.errors
