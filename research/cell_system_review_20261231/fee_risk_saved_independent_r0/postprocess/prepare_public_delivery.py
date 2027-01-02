"""Read original review outputs, copy public bytes, and aggregate saved intervals only."""
import argparse
import base64
from fractions import Fraction
import gzip
import hashlib
import json
from pathlib import Path
import re
import zipfile

NAMES = ("RESULT_R0.json", "ACTION_CERTIFICATES_R0.json",
         "POLICY_WEALTH_REVIEW_R0.json", "ADJACENT_ROBUSTNESS_R0.json")

def ident(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def dump(path, obj):
    path.write_bytes((json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False,
                                allow_nan=False)+"\n").encode())

def sign_counts(values):
    out = {"positive_lower": 0, "negative_upper": 0, "exact_zero": 0, "unresolved_sign": 0}
    for v in values:
        lo, hi = map(int, v)
        assert lo <= hi
        out["positive_lower" if lo > 0 else "negative_upper" if hi < 0 else
            "exact_zero" if lo == hi == 0 else "unresolved_sign"] += 1
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    root, out = args.root.resolve(), args.output.absolute()
    out.mkdir(mode=0o700)
    attempt = root/"attempt_r0"
    assert not (attempt/"FAILURE.json").exists()
    final = json.loads((attempt/"FINAL.json").read_text())
    raw = {name: (attempt/name).read_bytes() for name in NAMES}
    for name, body in raw.items():
        assert ident(body) == final["result_files"][name]
        assert not any(token in body for token in
                       (b"/home/", b"/Users/", b"/workspace/", b"/tmp/", b"/hepta-", b"provision-key"))
        assert not re.search(rb"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", body)
    result, robust = json.loads(raw[NAMES[0]]), json.loads(raw[NAMES[3]])
    assert result["checks"]["failed"] == 0 and result["checks"]["total"] == 110125
    comparisons = tuple(result["records"][0]["comparisons"])
    aggregate = {n: sign_counts(r["comparisons"][n]["minimum_q128"] for r in result["records"])
                 for n in comparisons}
    truth = {n: sign_counts(r["comparisons"][n]["known_simulation_law_value_q128"]
                           for r in result["records"]) for n in comparisons}
    minimum = None
    per_fee = {}
    total_endpoints = 0
    for r in robust["records"]:
        fee = tuple(r["fee"])
        for neighbor in r["neighbors"]:
            if not neighbor["feasible"]:
                continue
            for side, v in enumerate(neighbor["endpoint_q128"]):
                total_endpoints += 1
                low = int(v[0])
                item = {"lower_q128": str(low), "word": r["word"], "fee": r["fee"],
                        "depth": r["depth"], "prefix": r["prefix"], "stored_action": r["stored_action"],
                        "neighbor": neighbor["neighbor"], "probability_endpoint": "minus_epsilon" if side == 0 else "plus_epsilon"}
                if minimum is None or low < int(minimum["lower_q128"]):
                    minimum = item
                if fee not in per_fee or low < int(per_fee[fee]["lower_q128"]):
                    per_fee[fee] = item
    assert minimum is not None and total_endpoints == 34100 and int(minimum["lower_q128"]) > 0
    margin = Fraction(int(minimum["lower_q128"]), 1 << 128)
    summary = {
        "schema": "hepta.fee-risk-independent.public-actual-summary.r0",
        "status": "passed_complete_saved_data_review",
        "scope": "post hoc independent integer-interval review of saved policies; not a new scientific replication",
        "original_execution": {"outer_exit_code": 0, "review_invocations": 1, "automatic_retries": 0,
            "output_capture": "complete original combined stdout/stderr tool stream; no fabricated separate streams",
            "FINAL_and_four_outputs": True, "all_original_input_source_runtime_guards": True,
            "FAILURE_absent": True, "raw_archive_full_CRC_SHA_and_local_byte_readback": True},
        "checks": result["checks"],
        "actual_counts": result["actual_counts"],
        "comparison_effective_domain_signs": aggregate,
        "comparison_known_simulation_law_signs": truth,
        "all_family_fee_rows": result["summary"],
        "log_arithmetic": result["log_arithmetic"],
        "conditional_neighbor_result": {"actions_certified": 8525, "actions_not_certified": 0,
            "neighbor_slots": 17050, "endpoint_values": total_endpoints,
            "probability_epsilon": robust["probability_epsilon"],
            "minimum_endpoint_margin": minimum,
            "minimum_exact_lower_natural_log_units": [str(margin.numerator), str(margin.denominator)],
            "minimum_approximation_for_display_only": float(margin),
            "minimum_per_fee": list(per_fee.values()),
            "original_conditions": robust["original_conditions"],
            "new_forecast_native_or_owner_qualification": False},
        "preserved_risk_budget": result["risk_budget"],
        "preserved_original_risk_facts": result["original_risk_facts"],
        "all_480_HOLD": True, "new_samples": 0, "new_fits": 0, "new_policy_selections": 0,
        "new_independent_risk_evidence": 0, "HIA_calls": 0, "owner_adoptions": 0,
        "nonfee_costs_measured": False, "nonfee_cost_upper": None, "future_uses": None,
        "execution_observation": result["execution_observation"],
        "wall_through_original_archive_readback_seconds":
            json.loads((attempt/"CUSTODY_RESULT.json").read_text())["wall_including_archive_readback_seconds"],
        "original_source_packet": {"git_blob": "12d423c318c83b69f613f5f00b24a50a2101d7a9",
            "bytes": 81331, "sha256": "e8506dcdb3f5b0237be7e9d87d0795b801305ed482440563033cd46b1365123d"},
        "original_output_files": {n: ident(b) for n, b in raw.items()},
        "limitations": result["limitations"],
    }
    dump(out/"PUBLIC_SUMMARY_R0.json", summary)
    manifest = {"schema": "hepta.fee-risk-independent.public-output-copy.r0",
                "copied_byte_for_byte_from_original_review": True,
                "files": {"original/"+n: ident(b) for n, b in raw.items()}}
    manifest_raw = (json.dumps(manifest, sort_keys=True, indent=2)+"\n").encode()
    zpath = out/"PUBLIC_NUMERICAL_OUTPUTS_R0.zip"
    with zipfile.ZipFile(zpath, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, body in list(("original/"+n, b) for n, b in raw.items())+[("MANIFEST.json", manifest_raw)]:
            zi = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o100644 << 16
            z.writestr(zi, body, compresslevel=9)
    with zipfile.ZipFile(zpath) as z:
        assert z.testzip() is None
        for n, b in raw.items():
            assert z.read("original/"+n) == b
    transport = {"schema": "hepta.fee-risk-independent.public-gzip-transport.r0",
                 "encoding": "gzip+base64; deterministic mtime=0; each decoded JSON equals original bytes",
                 "files": []}
    for n, b in raw.items():
        packed = gzip.compress(b, compresslevel=9, mtime=0)
        assert gzip.decompress(packed) == b
        transport["files"].append({"path": n, "original": ident(b), "gzip": ident(packed),
                                   "gzip_base64": base64.b64encode(packed).decode()})
    dump(out/"PUBLIC_OUTPUTS_TRANSPORT_R0.json", transport)
    print(json.dumps({"summary": ident((out/"PUBLIC_SUMMARY_R0.json").read_bytes()),
          "zip": ident(zpath.read_bytes()), "transport": ident((out/"PUBLIC_OUTPUTS_TRANSPORT_R0.json").read_bytes()),
          "effective_domain_signs": aggregate, "known_law_signs": truth,
          "minimum_neighbor_margin": summary["conditional_neighbor_result"]["minimum_exact_lower_natural_log_units"],
          "minimum_neighbor_approx_display_only": float(margin), "minimum_location": minimum,
          "source_or_scientific_module_imports": 0, "log_or_policy_recomputations": 0}, sort_keys=True))

if __name__ == "__main__":
    main()
