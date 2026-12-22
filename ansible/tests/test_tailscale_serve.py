import unittest

import helpers

ts = helpers.load("library/tailscale_serve.py", "tailscale_serve_mod")


class ServeTests(unittest.TestCase):
    def test_reads_the_forward_for_a_port(self):
        cfg = {"TCP": {"11434": {"TCPForward": "127.0.0.1:11434"}, "443": {"HTTPS": True}}}
        self.assertEqual(ts.current_forward(cfg, 11434), "127.0.0.1:11434")
        self.assertIsNone(ts.current_forward(cfg, 443))
        self.assertIsNone(ts.current_forward({}, 11434))
        self.assertIsNone(ts.current_forward(None, 11434))

    def test_decide(self):
        self.assertEqual(ts.decide(None, "127.0.0.1:11434", "present"), "add")
        self.assertIsNone(ts.decide("127.0.0.1:11434", "127.0.0.1:11434", "present"))
        self.assertEqual(ts.decide("127.0.0.1:9999", "127.0.0.1:11434", "present"), "replace")
        self.assertEqual(ts.decide("127.0.0.1:11434", None, "absent"), "remove")
        self.assertIsNone(ts.decide(None, None, "absent"))


if __name__ == "__main__":
    unittest.main()
