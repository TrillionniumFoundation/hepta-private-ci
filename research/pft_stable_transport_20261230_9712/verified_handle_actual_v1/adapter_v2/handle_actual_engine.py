"""Metadata-first execution with caller-visible partial counts and final identity scans."""
from handle_actual_common import require, scan, parse_document, measure
import handle_actual_bindings as bindings
import handle_actual_documents as documents
import handle_actual_runtime as runtime
import handle_actual_operations as operations
from handle_actual_contract import PRIVATE_ROLES


def initial_result():
    return {"schema": "hepta.verified-handles.actual-result.v1", "status": "running",
        "file_reads_attempted": 0, "file_reads_completed": 0,
        "instrumented_file_bytes_returned": 0, "file_events": [], "JSON_parses": {},
        "experiment_attempts": 0, "experiment_completions": 0, "api_counts": {},
        "api_calls": [], "comparisons": [], "artifacts": [], "phases": [],
        "transition_events": {}, "operation_sequence_completed": False,
        "private_binding_reads_started": False, "NPZ_reads": 0, "model_forwards": 0,
        "optimizer_calls": 0, "candidate_constructions": 0, "binary_encodes": 0,
        "binary_decodes": 0, "new_envelope_batch_preparations": 0,
        "physical_network_experiments": 0, "physical_io_bytes": None,
        "old_qualification_suites_rerun": 0,
        "scope": "same-process immutable public handles; actual assemble work remains; no physical network",
        "read_accounting_scope": "explicit bounded file reads including cap probes; excludes Python-import reads and physical/OS-cache IO"}


def execute_profile(profile, extras, directory, result):
    records = bindings.combine_records(profile, extras)
    nonprivate = {k: v for k, v in records.items() if k not in PRIVATE_ROLES}
    before, errors_before = {}, {}
    private_started = False
    result["binding_key_count"] = len(records)
    result["distinct_binding_pathnames"] = len({row["path"] for row in records.values()})
    aliases = {}
    for key, row in records.items():
        aliases.setdefault(row["path"], []).append(key)
    result["binding_aliases"] = {path: keys for path, keys in aliases.items() if len(keys) > 1}
    try:
        found, cache, errors = scan(nonprivate, result, "before", bindings.METADATA_ROLES)
        before.update(found); errors_before.update(errors)
        result["bindings_before"], result["binding_errors_before"] = before, errors_before
        require(not errors, "source/public identity failure before private reads")
        docs = {key: parse_document(cache[key], result, key, "metadata")
                for key in bindings.METADATA_ROLES}
        context = measure(result, "phases", "metadata_contract",
                          lambda: bindings.metadata_contract(docs, profile, records))
        private_started = True
        result["private_binding_reads_started"] = True
        selected = {key: records[key] for key in PRIVATE_ROLES}
        found, cache, errors = scan(selected, result, "before_private", PRIVATE_ROLES)
        before.update(found); errors_before.update(errors)
        require(not errors, "sealed private file identity failure")
        for key in PRIVATE_ROLES:
            docs[key] = parse_document(cache[key], result, key, "private_input")
        bundle = measure(result, "phases", "private_document_contract",
                         lambda: documents.document_contract(docs, cache, context))
        paths = {row["path"] for key, row in records.items() if key.startswith("source:")}
        loaded = measure(result, "phases", "qualified_wrapper_import_and_binding",
                         lambda: runtime.load_runtime(paths, profile["context_sha256"], result))
        result["experiment_attempts"] += 1
        measure(result, "phases", "fixed_public_API_sequence",
                lambda: operations.run_sequence(bundle, loaded, directory, result))
        result["experiment_completions"] += 1
        result["status"] = "passed"
    except BaseException as error:
        result.update(status="failed", error_type=type(error).__name__, error=str(error))
    finally:
        selected = records if private_started else nonprivate
        result["bindings_not_read"] = [] if private_started else list(PRIVATE_ROLES)
        try:
            after, _, errors = scan(selected, result, "after")
            result["bindings_before"], result["binding_errors_before"] = before, errors_before
            result["bindings_after"], result["binding_errors_after"] = after, errors
            result["read_subset_unchanged"] = bool(not errors_before and not errors and before == after)
            result["all_bound_bytes_unchanged"] = bool(
                result["read_subset_unchanged"] and len(before) == len(records))
            if not result["all_bound_bytes_unchanged"]:
                result["status"] = "failed"
        except BaseException as error:
            result.update(status="failed", all_bound_bytes_unchanged=False,
                          final_binding_error_type=type(error).__name__, final_binding_error=str(error))
    return result

