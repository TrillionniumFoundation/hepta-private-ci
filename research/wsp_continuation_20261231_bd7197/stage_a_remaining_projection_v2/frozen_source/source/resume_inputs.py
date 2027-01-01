"""Only load previously qualified halfspaces; do not rerun fixtures/features."""
import bounded_io as B
from saved_stage_a_audit import load_saved_rows

OLD_ID = "wsp-bd719729-stage-a-saved-projection-once-v1"
FAILED = {"bytes": 838699, "sha256": "6a77e678b0504aba0296d989b7303fd9e4dd2359308337a61843a76f91fcf705"}
EXTERNAL = {"bytes": 918, "sha256": "8229eb9e4c68330b0fd95f1dc9759bd7a6e754f0570a2895d56264ce0b804387"}
OLD_FREEZE = "3f426f8efca7cd93134caaf51e3a3288758b8927b4ddb1820c81deafa9e5077a"
PINS = {
 "failed_execution/actual_once/INDEPENDENT_SAVED_AUDIT.private.json": {"bytes": 15600, "sha256": "9d47533d22a42b4f0465aa02200882541a3bf7208b9284929b4cbead1c430959"},
 "failed_execution/actual_once/SAVED_AUDIT_HCSN.private.json": {"bytes": 6331, "sha256": "2380db16ee1a10614393174204b6db8e670b92576653bc79a92b3b37f4318832"},
 "failed_execution/actual_once/SAVED_AUDIT_EWMA.private.json": {"bytes": 6338, "sha256": "7a4212995dbf695c6d380961644087136bfa49e34baf2d19cf29de59ff6017b1"},
 "failed_execution/actual_once/FIXTURE_SUMMARY.json": {"bytes": 1114, "sha256": "4e7f5775b6146bd699177dbc3f0e604c29f2cb4280abd0aada88f413618b49e6"},
 "failed_execution/actual_once/FAILURE.private.json": {"bytes": 2346, "sha256": "94442e136d3efb78f8f59230cc28abd424b38382daa6c3af6f3cffa38e28d350"},
 "failed_execution/INTERNAL_TERMINAL.private.json": {"bytes": 561, "sha256": "209c6043768f25cbca9a6313e4dd178a83e396b41ce36d2fd9d1e16e2e2388fe"},
 "failed_execution/SOURCE_REVIEW.json": {"bytes": 3123, "sha256": "a22e11429bf64813e6a890234386c5dbe10bb03b74e5571117f71954cb238fca"},
 "failed_execution/ROOT_ADMISSION.private.json": {"bytes": 1387, "sha256": "40d207d30b535a6b63cc527f72560f7f062669d611b610d77633e14397660c8c"},
 "CUSTODY_MANIFEST.private.json": {"bytes": 21362, "sha256": "149219a12e704bd631d6c8b6bc784089cce2b2c3315ad917d5de11bba49fb827"}}
HALF = {
 "hcsn": {"bytes": 631770, "sha256": "f338e1416a6f70008c77b89c0d2cf97ea71aa04a2e05e97472bcf2808c4bd197"},
 "ewma": {"bytes": 631306, "sha256": "046e016f2a1459932cc3199248584d2183dca82a8e11c2b3c8b17a422c99ea9c"}}
PROTECTED = {
 "hcsn": {"bytes": 410143, "sha256": "043310cb506057dd6ea4c4df0b63e27e918b673645099afc876a7f1f10a981f8"},
 "ewma": {"bytes": 409982, "sha256": "aa54ef3ffa40e75a98d9f20ac661cf9917c17ea2d45005910b14ec72a4cdb259"}}

def load_remaining(original, failed, external, persist):
    B.require(B.digest(original) == {"bytes": B.ZIP_BYTES, "sha256": B.ZIP_SHA}
              and B.digest(failed) == FAILED and B.digest(external) == EXTERNAL, "EXACT_THREE_INPUTS")
    old = B.zip_members(failed, 79, 16 * B.MIB)
    members = B.zip_members(original, 30, 8 * B.MIB)
    B.require(len(old) == 79 and len(members) == 30, "ORIGINAL_COMPLETE_NAMESPACE")
    for name, expected in PINS.items():
        B.require(B.digest(old[name]) == expected, "EXACT_PRIOR_EVIDENCE_" + name)
    custody = B.json_load(old["CUSTODY_MANIFEST.private.json"])
    listed = {r["path"]: {"bytes": r["bytes"], "sha256": r["sha256"]} for r in custody["files"]}
    B.require(len(listed) == len(custody["files"]) == 78
              and set(listed) == set(old) - {"CUSTODY_MANIFEST.private.json"}
              and custody["manifest_excludes_itself"] is True
              and custody["failed_execution_file_count"] == 60, "FULL_PRIOR_CUSTODY")
    B.require(all(B.digest(old[n]) == d for n, d in listed.items()), "ALL_PRIOR_BYTE_IDENTITIES")
    B.require(old["original_stage_a/TWO_PARAMETER_STAGE_A_COMPLETE.private.zip"] == original,
              "SAME_ORIGINAL_STAGE_A_ARCHIVE")
    B.require(old["failed_execution/STAGE_A_SAVED_PROJECTION_COMPLETE.private.zip"] == b""
              and old["failed_execution/actual_once/PROJECTION_HCSN.private.json"] == b"",
              "ORIGINAL_ENOSPC_ZERO_BYTE_OUTPUTS_PRESERVED")
    prior_freeze = B.json_load(old["frozen_source/SOURCE_FREEZE.json"])
    B.require(B.digest(old["frozen_source/SOURCE_FREEZE.json"])["sha256"] == OLD_FREEZE
              and len(prior_freeze["files"]) == 16, "ORIGINAL_REVIEWED_SOURCE_FREEZE")
    B.require(all(B.digest(old["frozen_source/" + n]) == d for n, d in prior_freeze["files"].items()),
              "ORIGINAL_SIXTEEN_SOURCES_UNCHANGED")
    review = B.json_load(old["failed_execution/SOURCE_REVIEW.json"])
    admission = B.json_load(old["failed_execution/ROOT_ADMISSION.private.json"])
    B.require(review["review_pass"] is True and review["source_freeze_sha256"] == OLD_FREEZE
              and admission["execution_id"] == OLD_ID
              and admission["source_freeze_sha256"] == OLD_FREEZE
              and admission["source_review_sha256"] == PINS["failed_execution/SOURCE_REVIEW.json"]["sha256"],
              "PRIOR_SOURCE_AUTHORITY_IDENTITY")
    ext = B.json_load(external)
    B.require(ext["schema"] == "hepta.external-exec-observation.v1"
              and ext["external_completion_observed"] is True
              and ext["not_inferred_from_internal_terminal"] is True
              and ext["start_call"]["result"]["session_id"] == 47674
              and ext["terminal_call"]["arguments"]["session_id"] == 47674
              and ext["terminal_call"]["result"]["exit_code"] == 1, "PRIOR_TRUE_EXTERNAL_FAILURE")
    failure = B.json_load(old["failed_execution/actual_once/FAILURE.private.json"])
    terminal = B.json_load(old["failed_execution/INTERNAL_TERMINAL.private.json"])
    B.require(failure["execution_id"] == terminal["execution_id"] == OLD_ID
              and failure["error"] == terminal["error"] ==
              {"type": "OSError", "message": "[Errno 28] No space left on device"}
              and terminal["intended_exit_code"] == 1 and terminal["package"] is None,
              "ORIGINAL_ENOSPC_FAILURE_NOT_UPGRADED")
    fixed = B.json_load(old["failed_execution/actual_once/FIXTURE_SUMMARY.json"])
    audit = B.json_load(old["failed_execution/actual_once/INDEPENDENT_SAVED_AUDIT.private.json"])
    B.require(fixed["fixed_cases_pass"] is True and fixed["cases"] == 42
              and audit["schema"] == "hepta.two-parameter-stage-a.saved-audit.v1"
              and audit["pass"] is True and audit["training_rows"] == 384
              and audit["counts"]["independent_halfspaces_reconstructed_and_compared"] == 740
              and audit["counts"]["independent_full_margin_rows"] == 708
              and audit["custody"]["archive"] == B.digest(original), "CARRIED_FORWARD_NUMERICAL_SCOPE")
    for i in range(1, 43):
        f = B.json_load(old["failed_execution/actual_once/FIXTURE_%03d.json" % i])
        B.require(f["ordinal"] == i and f["fixed_synthetic_only"] is True, "ALL_SAVED_FIXTURES_PRESENT_NOT_REEXECUTED")
    B.require(failure["counts_lower_bound"]["actual_projection_calls_attempted"] == 1
              and failure["counts_lower_bound"]["actual_projection_calls_returned"] == 1,
              "PRIOR_ONE_HCSN_RETURNED_BUT_REPORT_NOT_PERSISTED")
    accepted = {}
    for rep in ("hcsn", "ewma"):
        B.check_time()
        prior = B.json_load(old["failed_execution/actual_once/SAVED_AUDIT_" + rep.upper() + ".private.json"])
        B.require(prior == audit["representations"][rep]
                  and prior["source_halfspaces"] == HALF[rep]
                  and prior["original_anchor"]["all_370_conditions_pass"] is True
                  and prior["original_full_family_nonempty_by_saved_anchor"] is True
                  and prior["axis"]["empty"] is True and prior["candidate_materialized"] is False,
                  "QUALIFIED_ORIGINAL_HALFSPACE_AND_ANCHOR")
        half_raw = members["actual/" + rep.upper() + "_FULL_HALFSPACES.private.json"]
        role_raw = members["actual/" + rep.upper() + "_ORIGINAL_PROTECTED_ROWS.private.json"]
        B.require(B.digest(half_raw) == HALF[rep] and B.digest(role_raw) == PROTECTED[rep],
                  "ORIGINAL_QUALIFIED_HALFS_AND_ROLES")
        algebra, protected = B.json_load(half_raw), B.json_load(role_raw)
        rows = load_saved_rows(algebra)
        B.require(protected["count"] == len(protected["rows"]) == 354
                  and protected["representation"] == rep and protected["labels_used_for_selection"] is False
                  and protected["actual_score_calls"] == 0, "ONLY_SAVED_ROLE_METADATA")
        row_map = {}
        for item in protected["rows"]:
            i, rid, role = item["original_index"], item["original_row_id"], item["original_role"]
            B.require(type(i) is int and 0 <= i < 384 and type(rid) is int and type(role) is str
                      and len(role) <= 64, "BOUNDED_ORIGINAL_ROW_ROLE")
            name = "protected_" + str(rid)
            B.require(name not in row_map, "UNIQUE_ORIGINAL_ROLE")
            row_map[name] = {"original_index": i, "original_row_id": rid, "original_role": role}
        B.require(tuple(row_map) == tuple(r["name"] for r in rows[16:]), "ORIGINAL_PROTECTED_ROW_ORDER")
        B.count("saved_halfspace_rows_decoded", len(rows))
        B.count("saved_protected_role_metadata_records", len(row_map))
        accepted[rep] = {"rows": rows, "row_map": row_map}
    B.count("prior_evidence_members_byte_verified", len(old))
    B.count("original_stage_a_members_byte_verified", len(members))
    inherited = {"schema": "hepta.stage-a.remaining-projection.prior-evidence.v2",
        "prior_execution_id": OLD_ID, "prior_external_exit_code": 1,
        "prior_execution_remains_failed": True, "original_stage_a_external_chain_exit3_preserved": True,
        "fixed_42_fixtures_reused_not_rerun": True, "saved_740_halfspaces_and_708_margins_reused_not_recomputed": True,
        "prior_numerical_audit": PINS["failed_execution/actual_once/INDEPENDENT_SAVED_AUDIT.private.json"],
        "prior_fixture_summary": PINS["failed_execution/actual_once/FIXTURE_SUMMARY.json"],
        "prior_completed_actual_projection_calls": 1, "prior_durable_projection_result_files": 0,
        "prior_unreturned_fraction_operation_count": failure["unreturned_fraction_operation_count"],
        "prior_counts_lower_bound": failure["counts_lower_bound"], "original_stage_a": B.digest(original),
        "failed_bundle": FAILED, "external_observation": EXTERNAL, "new_actual_projection_calls_planned": 2,
        "new_F32_or_feature_decodes": 0, "new_score_filter_model_RNG_calls": 0,
        "numerical_role_fields_used_to_generate_candidate": False}
    persist("CARRIED_FORWARD_EVIDENCE.private.json", inherited)
    return accepted, inherited
