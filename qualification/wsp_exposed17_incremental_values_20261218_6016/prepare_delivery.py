"""Byte-only preservation and public metadata extraction after the unique run."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import zipfile

ROOT = Path(__file__).resolve().parent
RESULT_SHA = "0115fdd4205b2284661ec1c760a7230a55bb8b3d022d0a0b5eeb8be7318ed02f"
ARCHIVE_NAME = "Hepta_Exposed17_Incremental_Value_Validation_Complete_20261218.private.zip"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2,
                       allow_nan=False) + "\n").encode()


def once(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def main():
    raw = (ROOT / "output/RESULT.json").read_bytes()
    assert sha(raw) == RESULT_SHA
    result = json.loads(raw)
    receipt = json.loads((ROOT / "EXECUTION_RECEIPT.json").read_bytes())
    assert result["passed"] and receipt["original_returncode"] == 0 and receipt["failure"] is None
    assert receipt["result"] == {"bytes": len(raw), "sha256": RESULT_SHA}
    public = {k: v for k, v in result.items() if k not in ("cases", "first_mismatches")}
    public.update({
        "schema": "hepta.incremental17.public-summary.v1",
        "artifact_class": "GRAPH_POLICY_VALUE_VALIDATION",
        "original_result_bytes": len(raw), "original_result_sha256": RESULT_SHA,
        "envelope_wall_seconds": receipt["wall_seconds"],
        "child_user_plus_system_CPU_seconds": receipt["child_user_CPU_seconds"] +
                                              receipt["child_system_CPU_seconds"],
        "avoided_backup_fraction": {"numerator": 18990, "denominator": 19160},
        "same_original_one_step_core_reused": True,
        "independent_one_step_evaluator_claim": False,
        "weight_realizability_of_graph_policies_claim": False,
        "old_root_disjoint_D_theorem_empirical_trigger_count": 0,
        "case_sizes": [{"world": x["world"], "law": x["law"], "modes": x["modes"],
                       "states": x["states"], "D": len(x["D"]), "A": len(x["A"]),
                       "old_root_unchanged_by_closure": x["old_root_unchanged_by_closure"]}
                      for x in result["cases"]],
    })
    once(ROOT / "PUBLIC_RESULT.json", encode(public))
    names = [
        "INPUTS_FROZEN.json", "PROTOCOL_DRAFT.json", "PROTOCOL_FROZEN.json",
        "EXECUTION_ENVELOPE_DRAFT.json", "EXECUTION_ENVELOPE_FROZEN.json",
        "FINAL_FREEZE_RECEIPT.json", "PREPARATION_RECEIPT.json",
        "ROOT_STATIC_REVIEW_ZH.md", "ROOT_STATIC_REVIEW_PRE_EXECUTION_ZH.md",
        "ROOT_REVIEW_HISTORY.json", "THEOREM_AND_PROTOCOL_NOTES_ZH.md",
        "HIA_AGENT_STATIC_REVIEW_INCREMENTAL17_IO_ENVELOPE_20261218.json",
        "TOOL_LAUNCH_REQUEST.json", "TOOL_TERMINAL_RECEIPT.json",
        "LAUNCH_INTENT.json", "EXECUTION_RECEIPT.json", "PUBLIC_RESULT.json",
        "RESULT_ZH.md", "prepare_delivery.py",
        "source/incremental_worker.py", "source/incremental_io.py",
        "source/fixed_value_core.py", "source/limit_bootstrap.py", "launch_once.py",
        "output/WORKER_INTENT.json", "output/STDOUT.txt", "output/STDERR.txt",
    ]
    public_dir = ROOT / "public_payload"
    public_dir.mkdir()
    for name in names:
        path = public_dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        once(path, (ROOT / name).read_bytes())
    # The complete original archive is built below, after every member is pinned.
    excluded = {"ALL_EVIDENCE_MANIFEST.json", "DELIVERY_MANIFEST.json",
                "LIBRARY_SAVE_INTENT.json", "LIBRARY_SAVE_RAW.json", "LIBRARY_DELIVERY.json"}
    paths = sorted(p for p in ROOT.rglob("*") if p.is_file() and
                   public_dir not in p.parents and p.name not in excluded)
    assert all(not p.is_symlink() for p in paths)
    rows = []
    for path in paths:
        content = path.read_bytes()
        rows.append({"path": str(path.relative_to(ROOT)),
                     "bytes": len(content), "sha256": sha(content)})
    once(ROOT / "ALL_EVIDENCE_MANIFEST.json", encode({
        "schema": "hepta.incremental17.complete-evidence.v1", "files": rows,
        "scientific_launches": 1, "full_DP_reruns": 0, "result_sha256": RESULT_SHA,
    }))
    archive = ROOT.parent / ARCHIVE_NAME
    assert shutil.disk_usage(ROOT).free >= 64 * 1024**2 + sum(x["bytes"] for x in rows)
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED,
                         compresslevel=6) as stored:
        for row in rows + [{"path": "ALL_EVIDENCE_MANIFEST.json"}]:
            name = row["path"]
            content = (ROOT / name).read_bytes()
            if "sha256" in row:
                assert len(content) == row["bytes"] and sha(content) == row["sha256"]
            info = zipfile.ZipInfo(name, (2026, 12, 18, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o600 << 16
            stored.writestr(info, content)
    archive.chmod(0o600)
    with zipfile.ZipFile(archive) as stored:
        assert len(stored.namelist()) == len(rows) + 1
        for row in rows:
            content = stored.read(row["path"])
            assert len(content) == row["bytes"] and sha(content) == row["sha256"]
            assert (ROOT / row["path"]).read_bytes() == content
    archive_bytes = archive.read_bytes()
    delivery = {
        "schema": "hepta.incremental17.delivery.v1", "archive_path": str(archive),
        "archive_bytes": len(archive_bytes), "archive_sha256": sha(archive_bytes),
        "archive_members": len(rows) + 1, "manifest_rows_verified": len(rows),
        "all_archive_members_roundtrip_verified": True,
        "original_result_sha256": RESULT_SHA,
        "public_payload": str(public_dir), "public_files_before_delivery_map": len(names),
        "private_input_and_full_value_files_excluded_from_git": True,
        "Library_save_started": False,
    }
    once(ROOT / "DELIVERY_MANIFEST.json", encode(delivery))
    once(public_dir / "DELIVERY_MANIFEST.json", encode(delivery))
    print(json.dumps(delivery, sort_keys=True))


if __name__ == "__main__":
    main()
