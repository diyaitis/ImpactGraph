import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from impactgraph.scan import scan

class ScanTests(unittest.TestCase):
    def test_internal_dependencies(self):
        with TemporaryDirectory() as folder:
            root=Path(folder)
            (root/"provider.py").write_text("def f(): pass\n")
            (root/"consumer.py").write_text("from provider import f\nimport os\n")
            m=scan(root)
            self.assertEqual(m["edges"],[{"source":"consumer.py","target":"provider.py"}])
    def test_relative_import(self):
        with TemporaryDirectory() as folder:
            root=Path(folder);p=root/"pkg";p.mkdir()
            (p/"__init__.py").write_text("")
            (p/"core.py").write_text("x=1")
            (p/"use.py").write_text("from . import core")
            m=scan(root)
            self.assertIn({"source":"pkg/use.py","target":"pkg/core.py"},m["edges"])
