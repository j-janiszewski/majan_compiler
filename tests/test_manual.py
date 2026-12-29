"""Every example in manual.md must work as the manual says.

A `majan` block may be followed by an `input` and an `output` block. Without an
`output` block, the program must print nothing.
"""
import re
import unittest

from tests.helpers import ROOT, MajanTestCase

EXAMPLE = re.compile(
    r"^```majan\n(?P<source>.*?)^```\n"
    r"(?:\n```input\n(?P<input>.*?)^```\n)?"
    r"(?:\n```output\n(?P<output>.*?)^```\n)?",
    re.DOTALL | re.MULTILINE,
)
MANUAL = (ROOT / "manual.md").read_text(encoding="utf-8")


class ManualExamples(MajanTestCase):
    def test_all_examples_are_found(self):
        self.assertGreater(MANUAL.count("```majan"), 0)
        for language, group in (("majan", "source"), ("input", "input"), ("output", "output")):
            found = [m for m in EXAMPLE.finditer(MANUAL) if m[group] is not None]
            self.assertEqual(len(found), MANUAL.count(f"```{language}\n"), language)


def _add_test(line, source, stdin, expected):
    def test(self):
        self.assert_output(source, expected, stdin)

    setattr(ManualExamples, f"test_example_on_line_{line}", test)


for _match in EXAMPLE.finditer(MANUAL):
    _line = MANUAL.count("\n", 0, _match.start()) + 1
    _add_test(_line, _match["source"], _match["input"] or "", _match["output"] or "")


if __name__ == "__main__":
    unittest.main()
