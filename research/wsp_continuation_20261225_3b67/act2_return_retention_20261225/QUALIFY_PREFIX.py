"""Pure fake-return qualification; extracts only the patched callback bodies."""
import ast
import math
import os
from pathlib import Path
import struct
import sys
from types import SimpleNamespace
from RETURN_PREFIX import ReturnPrefix, identity, json_bytes, write_exact

CASES = (
    ("success", 4, 4, 4), ("base_shape", 1, 1, 0),
    ("A_shape", 2, 2, 1), ("A_nonfinite", 2, 2, 1),
    ("B_shape", 3, 3, 2), ("B_nonfinite", 3, 3, 2),
    ("head_shape", 4, 4, 3), ("head_nonfinite", 4, 4, 3),
    ("head_order", 4, 4, 3), ("head_bytes", 4, 4, 3),
    ("A_throws", 1, 1, 1), ("A_capture_fails", 2, 1, 1),
    ("short_write_success", 4, 4, 4), ("A_partial_write_fails", 2, 1, 1),
    ("head_wrong_dtype", 4, 4, 3), ("A_non_cpu_capture_fails", 2, 1, 1),
)


def need(condition, message):
    if not condition:
        raise ValueError(message)


class FakeTensor:
    def __init__(self, raw, shape, *, dtype="torch.float32", device="cpu", capture_fails=False):
        self.raw = raw
        self.shape = tuple(shape)
        self.dtype = dtype
        self.device = SimpleNamespace(type=device)
        self.capture_fails = capture_fails

    def stride(self):
        stride, result = 1, []
        for size in reversed(self.shape):
            result.insert(0, stride)
            stride *= size
        return tuple(result)

    def detach(self):
        return self

    def contiguous(self):
        return self

    def view(self, dtype):
        need(dtype == "torch.uint8", "byte view only in fake")
        return self

    def numpy(self):
        if self.device.type != "cpu":
            raise RuntimeError("synthetic unavailable non-CPU byte transfer")
        return self

    def tobytes(self):
        if self.capture_fails:
            raise RuntimeError("synthetic capture failure after returned metadata")
        return self.raw


def fake_finite(tensor):
    width = 8 if tensor.dtype == "torch.float64" else 4
    values = struct.unpack("<" + ("d" if width == 8 else "f") * (len(tensor.raw) // width), tensor.raw)
    return SimpleNamespace(all=lambda: all(math.isfinite(v) for v in values))


def callback_module(source):
    tree = ast.parse(source)
    capture = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "capture")
    names = ("raw_words", "words", "keep_return", "delegated_linear", "base_hook")
    selected = [next(n for n in capture.body if isinstance(n, ast.FunctionDef) and n.name == name) for name in names]
    loop = next(n for n in ast.walk(capture) if isinstance(n, ast.For) and isinstance(n.target, ast.Name)
                and n.target.id == "index")
    start = next(i for i, n in enumerate(loop.body) if isinstance(n, ast.AugAssign)
                 and ast.unparse(n.target) == "counts['head_returns']")
    stop = next(i for i, n in enumerate(loop.body) if i > start and isinstance(n, ast.For))
    head = ast.FunctionDef(name="head_return", args=ast.arguments(posonlyargs=[],
        args=[ast.arg(arg="logits")], vararg=None, kwonlyargs=[], kw_defaults=[], kwarg=None, defaults=[]),
        body=loop.body[start:stop], decorator_list=[], returns=None, type_comment=None, type_params=[])
    body = ast.fix_missing_locations(ast.Module(body=selected + [head], type_ignores=[]))
    # These are the exact retained-source functions/return block, never its imports/main.
    return compile(body, "frozen_ACT2_retained_callbacks_only", "exec"), ast.dump(body, include_attributes=False)


def one_case(root, name, code):
    root.mkdir(mode=0o700, exist_ok=False)
    counts = {k: 0 for k in ("head_intents", "head_returns", "base_hook_returns",
        "A_linear_intents", "A_linear_returns", "B_linear_intents", "B_linear_returns", "tensor_serializations")}
    io_counts = {"short_write_calls": 0, "partial_write_bytes": 0}
    def writer(path, raw, *, cap=1 << 20):
        if name == "short_write_success" and path.name.endswith(".returned.bin"):
            def short(fd, view):
                io_counts["short_write_calls"] += 1
                return os.write(fd, view[:3])
            return write_exact(path, raw, cap=cap, write=short)
        if name == "A_partial_write_fails" and path.name == "return_0001.returned.bin":
            def partial(fd, view):
                if io_counts["partial_write_bytes"]:
                    raise OSError("synthetic write failure after two retained bytes")
                count = os.write(fd, view[:2])
                io_counts["partial_write_bytes"] += count
                return count
            return write_exact(path, raw, cap=cap, write=partial)
        return write_exact(path, raw, cap=cap)
    prefix = ReturnPrefix(root / "prefix", {"fixture": name, "no_actual_model": True}, writer=writer)
    feature = bytes(1024)
    base_raw = struct.pack("<ff", .1, -.2)
    A_raw = struct.pack("<f", .25)
    B_raw = struct.pack("<ff", .2, -.2)
    head_raw = struct.pack("<ff", .3, -.4)
    actual_returns = []
    head = SimpleNamespace(A=object(), B=object())
    active = {"index": 0, "order": [], "feature_raw": feature}
    def tensor(label):
        shape = {"base": (1, 2), "A": (1, 1), "B": (1, 2), "head": (1, 2)}[label]
        raw = {"base": base_raw, "A": A_raw, "B": B_raw, "head": head_raw}[label]
        if name == label + "_shape":
            shape = (1, 3)
            raw = struct.pack("<fff", 1., 2., 3.)
        if name == label + "_nonfinite":
            # A noncanonical NaN payload is retained as bytes, not JSON float.
            raw = struct.pack("<I", 0x7FC12345) + raw[4:]
        if label == "head" and name == "head_bytes":
            raw = struct.pack("<ff", .3, -.5)
        dtype = "torch.float64" if label == "head" and name == "head_wrong_dtype" else "torch.float32"
        if dtype == "torch.float64":
            raw = struct.pack("<dd", .3, -.4)
        value = FakeTensor(raw, shape, dtype=dtype,
            device="cuda" if label == "A" and name == "A_non_cpu_capture_fails" else "cpu",
            capture_fails=(label == "A" and name == "A_capture_fails"))
        actual_returns.append({"kind": label, "raw_hex": raw.hex(), "shape": list(shape), "dtype": dtype})
        return value
    def linear(value, weight, bias=None):
        label = "A" if weight is head.A else "B"
        if name == "A_throws" and label == "A":
            raise OSError("synthetic operator raised before any A return")
        return tensor(label)
    namespace = {"need": need, "pin": identity, "sys": sys, "counts": counts, "active": active,
        "prefix": prefix, "before": {"synthetic_parameter_identity": identity(b"fixed fake")},
        "torch": SimpleNamespace(float32="torch.float32", uint8="torch.uint8", isfinite=fake_finite),
        "head": head, "original_linear": linear, "index": 0,
        "raw": {"base_logits": base_raw, "baseline_logits": head_raw, "restored_actual_logits": head_raw}}
    exec(code, namespace)
    error = None
    try:
        counts["head_intents"] += 1
        namespace["base_hook"](None, (FakeTensor(feature, (1, 256)),), tensor("base"))
        A = namespace["delegated_linear"](FakeTensor(feature[:256], (1, 64)), head.A)
        namespace["delegated_linear"](A, head.B)
        if name == "head_order":
            active["order"] = ["base", "B", "A"]
        namespace["head_return"](tensor("head"))
    except BaseException as failure:
        error = {"type": type(failure).__name__, "message": str(failure)}
    summary = prefix.finish(counts, {"error": error})
    inventory = {str(p.relative_to(root)): identity(p.read_bytes()) for p in root.rglob("*") if p.is_file()}
    result = {"fixture": name, "counts": counts, "prefix": summary, "error": error,
        "actual_virtual_returns": actual_returns, "io_counts": io_counts, "files": inventory}
    # Full fake return values, exact counters and error are durable before assertions.
    write_exact(root / "CASE.before_assert.json", json_bytes(result))
    return result


def qualify(root, source):
    root = Path(root)
    code, callback_ast = callback_module(source)
    write_exact(root / "EXTRACTED_CALLBACK_AST.txt", callback_ast.encode())
    records = []
    for name, returned, complete, accepted in CASES:
        write_exact(root / (name + ".INTENT.json"), json_bytes({"fixture": name, "expected":
            {"observed_returns": returned, "complete": complete, "accepted": accepted}}))
        result = one_case(root / name, name, code)
        records.append(result)
        summary = result["prefix"]
        need([summary["observed_returns"], summary["complete_return_records"], summary["accepted_returns"]]
             == [returned, complete, accepted], "exact retained prefix counters")
        need((result["error"] is None) == (name in ("success", "short_write_success")), "fixed outcome")
        for i, value in enumerate(result["actual_virtual_returns"]):
            metadata = root / name / "prefix" / ("return_%04d.metadata.json" % i)
            need(metadata.is_file(), "returned representation metadata persisted")
            raw = root / name / "prefix" / ("return_%04d.returned.bin" % i)
            completed = root / name / "prefix" / ("return_%04d.complete.json" % i)
            if completed.exists():
                need(raw.read_bytes().hex() == value["raw_hex"], "full exact return bytes before validation")
            else:
                need(name in ("A_capture_fails", "A_non_cpu_capture_fails", "A_partial_write_fails") and i == 1,
                     "only declared incomplete capture")
                need((raw.read_bytes().hex() == value["raw_hex"][:4]) if raw.exists() else
                     name in ("A_capture_fails", "A_non_cpu_capture_fails"), "preserve exact incomplete prefix")
        if name == "short_write_success":
            need(result["io_counts"]["short_write_calls"] > complete, "actual short-write loop exercised")
        if name == "A_throws":
            need(result["counts"]["A_linear_intents"] == 1 and result["counts"]["A_linear_returns"] == 0,
                 "failed call is not a returned value")
    totals = {key: sum(r["counts"][key] for r in records) for key in records[0]["counts"]}
    prefix_totals = {key: sum(r["prefix"][key] for r in records) for key in
                     ("observed_returns", "complete_return_records", "accepted_returns")}
    result = {"status": "before_aggregate_assert", "fixtures": len(records), "counts": totals, "prefix_totals": prefix_totals,
        "virtual_operator_intents_including_base": totals["head_intents"] + totals["base_hook_returns"] +
            totals["A_linear_intents"] + totals["B_linear_intents"],
        "actual_model_calls": 0, "actual_Torch_imports": 0, "actual_HIA_calls": 0,
        "original_72_capture_replays": 0, "records": records}
    write_exact(root / "AGGREGATE.before_assert.json", json_bytes(result))
    need(prefix_totals == {"observed_returns": 46, "complete_return_records": 43, "accepted_returns": 33},
         "fixed full prefix counts")
    need(result["virtual_operator_intents_including_base"] == 56 and totals["head_intents"] == 16 and
         totals["head_returns"] == 7 and totals["A_linear_intents"] == 15 and totals["A_linear_returns"] == 14
         and totals["B_linear_intents"] == totals["B_linear_returns"] == 9, "fixed virtual attempt/return counts")
    need(not any(name in sys.modules for name in ("torch", "numpy")), "no numerical package imported")
    result.update(passed=True, status="passed")
    return result
