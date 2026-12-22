import unittest

import helpers

ro = helpers.load("library/remap_owner.py", "remap_owner_mod")

OLLAMA = [{"from": 1000, "to": 2001, "count": 1}, {"from": 524288, "to": 200000, "count": 65536}]


class RemapTests(unittest.TestCase):
    def setUp(self):
        self.maps = ro.normalize(OLLAMA)

    def test_your_uid_becomes_the_app_uid(self):
        self.assertEqual(ro.remap_id(1000, self.maps), 2001)

    def test_container_user_911_keeps_its_offset(self):
        # 525198 is uid 911 in the old range; in svc-vpn-downloader's range (265536) it is 266446
        vpn = ro.normalize([{"from": 1000, "to": 2002, "count": 1}, {"from": 524288, "to": 265536, "count": 65536}])
        self.assertEqual(ro.remap_id(525198, vpn), 266446)

    def test_ids_outside_the_ranges_are_left_alone(self):
        for i in (0, 999, 1001, 524287, 589824):
            self.assertEqual(ro.remap_id(i, self.maps), i)

    def test_a_second_run_changes_nothing(self):
        first = ro.plan([("a", 1000, 1000), ("b", 525198, 525198), ("c", 0, 0)], self.maps)
        moved = [(p, nu, ng) for p, _, _, nu, ng in first]
        self.assertEqual(len(first), 2)
        self.assertEqual(ro.plan(moved, self.maps), [])

    def test_overlapping_ranges_are_rejected(self):
        with self.assertRaises(ValueError):
            ro.normalize([{"from": 1000, "to": 1000, "count": 1}])
        with self.assertRaises(ValueError):
            ro.normalize([{"from": 100, "to": 500, "count": 100}, {"from": 550, "to": 900, "count": 10}])

    def test_strings_from_templating_are_accepted(self):
        self.assertEqual(ro.normalize([{"from": "1000", "to": "2001", "count": "1"}])[0]["to"], 2001)

    def test_summary(self):
        changes = ro.plan([("a", 1000, 1000), ("b", 1000, 1000)], self.maps)
        self.assertEqual(ro.summarize(changes), {"1000:1000 -> 2001:2001": 2})


if __name__ == "__main__":
    unittest.main()
