"""Valid programs: MAJAN source + stdin -> expected stdout."""
import unittest

from tests.helpers import MajanTestCase


class Expressions(MajanTestCase):
    def check_expressions(self, cases, setup=""):
        source = setup + "\n".join(f"write({expression});" for expression, _ in cases)
        self.assert_output(source, "".join(f"{value}\n" for _, value in cases))

    def test_integer_arithmetic(self):
        self.check_expressions([
            ("2 + 5 * 3 + 3", "20"), ("(2 + 5) * 3", "21"), ("10 - 4 - 3", "3"),
            ("7 / 2", "3"),
        ])

    def test_signed_division(self):
        self.check_expressions([("-7 / 2", "-3"), ("7 / -2", "-3"), ("-7 / -2", "3")])

    def test_integer_limits_wrap_around(self):
        self.check_expressions([
            ("-2147483648", "-2147483648"), ("a", "2147483647"),
            ("a + 1", "-2147483648"), ("(-a - 1) / -1", "-2147483648"),
        ], "int a; a = 2147483647;")

    def test_signs_without_spaces(self):
        self.check_expressions([
            ("a-1", "5"), ("a+1", "7"), ("2+3", "5"), ("2-3", "-1"),
            ("-a", "-6"), ("+a", "6"), ("a - -1", "7"), ("-a * 2", "-12"),
            ("-(a + 1)", "-7"), ("-1.5", "-1.500000"),
        ], "int a; a = 6;")

    def test_float_and_mixed_arithmetic(self):
        self.check_expressions([
            ("6 + 0.6", "6.600000"), ("0.5 + 1", "1.500000"), ("a * f", "5.000000"),
            ("f / a", "1.250000"), ("f - f", "0.000000"),
        ], "int a; float f; a = 2; f = 2.5;")

    def test_large_float_literal(self):
        self.check_expressions([("100000000000000000000.0", "100000000000000000000.000000")])

    def test_float_output_matches_c(self):
        self.check_expressions([
            ("0.0078125", "0.007812"), ("0.0234375", "0.023438"),  # exact ties
            ("-0.0078125", "-0.007812"), ("0.1", "0.100000"),
            ("0.9999999", "1.000000"), ("0.0000001", "0.000000"), ("-0.0", "-0.000000"),
            ("1000000000000000000000.0", "1000000000000000000000.000000"),
            ("123456789.123456789", "123456789.123457"),
            ("1.0 / 0", "inf"), ("-1.0 / 0", "-inf"), ("0.0 / 0", "nan"),
            ("0.0 / 0 == 0.0 / 0", "False"), ("0.0 / 0 < 1.0", "False"),
        ])

    def test_two_variables(self):
        self.check_expressions([
            ("a + b", "7"), ("a - b", "-1"), ("a * b", "12"), ("b / a", "1"),
            ("a < b", "True"), ("a > b", "False"), ("a <= b", "True"),
            ("a >= b", "False"), ("a == b", "False"),
        ], "int a, b; a = 3; b = 4;")

    def test_variable_and_constant(self):
        self.check_expressions([
            ("a + 4", "7"), ("4 - a", "1"), ("a < 3", "False"), ("3 <= a", "True"),
        ], "int a; a = 3;")

    def test_float_and_bool_comparison(self):
        self.check_expressions([
            ("f < g", "True"), ("f == 1.5", "True"), ("f >= g", "False"),
            ("p == q", "False"), ("p == true", "True"), ("q < p", "True"),
        ], "float f, g; bool p, q; f = 1.5; g = 2.5; p = true; q = false;")

    def test_boolean_truth_tables(self):
        cases = []
        for left in (False, True):
            for right in (False, True):
                for op, value in (
                    ("and", left and right), ("or", left or right), ("xor", left != right),
                ):
                    names = "t" if left else "f", "t" if right else "f"
                    words = str(left).lower(), str(right).lower()
                    cases.append((f"{names[0]} {op} {names[1]}", value))
                    cases.append((f"{names[0]} {op} {words[1]}", value))
                    cases.append((f"{words[0]} {op} {words[1]}", value))
        self.check_expressions(cases, "bool t, f; t = true; f = false;")

    def test_boolean_precedence(self):
        self.check_expressions([
            ("a > 1 and a < 10", "True"),
            ("(a>= 0 and a<10) or b >3", "True"),
            ("true or true and false", "True"),
            ("a + 1 < b * 2", "True"),
            ("!p == q", "False"),
            ("!(p == q)", "False"),
            ("!p and q", "False"),
            ("!!p", "False"),
        ], "int a, b; bool p, q; a = 5; b = 4; p = false; q = false;")

    def test_nested_boolean_operators(self):
        self.check_expressions([
            ("(p and q) or (q and p) or p", "True"),
            ("p and (q or (p and p))", "True"),
        ], "bool p, q; p = true; q = false;")

    def test_short_circuit(self):
        self.assert_output(
            """function int noisy(int a) { write(a); return a; }
            write(false and noisy(1) == 1);
            write(true or noisy(2) == 2);
            write(true and noisy(3) == 3);
            write(false or noisy(4) == 4);""",
            "False\nTrue\n3\nTrue\n4\nTrue\n",
        )


class ControlFlow(MajanTestCase):
    def test_if_else(self):
        self.assert_output(
            """int a; a = 5;
            if (a > 3) { write(1); } else { write(2); }
            if (a > 9) { write(3); } else { write(4); }
            if (a > 9) { write(5); }
            if (true) { write(6); }""",
            "1\n4\n6\n",
        )

    def test_nested_while(self):
        self.assert_output(
            """int i, j; i = 0;
            while (i < 2) {
                j = 0;
                while (j < 2) { write(i * 10 + j); j = j + 1; }
                i = i + 1;
            }""",
            "0\n1\n10\n11\n",
        )

    def test_boolean_operator_in_conditions(self):
        self.assert_output(
            """int i; i = 0;
            while (i < 10 and !(i == 3)) { i = i + 1; }
            if (i == 3 or i == 4) { write(i); }""",
            "3\n",
        )

    def test_comments_and_whitespace(self):
        self.assert_output("# first\n\tint a; # second\n\n  a = 1;\nwrite(a); # end", "1\n")

    def test_empty_blocks(self):
        self.assert_output("if (true) {} else {} while (false) {} write(1);", "1\n")

    def test_windows_line_endings(self):
        self.assert_output("int a;\r\na = 1;\r\nwrite(a);\r\n", "1\n")

    def test_empty_programs(self):
        self.assert_output("", "")
        self.assert_output("# only a comment\n", "")


class InputOutput(MajanTestCase):
    def test_write_always_adds_a_newline(self):
        self.assert_output(
            'write(1); write(1.5); write(true); write("hi");', "1\n1.500000\nTrue\nhi\n"
        )

    def test_read_numbers(self):
        self.assert_output(
            "int a; float f; read(a); read(f); write(a + 1); write(f);",
            "-4\n2.500000\n", stdin="-5\n2.5\n",
        )

    def test_read_splits_input_like_scanf(self):
        self.assert_output(
            """int a; float f; string s;
            read(a); read(s); write(a); write(s);
            read(f); read(s); write(f); write(s);
            read(a); read(f); write(a); write(f);""",
            "12\nabc\n-0.250000\nx\n7\n0.500000\n",
            stdin=" \t12abc\n-2.5e-1x +7.5\n",
        )

    def test_failed_read_keeps_the_old_number(self):
        self.assert_output(
            """int a; float f; string s; a = 1; f = 1.5;
            read(a); read(f); write(a); write(f); read(s); write(s);
            read(a); read(f); read(s); write(a); write(f); write(s);""",
            "1\n1.500000\nword\n1\n1.500000\n\n", stdin="word",
        )

    def test_read_out_of_range_integers(self):
        self.assert_output(
            "int a; read(a); write(a); read(a); write(a);",
            "-1294967296\n-1\n", stdin="3000000000 99999999999999999999\n",
        )

    def test_read_splits_long_and_non_ascii_words(self):
        self.assert_output(
            "string s, t; read(s); read(t); write(length(s)); write(s + t); write(length(t));",
            f"255\n{'ż' * 130}\n5\n", stdin="ż" * 130,
        )

    def test_read_strings(self):
        self.assert_output(
            "string s, t; read(s); read(t); write(s + t); write(length(s));",
            "foobar\n3\n", stdin="foo\nbar\n",
        )

    def test_read_string_limit_is_255(self):
        self.assert_output(
            "string s; read(s); write(length(s)); write(s);",
            f"255\n{'x' * 255}\n", stdin="x" * 255 + "\n",
        )

    def test_read_into_local(self):
        self.assert_output(
            """function int f() {
                int a; string s;
                read(a); read(s); write(s);
                return a;
            }
            write(f());""",
            "word\n8\n", stdin="8 word\n",
        )


class Strings(MajanTestCase):
    def test_variable_concatenation_and_length(self):
        self.assert_output(
            """string a, b, c;
            a = "Hello, "; b = "world"; c = a + b + "!";
            write(c); write(length(c)); write(a);""",
            "Hello, world!\n13\nHello, \n",
        )

    def test_special_characters(self):
        self.assert_output(
            'write(""); write("100% \\d # no comment"); write("zażółć");',
            "\n100% \\d # no comment\nzażółć\n",
        )

    def test_copy_is_independent(self):
        self.assert_output(
            'string a, b; a = "x"; b = a; a = a + "y"; write(a); write(b);', "xy\nx\n"
        )

    def test_growth_in_loop(self):
        self.assert_output(
            """string s; int i; s = "a"; i = 0;
            while (i < 12) { s = s + s; i = i + 1; }
            write(length(s));""",
            "4096\n",
        )

    def test_long_strings_built_slowly(self):
        self.assert_output(
            """string s; int i; i = 0;
            while (i < 3000) { s = s + "ab"; i = i + 1; }
            write(length(s));""",
            "6000\n",
        )

    def test_string_built_in_function_outlives_it(self):
        self.assert_output(
            """string g;
            function int build(int n) {
                string local;
                local = "abc";
                g = local + "def";
                return 0;
            }
            function int clobber(int n) {
                string other;
                other = "zzzzzz" + "zzzzzz";
                return 0;
            }
            build(1); clobber(1); write(g);""",
            "abcdef\n",
        )

    def test_unassigned_string_is_empty(self):
        self.assert_output("string s; write(s); write(length(s));", "\n0\n")


class Functions(MajanTestCase):
    def test_unassigned_variables_are_zero(self):
        self.assert_output(
            """int g;
            function int f() {
                int i; float x; bool b; string s;
                write(i); write(x); write(b); write(s);
                return 0;
            }
            f(); write(g);""",
            "0\n0.000000\nFalse\n\n0\n",
        )

    def test_recursion(self):
        self.assert_output(
            """function int factorial(int n) {
                int result; result = 1;
                if (n > 1) { result = n * factorial(n - 1); }
                return result;
            }
            write(factorial(5));""",
            "120\n",
        )

    def test_literal_and_expression_arguments(self):
        self.assert_output(
            """int r;
            function int sum(int a, int b) { return a + b; }
            r = sum(3, 2); write(r);
            write(sum(r * 2, sum(1, 1)) - 1);""",
            "5\n11\n",
        )

    def test_argument_order(self):
        self.assert_output(
            """int p, q; p = 10; q = 3;
            function int f(int a, int b) { return a - b; }
            write(f(p, q));""",
            "7\n",
        )

    def test_float_function(self):
        self.assert_output(
            """function float half(float a) { return a / 2; }
            function float one() { return 1; }
            write(half(5.0)); write(half(3)); write(one());""",
            "2.500000\n1.500000\n1.000000\n",
        )

    def test_local_shadows_global(self):
        self.assert_output(
            """int x;
            function int f() { int x; x = 9; write(x); return 0; }
            x = 1; f(); write(x);""",
            "9\n1\n",
        )

    def test_same_local_name_in_two_functions(self):
        self.assert_output(
            """function int f() { int c; c = 1; return c; }
            function float g() { float c; c = 2.5; return c; }
            write(f()); write(g());""",
            "1\n2.500000\n",
        )

    def test_function_changes_global(self):
        self.assert_output(
            """int g;
            function int bump(int by) { g = g + by; return g; }
            bump(2); bump(3); write(g);""",
            "5\n",
        )

    def test_control_flow_in_function(self):
        self.assert_output(
            """function int count(int limit) {
                int c; c = 0;
                while (c < limit) { if (c == 2) { write(c); } c = c + 1; }
                return c;
            }
            write(count(4));""",
            "2\n4\n",
        )

    def test_names_do_not_clash_with_generated_code(self):
        self.assert_output(
            """int int1, g1, t1;
            function int strlen(int l1) { if (l1 > 0) { write(l1); } return l1; }
            function int main(int t1) { return t1 + 1; }
            t1 = 4; strlen(t1); write(main(1));""",
            "4\n2\n",
        )


class RuntimeErrors(MajanTestCase):
    def test_integer_division_by_zero(self):
        for division in ("a / b", "1 / 0"):
            with self.subTest(division):
                self.assert_output(
                    f"int a, b; a = 1; b = 0; write(7); write({division}); write(8);",
                    "7\n", returncode=1, error="Runtime error: division by zero\n",
                )


class ManualExamples(MajanTestCase):
    """Examples from instruction.tex, with `write` added where they are silent."""

    def test_program_structure(self):
        self.assert_output(
            """int a, b;

            function int sum(int a, int b)
            {
                int c;
                c = a + b;
                write(c);
                return 0;
            }

            a = 3;
            b = 2;
            sum(a, b);""",
            "5\n",
        )

    def test_variable_declarations(self):
        self.assert_output("int a;\nfloat b, c, d;\nstring s;\nbool tr;", "")

    def test_nested_functions(self):
        self.assert_output(
            """function float sum(int a, float b)
            {
                float c;
                c = a + b;
                return c;
            }

            function int myWrite(int a, float b)
            {
                float c;
                c = sum(a, b);
                write(c);
                return 0;
            }
            myWrite(1, 2.5);""",
            "3.500000\n",
        )

    def test_expressions(self):
        self.assert_output(
            """int n, x, y, a, b;
            n = 1;
            x+y;
            (a>= 0 and a<10) or b >3;
            677.4343;
            6 + 0.6;
            write(n);""",
            "1\n",
        )

    def test_if_with_else(self):
        self.assert_output(
            "int a;\nif(2 > 4){\na = 6;\n} else{\na = 8;\n}\nwrite(a);", "8\n"
        )

    def test_if_without_else(self):
        self.assert_output(
            "int a, b;\na=6;\nif(a > 0){\nb= a +1;\n}\nwrite(b);", "7\n"
        )

    def test_loop(self):
        self.assert_output("int a;\na=6;\nwhile(a <10){\na= a +1;\n}\nwrite(a);", "10\n")

    def test_read(self):
        self.assert_output("int a;\nread(a);\nwrite(a);", "42\n", stdin="42\n")

    def test_write(self):
        self.assert_output("write(2 + 5 * 3 + 3);", "20\n")


if __name__ == "__main__":
    unittest.main()
