"""Recount actual peer callbacks, local certificates and fixed SHD matrix-free optimizers."""

from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
import json, subprocess, gzip, struct, tarfile, io
from statistics import median
from pathlib import Path

PIN = "a35a68359871462c6526982ac76f621de8af5f38"
P = "tools/hcsn/"
H = P + "hia_coupled_drift_20261225/"
R = P + "coupled_force_20261225/"
F = P + "coupled_fisher_contract_20261225/"
A = P + "strict_output_20261225/proper_logit_edit/matrix_free/"


def raw(path):
    return subprocess.check_output(["git", "--no-lazy-fetch", "show", PIN + ":" + path])


def get(path):
    s = raw(path)
    return json.loads(gzip.decompress(s) if path.endswith(".gz") else s)


def native():
    out = get(H + "ACTUAL_NATIVE_RESULT.json")
    vec = get(H + "EXPORTED_VECTORS.json")
    with tarfile.open(
        fileobj=io.BytesIO(raw(H + "NATIVE_EVIDENCE_V2.tar.gz")), mode="r:gz"
    ) as f:
        data = f.extractfile("MEASUREMENTS.json").read()
    assert sha256(data).hexdigest() == out["measurements"]["sha256"]
    rec = json.loads(data)
    assert len(vec["vectors"]) == 64 and len(rec["observations"]) == 70
    valid = {r["id"]: r for r in vec["vectors"]}
    by_type = Counter()
    trials = Counter()
    for i, (v, m) in enumerate(zip(vec["cases"], rec["observations"], strict=True)):
        assert (
            i == m["index"]
            and v["function"] == m["function"]
            and v["arguments"] == m["arguments"]
        )
        for method in (
            "candidate_vm",
            "baseline_vm",
            "candidate_native",
            "baseline_native",
        ):
            assert all(
                v["expected"][k] == m[method][k]
                for k in ("buffers", "values", "status")
            )
            trials[method] += 1
        if v["id"] in valid:
            r = valid[v["id"]]
            data = struct.unpack("<106d", bytes.fromhex(m["arguments"][0]["bytes_hex"]))
            assert (
                list(data[:5]) == r["fields"] and list(data[53:58]) == r["coefficients"]
            )
            value = 0.0
            for a, b in zip(data[:53], data[53:], strict=True):
                prod = float(Fraction(a) * Fraction(b))
                value = float(Fraction(value) + Fraction(prod))
            blob = struct.pack("<d", value)
            assert blob.hex() == r["independent_output_hex"]
            assert (
                sha256(blob).hexdigest()
                == m["candidate_native"]["buffers"][1]["sha256"]
            )
            by_type[r["method"]] += 1
        else:
            by_type["rejection"] += 1
    evaluation = get(H + "EVALUATION.json")
    return dict(
        calls=trials,
        recomputed=by_type,
        outcome=evaluation["outcome"],
        adopted=evaluation["adopted"],
        training=out["model_training_updates"],
        same_artifact=rec["candidate_artifact"] == rec["baseline_artifact"],
    )


def rust():
    ref = get(F + "VALIDATION.json")
    baseline = ref["tested_before_fix_sha256"]
    middle = ref["after_fix_sha256"]
    latest = ref["final_formatted_sha256"]
    assert len(latest) == 13 and all(
        sha256(raw(k)).hexdigest() == digest for k, digest in latest.items()
    )

    def count(a, b):
        return sum(a[k] != b[k] for k in a)

    return dict(
        files=len(latest),
        between_checks=count(baseline, middle),
        between_formatted=count(middle, latest),
        rerun=ref["tests_rerun_after_fix_or_fmt"],
        checks=ref["numeric_checks"],
    )


def local():
    left, right = [
        get(R + k + "/RESULTS_CPU3.json")["rows"]
        for k in ("rate_floor_edit", "candidate_then_bound")
    ]
    assert len(left) == len(right) == 20
    for a, b in zip(left, right, strict=True):
        assert a["design"] == b["design"]
    result = {}
    for key in ["fast_kkt", "scalar_dual", "slsqp"]:
        cases = [v["methods"][key] for v in right]
        stats = Counter(v["status"] for v in cases)
        gaps = []
        for row, x in zip(right, cases, strict=True):
            if x["status"] == "infeasible" or key == "slsqp":
                continue
            assert x["qualified"]
            assert (
                x["lower_bound"] <= x["upper_bound"]
                and x["upper_bound"] - x["lower_bound"] <= x["gap"] + 1.0e-14
            )
            gaps.append(x["gap"])
        regular = [
            v
            for v, b in zip(cases, right, strict=True)
            if b["design"]["category"] == "ordinary"
        ]
        result[key] = dict(
            status=stats,
            gaps=len(gaps),
            max_gap=max(gaps, default=None),
            ordinary=len(regular),
            median_evaluations=median(v["evaluation_completed"] for v in regular),
            median_seconds=median(v["end_to_end_seconds"] for v in regular),
        )
    return result


def matrix(part, size):
    data = get(A + part + "evidence/panel_result.json.gz")
    assert data["complete"] and len(data["records"]) == size
    results = defaultdict(list)
    same = defaultdict(set)
    arms = defaultdict(list)
    for r in data["records"]:
        assert not r["timed_out"] and r["exit_code"] == 0
        v = r["result"]
        k = (v["speaker"], v["shots"], v["protected"], v["level"])
        same[k].add((v["input_sha256"], v["base_sha256"]))
        arms[k].append(v["method"])
        report = v["audit"]
        assert not report["reverse_autodiff"] and report["fixed_features"]
        if report["converged"]:
            assert report["gap"] <= report["tolerance"] * max(1.0, abs(report["upper"]))
        stats = v["quality"]["common_query"]
        results[str(v["shots"]) + "_" + v["method"]].append(
            (
                report["status"],
                int(report["converged"]),
                v["cost"]["solve_seconds"],
                stats["n"],
                stats["hits"],
                v["audit"]["counters"]["target_projection"]["seconds"],
            )
        )
    assert len(same) == (24 if size == 36 else 6) and all(
        len(s) == 1 for s in same.values()
    )
    for key, items in arms.items():
        expected = (
            ["matrix_free_row", "matrix_free_batch"]
            if part
            else (["matrix_free", "dense"] if key[1] == 5 else ["matrix_free"])
        )
        assert sorted(items) == sorted(expected)
    record = {}
    for k, rows in results.items():
        status, yes, t, n, h, p = zip(*rows, strict=True)
        record[k] = dict(
            status=Counter(status),
            converged=sum(yes),
            n=len(yes),
            query=sum(n),
            hits=sum(h),
            seconds=sum(t),
            target_seconds=sum(p),
        )
    return record


def run():
    now, old = [
        json.loads(Path(k + "_census.json").read_text()) for k in ["sixth", "fifth"]
    ]
    assert now["matching_manifest_sha256"] == old["matching_manifest_sha256"]
    return dict(
        peer=PIN,
        unchanged_selection=True,
        native=native(),
        rust=rust(),
        local=local(),
        matrix=matrix("", 36),
        batch=matrix("batch_targets/", 12),
    )


if __name__ == "__main__":
    print(json.dumps(run(), indent=1, allow_nan=False))
