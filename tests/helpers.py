"""Compile and run MAJAN programs end to end, each in its own directory."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMPILE_TIMEOUT = 60
RUN_TIMEOUT = 5
TARGETS = ("llvm", "wat")


class MajanTestCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)

    def compile_majan(self, source, target="llvm"):
        """Run the CLI on `source`; its output lands in this test's directory."""
        (self.dir / "program.mj").write_text(source, encoding="utf-8")
        return self.run_command(
            [sys.executable, str(ROOT / "compile.py"), "program.mj", "--target", target],
            COMPILE_TIMEOUT,
        )

    def run_command(self, command, timeout, stdin=""):
        return subprocess.run(
            command, cwd=self.dir, input=stdin,
            capture_output=True, encoding="utf-8", timeout=timeout,
        )

    def run_majan(self, source, stdin="", target="llvm"):
        """Compile and run with one backend, and return the finished process."""
        compiled = self.compile_majan(source, target)
        self.assertEqual(
            compiled.returncode, 0,
            f"MAJAN compiler failed:\n{compiled.stdout[-1500:]}{compiled.stderr[-1500:]}",
        )
        if target == "wat":
            command = ["node", str(ROOT / "wasm" / "run.js"), "output.wat"]
        else:
            linked = self.run_command(
                ["clang", "-Wno-override-module", "output.ll", "-o", "program"],
                COMPILE_TIMEOUT,
            )
            self.assertEqual(linked.returncode, 0, f"invalid LLVM IR:\n{linked.stderr}")
            command = [str(self.dir / "program")]
        return self.run_command(command, RUN_TIMEOUT, stdin)

    def assert_output(self, source, expected, stdin="", returncode=0, error=""):
        """Both backends must behave exactly as expected."""
        for target in TARGETS:
            with self.subTest(target=target):
                result = self.run_majan(source, stdin, target)
                self.assertEqual(result.returncode, returncode, result.stderr)
                self.assertEqual(result.stdout, expected)
                self.assertEqual(result.stderr, error)

    def assert_rejected(self, source, line=None):
        """The compiler must fail cleanly, name the line and write no IR."""
        result = self.compile_majan(source)
        output = result.stdout + result.stderr
        self.assertNotIn("Traceback", output)
        self.assertNotEqual(result.returncode, 0, "invalid program was accepted")
        self.assertFalse((self.dir / "output.ll").exists(), "output.ll was written")
        if line is not None:
            self.assertRegex(output, rf"line:? {line}\b")
