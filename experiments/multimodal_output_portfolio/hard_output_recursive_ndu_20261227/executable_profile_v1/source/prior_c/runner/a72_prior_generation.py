"""New composed admission: FAILED original G plus successful full readonly audit.

The original successful-G contract remains unchanged in its old profile. No
forward, target read, scoring, initializer or original return is reconstructed.
"""
import json
from pathlib import Path
from actor72_io import read, record, save, write, identity
from a72_composed_original import (G_PROFILE, G_OUTPUT, G_JOB, G_SOURCE, G_EXECUTOR,
                                  verify_original_failed_G)
from a72_composed_readonly import verify_readonly_audit


def admit_generation(source, profile_root, binding_raw, expected_binding_sha, output,
                     source_sha, executor_sha, published_commit):
    source, profile_root, output = Path(source), Path(profile_root), Path(output)
    if identity(binding_raw)["sha256"] != expected_binding_sha or len(binding_raw) > 65536:
        raise ValueError("Root-bound complete composed evidence bytes")
    binding = json.loads(binding_raw)
    keys = {"schema", "consumer_commit", "consumer_source_manifest_sha256",
            "consumer_executor_manifest_sha256", "execution_authorized", "original_G", "readonly_audit"}
    if (type(binding) is not dict or set(binding) != keys
            or binding["schema"] != "ndu.actor72.composed-generation-input.v1"
            or binding["consumer_commit"] != published_commit
            or binding["consumer_source_manifest_sha256"] != source_sha
            or binding["consumer_executor_manifest_sha256"] != executor_sha
            or binding["execution_authorized"] is not True):
        raise ValueError("Independent new consumer publication and explicit root authorization")
    output.mkdir(parents=False, exist_ok=False)
    write(output / "ROOT_COMPOSED_GENERATION_BINDING.original.json", binding_raw)
    original_evidence = verify_original_failed_G(binding["original_G"], output, source)
    audited = verify_readonly_audit(binding["readonly_audit"], original_evidence, output)
    inherit = json.loads(read(source / "bindings/NUMERIC_INHERITANCE.json", 1 << 20))
    original_files = original_evidence["source_files"]
    if inherit["original_source_manifest_sha256"] != G_SOURCE:
        raise ValueError("Frozen shared numerical ancestry")
    for name, pin in inherit["unchanged_files"].items():
        if original_files.get(name) != pin or record(source / name, 1 << 20) != pin:
            raise ValueError("Copied numerical dependency changed: " + name)
    # Names below deliberately refer to original G, never the new C manifest.
    source_sha, executor_sha = G_SOURCE, G_EXECUTOR
    generation, science, job = G_OUTPUT, G_OUTPUT / "science", G_JOB
    original, env_raw = original_evidence["original"], original_evidence["environment_raw"]
    raws = original_evidence["normal"]["raws"]
    generation_sf, generation_ef = original_files, original_evidence["executor_files"]
    outer_check, science_check = original_evidence["outer_archive"], original_evidence["science_archive"]
    readback = {"capture_identities": audited["capture_identities"]}
    loc = original["capture_names"]
    names = (loc["dynamic_tree"], loc["dynamic_emissions"], loc["dynamic_scores"],
             loc["generation_seal"], loc["target_release"])
    from n4_return_reader import read_captures
    from a72g_typed import decode_capture
    from actor72_hard_cache import nonactor_identity, retained_hard_projection_digest, PSI_SHA
    from actor72_support import PROFILE as CACHE_PROFILE, digest
    import natural400_adaptive_actor_core as core
    caps = dict(read_captures(science / "records", names))
    capture_rows = {}
    roles = ("tree", "emissions", "scores", "generation_seal", "target_release")
    for role, name in zip(roles, names):
        m = caps[name]["manifest"]
        if readback["capture_identities"][name]["manifest_sha256"] != m["frame"]["manifest_sha256"]:
            raise ValueError("Actual complete readback capture identity differs")
        capture_rows[role] = {"name": name, "manifest_sha256": m["frame"]["manifest_sha256"]}
    for role, operation in (("tree", "tree_forward"), ("emissions", "emit_all"),
                            ("scores", "score_tree"), ("target_release", "target_release")):
        called = caps[capture_rows[role]["name"]]["manifest"]["computation_returned"]
        if called.get("role") != "actual_return_before_any_assert" or called.get("operation") != operation:
            raise ValueError("Actual completed source operation for cache")
    # Classes are restored only now, after source/normal/archive/ACK evidence.
    tree = decode_capture(caps[names[0]], actual_actor24_classes=True)
    emitted, scored = decode_capture(caps[names[1]]), decode_capture(caps[names[2]])
    seal_row = decode_capture(caps[names[3]])
    if (type(tree) is not core.Tree or tree.identity != original["dynamic_tree_identity"]
            or tree.owner.identity != original["owner_identity"]
            or tree.initial_tape.source_manifest_sha256 != source_sha
            or seal_row["operation"] != "hard_generation_seal"
            or digest(seal_row["value"]) != original["generation_seal_sha256"]):
        raise ValueError("Complete original actor24 data, never a newly forged old Tree")
    tree.validate()
    projection = retained_hard_projection_digest(tree, emitted, scored)
    if projection != original["dynamic_hard_projection_sha256"]:
        raise ValueError("Full hard-quality/emission/source projection differs")
    admission = {"schema": "ndu.actor72.composed-hard-admission.v1", "profile": CACHE_PROFILE,
        "core_profile": core.PROFILE, "source_manifest_sha256": source_sha,
        "source_pins_sha256": record(source / "SOURCE_PINS.json", 1 << 20)["sha256"],
        "psi_source_sha256": PSI_SHA, "environment_identity_sha256": identity(env_raw)["sha256"],
        "split": "train", "context_ids": ["original-bank-train-8", "original-bank-train-9"],
        "target_law_scope": "singleton_original_target_quartet_per_row",
        "fee_scope": "frozen_exact_path_tariff_plus_fixed_root_extra_research_not_measured",
        "uniform_context_prior": True, "nonactor_identity": nonactor_identity(tree.owner),
        "initial_mode": tree.owner.initial_weights.mode, "tree_identity": tree.identity,
        "hard_projection_sha256": projection, "captures": capture_rows, "normal_job_id": job,
        "normal_status_sha256": identity(raws["status"])["sha256"],
        "archive_sha256": outer_check["archive_record"]["sha256"],
        "archive_manifest_sha256": outer_check["manifest"]["sha256"],
        "original_G_status": "FAILED", "original_G_exit_code": 1,
        "readonly_job_id": audited["normal"]["job_id"],
        "readonly_normal_status_sha256": identity(audited["normal"]["raws"]["status"])["sha256"],
        "readonly_source_manifest_sha256": audited["source_manifest_sha256"],
        "readonly_result_sha256": audited["result_identity"]["sha256"],
        "readonly_archive_sha256": audited["archive"]["archive_record"]["sha256"],
        "readonly_complete_exit0": True, "complete_archive_verified": True,
        "all_source_words_verified": True, "all_generation_before_targets_verified": True,
        "all_target_sources_verified": True, "all_actual_return_captures_verified": True,
        "hardware_cost_calibrated": False}
    save(output / "ACTUAL_HARD_ADMISSION.json", admission)
    admission_raw = read(output / "ACTUAL_HARD_ADMISSION.json", 262144)
    summary = {"schema": "ndu.actor72.composed-generation-consumption-readback.v1", "passed": True,
        "normal_job_id": job, "generation_root": str(generation),
        "original_G_status": "FAILED", "original_G_exit_code": 1,
        "readonly_job_id": audited["normal"]["job_id"],
        "readonly_result": audited["result_identity"], "readonly_archive": audited["archive"],
        "readonly_source_manifest_sha256": audited["source_manifest_sha256"],
        "original_C_actual_calls": 0,
        "outer_archive": outer_check, "science_archive": science_check,
        "capture_rows": capture_rows, "source_members": len(generation_sf),
        "executor_members": len(generation_ef), "hard_projection_sha256": projection,
        "admission": identity(admission_raw), "new_model_codec_target_scoring_calls": 0}
    save(output / "GENERATION_ADMISSION_READBACK.json", summary)
    return tree, emitted, scored, admission_raw, identity(admission_raw)["sha256"], summary
