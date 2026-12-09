"""Reproduce only the 14 log-parser checks; never import or run product code."""

import argparse
import ast
import hashlib
import json
from pathlib import Path
import re


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verifier", type=Path, default=Path(__file__).resolve().parents[1] / "verify_remote_evidence.py")
    args = parser.parse_args()
    source = args.verifier.read_bytes()
    syntax = ast.parse(source)
    function = next(node for node in syntax.body if isinstance(node, ast.FunctionDef) and node.name == "verbose_method_records")
    namespace = {"re": re}
    exec(compile(ast.Module(body=[function], type_ignores=[]), "<readonly-parser-only>", "exec"), namespace)
    parse = namespace["verbose_method_records"]
    rows = []

    def fixture(body, count=1, tail="OK"):
        return body + "\n\n" + "-" * 70 + "\nRan " + str(count) + " tests in 0.001s\n\n" + tail + "\n"

    def record(name, passed):
        rows.append(dict(name=name, passed=bool(passed)))
        if not passed:
            raise AssertionError(name)

    record("inline_ok", parse(fixture("test_a (m.C.test_a) ... ok"))[0]["terminal_status"] == "ok")
    warning = ("test_a (m.C.test_a) ... /tmp/a.py:1: ResourceWarning: unclosed database in <sqlite3.Connection object at 0x1>\n"
               "  x()\nResourceWarning: Enable tracemalloc to get the object allocation traceback\nok")
    rows_with_warning = parse(fixture(warning))
    record("warning_ok_kept", rows_with_warning[0]["terminal_status"] == "ok" and len(rows_with_warning[0]["diagnostics"]) == 3)
    for status in ["FAIL", "ERROR", "skipped 'reason'", "expected failure", "unexpected success"]:
        result = parse(fixture("test_a (m.C.test_a) ... " + status))
        record("nonpass_" + status, result[0]["terminal_status"] != "ok")
    for name, text in [
        ("missing_status", fixture("test_a (m.C.test_a) ... \ntest_b (m.C.test_b) ... ok", 2)),
        ("multiple_status", fixture("test_a (m.C.test_a) ... FAIL\nok")),
        ("unbound_ok", fixture("ok\ntest_a (m.C.test_a) ... ok")),
        ("mismatched_id", fixture("test_a (m.C.test_b) ... ok")),
        ("missing_summary", "test_a (m.C.test_a) ... ok\n"),
    ]:
        try:
            parse(text)
        except ValueError:
            record(name, True)
        else:
            record(name, False)
    duplicate = parse(fixture("test_a (m.C.test_a) ... ok\ntest_a (m.C.test_a) ... ok", 2))
    record("duplicate_preserved_for_exact_set_gate", len(duplicate) == 2 and len({item["method"] for item in duplicate}) == 1)
    unexpected = parse(fixture("test_unexpected (m.C.test_unexpected) ... ok"))
    record("unexpected_id_preserved_for_exact_set_gate", unexpected[0]["method"] == "m.C.test_unexpected")
    print(json.dumps(dict(schema="hepta.readonly-parser-contract.v1", verifier_sha256=hashlib.sha256(source).hexdigest(),
                          cases=rows, count=len(rows), failures=0, product_imports=0, model_calls=0, remote_reexecutions=0),
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
