import json
import unittest
from pathlib import Path
from impactgraph.engine import analyze, parse_diff, validate_manifest
from impactgraph.ai import explain
from unittest.mock import patch

DEMO=json.loads((Path(__file__).parents[1]/"examples/demo.json").read_text())

class EngineTests(unittest.TestCase):
    def test_demo_transitive_impact(self):
        result=analyze(DEMO["manifest"],DEMO["diff"])
        self.assertEqual(result["summary"]["changed_files"],2)
        self.assertEqual(result["summary"]["direct"],2)
        self.assertEqual(result["summary"]["affected"],8)
        by={n["id"]:n for n in result["nodes"]}
        self.assertEqual(by["payments"]["depth"],0)
        self.assertEqual(by["web"]["depth"],3)
        self.assertEqual(by["inventory"]["score"],0)
        self.assertEqual(by["web"]["chain"][:3],["web","gateway","orders"])
        self.assertIn("schema",by["db"]["signals"])
    def test_cycles_terminate(self):
        manifest={"nodes":[{"id":"a","paths":["a.py"]},{"id":"b"}],"edges":[{"source":"a","target":"b"},{"source":"b","target":"a"}]}
        r=analyze(manifest,"--- a/a.py\n+++ b/a.py\n+def f():")
        self.assertEqual(r["summary"]["affected"],2)
    def test_deleted_file(self):
        c=parse_diff("--- a/deleted.py\n+++ /dev/null\n-old")
        self.assertEqual(c["deleted.py"]["removed"],1)
    def test_unmapped(self):
        r=analyze(DEMO["manifest"],"--- a/unknown.py\n+++ b/unknown.py\n+new")
        self.assertEqual(r["unmatched"],["unknown.py"])
        self.assertEqual(r["summary"]["affected"],0)
    def test_validation(self):
        with self.assertRaises(ValueError):
            validate_manifest({"nodes":[{"id":"a"},{"id":"a"}],"edges":[]})
        with self.assertRaises(ValueError):
            validate_manifest({"nodes":[{"id":"a"}],"edges":[{"source":"a","target":"missing"}]})
        with self.assertRaises(ValueError):
            validate_manifest({"nodes":[{"id":"a","paths":"not a list"}],"edges":[]})
    def test_local_explanation(self):
        r=analyze(DEMO["manifest"],DEMO["diff"])
        with patch.dict("os.environ",{},clear=True):
            self.assertEqual(explain(r)["mode"],"local")
            self.assertIn("No OPENAI",explain(r,True)["warning"])
    def test_no_changes(self):
        self.assertEqual(analyze(DEMO["manifest"],"")["summary"]["max_score"],0)
if __name__=="__main__":
    unittest.main()
