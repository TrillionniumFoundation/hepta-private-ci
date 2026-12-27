"""Check the complete public export; no science or private target-source replay.

The separate 306 MB private science archive stays on ROG. Its independent full
admission is retained inside this export. This reader validates the public ZIP,
its exact published source, and the unchanged primary result links.
"""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def save(path, obj):
    raw = (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2,
                      allow_nan=False) + "\n").encode()
    with path.open("xb") as f:
        f.write(raw)
    return pin(raw)

def main(package, frozen, output):
    mr = (package / "PUBLICATION_MANIFEST.json").read_bytes()
    ar = (package / "public_originals_v1.zip").read_bytes()
    assert pin(mr) == {"bytes": 20951, "sha256": "671e6f47329491460137f3e51edaee2c1aa7c7c8ac358a5c1d97ed2ff12f141f"}
    assert pin(ar) == {"bytes": 648798, "sha256": "f2d2e24906558c36bbe9fc9a79928e9bb347af63c873c11514d26d337640fb6b"}
    m = json.loads(mr)
    raw = {}
    with zipfile.ZipFile(package / "public_originals_v1.zip") as z:
        names = z.namelist()
        assert len(names) == len(set(names)) == m["member_count"] == 43
        assert set(names) == set(m["members"])
        for n in names:
            assert not Path(n).is_absolute() and ".." not in Path(n).parts
            raw[n] = z.read(n)
            assert pin(raw[n]) == m["members"][n]
            assert raw[n] == (package / "originals" / n).read_bytes()
    assert sum(map(len, raw.values())) == m["uncompressed_bytes"] == 5104596
    source_names = sorted(n for n in raw if n.startswith("frozen_source/"))
    for n in source_names:
        assert raw[n] == (frozen / n.removeprefix("frozen_source/")).read_bytes()
    read = lambda n: json.loads(raw[n])
    pub = read("actual/PUBLIC_METRICS.json")
    score = read("actual/SCORING_RETURN.json")
    result = read("actual/RESULT.json")
    process = read("actual/PROCESS.json")
    adm = read("admission/RESULT.json")
    receipt = read("actual/ARTIFACT_RECEIPT.json")
    saved = read("actual/SAVED_SCORING_READBACK.json")
    for obj in (pub, score, result, process, adm, receipt, saved):
        assert obj["passed"] is True
    assert process["error"] is None and not process["finalization_errors"]
    assert receipt["error"] is None and not receipt["finalization_errors"]
    assert result["study"] == score
    assert pub["matrix"] == score["matrix"]
    assert adm["complete_normal_source_environment_and_both_archives"]["whole_source_environment_normal_and_both_archives_verified"] is True
    for key, name in (("original_result", "actual/RESULT.json"), ("public_metrics", "actual/PUBLIC_METRICS.json"), ("scoring_return", "actual/SCORING_RETURN.json")):
        assert pin(raw[name]) == {k: adm[key][k] for k in ("bytes", "sha256")}
    assert adm["normal_job_id"] == "1a2b9143004-49c7-e91"
    assert pub["static_selection_performed"] is False
    assert pub["private_raw_targets_or_payloads_included"] is False
    assert score["static_selection_or_automatic_adoption"] is False
    assert score["named_calls"] == saved["named_calls"] == 2673
    assert len(saved["phases"]) == 16 and saved["qualified_row_scores"] == 14
    native = read("exports/NATIVE_CALLBACKS.json")
    assert native["callbacks"] == 161 and len(native["sessions"]) == 7
    assert sum(len(s["callbacks"]) for s in native["sessions"]) == 161
    ag = pub["aggregate"]
    assert ag["primary_metric"] == "machine_raw_log_external_CE"
    assert ag["context_weights_exact"] == ["1/8"] * 4 + ["1/6"] * 3
    candidates = {}
    fields = ("external_CE", "recursive_NDU", "external_CE_row_values", "recursive_NDU_row_values", "main_static_mask")
    for owner in ("joint", "direct"):
        a = ag["candidates"][owner]
        b = score["aggregate"]["candidates"][owner]
        for k in fields:
            assert a[k] == b[k]
        for i, row in enumerate(pub["rows"]):
            assert row["candidates"][owner]["external_CE"] == a["external_CE_row_values"][i]
            assert row["candidates"][owner]["recursive_NDU"] == a["recursive_NDU_row_values"][i]
        candidates[owner] = {k: a[k] for k in fields}
    assert candidates["direct"]["main_static_mask"] == 15
    assert candidates["joint"]["main_static_mask"] is None
    delta = candidates["joint"]["external_CE"] - candidates["direct"]["external_CE"]
    assert delta == ag["joint_external_CE_minus_direct_static15"]
    summary = {"schema": "ndu.new7.S.root-readable-primary-summary.v1", "original_primary_F64_values_unchanged": True,
               "source_public_metrics": pin(raw["actual/PUBLIC_METRICS.json"]),
               "primary_metric": ag["primary_metric"], "inverse_risk_temperature": ag["inverse_risk_temperature"],
               "episodes": [r["episode_id"] for r in pub["rows"]], "context_weights_exact": ag["context_weights_exact"],
               "candidates": candidates, "joint_minus_direct": delta, "matrix": pub["matrix"], "process": process,
               "full_science_archive": receipt["science_archive"]["archive_record"],
               "full_control_archive": receipt["control_archive"]["archive_record"],
               "target_based_selection_or_adoption": False, "new_science_calls": 0}
    sp = save(output / "PRIMARY_RESULTS.json", summary)
    proof = {"schema": "ndu.new7.S.root-publication-readback.v1", "passed": True,
             "archive": pin(ar), "manifest": pin(mr), "members_full_SHA_CRC_EOF": 43,
             "complete_uncompressed_bytes": 5104596,
             "frozen_source_files_equal_pre_S_publication": source_names,
             "primary_result_links_and_14_row_values_verified": True,
             "full_private_archive_read_here": False,
             "upstream_independent_full_admission": pin(raw["admission/RESULT.json"]),
             "readable_summary": sp, "root_reader": pin(Path(__file__).read_bytes()),
             "new_model_native_codec_scoring_target_source_calls": 0}
    save(output / "ROOT_PUBLIC_READBACK.json", proof)
    print(json.dumps(proof, ensure_ascii=False, sort_keys=True))

if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("usage: root_public_readback.py PUBLIC_PACKAGE FROZEN_SOURCE OUTPUT")
    main(*(Path(p) for p in sys.argv[1:]))
