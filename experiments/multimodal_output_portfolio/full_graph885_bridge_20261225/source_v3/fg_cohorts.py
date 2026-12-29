"""Explicit stage admission; source groups and bytes, never a relabeled old holdout."""
import hashlib
import io
import json
from pathlib import Path
import numpy as np

COUNTS = {"fit": 8, "selection": 8, "evaluation": 16}
DATA_PROFILE = "declared-synthetic-masked64.v1"

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def load_stage(root, manifest_sha, role, store, *, selection_seal=None, selection_sha=None):
    if role not in COUNTS:
        raise ValueError("Only the three fixed stage roles are permitted")
    root = Path(root).resolve(strict=True)
    manifest_raw = (root / "COHORT_MANIFEST.json").read_bytes()
    if sha(manifest_raw) != manifest_sha:
        raise ValueError("Unfrozen cohort manifest")
    manifest = json.loads(manifest_raw)
    if type(manifest) is not dict or set(manifest) != {
            "schema", "profile", "confirmation517_used", "stages", "exposure_registry_sha256"}:
        raise ValueError("Exact input-only cohort metadata required")
    if (manifest["schema"] != "hepta.full-graph885.cohorts.v1"
            or manifest["profile"] != DATA_PROFILE
            or manifest["confirmation517_used"] is not False
            or set(manifest["stages"]) != set(COUNTS)):
        raise ValueError("Wrong task, roles, or confirmation boundary")
    registry_raw = (root / "EXPOSURE_REGISTRY.json").read_bytes()
    if sha(registry_raw) != manifest["exposure_registry_sha256"]:
        raise ValueError("Exposure registry identity differs")
    registry = json.loads(registry_raw)
    if (type(registry) is not dict or set(registry) != {
            "scope", "custodian_attestation", "source_group_ids"}
            or type(registry["source_group_ids"]) is not list
            or any(type(x) is not str or not x for x in registry["source_group_ids"])
            or len(set(registry["source_group_ids"])) != len(registry["source_group_ids"])):
        raise ValueError("Explicit source-group registry required")
    if (registry["scope"] != "declared_prior_source_groups"
            or registry["custodian_attestation"] != "complete_for_this_protocol"):
        raise ValueError("Explicit bounded-scope exposure attestation required")
    known = set(registry["source_group_ids"])
    groups = {}
    for stage, n in COUNTS.items():
        row = manifest["stages"][stage]
        if type(row) is not dict or set(row) != {
                "source_group_ids", "count", "observations_file", "observations_sha256"}:
            raise ValueError("Exact stage input metadata required")
        ids = row["source_group_ids"]
        if (type(ids) is not list or len(ids) != n or len(set(ids)) != n
                or any(type(x) is not str or not x for x in ids)
                or type(row["count"]) is not int or row["count"] != n):
            raise ValueError("One unique declared source group per context required")
        groups[stage] = set(ids)
    if (groups["fit"] & groups["selection"]
            or groups["evaluation"] & (known | groups["fit"] | groups["selection"])):
        raise ValueError("Declared source groups overlap forbidden stages/exposures")
    if role == "evaluation":
        if selection_seal is None or selection_sha is None:
            raise ValueError("Selection must be sealed before evaluation words")
        raw = Path(selection_seal).read_bytes()
        if sha(raw) != selection_sha:
            raise ValueError("Selection seal differs")
        seal = json.loads(raw)
        if type(seal) is not dict or set(seal) != {
                "status", "cohort_manifest_sha256", "evaluation_rows_opened",
                "selected_model_sha256", "source_manifest_sha256"}:
            raise ValueError("Exact selection seal metadata required")
        if (seal["status"] != "sealed" or seal["cohort_manifest_sha256"] != manifest_sha
                or seal["evaluation_rows_opened"] != 0
                or not seal["selected_model_sha256"]
                or not seal["source_manifest_sha256"]):
            raise ValueError("Incomplete selection-before-evaluation binding")
        store.capture("SELECTION_ADMISSION", {"raw": list(raw), "sha256": selection_sha})
    row = manifest["stages"][role]
    name = row["observations_file"]
    if (type(name) is not str or Path(name).name != name or not name.endswith(".npy")):
        raise ValueError("Single stage-local observation file required")
    path = root / name
    if path.is_symlink() or path.stat().st_size > 65536:
        raise ValueError("Unsafe or oversized stage file")
    raw = path.read_bytes()
    if sha(raw) != row["observations_sha256"]:
        raise ValueError("Stage observation bytes differ")
    store.capture("COHORT_ADMISSION", {"manifest_raw": list(manifest_raw),
                  "registry_raw": list(registry_raw), "stage": role,
                  "observations_raw": list(raw)})
    data = np.load(io.BytesIO(raw), allow_pickle=False)
    if (type(data) is not np.ndarray or data.dtype != np.dtype("<f8")
            or data.shape != (COUNTS[role], 64) or not np.isfinite(data).all()
            or np.any(data < 0) or np.any(data > 1)):
        raise ValueError("Expected stage-only finite F64 observed matrix")
    # The Engine independently checks the original checkerboard missing positions.
    # This reader verifies supplied evidence, not the truth of an external attestation.
    return data, manifest
