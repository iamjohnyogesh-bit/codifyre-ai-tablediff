"""Tests for reading tables and comparing them."""

import json
import os
import tempfile
import unittest

from tablediff.diff import TableError, diff, values_equal


def write(directory, name, text):
    path = os.path.join(directory, name)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path


OLD = "id,name,plan,mrr\n1,Ada,pro,10\n2,Grace,pro,20\n3,Alan,starter,5\n"
NEW = "id,name,plan,mrr\n1,Ada,pro,10\n2,Grace,team,30\n4,Ada,team,40\n"


class DiffTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = self.tmp.name

    def paths(self, old=OLD, new=NEW):
        return write(self.dir, "old.csv", old), write(self.dir, "new.csv", new)

    def test_counts(self):
        old, new = self.paths()
        result = diff(old, new, ["id"])
        self.assertEqual(len(result.added), 1)
        self.assertEqual(len(result.removed), 1)
        self.assertEqual(len(result.changed), 1)
        self.assertEqual(result.unchanged, 1)
        self.assertEqual(result.cell_changes, 2)

    def test_added_and_removed_keys(self):
        old, new = self.paths()
        result = diff(old, new, ["id"])
        self.assertEqual(result.added[0].key, ("4",))
        self.assertEqual(result.added[0].values["name"], "Ada")
        self.assertEqual(result.removed[0].key, ("3",))

    def test_changed_cells(self):
        old, new = self.paths()
        result = diff(old, new, ["id"])
        change = result.changed[0]
        self.assertEqual(change.key, ("2",))
        self.assertEqual([cell.column for cell in change.cells], ["plan", "mrr"])
        self.assertEqual(change.cells[0].before, "pro")
        self.assertEqual(change.cells[0].after, "team")

    def test_ignore_column(self):
        old = "id,name,updated_at\n1,Ada,2026-01-01\n"
        new = "id,name,updated_at\n1,Ada,2026-12-01\n"
        old_path, new_path = self.paths(old, new)
        self.assertTrue(diff(old_path, new_path, ["id"]).has_changes)
        self.assertFalse(diff(old_path, new_path, ["id"], ignore=["updated_at"]).has_changes)

    def test_no_changes(self):
        old_path, new_path = self.paths(OLD, OLD)
        result = diff(old_path, new_path, ["id"])
        self.assertFalse(result.has_changes)
        self.assertEqual(result.unchanged, 3)

    def test_composite_key(self):
        old = "region,id,name\nus,1,Ada\nus,2,Grace\neu,1,Ada\n"
        new = "region,id,name\nus,1,Ada\nus,2,Grace\n"
        old_path, new_path = self.paths(old, new)
        result = diff(old_path, new_path, ["region", "id"])
        self.assertEqual(len(result.removed), 1)
        self.assertEqual(result.removed[0].key, ("eu", "1"))
        self.assertEqual(result.unchanged, 2)

    def test_numeric_tolerance(self):
        old = "id,amount\n1,10.00\n"
        new = "id,amount\n1,10.004\n"
        old_path, new_path = self.paths(old, new)
        self.assertTrue(diff(old_path, new_path, ["id"]).has_changes)
        self.assertFalse(diff(old_path, new_path, ["id"], tolerance=0.01).has_changes)

    def test_numeric_equality_without_tolerance(self):
        old = "id,amount\n1,10.0\n"
        new = "id,amount\n1,10.00\n"
        old_path, new_path = self.paths(old, new)
        self.assertFalse(diff(old_path, new_path, ["id"]).has_changes)

    def test_blank_values_are_equal(self):
        self.assertTrue(values_equal("", "null"))
        self.assertTrue(values_equal("N/A", "none"))
        self.assertFalse(values_equal("", "0"))

    def test_new_column_is_a_change(self):
        old = "id,name\n1,Ada\n"
        new = "id,name,plan\n1,Ada,pro\n"
        old_path, new_path = self.paths(old, new)
        result = diff(old_path, new_path, ["id"])
        self.assertIn("plan", result.columns)
        self.assertEqual(result.changed[0].cells[0].column, "plan")

    def test_tsv_input(self):
        old = write(self.dir, "old.tsv", "id\tname\n1\tAda\n")
        new = write(self.dir, "new.tsv", "id\tname\n1\tAda\n2\tGrace\n")
        result = diff(old, new, ["id"])
        self.assertEqual(len(result.added), 1)
        self.assertEqual(result.added[0].values["name"], "Grace")

    def test_jsonl_input(self):
        old = write(self.dir, "old.jsonl", '{"id": 1, "amount": 10}\n')
        new = write(self.dir, "new.jsonl", '{"id": 1, "amount": 12.5}\n')
        result = diff(old, new, ["id"])
        self.assertEqual(result.changed[0].cells[0].before, "10")
        self.assertEqual(result.changed[0].cells[0].after, "12.5")

    def test_json_array_input(self):
        old = write(self.dir, "old.json", json.dumps([{"id": 1, "name": "Ada"}]))
        new = write(self.dir, "new.json", json.dumps([{"id": 1, "name": "Ada"}, {"id": 2, "name": "Grace"}]))
        result = diff(old, new, ["id"])
        self.assertEqual(len(result.added), 1)

    def test_missing_key_column(self):
        old, new = self.paths()
        with self.assertRaises(TableError) as caught:
            diff(old, new, ["nope"])
        self.assertIn("key column(s) nope", str(caught.exception))

    def test_duplicate_key(self):
        old = write(self.dir, "dup.csv", "id,name\n1,Ada\n1,Grace\n")
        new = write(self.dir, "ok.csv", "id,name\n1,Ada\n")
        with self.assertRaises(TableError) as caught:
            diff(old, new, ["id"])
        self.assertIn("duplicate key", str(caught.exception))

    def test_ragged_row(self):
        old = write(self.dir, "ragged.csv", "id,name\n1,Ada,extra\n")
        new = write(self.dir, "ok.csv", "id,name\n1,Ada\n")
        with self.assertRaises(TableError) as caught:
            diff(old, new, ["id"])
        self.assertIn("row 2 has 3 cells", str(caught.exception))

    def test_empty_file(self):
        old = write(self.dir, "empty.csv", "")
        new = write(self.dir, "ok.csv", "id,name\n1,Ada\n")
        with self.assertRaises(TableError) as caught:
            diff(old, new, ["id"])
        self.assertIn("file is empty", str(caught.exception))

    def test_missing_file(self):
        new = write(self.dir, "ok.csv", "id,name\n1,Ada\n")
        with self.assertRaises(TableError) as caught:
            diff(os.path.join(self.dir, "nope.csv"), new, ["id"])
        self.assertIn("file not found", str(caught.exception))

    def test_short_row_is_padded(self):
        old = write(self.dir, "short.csv", "id,name,plan\n1,Ada\n")
        new = write(self.dir, "ok.csv", "id,name,plan\n1,Ada,\n")
        self.assertFalse(diff(old, new, ["id"]).has_changes)

    def test_to_dict_shape(self):
        old, new = self.paths()
        payload = diff(old, new, ["id"]).to_dict()
        self.assertEqual(payload["counts"]["added"], 1)
        self.assertEqual(payload["key_columns"], ["id"])
        self.assertEqual(payload["changed"][0]["key"], {"id": "2"})
        self.assertEqual(payload["changed"][0]["cells"][0]["column"], "plan")


if __name__ == "__main__":
    unittest.main()
