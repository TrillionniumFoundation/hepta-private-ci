"""Independent stdlib-only check of a saved necessary-outer separation.

Reads the original safetensors and NPY words, never the worker's compiled A/RHS,
and never imports or executes an archived program. No optimizer or model call.
"""
from fractions import Fraction
from pathlib import Path
import argparse
import ast
import hashlib
import io
import json
import math
import resource
import signal
import struct
import sys
import time
import zipfile


F = Fraction
PROTOCOL_SHA = "7315651d7b3fd7425e60d0d4a5d17b44b4aac35fc09301a9e85eaab54155c783"
CERT_SHA = "00c5043ec7b8ee9e40e86d6a1f79009ad8a4cd2e0217a4f7b6e0a8f103225ec2"
MARG_SHA = "636e587bdde9a013decb1bfcc9cdf599871b568885811bdefce1900c60eed27c"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def exact(x):
    return F(*x.as_integer_ratio())


def ratio(obj):
    return F(int(obj["numerator"]), int(obj["denominator"]))


def serialize(value):
    if isinstance(value, F):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {k: serialize(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [serialize(v) for v in value]
    return value


def enclosing_root(q):
    assert q >= 0
    denominator = 1 << 80
    floor_n = math.isqrt(q.numerator * denominator * denominator // q.denominator)
    lo = F(floor_n, denominator)
    hi = lo if lo * lo == q else F(floor_n + 1, denominator)
    assert lo * lo <= q <= hi * hi
    return lo, hi


def pinned(row):
    path = Path(row["path"])
    assert path.is_file() and not path.is_symlink()
    before = path.stat()
    raw = path.read_bytes()
    after = path.stat()
    assert (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) == (
        after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns
    )
    assert len(raw) == row["bytes"] and digest(raw) == row["sha256"]
    return raw


def npy_words(raw, kind, expected_shape):
    assert raw[:6] == b"\x93NUMPY"
    major, minor = raw[6:8]
    assert minor == 0 and major in (1, 2, 3)
    width = 2 if major == 1 else 4
    length = int.from_bytes(raw[8:8 + width], "little")
    header_end = 8 + width + length
    header = ast.literal_eval(raw[8 + width:header_end].decode("utf8" if major == 3 else "latin1"))
    assert not header["fortran_order"] and header["shape"] == expected_shape
    payload = raw[header_end:]
    count = math.prod(expected_shape)
    if kind == "f64":
        assert header["descr"] == "<f8" and len(payload) == count * 8
        values = [v[0] for v in struct.iter_unpack("<d", payload)]
        assert all(math.isfinite(v) for v in values)
        return values
    assert header["descr"] == ("|b1" if kind == "bool" else "|u1")
    assert len(payload) == count
    if kind == "bool":
        assert all(x in (0, 1) for x in payload)
    return list(payload)


def stored_tensors(raw):
    header_len = int.from_bytes(raw[:8], "little")
    assert 0 < header_len <= len(raw) - 8
    header = json.loads(raw[8:8 + header_len])
    body = raw[8 + header_len:]
    result = {}
    intervals = []
    for name, info in header.items():
        if name == "__metadata__":
            continue
        assert info["dtype"] == "F32"
        lo, hi = info["data_offsets"]
        assert 0 <= lo <= hi <= len(body)
        assert hi - lo == 4 * math.prod(info["shape"])
        block = body[lo:hi]
        result[name] = (info["shape"], [v[0] for v in struct.iter_unpack("<f", block)], block)
        intervals.append((lo, hi))
    cursor = 0
    for lo, hi in sorted(intervals):
        assert lo == cursor
        cursor = hi
    assert cursor == len(body)
    assert set(result) == {"network.w1", "network.b1", "network.w2", "network.b2"}
    return {name.removeprefix("network."): value for name, value in result.items()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--evidence", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
    resource.setrlimit(resource.RLIMIT_AS, (384 * 1024**2, 384 * 1024**2))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024**2, 4 * 1024**2))
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("root proof wall15")))
    signal.alarm(15)
    started, cpu = time.monotonic(), time.process_time()
    output = Path(args.output)
    output.mkdir(mode=0o700)
    protocol_raw = Path(args.protocol).read_bytes()
    assert digest(protocol_raw) == PROTOCOL_SHA
    protocol = json.loads(protocol_raw)
    inputs = {k: pinned(protocol["inputs"][k]) for k in ("combined2272", "BP4", "R")}
    evidence = Path(args.evidence)
    certificate_raw = (evidence / "EXACT_SEPARATION_CERTIFICATE.json").read_bytes()
    marg_raw = (evidence / "RAW_INEQUALITY_MARGINALS.npz").read_bytes()
    assert digest(certificate_raw) == CERT_SHA and digest(marg_raw) == MARG_SHA
    certificate = json.loads(certificate_raw)
    with zipfile.ZipFile(io.BytesIO(inputs["combined2272"])) as z:
        h = npy_words(z.read("hidden49.npy"), "f64", (2272, 49))
        scores = npy_words(z.read("BP4_q.npy"), "f64", (2272, 6))
        mask = npy_words(z.read("masks.npy"), "bool", (2272, 6))
        desired = npy_words(z.read("desired_actions.npy"), "u1", (2272,))
        saved_head = npy_words(z.read("reference_head.npy"), "f64", (4, 49))
    assert max(abs(x) for x in h) <= 1 and all(h[i * 49 + 48] == 1 for i in range(2272))
    # Every exact hidden word lies on the stated dyadic grid, independently of NumPy.
    assert all((exact(x) * (1 << 69)).denominator == 1 for x in h)
    bp4, reference = stored_tensors(inputs["BP4"]), stored_tensors(inputs["R"])
    assert all(bp4[k][2] == reference[k][2] for k in ("w1", "b1"))
    for model in (bp4, reference):
        assert model["w2"][0] == [4, 48] and model["b2"][0] == [4]
    parent_rows = [bp4["w2"][1][j * 48:(j + 1) * 48] + [bp4["b2"][1][j]] for j in range(4)]
    reference_rows = [reference["w2"][1][j * 48:(j + 1) * 48] + [reference["b2"][1][j]] for j in range(4)]
    assert [x for row in parent_rows for x in row] == saved_head
    p = [[exact(x) for x in row] for row in parent_rows]
    r = [[exact(x) for x in row] for row in reference_rows]
    fixed = sum((a - b)**2 for a, b in zip(p[3], r[3]))
    radius2 = F(16) - fixed
    assert radius2 > 0 and radius2 == ratio(certificate["remaining_Q_radius_squared"])
    with zipfile.ZipFile(io.BytesIO(marg_raw)) as z:
        marginals = npy_words(z.read("marginals.npy"), "f64", (5714,))
    unnormalized = [max(F(0), -exact(x)) for x in marginals]
    maximum = max(unnormalized)
    assert maximum > 0 and maximum == ratio(certificate["normalization_positive_maximum"])
    weights = [x / maximum for x in unnormalized]
    positive = [k for k, w in enumerate(weights) if w]
    assert positive == certificate["positive_indices"]
    assert [weights[k] for k in positive] == [ratio(x) for x in certificate["positive_weights"]]
    gamma = F(100, (1 << 53) - 100)
    normal = [F(0)] * 147
    rhs_sum = F(0)
    positive_rows = []
    row_index = fixed_count = changed_count = 0
    for i in range(2272):
        legal = [a for a in range(6) if mask[i * 6 + a]]
        w = desired[i]
        assert w in legal
        changed_count += max(legal, key=lambda a: scores[i * 6 + a]) != w
        for u in legal:
            if u == w:
                continue
            terms = [(a - 1, sign) for a, sign in ((w, 1), (u, -1)) if 1 <= a <= 3]
            gap = exact(scores[i * 6 + w]) - exact(scores[i * 6 + u])
            if not terms:
                assert gap > 0 if u < w else gap >= 0
                fixed_count += 1
                continue
            k = row_index
            row_index += 1
            if not weights[k]:
                continue
            hi = [exact(x) for x in h[i * 49:(i + 1) * 49]]
            old_l1 = r_l1 = center = F(0)
            for action, sign in terms:
                old_l1 += sum(abs(t) * abs(q) for t, q in zip(hi, p[action]))
                r_l1 += sum(abs(t) * abs(q) for t, q in zip(hi, r[action]))
                center += sign * sum(t * (a - b) for t, a, b in zip(hi, p[action], r[action]))
                for j, t in enumerate(hi):
                    normal[action * 49 + j] += sign * weights[k] * t
            _, row_support = enclosing_root(radius2 * len(terms) * sum(t * t for t in hi))
            rhs = center - gap - gamma * (old_l1 + r_l1 + row_support)
            rhs_sum += weights[k] * rhs
            positive_rows.append({"comparison": k, "state_position": i, "winner": w, "competitor": u,
                                  "weight": weights[k], "rhs": rhs})
    assert row_index == 5714 and fixed_count == 1814 and changed_count == 21
    assert len(positive_rows) == 99
    assert normal == [ratio(x) for x in certificate["summed_normal"]]
    norm2 = sum(x * x for x in normal)
    _, support = enclosing_root(radius2 * norm2)
    separation = rhs_sum - support
    assert norm2 == ratio(certificate["summed_normal_norm_squared"])
    assert rhs_sum == ratio(certificate["weighted_required_rhs"])
    assert support == ratio(certificate["ball_support_upper"])
    assert separation == ratio(certificate["exact_separation_margin"]) and separation > 0
    result = {
        "schema": "hepta.closed2272-outer-independent-stdlib-root-check.v1",
        "passed": True,
        "source_sha256": digest(Path(__file__).read_bytes()),
        "original_protocol_sha256": PROTOCOL_SHA,
        "certificate_sha256": CERT_SHA,
        "raw_marginals_sha256": MARG_SHA,
        "input_pins": {k: protocol["inputs"][k] for k in inputs},
        "all_row_identities_rebuilt": row_index,
        "fixed_terminal_comparisons_rechecked": fixed_count,
        "saved_argmax_rows_read": 2272,
        "changed_target_rows": changed_count,
        "positive_support_rows_rebuilt": len(positive_rows),
        "remaining_Q_radius_squared": radius2,
        "weighted_required_rhs": rhs_sum,
        "summed_normal_norm_squared": norm2,
        "ball_support_upper": support,
        "exact_separation_margin": separation,
        "approximate_margin_display_only": float(separation),
        "positive_rows": positive_rows,
        "new_solver_calls": 0,
        "new_Actor_DP_forward_backward_native_candidates": 0,
        "archived_source_executed": False,
        "worker_compiled_matrix_or_RHS_read": False,
        "scope": "Same 2272 fixed labels/H/B and original full196 L2-to-R<=4, qualified original arithmetic. No claim about changed B/body, unbounded Q, alternative labels, or global NDU.",
        "CPU_seconds": time.process_time() - cpu,
        "wall_seconds": time.monotonic() - started,
        "maxrss_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    }
    raw = (json.dumps(serialize(result), ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with (output / "RESULT.json").open("xb") as f:
        f.write(raw)
    signal.alarm(0)
    print(json.dumps({"passed": True, "result_sha256": digest(raw), "result_bytes": len(raw),
                      "margin_display": float(separation), "positive_rows": len(positive_rows),
                      "CPU_seconds": result["CPU_seconds"], "wall_seconds": result["wall_seconds"],
                      "maxrss_KiB": result["maxrss_KiB"], "new_solvers": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
