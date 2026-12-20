"""Check recorded Responses API function calls without replaying them."""

import argparse
import json
import sys
from decimal import Decimal, InvalidOperation
from math import isfinite
from pathlib import Path


def reject_constant(_):
    raise ValueError("invalid JSON number")


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def exact_decimal(token):
    if not isfinite(float(token)):
        raise ValueError("number out of range")
    try:
        return Decimal(token)
    except InvalidOperation as exc:
        raise ValueError("invalid decimal") from exc


def decode(text):
    return json.loads(
        text,
        object_pairs_hook=unique_keys,
        parse_constant=reject_constant,
        parse_float=exact_decimal,
    )


def canonical(value):
    # JSON distinguishes true from 1, unlike Python equality.
    if isinstance(value, dict):
        return {key: canonical(v) for key, v in value.items()}
    if isinstance(value, list):
        return [canonical(v) for v in value]
    if isinstance(value, float):
        value = exact_decimal(str(value))
    return type(value), value


def check(case):
    """Return discrepancies, or raise ValueError or TypeError for malformed test fixtures."""
    if not isinstance(case, dict) or set(case) != {"expected", "response"}:
        raise ValueError
    expected, response = case["expected"], case["response"]
    if not isinstance(expected, list) or not isinstance(response, dict):
        raise TypeError
    for call in expected:
        if (
            not isinstance(call, dict)
            or set(call) != {"name", "arguments"}
            or not isinstance(call["name"], str)
            or not call["name"].strip()
            or not isinstance(call["arguments"], dict)
        ):
            raise ValueError
        canonical(call["arguments"])
    output = response.get("output")
    if not isinstance(output, list):
        raise TypeError
    errors = []
    if response.get("status", "completed") != "completed":
        errors.append("response not completed")
    ids = set()
    count = 0
    for item in output:
        if not isinstance(item, dict) or not isinstance(item.get("type"), str):
            raise TypeError
        if item["type"] in ("message", "reasoning"):
            continue
        if item["type"] != "function_call":
            errors.append("unsupported output type")
            continue
        count += 1
        label = f"call {count}"
        call_id = item.get("call_id")
        if not isinstance(call_id, str) or not call_id.strip() or call_id in ids:
            errors.append(f"{label}: missing or duplicate call_id")
        else:
            ids.add(call_id)
        if item.get("status", "completed") != "completed":
            errors.append(f"{label}: not completed")
        if count > len(expected):
            errors.append(f"{label}: unexpected function call")
            continue
        want = expected[count - 1]
        if item.get("name") != want["name"]:
            errors.append(f"{label}: wrong function")
        try:
            raw = item.get("arguments")
            if not isinstance(raw, str):
                raise TypeError
            args = decode(raw)
            if not isinstance(args, dict):
                raise TypeError
            if canonical(args) != canonical(want["arguments"]):
                errors.append(f"{label}: arguments differ")
        except (ValueError, TypeError, RecursionError):
            errors.append(f"{label}: invalid argument JSON object")
    if count < len(expected):
        errors.append(f"missing {len(expected) - count} function call(s)")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=Path, help="JSON Lines fixture file")
    parser.add_argument("--json", action="store_true", help="emit a single JSON report")
    opts = parser.parse_args()
    failures = []
    total = 0
    try:
        with opts.cases.open(encoding="utf-8") as stream:
            for line_no, line in enumerate(stream, 1):
                if not line.strip():
                    continue
                total += 1
                try:
                    errors = check(decode(line))
                except (ValueError, TypeError, RecursionError):
                    print(f"Invalid fixture on line {line_no}", file=sys.stderr)
                    return 2
                if errors:
                    failures.append({"line": line_no, "errors": errors})
    except (OSError, UnicodeError):
        print("Cannot read a UTF-8 fixture file", file=sys.stderr)
        return 2
    if not total:
        print("No test cases found", file=sys.stderr)
        return 2
    passed = total - len(failures)
    if opts.json:
        print(json.dumps({"total": total, "passed": passed, "failures": failures}))
    else:
        for row in failures:
            print("Line", row["line"], " | ".join(row["errors"]))
        print(f"{passed}/{total} passed")
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
