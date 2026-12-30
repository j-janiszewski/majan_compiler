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

    def test_marked_helper_code_is_the_same_for_every_program(self):
        import re

        helpers = re.compile(r"; --- Helper code.*?--- End of helper code ---", re.DOTALL)
        small = self.compile_source("")
        large = self.compile_source(
            """float a; string s; function int f(int x) { return x / 2; }
            read(a); s = "x" + "y"; write(s); write(f(5));"""
        )
        for field, parts in (("llvm_ir", 1), ("wat", 2)):
            with self.subTest(field):
                found = helpers.findall(getattr(small, field))
                self.assertEqual(len(found), parts)
                self.assertEqual(found, helpers.findall(getattr(large, field)))
                # Nothing generated for the program itself may be hidden.
                self.assertNotIn("main", "".join(found))
                rest = helpers.sub("", getattr(large, field))
                self.assertIn("fn.f", rest)
                self.assertNotIn("rt.concat(i8* %a", rest)
                self.assertNotIn("func $rt.", rest)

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
