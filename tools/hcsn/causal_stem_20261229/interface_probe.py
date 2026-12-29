"""Cross-check HIA v8/v9, archived Rust projection fixtures and rounding profiles.

This is an offline numeric check. It neither calls a Rust process nor dispatches a Cell.
Supply separate pinned checkouts as documented in the companion interface audit.
"""
import argparse
import io
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from hashlib import sha256
from pathlib import Path

import numpy as np

Q = 1 << 24
ARCHIVE = "research/hcsn_continuation_20261228/editing/native_bridge/ROG_ORIGINALS.zip"
ARCHIVE_SHA = "d319c2f43e7e26a04a8303a039c80db779485aefc225f4cf1a3b811cc365ca71"
V8_SHA = "26327a1e89b56620bd27d52ee9f509b1caf18902cf7165421238b74c86c5bc5b"


def check(good, msg):
    if not good:
        raise ValueError(msg)


def digest(data):
    return sha256(data).hexdigest()


def q24(raw):
    a = np.asarray(raw, dtype="<u4").view("<f4")
    check(np.isfinite(a).all() and np.abs(a).max() <= 8, "out of Q24 domain")
    return np.rint(a.astype(np.float64) * Q).astype("<i8")


def round_even(x):
    unit, low = divmod(abs(x), Q)
    increment = low > Q // 2 or (low == Q // 2 and unit % 2 == 1)
    return (-1 if x < 0 else 1) * (unit + int(increment))


def convert(raw, bias, mode):
    if mode == "pin":
        # PinnedQ24ProjectionV1 rounds the dot before adding the integer bias.
        y = round_even(raw) + bias
    elif mode == "head":
        total = raw + bias * Q
        y = (-1 if total < 0 else 1) * (abs(total) // Q)
    else:
        raise ValueError("unknown arithmetic")
    check(abs(y) <= 8 * Q, "invalid output")
    return y


def segmented_dot(op, x, w):
    """Native Q48 products. No float32 round-trip or intermediate rounding."""
    check(0 < x.size <= 4096 and x.shape == w.shape and x.ndim == 1, "shape")
    for a in (x, w):
        check(a.dtype == np.dtype("<i8") and a.min() >= -8 * Q and a.max() <= 8 * Q, "words")
    result = np.zeros(1, dtype="<i8")
    total = 0
    # Each chunk has absolute partial sum <= 256*(8*2**24)**2 = 2**62.
    # Full-width accumulation can exceed i64 even for a legal zero result.
    for i in range(0, x.size, 256):
        chunk = np.ascontiguousarray(x[i:i+256])
        row = np.empty(1 + chunk.size, dtype="<i8")
        row[0], row[1:] = 0, w[i:i+256]
        code = op._affine(row.ctypes.data, row.nbytes, chunk.ctypes.data,
                          chunk.nbytes, result.ctypes.data, result.nbytes)
        check(code == 0, "HIA status")
        total += int(result[0])
    check(total == sum(int(a)*int(b) for a, b in zip(x, w, strict=True)), "Q48 integer oracle")
    return total


def projection(root, op):
    z = (root / ARCHIVE).read_bytes()
    check(digest(z) == ARCHIVE_SHA, "fixture identity")
    counts, details = 0, []
    with zipfile.ZipFile(io.BytesIO(z)) as archive:
        saved = json.loads(archive.read("native_qualification/stdout.json"))
        check(saved["passed"], "archived Rust qualification")
        index = {(r["case"], r["projection"], r["row"]): r["output"] for r in saved["rows"]}
        def fixture(name, pin=None):
            data = archive.read("evidence/fixtures/" + name)
            check(pin is None or digest(data) == pin, "frame pin")
            return json.loads(data)
        for case in fixture("CASES.json")["cases"]:
            frame = fixture(case["frame_path"], case["frame_sha256"])
            width = frame["context"]["width"]
            check(1 <= width <= 1024 and case["context"] == frame["context"], "pinned source width")
            hidden = q24(frame["hidden"]).reshape(4, width)
            for item in case["projections"]:
                spec = fixture(item["path"], item["sha256"])
                check(all(frame["context"][k] == spec[k] for k in
                          ("source", "profile", "checkpoint", "width")), "context")
                weights = q24(spec["weights"]).reshape(4, width)
                bias = q24(spec["bias"]).tolist()
                different, deviations = 0, []
                for i, x in enumerate(hidden):
                    row = index.pop((case["name"], item["name"], i))
                    raw = [segmented_dot(op, x, w) for w in weights]
                    out = [convert(v, b, "pin") for v, b in zip(raw, bias, strict=True)]
                    head = [convert(v, b, "head") for v, b in zip(raw, bias, strict=True)]
                    check(out == row["features_q24"] == item["expected_q24"][i], "Rust projection")
                    check(row["borrowed_authority_deny_all"], "archived authority")
                    different += sum(a != b for a, b in zip(out, head, strict=True))
                    deviations.extend(abs(a-b) for a, b in zip(out, head, strict=True))
                    counts += len(out)
                details.append(dict(case=case["name"], head=item["name"], width=width,
                                    score_count=16, different_if_head=different, max_word_delta=max(deviations)))
        check(not index and counts == 64, "incomplete fixture consumption")
    cancellation = []
    for width in (1024, 2048, 2560, 4096):
        x = np.full(width, 8 * Q, dtype="<i8")
        w = x.copy()
        w[width//2:] *= -1
        total = segmented_dot(op, x, w)
        check(total == 0, "cancellation")
        cancellation.append(dict(width=width, positive_prefix=width//2*(8*Q)**2, dot=total))
    check(convert(Q//2, 1, "pin") == 1 and round_even(Q + Q//2) == 2,
          "bias rounding order")
    check(convert(-3*Q//2, 0, "pin") == -2 and convert(-3*Q//2, 0, "head") == -1,
          "signed half")
    return dict(archive_sha256=ARCHIVE_SHA, exact_rust_scores=counts, cases=details,
                synthetic_cancellation=cancellation, builds=op.report)


def transitions(main, scratch, op):
    folder = main / "tools/hcsn/direct_stem_20261227/hia_renewal"
    sys.path.insert(0, str(folder))
    import native_renewal as legacy
    path = Path(scratch) / "v8"
    report = legacy.qualify(folder, path)
    data = (path / "TRAJECTORIES.json").read_bytes()
    check(report["passed"] and digest(data) == V8_SHA, "v8 trajectory")
    traces = json.loads(data)
    state = np.zeros((12, 7), dtype="<u8")
    state[:, :2] = [[round(s*Q) for s in t["initial"]] for t in traces]
    for k in range(512):
        rows = [t["steps"][k] for t in traces]
        state[:, 2:] = [legacy.quantize(legacy.prepare(*r[:2])) for r in rows]
        state[:, :2] = op.step(state)
        check(np.array_equal(state[:, :2], [r[2:4] for r in rows]), "V9 vs V8 difference")
    return dict(v8_calls=report["native_calls"], v8_trajectory_sha256=V8_SHA,
                v8_rejected=report["invalid_inputs_rejected_before_ffi"],
                v8_elf_sha256=report["native_sha256"], v8_max_errors=report["maximum_state_errors"],
                v9_state_pairs=op.lanes, v9_calls=op.steps, max_q24_word_difference=0, builds=op.report)


def run(args):
    branch, main, compiler = (getattr(args, k).resolve() for k in ("branch", "main", "compiler"))
    sys.path[:0] = [str(branch), str(compiler)]
    from tools.hcsn.renewal_evidence_20261228 import native_dense, native_renewal
    with tempfile.TemporaryDirectory() as td:
        results = dict(offline_only=True, rust_executed=False, full_model_executed=False,
                       source_sha256=digest(Path(__file__).read_bytes()), numpy=np.__version__)
        results["projection"] = projection(main, native_dense.NativeAffine(td))
        results["renewal"] = transitions(main, td, native_renewal.NativeRenewal(td))
        env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(branch), str(compiler)]),
                   OPENBLAS_NUM_THREADS="1")
        def invoke(*argv):
            return subprocess.check_output([sys.executable, "-B", *argv], cwd=branch, env=env)
        fields = invoke("-m", "tools.hcsn.renewal_evidence_20261228.check_fields")
        check(fields == (branch/"research/hcsn_evidence_20261228/HIA_FIELDS_CHECKS.json").read_bytes(),
              "field replay changed")
        role_path = branch/"research/hcsn_rolehia_20261229"
        roles = Path(td)/"actual.json"
        invoke(role_path/"verify.py", branch, "--emit", roles)
        check(roles.read_bytes() == (role_path/"evidence.json").read_bytes(), "role replay changed")
        results["reproduced_bytes"] = dict(fields_sha256=digest(fields),
                                           roles_sha256=digest(roles.read_bytes()))
        return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for flag in ("main", "branch", "compiler"):
        parser.add_argument("--" + flag, required=True, type=Path)
    print(json.dumps(run(parser.parse_args()), sort_keys=True, indent=2, allow_nan=False))
