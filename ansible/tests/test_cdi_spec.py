import os
import tempfile
import unittest

import helpers

cdi = helpers.load("library/cdi_spec.py", "cdi_spec_mod")


class CdiTests(unittest.TestCase):
    def test_missing_file_reads_as_empty(self):
        self.assertEqual(cdi.read_text("/nonexistent/nvidia.yaml"), "")

    def test_reads_existing_file(self):
        with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as handle:
            handle.write("cdiVersion: 0.5.0\n")
        self.addCleanup(os.remove, handle.name)
        self.assertEqual(cdi.read_text(handle.name), "cdiVersion: 0.5.0\n")

    def test_differs(self):
        self.assertTrue(cdi.differs("", "spec"))
        self.assertFalse(cdi.differs("spec", "spec"))


if __name__ == "__main__":
    unittest.main()
