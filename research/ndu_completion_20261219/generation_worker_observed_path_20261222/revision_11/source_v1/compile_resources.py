"""Read existing v9 MODULES; one fixed macro-only overlay, no cache copies."""
from pathlib import Path
import json
import os
import stat
import byte_inputs as bio
from byte_inputs import require, check_time, read_file, file_identity, blob_id, write_new, stamp
import worker_inputs as inputs
import cache_repair_epoch

COMMIT = "3681dd297fe6b30b1bd27ca13b20e4d78c5ab655"
RELATIVE = "docs/modules/MODULES.json"
PIN = {"bytes":60117,"sha256":"be10ee569a0a12c94631e0d5f25e5ee627b337369e8bccf5b75f236c98d444a5"}
GIT_BLOB = "e4a5965a06b0af917130bd929158e714684a91bc"
SELECTION_PIN = {"bytes":769,"sha256":"7507375948b2bcf04070ae77599ec71c0b5748bc251bb1599bbc73c8d5ca40a4"}
CATALOG_PIN = {"mode":"100644","bytes":14778,
    "sha256":"1372843a06d3aaefaad74b6adcd22a5720189e8f43f35cb59c26c336e6cd56fd"}
MACRO_RELATIVE = "codex-rs/hepta-infer-worker-host/tests/generation_execution/observed_path_tests.rs"
MACRO_OLD = {"bytes":6776,"sha256":"e2ea5a4f9d9de3b6414240b12478db81bc8f73ff75cbff2d4efdbaa1e29a8fa2"}
MACRO_NEW = {"bytes":6810,"sha256":"e59078f53ce239d8d9ad4ea12f1fbca636ce3584c3c94ac2685bd9a07fdfea87"}
MACRO_BLOB = "10b599e67c64c214c29041564e020f4e038c1759"
MARKER = b"use codex_hepta_ndu::GenerationOwnerTraceGapV1 as Gap;\n"
INSERT = b"use pretty_assertions::assert_eq;\n"
STATE = {"schema":"ndu.worker.existing-resource-macro-overlay.v11",
    "commit":COMMIT,"resource_path":RELATIVE,"resource_pin":PIN,
    "started":False,"readback_completed":False,"after_completed":False,
    "resource_write_calls":0,"cache_write_calls":0,"directories_created":[],
    "source_tree_copies":0,"macro_started":False,"macro_write_completed":False,
    "rename_attempted":False,"rename_returned":False,"directory_synced":False,
    "full_tree_checked":False,"first_error":None,"IO":[],
    "external_namespace_exclusion":None,"automatic_rollback":False}


def compose(prior, expected, deadline):
    inputs.INPUTS["compile_resource"] = STATE
    before_io = dict(bio.IO)
    try:
        require(not STATE["started"] and cache_repair_epoch.STATE["admitted"] and
                cache_repair_epoch.STATE["rules_admitted"],
                "one_existing_resource_after_repair_admission")
        STATE["started"] = True
        selection_pin, raw, _ = read_file(bio.SOURCE/"SOURCE_SELECTION.json",
                                         deadline, SELECTION_PIN["bytes"], keep=True)
        require(selection_pin == SELECTION_PIN and
                prior["source_before"][str(bio.ROOT/"source_v1/SOURCE_SELECTION.json")] == SELECTION_PIN,
                "original_actual_source_selection_pin")
        selection = json.loads(raw)
        require(selection["commit"] == COMMIT and selection["selectors"] == [".cargo","codex-rs"] and
                selection["files"] == 10451 and selection["bytes"] == 110200544,
                "same_original_commit_not_latest_research_head")
        require(len(expected) == 10460 and sum(x["bytes"] for x in expected.values()) == 110331776 and
                expected["codex-rs/hepta-fleet/src/module_catalog.rs"] == CATALOG_PIN and
                RELATIVE not in expected and expected[MACRO_RELATIVE] == dict(MACRO_OLD,mode="100644"),
                "original_full_v6_tree_and_old_macro")
        resource = cache_repair_epoch.V9["inputs"]["compile_resource"]
        require(resource["commit"] == COMMIT and resource["path"] == RELATIVE and resource["pin"] == PIN and
                resource["git_blob"] == GIT_BLOB and resource["readback_completed"] is True and
                resource["after_completed"] is True and resource["files_added"] == 1,
                "fixed_actual_v9_resource_already_present")
        found, data, _ = read_file(bio.SOURCE/"MODULES.json",deadline,PIN["bytes"],keep=True)
        require(found == PIN and blob_id(data) == GIT_BLOB, "same_commit_resource_source")
        actual, _, metadata = read_file(inputs.TREE/RELATIVE,deadline,PIN["bytes"])
        STATE["resource_before"] = {"pin":actual,"metadata":metadata}
        require(actual == PIN, "existing_MODULES_full_bytes_no_creation")
        successor = dict(expected)
        successor[RELATIVE] = dict(PIN,mode="100644")
        require(len(successor) == 10461 and sum(x["bytes"] for x in successor.values()) == 110391893,
                "full_current_10461_tree")
        STATE.update(readback_completed=True,before_tree_files=10461,before_tree_bytes=110391893)
        return successor
    except BaseException as exc:
        STATE["first_error"] = STATE["first_error"] or {"type":type(exc).__name__,"message":str(exc)}
        raise
    finally:
        STATE["IO"].append({k:bio.IO[k]-before_io[k] for k in before_io})


def apply_macro(expected, deadline):
    before_io = dict(bio.IO)
    target = inputs.TREE/MACRO_RELATIVE
    temporary = target.with_name(".ndu_v11_observed_path_tests.tmp")
    backup = inputs.OUTPUT/"MACRO_BEFORE.rs"
    STATE.update(target=str(target),temporary=str(temporary),backup=str(backup))
    try:
        require(STATE["readback_completed"] and not STATE["macro_started"],
                "single_fixed_macro_replacement")
        STATE["macro_started"] = True
        require(len(expected) == 10461 and sum(x["bytes"] for x in expected.values()) == 110391893 and
                expected[MACRO_RELATIVE] == dict(MACRO_OLD,mode="100644"),
                "all_current_tree_was_checked_before_macro")
        before, old, old_metadata = read_file(target,deadline,MACRO_OLD["bytes"],keep=True)
        STATE["macro_before"] = {"pin":before,"metadata":old_metadata}
        require(before == MACRO_OLD and old.count(MARKER) == 1 and INSERT not in old,
                "fixed_macro_old_file_and_unique_literal")
        found, new, _ = read_file(bio.SOURCE/"observed_path_tests.rs",deadline,MACRO_NEW["bytes"],keep=True)
        require(found == MACRO_NEW and blob_id(new) == MACRO_BLOB and
                new == old.replace(MARKER,MARKER+INSERT,1), "one_line_34_byte_macro_change_only")
        require(target.parent.resolve(strict=True) == target.parent and
                not os.path.lexists(temporary) and old_metadata[3] == os.getuid() == 1000 and
                old_metadata[4] == os.getgid() == 1000, "owned_canonical_macro_parent_and_fresh_temp")
        check_time(deadline)
        write_new(backup,old)
        STATE["backup_written"] = len(old)
        require(file_identity(backup,deadline,MACRO_OLD["bytes"]) == MACRO_OLD,
                "whole_original_macro_saved_before_replacement")
        write_new(temporary,new)
        STATE["macro_write_completed"] = True
        os.chmod(temporary,stat.S_IMODE(old_metadata[2]))
        temp_pin, _, temp_metadata = read_file(temporary,deadline,MACRO_NEW["bytes"])
        STATE["temporary_before_rename"] = {"pin":temp_pin,"metadata":temp_metadata}
        require(temp_pin == MACRO_NEW and temp_metadata[3:6] == old_metadata[3:6],
                "temporary_content_owner_and_single_link")
        require(list(stamp(target.lstat())) == old_metadata and
                target.resolve(strict=True) == target and temporary.resolve(strict=True) == temporary,
                "macro_observed_before_rename_not_atomic_CAS")
        check_time(deadline)
        STATE["rename_attempted"] = True
        os.replace(temporary,target)
        STATE["rename_returned"] = True
        descriptor = os.open(target.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        primary = None
        try:
            os.fsync(descriptor)
            STATE["directory_synced"] = True
        except BaseException as exc:
            primary = exc
            raise
        finally:
            try:
                os.close(descriptor)
            except BaseException as exc:
                bio.CLEANUP.append({"type":type(exc).__name__,"message":str(exc)})
                if primary is None:
                    raise
        actual, _, metadata = read_file(target,deadline,MACRO_NEW["bytes"])
        STATE["macro_after"] = {"pin":actual,"metadata":metadata}
        require(actual == MACRO_NEW and metadata[:8] == temp_metadata[:8] and not os.path.lexists(temporary),
                "exact_installed_macro_no_remaining_temp")
        successor = dict(expected)
        successor[MACRO_RELATIVE] = dict(MACRO_NEW,mode="100644")
        require(len(successor) == 10461 and sum(x["bytes"] for x in successor.values()) == 110391927,
                "same_10461_with_only_34_added_bytes")
        observed = bio.tree_identities(inputs.TREE,successor,deadline)
        require(observed == successor, "full_10461_tree_after_macro")
        manifest_pin = inputs.metadata(inputs.OUTPUT/"PATCHED_TREE_MANIFEST.json",successor)
        require(bio.pinned_json(inputs.OUTPUT/"PATCHED_TREE_MANIFEST.json",manifest_pin,deadline) == successor,
                "whole_new_tree_manifest_readback")
        STATE.update(full_tree_checked=True,tree_manifest=manifest_pin,
                     after_tree_files=10461,after_tree_bytes=110391927)
        return successor
    except BaseException as exc:
        STATE["first_error"] = STATE["first_error"] or {"type":type(exc).__name__,"message":str(exc)}
        STATE["temporary_exists_at_failure"] = os.path.lexists(temporary)
        STATE["target_exists_at_failure"] = os.path.lexists(target)
        raise
    finally:
        STATE["IO"].append({k:bio.IO[k]-before_io[k] for k in before_io})


def after(deadline):
    before_io = dict(bio.IO)
    try:
        require(STATE["readback_completed"], "existing_resource_was_read")
        resource, _, metadata = read_file(inputs.TREE/RELATIVE,deadline,PIN["bytes"])
        STATE["resource_after"] = {"pin":resource,"metadata":metadata}
        require(STATE["resource_after"] == STATE["resource_before"], "existing_resource_first_last")
        if STATE["rename_returned"]:
            found, _, metadata = read_file(inputs.TREE/MACRO_RELATIVE,deadline,MACRO_NEW["bytes"])
            STATE["macro_final"] = {"pin":found,"metadata":metadata}
            require(STATE["full_tree_checked"] and STATE["macro_final"] == STATE["macro_after"],
                    "macro_final_exact_identity")
        STATE["after_completed"] = True
    except BaseException as exc:
        STATE["first_error"] = STATE["first_error"] or {"type":type(exc).__name__,"message":str(exc)}
        raise
    finally:
        STATE["IO"].append({k:bio.IO[k]-before_io[k] for k in before_io})
