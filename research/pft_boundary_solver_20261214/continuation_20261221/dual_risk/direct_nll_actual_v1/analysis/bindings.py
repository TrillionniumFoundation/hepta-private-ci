"""Read-only source, candidate and public-artifact binding for next64 review."""
from pathlib import Path
import re
from math_checks import core

SOURCES = {
    "run_actual.py": "b8107e945114a1930948fb32d39306a326e0a6059941c5a445e0ac7cd8ed2f85",
    "preparation.py": "8c999bcedc7b3d3b325e76430c99fd4f02c08f1c3a70da7534973cee8fdc9587",
    "NEXT64_DATA_PROTOCOL.json": "5ba72d210797276c7690b1f4d42b69d067016ffddd976c0b875a2d374338032f",
    "../fresh64/admission.py": "771c5521626778b8e7e70e6d9e671fe5271d233810fbd7279406e5d7c7185916",
    "../fresh64/evidence.py": "fd763c9b1579130461dd55d111d02ef28b9485eb58710b7877a611a16116950d",
    "../fresh64/runtime.py": "59c66de3fd66698f396acc6ed11e5550af6c36cb04fc3ad1cf7dfc1c99efa618",
    "../fresh64/RUNTIME_PROFILE.json": "6bc335e57e100ab6deafb70ac9414f6a8da227dddde320aea529877abb514a76"}
ALLOWED = {"PUBLIC_RESULTS.json", "NEXT64_INPUTS.npz", "PARENT_STATISTICS.npz", "PARTIAL_PARENT.npz",
           "direct_nll/ACTUAL_EVIDENCE.npz", "design951/ACTUAL_EVIDENCE.npz"}
ARMS = [("direct_nll", "direct_nll_update"), ("design951", "design951_update")]
ROLES = {"old_inputs", "old_transfer", "exposed_cache", "exposed_parent", "design951_reference",
         "corpus_slice", "candidate_archive", "primary_fit_result"}


def repository_path(root, base, relative):
    if Path(relative).is_absolute():
        raise ValueError("repository-relative binding required")
    result = (base/relative).resolve()
    if root.resolve() not in result.parents:
        raise ValueError("binding outside the study repository tree")
    return result


def bind(review, manifest_path, expected_sha, artifacts, public_sha, source):
    if not re.fullmatch("[0-9a-f]{64}", expected_sha) or core.sha256(manifest_path) != expected_sha:
        raise ValueError("external sealed manifest SHA differs")
    manifest = core.unique_json(manifest_path)
    required = manifest.get("schema") == "pft.direct-nll.next64.sealed-candidates.v1" and manifest.get("status") == "SEALED"
    required = required and manifest.get("scientific_gates_frozen") is True
    required = required and manifest.get("next64_read_for_fitting_or_selection") is False
    required = required and manifest.get("exposed_fresh64_used_for_fitting") is True
    required = required and manifest.get("cached_primary_joint_gates_passed") is True
    required = required and manifest.get("primary_candidate") == "direct_nll"
    required = required and [(x.get("id"), x.get("update_key")) for x in manifest.get("candidates", [])] == ARMS
    required = required and bool(re.fullmatch("[0-9a-f]{40}", manifest.get("source_commit", "")))
    if not review.check("sealed_manifest_contract", required):
        raise ValueError("fixed next64 manifest contract differs")
    if manifest.get("source_files") != SOURCES:
        raise ValueError("fixed complete source identities differ")
    known_bytes = manifest_path.stat().st_size
    for relative, sha in SOURCES.items():
        path = repository_path(source.parent, source, relative)
        if not review.check("source."+relative, core.sha256(path) == sha):
            raise ValueError("published source bytes differ")
        known_bytes += path.stat().st_size
    data = core.unique_json(source/"NEXT64_DATA_PROTOCOL.json")
    profile = core.unique_json(source/"../fresh64/RUNTIME_PROFILE.json")
    review.check("unchanged_original_scientific_gates", manifest["scientific_gates"] == data["scientific_gates"])
    review.check("pinned_parent_state", manifest.get("parent_state_sha256") == data["parent_state_sha256"] == profile["parent_state_sha256"])
    expected = dict(old_inputs=data["old_input_archive_sha256"], old_transfer=data["old_transfer_archive_sha256"],
        exposed_cache=data["exposed_cache_sha256"], exposed_parent=data["exposed_parent_statistics_sha256"],
        design951_reference=data["original_candidate_archive_sha256"], corpus_slice=data["source_slice_sha256"])
    if set(manifest.get("data_files", {})) != ROLES:
        raise ValueError("fixed complete data binding differs")
    paths = {}
    for role, record in manifest["data_files"].items():
        path = repository_path(source.parent, manifest_path.parent, record["path"])
        valid = core.sha256(path) == record["sha256"] and (role not in expected or record["sha256"] == expected[role])
        if not review.check("input."+role, valid):
            raise ValueError("bound input bytes differ")
        known_bytes += path.stat().st_size
        paths[role] = path
    public_path = artifacts/"PUBLIC_ARTIFACTS.json"
    if not re.fullmatch("[0-9a-f]{64}", public_sha) or core.sha256(public_path) != public_sha:
        raise ValueError("external public-artifact manifest SHA differs")
    public = core.unique_json(public_path)
    if public.get("schema") != "pft.direct-nll.next64.public-artifacts.v1":
        raise ValueError("public artifact schema differs")
    names = set(public["files"])
    actual_npz = {str(p.relative_to(artifacts)) for p in artifacts.rglob("*.npz")}
    if not review.check("public_whitelist_complete", names <= ALLOWED and "PUBLIC_RESULTS.json" in names
                        and names == {"PUBLIC_RESULTS.json"}|actual_npz):
        raise ValueError("unregistered or missing published evidence")
    for name, record in public["files"].items():
        path = core.inside(artifacts, name)
        if not review.check("public."+name, path.is_file() and path.stat().st_size == record["bytes"]
                            and core.sha256(path) == record["sha256"]):
            raise ValueError("published byte identity differs")
    review.check("public_size_budget", sum(x["bytes"] for x in public["files"].values())
                 +public_path.stat().st_size <= profile["resource_limit"]["output_bytes"])
    result = core.unique_json(artifacts/"PUBLIC_RESULTS.json")
    for key, value in (("manifest_sha256", expected_sha), ("source_commit", manifest["source_commit"]),
                       ("primary_candidate", "direct_nll"), ("scientific_gates", manifest["scientific_gates"]),
                       ("model_revision", profile["model_revision"])):
        review.check("result."+key, result.get(key) == value)
    review.check("result.bound_file_byte_floor", isinstance(result.get("bound_file_bytes"), int)
                 and result["bound_file_bytes"] >= known_bytes)
    private = artifacts/"RESULTS.json"
    if private.exists():
        review.check("private_result_sha", core.sha256(private) == result["publication_projection"]["private_result_sha256"])
        original = core.unique_json(private)
        for key in ("complete", "scientific_success", "primary_candidate", "scientific_gates", "model_counts"):
            review.check("private_public."+key, original.get(key) == result.get(key))
        review.check("private_public.arm_order", [a["id"] for a in original.get("arms", [])] == [a["id"] for a in result.get("arms", [])])
        for a, b in zip(original.get("arms", []), result.get("arms", [])):
            for key in ("id", "evaluated", "parent_restored", "gates", "scientific_success", "metrics"):
                review.check("private_public."+b["id"]+"."+key, a.get(key) == b.get(key))
    else:
        review.limitations.append("Private receipt not supplied; its claimed SHA is retained without byte remeasurement.")
    return manifest, data, profile, paths, public, result
