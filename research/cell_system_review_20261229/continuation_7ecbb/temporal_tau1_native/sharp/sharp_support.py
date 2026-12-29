"""Read-only reuse of the reviewed primary decoder/codec; zero native calls."""
import hashlib
import json
import os
from pathlib import Path
import sys
import types

if sys.flags.optimize:
    raise SystemExit("sharp checkers refuse Python -O/-OO")

PRIMARY_SHA = "3c471a43c10ed1da0f3053aa7557d7f850b5903954abb7e7507e43637599734f"


def primary(path):
    with path.open("rb") as source:
        raw = source.read(65537)
    if len(raw) > 65536 or hashlib.sha256(raw).hexdigest() != PRIMARY_SHA:
        raise ValueError("primary checker does not match the reviewed frozen source")
    module = types.ModuleType("hepta_tau1_frozen_reference")
    module.__file__ = str(path)
    sys.modules[module.__name__] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def arguments(parser):
    parser.add_argument("traces", type=Path)
    parser.add_argument("--primary-checker", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="new report outside trace directory")


def run(parser, worker, schema):
    args = parser.parse_args()
    try:
        reference = primary(args.primary_checker)
        root, output = args.traces.resolve(), args.output.resolve()
        if output == root or root in output.parents:
            raise ValueError("report must be outside the trace directory")
        destination = args.output.open("x", encoding="utf-8")
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 2
    with destination:
        common = {"schema": schema, "primary_checker_sha256": PRIMARY_SHA,
                  "theory_sha256": "f2becd404d6a138e6f1ba739446e00ffd96fad1d5840f46eb316479ff72542ae",
                  "analysis_plan_sha256": "db45cd68192887befb2e218f1a02879e0c749017dd1083c07f0d149debde2ad3",
                  "expected_bindings": {key: value for key, value in vars(args).items() if key.startswith("expected_")},
                  "checker_sha256": hashlib.sha256(Path(sys.argv[0]).read_bytes()).hexdigest(),
                  "support_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  "checker_new_native_calls": 0,
                  "scope": "functional integer/codec checks; no source/host/owner authentication"}
        try:
            result = worker(args, reference)
            code = 0
        except (reference.Invalid, OSError, ValueError) as error:
            result, code = {"status": "rejected", "reason": str(error)}, 1
        except Exception as error:
            result, code = {"status": "checker_error", "reason": f"{type(error).__name__}: {error}"}, 2
        json.dump({**common, **result}, destination, indent=2, sort_keys=True)
        destination.write("\n")
        destination.flush()
        os.fsync(destination.fileno())
    print(result["status"])
    return code
