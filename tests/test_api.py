"""compile_source(): the importable entry point used by the CLI and playground."""
import unittest


class CompileSource(unittest.TestCase):
    def setUp(self):
        from compiler import compile_source

        self.compile_source = compile_source

    def test_valid_program(self):
        result = self.compile_source("int a; a = 1; write(a);")
        self.assertEqual(result.errors, [])
        self.assertIn("define", result.llvm_ir)
        self.assertIn("(module", result.wat)
        self.assertTrue(result.ast)

    def test_errors_have_line_numbers(self):
        for source, line in (("int a;\na = ;", 2), ("int a;\n\nb = 1;", 3)):
            with self.subTest(source):
                result = self.compile_source(source)
                self.assertEqual(result.errors[0].line, line)
                self.assertTrue(result.errors[0].message)
                self.assertFalse(result.llvm_ir)
                self.assertFalse(result.wat)

    def test_compilations_are_independent(self):
        first = """int a; string s;
        function int f(int x) { if (x > 0) { write(x); } return x; }
        a = 1; s = "x"; f(a);"""
        second = "float a; a = 2.5; write(a);"
        expected = self.compile_source(second)
        original = self.compile_source(first)
        self.compile_source("int a;\na = ;")
        self.compile_source("b = 1;")
        self.assertEqual(self.compile_source(second), expected)
        self.assertEqual(self.compile_source(first), original)
        self.assertTrue(self.compile_source("f(1);").errors)


if __name__ == "__main__":
    unittest.main()
