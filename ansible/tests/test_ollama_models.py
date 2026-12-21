import unittest

import helpers

om = helpers.load("library/ollama_models.py", "ollama_models_mod")

LIST = """NAME             ID              SIZE      MODIFIED
gemma4:e4b       abc123          9.6 GB    2 days ago
llama3:latest    def456          4.7 GB    3 weeks ago
"""


class ModelTests(unittest.TestCase):
    def test_normalize_adds_latest(self):
        self.assertEqual(om.normalize("llama3"), "llama3:latest")
        self.assertEqual(om.normalize("gemma4:e4b"), "gemma4:e4b")

    def test_normalize_registry_path_without_tag(self):
        self.assertEqual(om.normalize("hf.co/user/model"), "hf.co/user/model:latest")

    def test_parse_list_skips_header(self):
        self.assertEqual(om.parse_list(LIST), ["gemma4:e4b", "llama3:latest"])

    def test_parse_list_empty(self):
        self.assertEqual(om.parse_list("NAME ID SIZE MODIFIED\n"), [])
        self.assertEqual(om.parse_list(""), [])

    def test_decide_pulls_missing_and_removes_extra(self):
        pull, remove = om.decide(["gemma4:e4b", "llama3:latest"], ["gemma4:e4b", "qwen3.5:9b"])
        self.assertEqual((pull, remove), (["qwen3.5:9b"], ["llama3:latest"]))

    def test_decide_without_prune_keeps_extra(self):
        self.assertEqual(om.decide(["a:1"], ["b:1"], prune=False), (["b:1"], []))

    def test_decide_is_idempotent(self):
        self.assertEqual(om.decide(["a:latest"], ["a"]), ([], []))

    def test_decide_dedupes_wanted(self):
        self.assertEqual(om.decide([], ["a:1", "a:1"]), (["a:1"], []))


if __name__ == "__main__":
    unittest.main()
