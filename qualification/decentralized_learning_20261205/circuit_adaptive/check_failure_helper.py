#!/usr/bin/env python3
"""Tiny exception-injection check of the exact reviewed failure helper only."""
import ast
from contextlib import contextmanager, redirect_stderr
import hashlib
import io
import json
from pathlib import Path
import sys
import time

source = Path("/tmp/hepta-continuation-67ad8f/circuit_adaptive/adaptive.py")
expected = "a4a277f0e6127577e33826d90eb3c646beee4b4d708f7ffd6920d969bfaa9010"
raw = source.read_bytes()
assert hashlib.sha256(raw).hexdigest() == expected
tree = ast.parse(raw)
definition = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "preserve_primary")
scope = {"contextmanager": contextmanager, "sys": sys}
exec(compile(ast.fix_missing_locations(ast.Module(body=[definition], type_ignores=[])), str(source), "exec"), scope)
helper = scope["preserve_primary"]

class BrokenStream:
    def write(self, text):
        raise BrokenPipeError("synthetic stderr failure")
    def flush(self):
        raise BrokenPipeError("synthetic stderr flush failure")

start = time.perf_counter()
results = []
for name, stream in [("secondary_io_error", io.StringIO()), ("secondary_io_and_stderr_errors", BrokenStream())]:
    primary = ArithmeticError("synthetic precast stationarity failure")
    final = None
    try:
        try:
            raise primary
        except BaseException as caught:
            with redirect_stderr(stream), helper(caught, "synthetic diagnostic"):
                raise OSError("synthetic evidence write failure")
            raise
    except BaseException as caught:
        final = caught
    assert final is primary and isinstance(final, ArithmeticError)
    assert len(primary.__notes__) == 1 and "OSError" in primary.__notes__[0]
    results.append({"case": name, "same_primary_object_rethrown": True, "secondary_note_recorded": True})
primary = ArithmeticError("synthetic primary")
with helper(primary, "successful diagnostic"):
    marker = 1
assert marker == 1 and not hasattr(primary, "__notes__")
results.append({"case": "successful_diagnostic_no_note", "passed": True})
output = {
    "source_sha256": expected, "all_checks_passed": True,
    "scope": "AST-extracted preserve_primary helper only",
    "task_data_read": False, "forward_calls": 0, "fit_calls": 0,
    "module_top_level_executed": False, "cases": results,
    "wall_seconds": time.perf_counter() - start,
}
path = Path(__file__).with_name("FAILURE_HELPER_CHECK.json")
path.write_text(json.dumps(output, indent=2)+"\n")
print(json.dumps(output))

