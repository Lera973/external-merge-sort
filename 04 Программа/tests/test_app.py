import unittest
from src.app import run_request, demo_csv


class AppTests(unittest.TestCase):
    def test_demo(self):
        r = run_request({"demo": True, "chunk": 4, "fan": 2})
        self.assertEqual(r["stats"]["rows"], 12)
        self.assertEqual(r["stats"]["merge_passes"], 2)
        self.assertEqual(r["after"][:2], [(-1, "Запись 03"), (-1, "Запись 08")])
        self.assertIn("ключ,значение", r["csv"])

    def test_multimerge_demo(self):
        r = run_request({"demo": True, "mode": "merge_demo"})
        self.assertEqual(r["stats"]["rows"], 7)
        self.assertEqual([v for k, v in r["after"] if k == 2], ["А1", "А2", "Б1"])

    def test_preview_limit(self):
        csv = "ключ,значение\n" + "".join(f"{100-i},v{i}\n" for i in range(80))
        r = run_request({"csv": csv, "chunk": 8, "fan": 8})
        self.assertEqual(len(r["after"]), 25)
        self.assertEqual(r["stats"]["rows"], 80)

    def test_bad_csv(self):
        with self.assertRaises(ValueError):
            run_request({"csv": "wrong\n1\n"})

    def test_bad_payload(self):
        with self.assertRaises(ValueError):
            run_request([])

    def test_large_upload(self):
        with self.assertRaises(ValueError):
            run_request({"csv": "x" * (4 * 1024 * 1024 + 1)})


if __name__ == "__main__":
    unittest.main()
