import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class SchemaScoutTests(unittest.TestCase):
    def run_cli(self, before, after, *args):
        with tempfile.TemporaryDirectory() as directory:
            paths = [Path(directory) / filename for filename in ("before.jsonl", "after.jsonl")]
            for path, contents in zip(paths, (before, after)):
                path.write_text(contents, encoding="utf-8")
            return subprocess.run(
                [sys.executable, "-m", "schema_scout", *map(str, paths), *args],
                capture_output=True,
                text=True,
                check=False,
            )

    def test_nested_presence_counts_and_values_stay_out_of_output(self):
        before = '{"items":[{"name":"original"},{}]}\n{"items":null}\n{"items":[]}\n'
        after = '{"items":[{"name":null}, {"name":"private"}]}\n{"items":[]}\n'
        result = self.run_cli(before, after, "--format", "json", "--fail-on-change")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertNotIn("private", result.stdout)
        report = json.loads(result.stdout)
        self.assertEqual(report["records"], {"before": 3, "after": 2})
        field = next(change for change in report["changes"] if change["path"] == ["items", None, "name"])
        self.assertEqual(field["before"], {"types": {"string": 1}, "present": 1, "possible": 2, "presence": "sometimes"})
        self.assertEqual(field["after"], {"types": {"null": 1, "string": 1}, "present": 2, "possible": 2, "presence": "always"})
        self.assertEqual(field["types_added"], ["null"])

    def test_frequency_changes_with_same_presence_are_ignored(self):
        result = self.run_cli('[1, false, true]\n', '[123, true]\n[1, false]\n', "--format", "json", "--fail-on-change")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["changes"], [])

    def test_array_wildcards_have_distinct_paths_from_field_names(self):
        result = self.run_cli('{"x":[1]}\n', '{"x":{"[*]":1}}\n', "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        paths = {tuple(item["path"]): item["status"] for item in json.loads(result.stdout)["changes"]}
        self.assertEqual(paths, {("x",): "changed", ("x", None): "removed", ("x", "[*]"): "added"})

    def test_value_grammar_and_duplicate_fields_are_checked(self):
        for invalid, error in (("NaN", "JSON number grammar"), ('{"x": 1, "x": 2}', "duplicate object field"), (" ", "Expecting value")):
            with self.subTest(invalid=invalid):
                result = self.run_cli("{}\n", f"{{}}\n{invalid}\n")
                self.assertEqual(result.returncode, 2)
                self.assertIn("after.jsonl:2", result.stderr)
                self.assertIn(error, result.stderr)

    def test_large_valid_number_tokens_and_decimal_types(self):
        result = self.run_cli(f"{'1' * 5000}\n", "1e5000\n", "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        change = json.loads(result.stdout)["changes"][0]
        self.assertEqual(change["path"], [])
        self.assertEqual(change["types_added"], ["number"])
        self.assertEqual(change["types_removed"], ["integer"])
