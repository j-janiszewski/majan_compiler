"""Behaviour specific to the WebAssembly backend."""
import unittest

from tests.helpers import ROOT, RUN_TIMEOUT, MajanTestCase


class WasmRuntimeErrors(MajanTestCase):
    def test_out_of_memory(self):
        compiled = self.compile_majan(
            'string s; s = "0123456789"; write(1); while (true) { s = s + s; }', "wat"
        )
        self.assertEqual(compiled.returncode, 0, compiled.stderr)
        path = self.dir / "output.wat"
        # Lower the limit from 1 GiB to 1 MiB, to keep the test light.
        code = path.read_text(encoding="utf-8")
        self.assertIn(" 16384)", code)
        path.write_text(code.replace(" 16384)", " 16)"), encoding="utf-8")
        result = self.run_command(
            ["node", str(ROOT / "wasm" / "run.js"), "output.wat"], RUN_TIMEOUT
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "1\n")
        self.assertEqual(result.stderr, "Runtime error: out of memory\n")

    def test_endless_recursion(self):
        result = self.run_majan(
            "function int f(int a) { return f(a + 1) + 1; } write(1); f(1);",
            target="wat",
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "1\n")
        self.assertEqual(result.stderr, "Runtime error: stack overflow\n")


if __name__ == "__main__":
    unittest.main()
