"""Compile and run MAJAN programs end to end, each in its own directory."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMPILE_TIMEOUT = 60
RUN_TIMEOUT = 5


class MajanTestCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)

    def compile_majan(self, source):
        """Run the CLI on `source`; output.ll lands in this test's directory."""
        (self.dir / "program.mj").write_text(source)
        return subprocess.run(
            [sys.executable, str(ROOT / "compile.py"), "program.mj"],
            cwd=self.dir, capture_output=True, text=True, timeout=COMPILE_TIMEOUT,
        )

    def run_majan(self, source, stdin=""):
        """Compile with MAJAN and clang, run, and return the finished process."""
        compiled = self.compile_majan(source)
        self.assertEqual(
            compiled.returncode, 0,
            f"MAJAN compiler failed:\n{compiled.stdout[-1500:]}{compiled.stderr[-1500:]}",
        )
        linked = subprocess.run(
            ["clang", "-Wno-override-module", "output.ll", "-o", "program"],
            cwd=self.dir, capture_output=True, text=True, timeout=COMPILE_TIMEOUT,
        )
        self.assertEqual(linked.returncode, 0, f"invalid LLVM IR:\n{linked.stderr}")
        return subprocess.run(
            [str(self.dir / "program")],
            input=stdin, capture_output=True, text=True, timeout=RUN_TIMEOUT,
        )

    def assert_output(self, source, expected, stdin=""):
        result = self.run_majan(source, stdin)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, expected)

    def assert_rejected(self, source, line=None):
        """The compiler must fail cleanly, name the line and write no IR."""
        result = self.compile_majan(source)
        output = result.stdout + result.stderr
        self.assertNotIn("Traceback", output)
        self.assertNotEqual(result.returncode, 0, "invalid program was accepted")
        self.assertFalse((self.dir / "output.ll").exists(), "output.ll was written")
        if line is not None:
            self.assertRegex(output, rf"line:? {line}\b")
