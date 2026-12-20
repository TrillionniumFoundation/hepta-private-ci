"""Check bounded transport failures without network, dependencies or generation."""
import ast
import hashlib
import io
import json
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
source = (HERE / "run_cloud.py").read_bytes()
parsed = ast.parse(source)
node = next(n for n in parsed.body if isinstance(n, ast.FunctionDef)
            and n.name == "download_verified_bytes")
clock = SimpleNamespace(monotonic=lambda: 0.0)
namespace = {"hashlib": hashlib, "io": io, "time": clock}
exec(compile(ast.Module(body=[node], type_ignores=[]), "transport_under_review", "exec"), namespace)
load_bytes = namespace["download_verified_bytes"]
raw = b"fixed public tensor payload"
identity = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


class Response:
    def __init__(self, blocks, headers, http_failure=False):
        self.blocks, self.headers, self.http_failure = blocks, headers, http_failure
        self.closed, self.bytes_consumed = False, 0

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.closed = True

    def raise_for_status(self):
        if self.http_failure:
            raise RuntimeError("injected HTTP error")

    def iter_content(self, chunk_size):
        assert chunk_size == 4*1024*1024
        for block in self.blocks:
            self.bytes_consumed += len(block)
            yield block


cases = [
    ("complete", [raw[:7], b"", raw[7:]], {}, False, 180, True),
    ("declared_complete", [raw], {"Content-Length": str(len(raw))}, False, 180, True),
    ("truncated", [raw[:-1]], {}, False, 180, False),
    ("corrupted", [raw[:-1] + b"?"], {}, False, 180, False),
    ("oversized", [raw, b"unexpected"], {}, False, 180, False),
    ("declared_wrong_size", [raw], {"Content-Length": str(len(raw)+1)}, False, 180, False),
    ("declared_invalid_size", [raw], {"Content-Length": "invalid"}, False, 180, False),
    ("expired", [raw], {}, False, -1, False),
    ("http_error", [raw], {}, True, 180, False),
]
rows = []
for name, blocks, headers, http_failure, deadline, should_pass in cases:
    response = Response(blocks, headers, http_failure)
    calls = []
    def get(url, **kwargs):
        calls.append((url, kwargs))
        assert url == "https://example.invalid/pinned-public-weight"
        assert kwargs == {"stream": True, "timeout": (10, 60)}
        return response
    error_type = None
    try:
        result = load_bytes("https://example.invalid/pinned-public-weight", identity,
                            SimpleNamespace(get=get), deadline)
    except (AssertionError, ValueError, RuntimeError) as error:
        assert not should_pass
        error_type = type(error).__name__
    else:
        assert should_pass and result == raw
    assert response.closed and len(calls) == 1
    if name in ("declared_wrong_size", "declared_invalid_size", "http_error"):
        assert response.bytes_consumed == 0
    rows.append({"case": name, "passed": True, "accepted": should_pass,
                 "error_type": error_type, "network_calls": 0})
plan = json.loads((HERE / "PLAN.json").read_text())
old_plan = json.loads((HERE.parent / "continuation_runtime" / "generative_text_pilot_v1" / "PLAN.json").read_text())
assert {k: v for k, v in plan.items() if k != "transport"} == old_plan
assert not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
               and n.func.attr in ("setrlimit", "prlimit") for n in ast.walk(parsed))
evidence = {"schema": "hepta.ndu.transport-review.v1", "cases": rows,
            "source_sha256": hashlib.sha256(source).hexdigest(),
            "scientific_plan_unchanged": True, "inherited_limits_modified": False,
            "model_calls": 0, "claim": "Transport admission only; no GPU or model result."}
(HERE / "TRANSPORT_REVIEW.json").write_text(json.dumps(evidence, indent=2) + "\n")
print(json.dumps(evidence))
