"""Recover deterministic original records only when all frozen identities match."""
import copy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PREFIX = "research/cell_system_review_20261227/"
BASE = PREFIX + "t8/"
original = json.loads((ROOT / "ORIGINAL_PUBLICATION_MANIFEST.json").read_bytes())
expected = {row["repo_path"]: row for row in original["files"]}
records = []


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def recover(name, data, provenance):
    row = expected[BASE + name]
    sha = hashlib.sha256(data).hexdigest()
    blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    matched = len(data) == row["bytes"] and sha == row["sha256"] and blob == row["git_blob_sha1"]
    folder = "original-recovered" if matched else "unverified-original-candidates"
    path = ROOT / folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError("Existing candidate differs: " + str(path))
    else:
        with path.open("xb") as out:
            out.write(data)
    records.append({"original_repo_path": BASE + name, "local_path": str(path),
                    "bytes": len(data), "sha256": sha, "git_blob_sha1": blob,
                    "matches_original": matched, "provenance": provenance})


core_names = ["PROTOCOL.json", "METHOD.md", "guard_curvature.py", "guard_session.py",
              "rules.py", "run_online_guard.py", "preflight.py", "run_bounded.py",
              "build_cloud_bundle.py", "cloud_template.py.in"]
core2 = {name: expected[BASE + name]["sha256"] for name in core_names}
core1 = dict(core2)
core1.update({"METHOD.md": expected[BASE + "preexecution/METHOD.preflight-1.md"]["sha256"],
              "preflight.py": expected[BASE + "preexecution/preflight.executed-attempt1.py"]["sha256"],
              "run_bounded.py": expected[BASE + "preexecution/run_bounded.unexecuted-v1.py"]["sha256"],
              "cloud_template.py.in": expected[BASE + "preexecution/cloud_template.unexecuted-v1.py.in"]["sha256"]})
scope = "Original visible creation/console data, serialized by the original JSON convention; no guessed fields"
for name in ("preflight-1.stderr", "preflight-2.stderr", "cloud-build.stderr"):
    if expected[BASE + "preexecution/" + name]["bytes"] != 0:
        raise ValueError("Only explicitly empty original files are restored from length alone")
    recover("preexecution/" + name, b"", "Original manifest fully specifies zero bytes")
identity1 = dict(core1)
for name in (".hepta-lock-18c30b894c14579e64142f7c", ".hepta-lock-256e4245f7a5603d7a7555a3",
             ".hepta-lock-73e5a90faeb288ecae26c9dc", ".hepta-lock-81dba793c3a9dfc91cdfb212",
             ".hepta-lock-aa8506ad9809172e1b1af8e3"):
    identity1[name] = hashlib.sha256(b"").hexdigest()
for number, identity, cpu, wall, plan_scope in (
    (1, identity1, 0.050556, 0.11464563221670687,
     "Syntax, original numerical AST equivalence, and fixed rational algebra only"),
    (2, core2, 0.04508, 0.06416681106202304,
     "Final source syntax including cloud template, original numerical AST, and fixed rational algebra only"),
):
    plan = {"scope": plan_scope, "cpu_seconds": 30, "wall_seconds": 60,
            "source_sha256": identity, "new_study_worlds": 0, "fit_calls": 0, "native_calls": 0}
    if number == 2:
        plan["previous_attempt_preserved"] = True
    execution = {"exit_code": 0, "timed_out": False, "cpu_seconds": cpu, "wall_seconds": wall,
                 "changed_sources": [], "result_exists": True, "source_sha256": identity,
                 "new_study_worlds": 0, "fit_calls": 0, "native_calls": 0}
    recover(f"preexecution/PREFLIGHT_PLAN_{number}.json", encoded(plan), scope)
    recover(f"preexecution/PREFLIGHT_EXECUTION_{number}.json", encoded(execution),
            scope + "; original CPU/wall values were present in the retained H console output")
    stdout = {"status": "passed", "source_count": 10, "syntax_count": 7 if number == 1 else 8,
              "fixed_AD_cases": 12, "strict_floor_cases": 6, "numerical_path_passed": True,
              "new_study_worlds": 0, "native_calls": 0}
    recover(f"preexecution/preflight-{number}.stdout", (json.dumps(stdout) + "\n").encode(), scope)

# The original first-result cost values were actually read in full in the H
# result summary. Its deterministic fixed-algebra payload is checked by the
# original full-file identity. The original SECOND result's unseen inner times
# are deliberately not reconstructed.
first = copy.deepcopy(json.loads((ROOT / "checkpoint-primary-v1/PREFLIGHT_RESULT_RECOVERY_1.json").read_bytes()))
first["source_sha256"] = core1
first["syntax_checked_files"] = sorted(name for name in core1 if name.endswith(".py"))
first["cost_before_result_write"] = {"cpu_seconds": 0.013360432000000002,
                                   "wall_seconds": 0.018067570170387626}
recover("preexecution/PREFLIGHT_RESULT_1.json", encoded(first),
        "Original observed inner timing and source metadata plus deterministic fixed-algebra payload; require original full-file match")

dependencies = {"schema": "hepta.cell.T8.frozen-dependencies.v1",
                "scope": "Actual imported frozen dependency closure; historical unused T7 runner/data are not runtime inputs.",
                "T7_source_commit": "d03960646fbb1b00f2a7a54b13c453dc74e1c603",
                "T7_bundle_sha256": "00f48921842e6c535997f6786d850ddf4c2ac53b8e3da7dc8313dbe291def13c",
                "T7_source_lock_sha256": "ea21c37960d4b595e0fd6a12d4932763a63b022d72e11fe86e669d6019b38a86",
                "all_original_extracted_files_verified_unchanged": True,
                "files": original["unchanged_repo_dependencies"]}
recover("DEPENDENCIES.json", encoded(dependencies), scope)
locked = dict(core2)
locked["PREFLIGHT_CHECKS.json"] = expected[BASE + "PREFLIGHT_CHECKS.json"]["sha256"]
locked["DEPENDENCIES.json"] = expected[BASE + "DEPENDENCIES.json"]["sha256"]
for row in original["unchanged_repo_dependencies"]:
    locked["../" + row["repo_path"][len(PREFIX):]] = row["sha256"]
old_lock = {"schema": "hepta.cell.T8.source-lock.v1", "files": dict(sorted(locked.items())),
            "frozen_T7_bundle_sha256": dependencies["T7_bundle_sha256"],
            "final_fixed_preflight_sha256": expected[BASE + "PREFLIGHT_CHECKS.json"]["sha256"],
            "review_scope": "Root read-only source/math review and actual fixed algebra/AST preflight; no completed peer implementation review is claimed.",
            "new_study_worlds_generated": 0, "fit_calls": 0, "native_calls": 0,
            "GitHub_freeze_required_before_science": True}
recover("SOURCE_LOCK.json", encoded(old_lock), scope + "; archived reference only, not the new runnable checkpoint")
recover("CLOUD_BUNDLE.json", encoded(original["cloud_bundle"]), scope)
recover("preexecution/cloud-build.stdout",
        (json.dumps(original["cloud_bundle"], sort_keys=True) + "\n").encode(), scope)

current_guard = (ROOT / "source/t8/guard_curvature.py").read_bytes()
new = b"if Fraction(arithmetic.downward_mean([Decimal(1), Decimal(2), Decimal(2)])) > Fraction(5, 3):"
old = b"if arithmetic.downward_mean([Decimal(1), Decimal(2), Decimal(2)]) > Decimal(5) / Decimal(3):"
if current_guard.count(new) != 1:
    raise ValueError("Visible original one-line edit no longer identifies a unique location")
recover("preexecution/guard_curvature.unexecuted-v1.py", current_guard.replace(new, old),
        "Exact inverse of visible original one-line preexecution change")

result = {"scope": "Byte recovery only; original identities checked, no T8 scientific work",
          "records": records, "matched": sum(row["matches_original"] for row in records),
          "unmatched": sum(not row["matches_original"] for row in records),
          "unobserved_time_fields_guessed": False, "new_study_worlds": 0, "fit_calls": 0, "native_calls": 0}
with (ROOT / "KNOWN_RECORDS_RECOVERY_RESULT.json").open("x") as out:
    json.dump(result, out, sort_keys=True, indent=2)
    out.write("\n")
print(json.dumps({"matched": result["matched"], "unmatched": result["unmatched"],
                  "unmatched_paths": [r["original_repo_path"] for r in records if not r["matches_original"]]}))

