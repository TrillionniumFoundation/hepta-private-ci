"""Verify saved financial fields and interval arithmetic; no model imports or solves."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import struct
import tarfile
import time
import uuid
from fractions import Fraction as F

ARCHIVE_SHA = "aadc65666f75cf4d0114244861e10664e2dd18991f710810ce80d3c7ab94d41f"
RESULT_SHA = "946c70a33d61486b80d9a9dfef6579de300dbeb88cdb010da6f9c7582d99f105"

def main():
    p = argparse.ArgumentParser()
    p.add_argument("archive")
    p.add_argument("report")
    args = p.parse_args()
    start = time.monotonic()
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    source = Path(__file__).read_bytes()
    checks = []
    def check(name, passed):
        checks.append({"name": name, "passed": bool(passed)})
        if not passed:
            raise AssertionError(name)
    archive = Path(args.archive).read_bytes()
    report = {"schema": "hepta.hcsn.r15.saved-field-arithmetic-review.v1",
              "execution_id": str(uuid.uuid4()), "model_imports": 0,
              "scientific_calls": 0, "ODE": 0, "LP": 0, "new_data": 0,
              "source_sha256": hashlib.sha256(source).hexdigest(),
              "archive_sha256": hashlib.sha256(archive).hexdigest(),
              "checks": checks, "fields": [], "failures": []}
    try:
        check("archive_identity", report["archive_sha256"] == ARCHIVE_SHA)
        with tarfile.open(args.archive, "r:gz") as tar:
            members = tar.getmembers()
            check("only_unique_regular_members",
                  all(m.isfile() for m in members)
                  and len({m.name for m in members}) == len(members) == 41)
            data = {}
            for member in members:
                body = tar.extractfile(member).read()
                check("member_size:" + member.name, len(body) == member.size)
                data[member.name] = body
        result_raw = data["run/science/RESULTS.json"]
        check("result_identity", hashlib.sha256(result_raw).hexdigest() == RESULT_SHA)
        r = json.loads(result_raw)
        check("thirteen_declared_gates", len(r["checks"]) == 13 and all(r["checks"].values()))
        check("fixed_solves_steps", r["budget"]["counts"]["solves"] == 4
              and r["budget"]["counts"]["steps"] == 349)
        check("no_training_or_new_financial_calls", all(r[k] == 0 for k in
              ("BP_calls", "gradient_descent_steps", "optimizer_calls",
               "new_raw_HX_evaluations", "new_stochastic_paths", "old_R14_ODE_calls")))
        all_fields = []
        for case in r["editing"]["cases"]:
            target_C = F(case["target_C"])
            check("true_root_distance:C" + str(case["index"]),
                  F(case["proposal"]["true_root_distance_upper"]) <= F(1, 10**10))
            for fmt in case["formats"]:
                for field in fmt["fields"]:
                    name = field["write"]["name"]
                    found = [v for k, v in data.items() if k.endswith("/" + name)]
                    check("unique_field:" + name, len(found) == 1)
                    raw = found[0]
                    check("field_exact_bytes:" + name, raw.hex() == field["actual_bytes_hex"]
                          and len(raw) == field["write"]["bytes"]
                          and hashlib.sha256(raw).hexdigest() == field["write"]["sha256"])
                    theta_float, scale_float = struct.unpack("<dd" if fmt["format"] == "F64" else "<ff", raw)
                    theta, scale = F(theta_float), F(scale_float)
                    check("field_decode:" + name, theta == F(field["vartheta"])
                          == F(fmt["actual_theta"]) and scale == F(field["scale"]))
                    obs = field["observation"]
                    check("observation_uses_actual_field:" + name,
                          F(obs["scale"]) == scale and F(obs["shape"]["vartheta"]) == theta)
                    mlo, mhi = map(F, obs["shape"]["m"])
                    vlo, vhi = map(F, obs["shape"]["v"])
                    h = F(obs["refractory"])
                    check("positive_domains:" + name, 0 < mlo <= mhi
                          and 0 < vlo <= vhi and scale > 0 and h == F(1, 5))
                    tmlo, tmhi = scale*mlo+h, scale*mhi+h
                    exact = {
                        "C": (vlo/mhi**2, vhi/mlo**2),
                        "rate": (1/tmhi, 1/tmlo),
                        "Fano": (scale**2*vlo/tmhi**2, scale**2*vhi/tmlo**2)}
                    target_rate = F(field["target_rate"])
                    target_fano = F(field["target_Fano"])
                    check("physical_target:" + name, target_fano == target_C*(1-h*target_rate)**2)
                    targets = {"C": target_C, "rate": target_rate, "Fano": target_fano}
                    gate = F(1, 10**9 if fmt["format"] == "F64" else 10**7)
                    check("fixed_gate:" + name, F(field["absolute_gate"]) == gate)
                    verified = {}
                    for key in ("C", "rate", "Fano"):
                        saved = obs["shape"]["C"] if key == "C" else obs[key]
                        lo, hi = map(F, saved)
                        check("rational_enclosure:" + name + ":" + key,
                              lo <= exact[key][0] <= exact[key][1] <= hi)
                        error = max(abs(lo-targets[key]), abs(hi-targets[key]))
                        check("reported_error:" + name + ":" + key,
                              F(field["errors_upper"][key]) >= error)
                        check("actual_gate:" + name + ":" + key, error <= gate)
                        verified[key] = str(error)
                    check("qualified_flags:" + name, field["individual_pass"]
                          and field["global_qualified"] and field["qualified_for_this_panel"])
                    report["fields"].append({"name": name, "format": fmt["format"],
                         "target_C": str(target_C), "target_rate": str(target_rate),
                         "exact_endpoint_error": verified, "actual_bytes_hex": raw.hex()})
                    all_fields.append(name)
        check("all_eighteen_fields", len(all_fields) == len(set(all_fields)) == 18
              and r["global_fields_qualified"] == 18)
        check("science_time_gate", r["scientific_seconds_through_final_checks"] <= 120)
        check("source_unchanged", Path(__file__).read_bytes() == source)
        report["accepted"] = True
    except Exception as exc:
        report["accepted"] = False
        report["failures"].append({"type": type(exc).__name__, "message": str(exc)})
    report["elapsed_seconds"] = time.monotonic()-start
    report["resources"] = {"affinity": sorted(os.sched_getaffinity(0)),
                           "AS_bytes": 128 << 20, "CPU_soft_hard": [20, 25],
                           "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    Path(args.report).write_text(json.dumps(report, ensure_ascii=True, sort_keys=True)+"\n")
    print(json.dumps({"accepted": report["accepted"], "checks": len(checks),
                      "fields": len(report["fields"]), "elapsed_seconds": report["elapsed_seconds"],
                      "failures": report["failures"]}))
    return 0 if report["accepted"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
