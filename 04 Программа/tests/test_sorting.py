import csv
import tempfile
import random
import unittest
from pathlib import Path
from unittest.mock import patch
from src.sorting import (
    external_sort,
    merge_sorted_files,
    read_input,
    publish,
    memory_sort,
    HEADER,
)


class SortingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "Вход с пробелом.csv"
        self.out = self.root / "Готовый результат.csv"

    def tearDown(self):
        self.temp.cleanup()

    def write(self, rows, path=None):
        path = path or self.source
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(HEADER)
            writer.writerows(rows)
        return path

    def check(self, rows, chunk=3, fan=2):
        self.write(rows)
        s = external_sort(self.source, self.out, chunk, fan, True)
        self.assertEqual(list(read_input(self.out)), sorted(rows, key=lambda r: r[0]))
        self.assertLessEqual(s.max_chunk_rows, chunk)
        self.assertLessEqual(s.max_open_inputs, fan)
        self.assertEqual(s.rows, len(rows))
        self.assertFalse(list(self.root.glob("sort_*")))
        return s

    def test_empty(self):
        self.assertEqual(self.check([]).initial_runs, 0)

    def test_one(self):
        self.check([(9, "одна")])

    def test_sorted(self):
        self.check([(i, str(i)) for i in range(19)])

    def test_reverse(self):
        self.check([(i, str(i)) for i in range(19, -1, -1)])

    def test_stability_across_runs(self):
        self.check([(i % 3, f"Запись {i}") for i in range(41)], 2, 3)

    def test_all_equal(self):
        self.check([(2, str(i)) for i in range(40)], 4, 2)

    def test_negative_and_int64(self):
        self.check([(-(2**63), "a"), (2**63 - 1, "b"), (0, "c"), (-2, "d")])

    def test_csv_quoting_newlines(self):
        self.check([(2, "текст, с запятой"), (1, "две\nстроки"), (2, '"кавычки"')])

    def test_single_run(self):
        self.assertEqual(self.check([(3, "а"), (1, "б")], 50).merge_passes, 0)

    def test_singleton_carry(self):
        self.assertEqual(
            self.check([(i, str(i)) for i in range(17)], 4, 2).merge_passes, 3
        )

    def test_eight_way(self):
        self.assertEqual(
            self.check([(i, str(i)) for i in range(23)], 3, 8).merge_passes, 1
        )

    def test_fuzz_configurations(self):
        rng = random.Random(2718)
        for chunk, fan in [(1, 2), (2, 3), (7, 8), (19, 32)]:
            rows = [(rng.randrange(-5, 6), str(i)) for i in range(67)]
            with self.subTest(chunk=chunk, fan=fan):
                self.check(rows, chunk, fan)
                self.out.unlink()

    def test_invalid_budget(self):
        self.write([])
        for c, f in [(0, 2), (1, 1), (1, 33), (True, 2), (1.5, 2), (250001, 8)]:
            with self.subTest(c=c, f=f), self.assertRaises(ValueError):
                external_sort(self.source, self.out, c, f)

    def test_existing_destination_preserved(self):
        self.write([(1, "а")])
        self.out.write_text("KEEP")
        with self.assertRaises(FileExistsError):
            external_sort(self.source, self.out)
        self.assertEqual(self.out.read_text(), "KEEP")

    def test_same_path(self):
        self.write([(1, "a")])
        before = self.source.read_bytes()
        with self.assertRaises(ValueError):
            external_sort(self.source, self.source)
        self.assertEqual(self.source.read_bytes(), before)

    def test_wrong_header(self):
        self.source.write_text("id,value\n1,x\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            external_sort(self.source, self.out)
        self.assertFalse(self.out.exists())

    def test_extra_column(self):
        self.source.write_text("ключ,значение\n1,x,y\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            external_sort(self.source, self.out)

    def test_bad_key_after_spill_cleanup(self):
        self.write([(i, str(i)) for i in range(10)])
        with self.source.open("a", encoding="utf-8") as f:
            f.write("bad,ошибка\n")
        with self.assertRaises(ValueError):
            external_sort(self.source, self.out, 2, 2)
        self.assertFalse(self.out.exists())
        self.assertFalse(list(self.root.glob("sort_*")))

    def test_long_value(self):
        self.write([(1, "x" * 4097)])
        with self.assertRaises(ValueError):
            external_sort(self.source, self.out)

    def test_key_overflow(self):
        self.write([(2**63, "x")])
        with self.assertRaises(ValueError):
            external_sort(self.source, self.out)

    def test_publish_race_preserves_target(self):
        self.write([(1, "а")])
        original = publish

        def raced(temp, target):
            target.write_text("OTHER")
            original(temp, target)

        with patch("src.sorting.publish", raced), self.assertRaises(FileExistsError):
            external_sort(self.source, self.out)
        self.assertEqual(self.out.read_text(), "OTHER")
        self.assertFalse(list(self.root.glob("sort_*")))

    def test_failure_during_merge_cleanup(self):
        self.write([(i, str(i)) for i in range(20)])
        with patch(
            "src.sorting.merge_iterators", side_effect=OSError("disk")
        ), self.assertRaises(OSError):
            external_sort(self.source, self.out, 2)
        self.assertFalse(self.out.exists())
        self.assertFalse(list(self.root.glob("sort_*")))

    def test_direct_merge_stable_order(self):
        a = self.write([(1, "a1"), (2, "a2"), (2, "a3")])
        b = self.write([(0, "b0"), (2, "b2")], self.root / "б.csv")
        s = merge_sorted_files([a, b], self.out)
        self.assertEqual(
            list(read_input(self.out)),
            [(0, "b0"), (1, "a1"), (2, "a2"), (2, "a3"), (2, "b2")],
        )
        self.assertEqual(s.rows, 5)

    def test_direct_merge_unsorted_cleanup(self):
        a = self.write([(1, "а"), (0, "б")])
        with self.assertRaises(ValueError):
            merge_sorted_files([a], self.out)
        self.assertFalse(self.out.exists())
        self.assertFalse(list(self.root.glob("merge_*")))

    def test_merge_empty_files(self):
        a = self.write([])
        b = self.write([], self.root / "b.csv")
        merge_sorted_files([a, b], self.out)
        self.assertEqual(list(read_input(self.out)), [])

    def test_merge_count(self):
        with self.assertRaises(ValueError):
            merge_sorted_files([], self.out)

    def test_memory_reference(self):
        rows = [(2, "a"), (1, "b"), (2, "c")]
        self.write(rows)
        memory_sort(self.source, self.out)
        self.assertEqual(list(read_input(self.out)), [(1, "b"), (2, "a"), (2, "c")])


if __name__ == "__main__":
    unittest.main()
