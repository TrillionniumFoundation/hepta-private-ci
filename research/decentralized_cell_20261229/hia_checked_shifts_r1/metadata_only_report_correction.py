"""Preserve validated sources and correct one over-specific report field name."""
import ast
import difflib
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path("/home/qian/ce99-chain-r2-hia-checked-shifts-r1")
OLD_SHA = "155a62446ad15ae32a53f2f15f573cc7366451fa7c99e8f17bce4307def1a679"
OLD = "full_core_count_checked_before_machine_count_mask=True"
NEW = "checked_shift_full_normalized_count_semantics_refined=True"


def main():
    old_root = ROOT / "candidate-r1"
    new_root = ROOT / "candidate-r1-report-r2"
    raw = (old_root / "hepta/hia_safe_core.py").read_bytes()
    if hashlib.sha256(raw).hexdigest() != OLD_SHA or raw.count(OLD.encode()) != 1:
        raise ValueError("metadata correction source differs from reviewed candidate")
    revised = raw.replace(OLD.encode(), NEW.encode(), 1)
    ast.parse(revised)
    # An existing destination is never overwritten. Original proof source survives.
    shutil.copytree(old_root, new_root)
    (new_root / "hepta/hia_safe_core.py").write_bytes(revised)
    patch = "".join(difflib.unified_diff(raw.decode().splitlines(True), revised.decode().splitlines(True),
        fromfile="validated-candidate/hia_safe_core.py", tofile="report-r2/hia_safe_core.py"))
    (new_root / "patches/report_metadata_only.patch").write_text(patch)
    correction = {"schema": "ce99.hia.report-metadata-correction.v1", "metadata_only": True,
        "reason": "functional refinement does not prove physical guard/shift instruction order",
        "before_sha256": OLD_SHA, "after_sha256": hashlib.sha256(revised).hexdigest(),
        "removed_report_field": OLD.removesuffix("=True"),
        "replacement_report_field": NEW.removesuffix("=True"),
        "old_proofs_relabelled_as_rerun": False, "semantic_model_or_obligations_changed": False,
        "corrector_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (new_root / "REPORT_METADATA_CORRECTION.json").write_text(json.dumps(correction, indent=2) + "\n")
    identity = json.loads((new_root / "CANDIDATE_IDENTITY.json").read_text())
    identity["metadata_only_correction"] = correction
    identity["changed"]["hia_safe_core.py"]["after"] = correction["after_sha256"]
    identity["candidate_source_root"] = str(new_root / "hepta")
    (new_root / "CANDIDATE_IDENTITY.json").write_text(json.dumps(identity, indent=2, sort_keys=True) + "\n")
    print(json.dumps(correction, sort_keys=True))


if __name__ == "__main__":
    main()
