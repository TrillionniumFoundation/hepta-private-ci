"""Only saved-byte arithmetic; no Torch, model or native calls."""
import hashlib
import json
from pathlib import Path
import struct
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
Q = 1 << 24


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(name):
    return json.loads((HERE / name).read_text())


def words(raw):
    return [round(struct.unpack("<f", struct.pack("<I", b))[0] * Q) for b in raw]


def rne(total):
    whole, remainder = divmod(abs(total), Q)
    whole += int(remainder > Q // 2 or remainder == Q // 2 and whole % 2 == 1)
    return -whole if total < 0 else whole


def main():
    result, execution, producer = (load(p) for p in
        ("native_qualification/stdout.json", "native_qualification/EXECUTION.json", "fixtures/PRODUCER.json"))
    cases = load("fixtures/CASES.json")["cases"]
    checks = dict(reported_45_checks=len(result["checks"]) == 45 and all(r["passed"] for r in result["checks"]),
        stdout_pin=sha(HERE / "native_qualification/stdout.json") == execution["stdout_sha256"],
        cases_pin=sha(HERE / "fixtures/CASES.json") == execution["cases_sha256"] == producer["cases_sha256"],
        sources_173_unchanged=len(execution["source_before"]) == 173 and execution["source_before"] == execution["source_after"],
        producer_sources=all(sha(ROOT / p) == v for p, v in producer["source"].items()),
        tiny7_large0=producer["fresh_body_forward_events"] == producer["fresh_session_ledger"]["forward_events"] == 7
            and producer["session_work"]["forward_event_attempts"] == 7 and producer["large_body_forward_events"] == 0)
    sources = {p: v for p, v in execution["source_before"].items() if p != "codex-rs/Cargo.toml"}
    mismatch = [p for p, v in sources.items() if not (ROOT / p).is_file() or sha(ROOT / p) != v]
    checks["172_local_sources_match"] = len(sources) == 172 and not mismatch
    observed = {(r["case"], r["projection"], r["row"]): r for r in result["rows"]}
    checks["16_distinct_rows"] = len(observed) == len(result["rows"]) == 16
    maximum, shapes = 0., []
    for case in cases:
        path = HERE / "fixtures" / case["frame_path"]
        checks[case["name"] + "_frame_pin"] = sha(path) == case["frame_sha256"]
        frame = json.loads(path.read_text())
        width = frame["context"]["width"]
        hidden = words(frame["hidden"])
        shapes.append(dict(case=case["name"], width=width))
        with np.load(HERE / "fixtures" / (case["name"] + ".ACTUAL.npz"), allow_pickle=False) as saved:
            for spec in case["projections"]:
                path = HERE / "fixtures" / spec["path"]
                checks[case["name"] + "_" + spec["name"] + "_projection_pin"] = sha(path) == spec["sha256"]
                projection = json.loads(path.read_text())
                w, bias = words(projection["weights"]), words(projection["bias"])
                for row in range(4):
                    h = hidden[row * width:(row + 1) * width]
                    expected = [rne(sum(h[k] * w[j * width + k] for k in range(width))) + bias[j] for j in range(4)]
                    actual = observed[(case["name"], spec["name"], row)]
                    o = actual["output"]
                    ref = np.asarray(spec["expected_f32"][row])
                    error = float(np.max(np.abs(np.asarray(expected, dtype=np.float64) / Q - ref)))
                    maximum = max(maximum, error)
                    checks[f"{case['name']}_{spec['name']}_{row}_projection"] = (
                        expected == o["features_q24"] == spec["expected_q24"][row]
                        and o["echo_q24"] == expected and o["negate_q24"] == [-v for v in expected]
                        and error == actual["maximum_f32_error"] and error <= .0002
                        and np.array_equal(ref, saved[spec["name"] + "_ACT"][row])
                        and o["encode_attempts"] == o["projection_attempts"] == o["cache_entries"] == 1
                        and all(o[k] for k in ("shared_allocation", "borrowed_authority_deny_all",
                            "rejected_revoked_access", "rejected_stale_lease", "rejected_wrong_head_generation")))
    report = dict(passed=all(checks.values()), checks=checks, maximum_f32_error_recomputed=maximum,
        complete_projected_rows=16, shapes=shapes, mismatched_local_sources=mismatch,
        generated_workspace_excluded="173 before/after equal; 172 local matches; generated Cargo.toml is not production workspace",
        identities={"script":sha(Path(__file__)), "stdout":sha(HERE / "native_qualification/stdout.json"),
                    "execution":sha(HERE / "native_qualification/EXECUTION.json"), "producer":sha(HERE / "fixtures/PRODUCER.json")},
        new_model_calls=0, new_native_calls=0, training_calls=0)
    with (HERE / "SAVED_MATH_REVIEW.json").open("x") as stream:
        json.dump(report, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(dict(passed=report["passed"], checks=len(checks), maximum_error=maximum, mismatches=mismatch)))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
