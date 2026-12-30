"""Root byte/AST closure only. This file never imports project modules."""
from pathlib import Path, PurePosixPath
import ast
import hashlib
import json
import zipfile

BASE = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pin(path):
    b = path.read_bytes()
    return {"bytes": len(b), "sha256": digest(b)}


def frozen_source(root, archive, manifest_sha, count, ast_count):
    mp = root / "SOURCE_MANIFEST.json"
    mb = mp.read_bytes()
    assert digest(mb) == manifest_sha
    mf = json.loads(mb)
    files = mf["files"]
    assert len(files) == count
    actual = {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
    expected = set(files) | {"SOURCE_MANIFEST.json"}
    assert actual == expected, (len(actual), len(expected))
    parsed = []
    for name, identity in files.items():
        rel = PurePosixPath(name)
        assert not rel.is_absolute() and ".." not in rel.parts
        p = root / name
        assert not p.is_symlink() and pin(p) == identity
        if name.endswith(".py"):
            ast.parse(p.read_bytes(), filename=name)
            parsed.append(name)
    assert len(parsed) == ast_count
    with zipfile.ZipFile(archive) as z:
        assert len(z.infolist()) == len(expected)
        assert set(z.namelist()) == expected
        assert z.testzip() is None
        for item in z.infolist():
            assert not item.is_dir()
            assert z.read(item) == (root / item.filename).read_bytes()
    return {"manifest": pin(mp), "archive": pin(archive),
            "payload_count": count, "zip_members": count + 1,
            "all_AST_count": len(parsed), "full_byte_closure": True,
            "project_imports": 0, "candidate_function_calls": 0}


def main():
    v2 = BASE / "repo_audit/joint_target_free_saved_diagnostics_v2"
    v2d = v2.with_name(v2.name + "_delivery")
    vm = frozen_source(v2, v2d / "SOURCE_ORIGINALS.zip",
                       "4eb211399a0d5702662006f42215500a5fcda42e1223da4483551649937b4957",
                       77, 44)
    vh = json.loads((v2d / "HANDOFF.json").read_text())
    v1 = v2.with_name("joint_target_free_saved_diagnostics_v1")
    for name in vh["unchanged_V1_active"]:
        assert (v2 / name).read_bytes() == (v1 / name).read_bytes()
    assert len(vh["unchanged_V1_active"]) == 11
    active = sorted(str(p.relative_to(v2)) for p in (v2 / "source").glob("*.py"))
    assert len(active) == 17
    assert set(active) == set(vh["unchanged_V1_active"] + vh["changed_V1_active"] + vh["new_active"])
    assert vh["diagnostic_actual"] is None and not any(vh["review_flags"].values())
    review = json.loads((v2d / "ROOT_REVIEW.template.json").read_text())
    assert review["actual_execution"] is None and review["passed"] is False
    for name in vh["review_flags"]:
        assert review[name] is False
    for name, seconds, memory, suffix in (
        ("NORMAL_REQUEST.template.json", 16500, 8 << 30, "-first"),
        ("NORMAL_METADATA_REQUEST.template.json", 90, 512 << 20, "-prepare-normal-first"),
    ):
        normal = json.loads((v2d / name).read_text())
        assert normal["host"] == "desktop" and normal["timeout_seconds"] == seconds
        assert normal["memory_max_bytes"] == memory and normal["nice"] == 15
        assert normal["cpu_quota_percent"] == 100
        assert normal["idempotency_key"] == "ndu-joint-target-free-saved-diagnostics-29c21622-v2" + suffix
        assert normal["args"].count(None) == (3 if suffix == "-first" else 4)
    vm.update({"status": "ROOT_SOURCE_REVIEW_PASSED_ACTUAL_INPUT_PENDING",
               "active_modules_full_read_by_root": active,
               "full_theory_root_read": pin(v2 / "THEORY_ZH.md"),
               "unchanged_prior_full_read_modules": vh["unchanged_V1_active"],
               "source_only_not_scientific_result": True,
               "actual_complete_f4_archive": None, "installed_source": None,
               "dispatch_authorized_by_this_report": False})

    fm = BASE / "ndu_theory/fixed_task_joint_initial_profile_v1r1/source_package"
    fmd = BASE / "ndu_theory/fixed_task_joint_initial_profile_v1r1_delivery"
    fr = frozen_source(fm, fmd / "SOURCE_ORIGINALS.zip",
                       "473a905213f93e0a7ba8ba12ca5b03360eda74fab61cf4e6169e030954e16904",
                       1001, 417)
    parent = BASE / "runtime_hia/encoder_joint_initial_source_v1/source_package"
    pm = json.loads((parent / "SOURCE_MANIFEST.json").read_text())
    assert digest((parent / "SOURCE_MANIFEST.json").read_bytes()) == "f4cb89f7522f49060332c1ef4b922f842409444d7af86f7917549a2a9476a3ca"
    same, changed = [], []
    for name, identity in pm["files"].items():
        assert pin(parent / name) == identity
        (same if (fm / name).read_bytes() == (parent / name).read_bytes() else changed).append(name)
    assert len(same) == 436 and len(changed) == 30
    peer = BASE / "runtime_hia/fixed_mu_full_profile_peer_v1"
    assert digest((peer / "REVIEW_ZH.md").read_bytes()) == "8d7267cd2eb15c07e397187acc8bace6e17cd99e3a2e7d973558c7eae5867d8c"
    assert digest((peer / "LOCATION_ERRATUM_ZH.md").read_bytes()) == "ad8b5fe5260d3eae24658d3521334e417d2922c9ef0e6f705bf4c3cf70e49624"
    fr.update({"status": "ROOT_SOURCE_REVIEW_PASSED_NO_ACTUAL_ADMISSION",
               "unchanged_f4_payload_count": len(same), "changed_f4_paths": sorted(changed),
               "root_review_coverage": "Complete 30-file delta and two new numerical modules read; inherited f4 prior reviewed bytes preserved; full independent 47-active-module peer report read with location erratum.",
               "peer_report": pin(peer / "REVIEW_ZH.md"),
               "peer_location_erratum": pin(peer / "LOCATION_ERRATUM_ZH.md"),
               "root_read_entire_496269_byte_concatenated_view": False,
               "fixed_mu_recomputes_q": True,
               "conditional_hard_and_policy_held_gradient_only": True,
               "new_scientific_result": None, "source_install": None,
               "dispatch_authorized_by_this_report": False})
    report = {"schema": "hepta.checkpoint34.root-source-closure.v1",
              "metadata_checks_passed": True, "saved_diagnostic_v2": vm,
              "fixed_mu_full_profile": fr, "project_function_calls": 0,
              "normal_requests_dispatched": 0, "no_actual_flags_promoted": True}
    b = (json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    out = OUT / "ROOT_SOURCE_REVIEW.json"
    if out.exists():
        assert out.read_bytes() == b
    else:
        out.write_bytes(b)
    print(json.dumps({"report": str(out), **pin(out),
                      "V2_payloads": 77, "fixed_mu_payloads": 1001,
                      "project_function_calls": 0}))


if __name__ == "__main__":
    main()
