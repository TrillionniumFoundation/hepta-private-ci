"""Pure synthetic gate logic checks; no saved candidate/head/cache is opened."""
import copy
import hashlib
import json
import math
from pathlib import Path
from datetime import datetime, timezone
import time
import gate_logic

ROOT = Path(__file__).resolve().parent


def run():
    manifest = json.loads((ROOT / "FROZEN_MANIFEST.json").read_text())
    for item in manifest["files"]:
        assert hashlib.sha256((ROOT / item["path"]).read_bytes()).hexdigest() == item["sha256"]
    output = ROOT / "tiny_gate_0001"
    output.mkdir(exist_ok=False)
    start = time.perf_counter()
    protocol = json.loads((ROOT / "GATE_PROTOCOL.json").read_text())
    integrity = {name: True for name in gate_logic.REQUIRED_INTEGRITY}
    replays = {}
    for mode in protocol["modes"]:
        replays[mode["name"]] = {
            "target": {"rows": 8, "candidate_correct": 8,
                       "candidate_min_target_margin": mode["min_target_margin"]},
            "protection": {"rows": 32, "argmax_changes": 0,
                           "max_abs_logit_change": mode["max_protected_change"]},
            "fit": {"rows": 256, "articles": 128, "mean_nll_change": 0.0,
                    "worst_quarter_article_cvar_nll_change": 0.0,
                    "mean_kl_parent_candidate": 0.01}}
    base = gate_logic.qualify(replays, protocol, integrity)
    assert base["eligible"] is True
    records = [{"name": "all_exact_boundaries_pass", "passed": True}]
    fields = (
        ("target", "rows", 9), ("protection", "rows", 33),
        ("fit", "rows", 255), ("fit", "articles", 127),
        ("target", "candidate_correct", 7),
        ("protection", "argmax_changes", 1),
        ("fit", "mean_nll_change", math.nextafter(0.0, math.inf)),
        ("fit", "worst_quarter_article_cvar_nll_change", math.nextafter(0.0, math.inf)),
        ("fit", "mean_kl_parent_candidate", math.nextafter(0.01, math.inf)))
    for mode in protocol["modes"]:
        mode_fields = fields + (
            ("target", "candidate_min_target_margin", math.nextafter(mode["min_target_margin"], -math.inf)),
            ("protection", "max_abs_logit_change", math.nextafter(mode["max_protected_change"], math.inf)))
        for panel, field, value in mode_fields:
            modified = copy.deepcopy(replays)
            modified[mode["name"]][panel][field] = value
            result = gate_logic.qualify(modified, protocol, integrity)
            assert result["eligible"] is False
            records.append({"name": mode["name"] + "." + field, "passed": True,
                            "changed_value": value})
    for name in integrity:
        modified = dict(integrity, **{name: False})
        assert gate_logic.qualify(replays, protocol, modified)["eligible"] is False
        records.append({"name": name + "_false_rejected", "passed": True})
    for value in (math.nan, math.inf, -math.inf):
        modified = copy.deepcopy(replays)
        modified["saved_f32"]["fit"]["mean_nll_change"] = value
        result = gate_logic.qualify(modified, protocol, integrity)
        assert result["eligible"] is False
        json.dumps(result, allow_nan=False)
        records.append({"name": "nonfinite_" + repr(value), "passed": True})
    wrong_type = dict(integrity, parent_file_unchanged="True")
    assert gate_logic.qualify(replays, protocol, wrong_type)["eligible"] is False
    records.append({"name": "string_boolean_rejected", "passed": True})
    missing = dict(integrity)
    del missing["parent_file_unchanged"]
    try:
        gate_logic.qualify(replays, protocol, missing)
    except ValueError:
        records.append({"name": "missing_integrity_rejected", "passed": True})
    else:
        raise AssertionError("missing integrity was accepted")
    modified = copy.deepcopy(replays)
    for mode in protocol["modes"]:
        modified[mode["name"]]["old_diagnostic"] = {
            "mean_nll_change": 1e100, "worst_quarter_article_cvar_nll_change": 1e100}
    assert gate_logic.qualify(modified, protocol, integrity) == base
    records.append({"name": "diagnostic_metrics_do_not_change_eligibility", "passed": True})
    result = {"schema": "hepta.fit-risk-saved-gate.tiny.v1", "passed": True,
              "checks": records, "count": len(records), "real_replays": 0,
              "real_candidate_reads": 0, "head_loads": 0,
              "completed_utc": datetime.now(timezone.utc).isoformat(),
              "wall_seconds": time.perf_counter()-start,
              "source_manifest_sha256": hashlib.sha256((ROOT / "FROZEN_MANIFEST.json").read_bytes()).hexdigest()}
    (output / "result.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"passed": True, "count": len(records), "result": str(output / "result.json")}))


if __name__ == "__main__":
    run()
