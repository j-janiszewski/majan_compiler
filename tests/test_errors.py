"""Invalid programs must be rejected with a line number and no output.ll."""
import unittest

from tests.helpers import MajanTestCase

FUNCTION = "function int f(int a) { return a; }\n"

# name: (source, line of the error)
INVALID = {
    "syntax error": ("int a;\na = ;", 2),
    "missing semicolon": ("int a;\na = 6\nwrite(a);", 3),
    "unexpected end of input": ("int a;\na = 1", 2),
    "unclosed block": ("int a;\nif (true) {\na = 1;", 3),
    "illegal character": ("int a;\na = 1;\n@ write(a);", 3),
    "leading zero": ("int a;\na = 007;", 2),
    "undeclared in assignment": ("int a;\nb = 1;", 2),
    "undeclared in expression": ("int a;\na = b + 1;", 2),
    "undeclared in if": ("int a;\nif (true) {\nb = 1;\n}", 3),
    "undeclared in while": ("int a;\nwhile (false) {\nb = 1;\n}", 3),
    "undeclared in read": ("int a;\nread(b);", 2),
    "duplicate variable": ("int a;\nfloat a;", 2),
    "float assigned to int": ("int a;\na = 1.5;", 2),
    "string assigned to int": ('int a;\na = "x";', 2),
    "arithmetic on bool": ("int a;\na = true + 1;", 2),
    "string minus string": ('string s;\ns = "a" - "b";', 2),
    "minus applied to bool": ("bool b;\nb = -true;", 2),
    "comparison of mixed types": ("bool b;\nb = 1 < 1.5;", 2),
    "comparison of strings": ('bool b;\nb = "a" == "b";', 2),
    "boolean operator on int": ("bool b;\nb = 1 and true;", 2),
    "negation of int": ("bool b;\nb = !1;", 2),
    "int condition in if": ("int a;\nif (a) {\na = 1;\n}", 2),
    "int condition in while": ("int a;\nwhile (a) {\na = 1;\n}", 2),
    "length of int": ("int a;\nwrite(length(a));", 2),
    "read into bool": ("bool b;\nread(b);", 2),
    "declaration in if": ("int a;\nif (true) {\nint b;\n}", 3),
    "declaration in while": ("int a;\nwhile (false) {\nint b;\n}", 3),
    "undeclared function": ("int a;\ng(a);", 2),
    "function used before declaration": ("f(1);\n" + FUNCTION, 1),
    "duplicate function": (FUNCTION + FUNCTION, 2),
    "duplicate parameter": ("int g;\nfunction int f(int a, int a) { return a; }", 2),
    "local duplicates parameter": (
        "function int f(int a) {\nint a;\nreturn a;\n}", 2),
    "too few arguments": (FUNCTION + "f();", 2),
    "too many arguments": (FUNCTION + "f(1, 2);", 2),
    "wrong argument type": (FUNCTION + "f(1.5);", 2),
    "wrong return type": ("function int f() {\nreturn 1.5;\n}", 2),
    "undeclared in return": ("function int f() {\nreturn b;\n}", 2),
    "undeclared in function body": (
        "function int f() {\nb = 1;\nreturn 0;\n}", 2),
    "local used outside its function": (
        "function int f() { int c; c = 1; return c; }\nc = 5;", 2),
    "function inside function": (
        "function int f() {\nfunction int g() { return 1; }\nreturn 1;\n}", 2),
    "function inside if": ("if (true) {\n" + FUNCTION + "}", 2),
    "calling a variable": (FUNCTION + "int g;\ng(1);", 3),
    "function used as variable": (FUNCTION + "write(f);", 2),
    "integer too large": ("int a;\na = 2147483648;", 2),
    "unclosed text": ('string s;\ns = "abc;', 2),
    "error after multiline text": ('string s;\ns = "a\nb";\nx = 1;', 4),
    "error after a valid function": (FUNCTION + "int a;\na = 1.5;", 3),
}


class InvalidPrograms(MajanTestCase):
    def test_no_wat_is_written(self):
        result = self.compile_majan("int a;\na = true;", target="wat")
        self.assertEqual(result.returncode, 1)
        self.assertFalse((self.dir / "output.wat").exists())

    def test_all_semantic_errors_are_reported(self):
        result = self.compile_majan("int a;\nb = 1;\na = 1;\na = true;")
        self.assertRegex(result.stderr, r"(?s)line 2\b.*line 4\b")


def _add_test(name, source, line):
    def test(self):
        self.assert_rejected(source, line)

    setattr(InvalidPrograms, "test_" + name.replace(" ", "_"), test)


for _name, (_source, _line) in INVALID.items():
    _add_test(_name, _source, _line)


if __name__ == "__main__":
    unittest.main()
