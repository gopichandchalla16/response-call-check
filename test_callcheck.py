import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from callcheck import check, decode


def item(name="lookup", raw='{"key":1}', cid="a"):
    return {"type": "function_call", "name": name, "arguments": raw, "call_id": cid}


expected = {"name": "lookup", "arguments": {"key": 1}}


def run(*items, want=None, status="completed"):
    return check(
        {
            "expected": [expected] if want is None else want,
            "response": {"output": list(items), "status": status},
        }
    )


class Checks(unittest.TestCase):
    def test_different_key_order(self):
        want = [{"name": "lookup", "arguments": {"a": 2, "b": 3}}]
        self.assertEqual(run(item(raw='{"b":3,"a":2}'), want=want), [])

    def test_text_only(self):
        self.assertEqual(run({"type": "message"}, want=[]), [])

    def test_reasoning_then_call(self):
        self.assertEqual(run({"type": "reasoning"}, item()), [])

    def test_extra_call(self):
        self.assertIn("call 1: unexpected function call", run(item(), want=[]))

    def test_missing_call(self):
        self.assertTrue(run())

    def test_call_order(self):
        second = dict(expected, name="verify")
        self.assertEqual(
            run(item(), item("verify", cid="b"), want=[expected, second]), []
        )
        self.assertTrue(run(item("verify"), item(cid="b"), want=[expected, second]))

    def test_duplicate_id(self):
        self.assertTrue(run(item(), item(), want=[expected, expected]))

    def test_missing_id(self):
        self.assertTrue(run(item(cid="")))

    def test_invalid_arguments(self):
        for raw in [
            "{",
            "[]",
            '{"key":1,"key":1}',
            '{"key":NaN}',
            None,
            '{"key":1e999}',
        ]:
            with self.subTest(raw=raw):
                self.assertIn(
                    "call 1: invalid argument JSON object", run(item(raw=raw))
                )

    def test_json_types(self):
        self.assertTrue(run(item(raw='{"key":true}')))

    def test_decimal_precision(self):
        for actual, target, matches in [
            ("1.0000000000000001", "1.0", False),
            ("1.0", "1.0000000000000001", False),
            ("1e-400", "0.0", False),
            ("1.20", "1.2", True),
            ("1e0", "1", False),
        ]:
            with self.subTest(actual=actual, target=target):
                want = [{"name": "lookup", "arguments": {"key": [decode(target)]}}]
                errors = run(item(raw='{"key":[' + actual + "]}"), want=want)
                self.assertEqual(
                    errors, [] if matches else ["call 1: arguments differ"]
                )

    def test_python_float(self):
        want = [dict(expected, arguments={"key": 0.1})]
        self.assertEqual(run(item(raw='{"key":0.10}'), want=want), [])

    def test_incomplete_response(self):
        self.assertTrue(run(want=[], status="incomplete"))

    def test_incomplete_call(self):
        self.assertTrue(run(dict(item(), status="in_progress")))

    def test_unknown_tool(self):
        self.assertTrue(run({"type": "web_search_call"}, want=[]))

    def test_invalid_fixture(self):
        with self.assertRaises(ValueError):
            run(want=[{"name": "oops"}])
        with self.assertRaises(ValueError):
            decode('{"expected":[],"expected":[]}')

    def invoke(self, path):
        return subprocess.run(
            [sys.executable, "callcheck.py", str(path), "--json"],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_examples(self):
        self.assertEqual(self.invoke("examples/pass.jsonl").returncode, 0)
        result = self.invoke("examples/regression.jsonl")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(len(json.loads(result.stdout)["failures"][0]["errors"]), 2)

    def test_invalid_input(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.jsonl"
            for content in ["", "{}", "not-json"]:
                path.write_text(content, encoding="utf-8")
                self.assertEqual(self.invoke(path).returncode, 2)

    def test_no_payload_in_report(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.jsonl"
            case = {
                "expected": [expected],
                "response": {"output": [item(raw='{"key":"secret"}')]},
            }
            path.write_text(json.dumps(case), encoding="utf-8")
            result = self.invoke(path)
            self.assertEqual(result.returncode, 1)
            self.assertNotIn("secret", result.stdout + result.stderr)
