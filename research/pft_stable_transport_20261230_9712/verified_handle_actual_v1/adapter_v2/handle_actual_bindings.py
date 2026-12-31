"""Actual-only profile and historical public-metadata contracts."""
from pathlib import Path
from handle_actual_common import require, check_records, canonical, digest
from handle_actual_contract import (PINS, QUALIFIED_PINS, PRIVATE_ROLES,
    ARENA_LIMITS, CONTEXT_BUDGET, CONTEXT_SHA, HISTORICAL_ARCHIVE_SHA, INPUT_SCHEMA)

METADATA_ROLES = tuple(k for k in PINS if k not in PRIVATE_ROLES) + tuple(QUALIFIED_PINS)
PLAN = {"forward_indices": [0, 1, 2, 3, 2],
        "reverse_indices": [3, 2, 1, 0], "withdrawal_indices": [4, 1, 4]}
IDENTITY_KEYS = {"parent_sha256", "field_layout_sha256", "basis_sha256",
    "constraint_mapping_sha256", "threshold_sha256", "source_version_sha256",
    "storage_semantics_sha256", "strict_audit_sha256", "u_semantics_sha256",
    "coefficient_semantics_sha256"}


def size_hash(row):
    return {key: row[key] for key in ("bytes", "sha256")}


def validate_profile(profile):
    require(type(profile) is dict and set(profile) == {
        "schema", "kind", "records", "context_sha256", "arena_limits",
        "dimensions", "logical_shards", "historical_archive_sha256",
        "historical_apply_cpu_seconds", "fixed_plan"}, "profile fields")
    require(profile["schema"] == INPUT_SCHEMA and
            profile["kind"] == "actual-state-projection-readonly", "actual profile required")
    require(profile["context_sha256"] == CONTEXT_SHA, "Context digest")
    require(profile["arena_limits"] == ARENA_LIMITS, "unchanged Arena limits")
    require(profile["dimensions"] == {"constraints": 42, "feature": 768, "selected": 764},
            "fixed dimensions")
    require(profile["logical_shards"] == [[0, 11], [11, 22], [22, 32], [32, 42]],
            "four fixed logical shards")
    require(profile["historical_archive_sha256"] == HISTORICAL_ARCHIVE_SHA,
            "historical recovery archive identity")
    require(profile["historical_apply_cpu_seconds"] == 10.461276729,
            "historical single-run reference")
    require(profile["fixed_plan"] == PLAN, "fixed sequence")
    records = profile["records"]
    check_records(records)
    require(set(records) == set(PINS) | set(QUALIFIED_PINS), "fixed input roster")
    for key, pinned in {**PINS, **QUALIFIED_PINS}.items():
        require(size_hash(records[key]) == pinned, "pinned input identity: " + key)


def combine_records(profile, extras):
    records = dict(profile["records"])
    for key, row in extras.items():
        require(key not in records or records[key] == row, "binding key collision")
        records[key] = row
    check_records(records)
    private_paths = {str(Path(records[k]["path"]).resolve()) for k in PRIVATE_ROLES}
    public_paths = {str(Path(v["path"]).resolve()) for k, v in records.items()
                    if k not in PRIVATE_ROLES}
    require(len(private_paths) == 4 and not private_paths.intersection(public_paths),
            "private aliases may not bypass the metadata-first gate")
    return records


def qualification_contract(documents, records):
    freeze = documents["qualified_source_freeze"]
    controls = documents["qualified_controls"]
    receipt = documents["qualified_operator"]
    require(freeze["status"] == "prepared_not_executed" and
            freeze["qualification_runs_completed"] == 0,
            "historical source snapshot remains pre-execution")
    require(len(freeze["files"]) == 16, "qualified source roster")
    for name, row in freeze["files"].items():
        key = "source:qualified_wrapper/" + name
        require(key in records and size_hash(records[key]) == row,
                "qualified byte-copy identity: " + name)
    require(controls["schema"] == "hepta.verified-handles.synthetic-controls.v1" and
            controls["attempted"] == controls["passed"] == 12 and
            controls["all_nested_children_terminal"] is True, "old qualification result")
    require(receipt["schema"] == "hepta.verified-handles.qualification-operator.v1" and
            receipt["status"] == "passed" and receipt["passed"] is True and
            receipt["source_unchanged"] is True and receipt["valid_controls"] is True and
            receipt["retries"] == 0, "old qualification operator")
    child = receipt["child"]
    require(child["child_terminal_received"] is True and child["child_exit_code"] == 0 and
            child["terminal_unknown"] is False and child["wall_timed_out"] is False,
            "old qualification known terminal state")
    for key in ("actual_inputs", "npz_reads", "model_forwards", "new_candidates"):
        require(controls[key] == receipt[key] == 0, "old qualification scope")


def metadata_contract(documents, profile, records):
    context = documents["context_metadata"]
    require(type(context) is dict and set(context) == {"identities", "rows", "domain", "budget"},
            "Context fields")
    require(set(context["identities"]) == IDENTITY_KEYS, "ten Context identities")
    require(context["rows"] == list(range(4, 768)) and
            context["domain"] == [["0", "1"], ["1", "1"]], "fixed rows and domain")
    require(context["budget"] == CONTEXT_BUDGET and digest(canonical(context)) == CONTEXT_SHA,
            "exact Context and unchanged budgets")
    public, seal = documents["wire_public"], documents["wire_seal"]
    operator, frozen = documents["wire_operator"], documents["wire_source_freeze"]
    require(public["schema"] == "hepta.compact-wire.readonly-result.v1" and
            public["status"] == "passed" and public["bound_bytes_unchanged"] is True,
            "historical wire public")
    require(public["experiment_attempts"] == public["experiment_completions"] == 1 and
            public["all_exact_comparisons_passed"] is True, "one old completed wire instance")
    require(len(public["comparisons"]) == 13 and all(x["attempted"] is True and
            x["completed"] is True and x["equal"] is True for x in public["comparisons"]),
            "historical thirteen comparisons")
    require(public["fixed_plan"] == dict(PLAN, unique_additions=4, unique_removals=1,
            binary_encodes=5, binary_decodes_with_rebuild=5, immutable_ledger_transitions=12),
            "historical fixed plan")
    require(public["final_states"] == {"forward": PINS["expected_full"],
            "withdrawal": PINS["expected_withdrawn"]}, "old final states")
    require(public["freeze_sha256"] == PINS["wire_source_freeze"]["sha256"],
            "old source-freeze link")
    for key in ("forward_input", "withdrawal_input"):
        require(public["bindings_before"][key] == PINS[key], "old sealed input link")
    require(public["bindings_before"]["context"] == PINS["context_metadata"],
            "old Context metadata link")
    require(seal["schema"] == "hepta.compact-wire.readonly-seal.v1" and
            seal["status"] == "passed" and seal["freeze_sha256"] == public["freeze_sha256"],
            "old seal")
    named = {x["name"]: x for x in seal["files"]}
    require(len(named) == len(seal["files"]) == 9, "unique old artifact names")
    for name, key in (("FORWARD_STATE.private.json", "expected_full"),
                      ("WITHDRAWAL_STATE.private.json", "expected_withdrawn"),
                      ("WIRE_PUBLIC_RESULTS.json", "wire_public")):
        require(size_hash(named[name]) == PINS[key], "old seal artifact link")
    require(size_hash(named["CONTEXT_BOOTSTRAP.private.json"]) ==
            {"bytes": 4264, "sha256": CONTEXT_SHA}, "canonical Context versus newline metadata")
    require(operator["schema"] == "hepta.compact-wire.readonly-operator.v2" and
            operator["status"] == "passed" and operator["public"] == PINS["wire_public"],
            "old operator result link")
    require(operator["child_terminal_received"] is True and operator["child_exit_code"] == 0 and
            operator["terminal_unknown"] is False and operator["cleanup_completed"] is True and
            operator["sources_unchanged"] is True and operator["freeze_unchanged"] is True,
            "old operator terminal and sources")
    require(frozen["schema"] == "hepta.compact-wire.readonly-freeze.v1" and
            frozen["operator_version"] == 2 and frozen["context_value_sha256"] == CONTEXT_SHA and
            len(frozen["files"]) == 63, "old freeze chain")
    require(frozen["qualification"]["passed"] is True and
            frozen["qualification"]["cleanup_passed"] is True, "old qualified cleanup")
    ancestor = documents["ancestor_public"]
    require(ancestor["schema"] == "hepta.affine-ledger.readonly-result.v1" and
            ancestor["status"] == "passed" and ancestor["context_value_sha256"] == CONTEXT_SHA and
            ancestor["all_exact_comparisons_passed"] is True, "original coefficient instance")
    package = documents["package_manifest"]
    require(package["schema"] == "hepta.compact-wire.private-actual-package.v1" and
            package["source_freeze"] == PINS["wire_source_freeze"] and
            package["actual_public"] == PINS["wire_public"] and
            package["actual_operator"] == PINS["wire_operator"] and
            package["NPZ_included"] is False, "historical archive manifest")
    qualification_contract(documents, records)
    return context

