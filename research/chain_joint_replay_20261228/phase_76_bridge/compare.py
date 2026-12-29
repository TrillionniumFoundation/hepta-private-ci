"""Join the live native consumer output to the v2 package or check its retained projection."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BEFORE = "082544957ad3707e6afe7b6a4581553c7a722be0cf70706bbffcfabb6a793ae7"
AFTER = "0521b016159b7c7151034b6ba98781c9b4b06f5f280bbd680bc9832a9c9048f4"
CASES = "537b5d7b3b1d36dec5f2971cb387f66f1a9ad1ca53f44ae5ba94695f4f45a6ca"
DIFFER = ["complete_input_digest", "projection_digest", "request_encoder_digest"]


def need(ok, name):
    if not ok:
        raise ValueError(name)


def enc(x):
    return json.dumps(x, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def pin(raw):
    return hashlib.sha256(raw).hexdigest()


def checked(path, digest):
    raw = path.read_bytes()
    need(pin(raw) == digest, path.name)
    return json.loads(raw)


def project(a, b, repeat):
    left = checked(a, BEFORE)
    right = checked(b, AFTER)
    need(b.read_bytes() == repeat.read_bytes(), "same stdout")
    rows = []
    for run in (left, right):
        need(run["passed"] and len(run["checks"]) == 45 and all(c["passed"] for c in run["checks"]),
             "native checks")
        need(len(run["rows"]) == 16, "consumer rows")
    for old, new in zip(left["rows"], right["rows"]):
        tiny = new["case"] == "fresh_tiny"
        need(old["case"] == ("fresh_tiny" if tiny else "saved_0p1b"), "legacy identity")
        need(old["row"] == new["row"] and old["projection"] == new["projection"], "pairing")
        x = old["output"]
        y = new["output"]
        changed = sorted(k for k in x if x[k] != y[k])
        need(x.keys() == y.keys() and changed == ([] if tiny else DIFFER), "context-sensitive identity")
        need(x["features_q24"] == y["features_q24"] == y["echo_q24"] and len(y["features_q24"]) == 4,
             "projection feature")
        need(y["negate_q24"] == [-v for v in y["features_q24"]], "second head")
        need(y["cache_entries"] == y["encode_attempts"] == y["projection_attempts"] == 1 and
             y["borrowed_authority_deny_all"] and y["shared_allocation"], "local only")
        need(old["maximum_f32_error"] == new["maximum_f32_error"], "same error")
        rows.append(dict(case=new["case"], projection=new["projection"], row=new["row"],
                         context_changes=changed, max_error=new["maximum_f32_error"],
                         q24_sha256=pin(enc(y["features_q24"])), previous=pin(enc(x)), current=pin(enc(y))))
    return dict(rows=rows, previous=BEFORE, current=AFTER, repeat=AFTER, native_checks_per_run=45,
                rows_per_fixture=8, source_change_only=True, new_forward_events=0, production=False)


def verify():
    parser = argparse.ArgumentParser()
    parser.add_argument("--session", type=Path, default=HERE.parent / "phase_71_session" / "receipt.json")
    parser.add_argument("--bundle", type=Path)
    parser.add_argument("--runs", type=Path)
    args = parser.parse_args()
    need(bool(args.runs) == bool(args.bundle), "original bundle and consumer output directory together")
    cmd = [sys.executable, "-IBO" if sys.flags.optimize else "-IB", str(HERE / "verify.py"),
           "--session", str(args.session)]
    if args.runs:
        cmd += ["--bundle", str(args.bundle), "--native-stdout", str(args.runs / "v2.out")]
    report = json.loads(subprocess.check_output(cmd, cwd=HERE))
    need(report["cases"] == CASES and report["prior_receipt_read"], "original session")
    actual = checked(HERE / "native_check.json", "eeda5a0f985e91fd8e625678c1d2d8ac98376cb3d0c983ce1c32e9501f8146c9")
    need(actual["cases"] == report["cases"] and actual["bundle"] == report["bundle"] and
         actual["integer_values_rechecked"] == 64 and actual["native_stdout_compared"], "retained check")
    summary = json.loads((HERE / "rows.json").read_bytes())
    if args.runs:
        need(report == actual and summary == project(*(args.runs / x for x in ("v1.out", "v2.out", "v2repeat.out"))),
             "full native recheck")
    need(summary["previous"] == BEFORE and summary["current"] == summary["repeat"] == AFTER and
         summary["native_checks_per_run"] == 45 and not summary["production"] and summary["new_forward_events"] == 0,
         "native evidence scope")
    expected = {(case, projection, i) for case in ("fresh_tiny", "saved_0p1b_v2")
                for projection in ("old", "new") for i in range(4)}
    observed = summary["rows"]
    need(len(observed) == 16 and {(r["case"], r["projection"], r["row"]) for r in observed} == expected, "roster")
    for r in observed:
        tiny = r["case"] == "fresh_tiny"
        need(r["context_changes"] == ([] if tiny else DIFFER) and (r["previous"] == r["current"]) == tiny,
             "identity split")
        need(all(len(bytes.fromhex(r[k])) == 32 for k in ("q24_sha256", "previous", "current")), "digest")
    for name, maximum in actual["native_maximum_errors"].items():
        need(max(r["max_error"] for r in observed if r["case"] == name) == maximum, "maximum")
    return dict(session_rechecked=True, original_outputs_rechecked=bool(args.runs), paired_rows=len(observed),
                distinct_v2_identities=sum(r["previous"] != r["current"] for r in observed),
                recorded_numeric_matches=64, checks_per_run=45, historical_replays=3,
                source_only=True, new_user_tasks=0, new_model_executions=0, production=False)


if __name__ == "__main__":
    print(enc(verify()).decode())
