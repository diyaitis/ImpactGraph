import json
import unittest
import subprocess
import sys
from tempfile import TemporaryDirectory
from pathlib import Path
from impactgraph.pr_report import markdown, safe, MARKER
from impactgraph.engine import analyze
from impactgraph.ai import explain

ROOT=Path(__file__).parents[1]
class PRTests(unittest.TestCase):
    def test_report(self):
        data=json.loads((ROOT/"examples/demo.json").read_text())
        r=analyze(data["manifest"],data["diff"])
        r["explanation"]=explain(r)
        md=markdown(r)
        self.assertTrue(md.startswith(MARKER))
        self.assertIn("Payment service",md)
        self.assertIn("- [ ]",md)
        self.assertIn("| 2 | 2 | 8 |",md)
    def test_escapes_untrusted_markup(self):
        value=safe("<script>@everyone|[link](evil)\n# hi")
        for char in ("<","@", "|","[","]","(",")","\n","# hi"):
            self.assertNotIn(char,value)
    def test_cli_roundtrip(self):
        diff="diff --git a/impactgraph/engine.py b/impactgraph/engine.py\n--- a/impactgraph/engine.py\n+++ b/impactgraph/engine.py\n@@ -1 +1 @@\n-old\n+new\n"
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            (p/"change.diff").write_text(diff)
            subprocess.run([sys.executable,"-m","impactgraph.pr_report","--diff",str(p/"change.diff"),"--manifest",str(ROOT/".impactgraph.json"),"--markdown",str(p/"review.md"),"--json",str(p/"report.json")],cwd=ROOT,check=True,capture_output=True)
            r=json.loads((p/"report.json").read_text())
            self.assertGreater(r["summary"]["affected"],1)
            self.assertIn("Impact engine",(p/"review.md").read_text())
