"""Read the complete installed v13 tree; do not replay its completed edits."""
import json
import byte_inputs as bio
from byte_inputs import require, read_file, blob_id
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
FIXTURE_RELATIVE = "codex-rs/hepta-infer-worker-host/src/audio_text_completion_tests.rs"
FIXTURE_OLD = {"bytes":18372,"sha256":"fd26e6539faaa7ff23116e4a585a62021750a373ab500e0623a9b6683c486644"}
FIXTURE_NEW = {"bytes":18646,"sha256":"33dbe5c9076fa16e79e6cc05206579064a48eeb524b08f1cdb435468f9bb745d"}
FIXTURE_BLOB = "14e63d690b1dbc5c9071b5381ff65b74705948c6"
STATE = {"schema":"ndu.worker.existing-v13-installed-tree.v14",
    "commit":COMMIT,"resource_path":RELATIVE,"resource_pin":PIN,
    "started":False,"readback_completed":False,"after_completed":False,
    "resource_write_calls":0,"macro_write_calls":0,"fixture_write_calls":0,"cache_write_calls":0,
    "directories_created":[],"source_tree_copies":0,
    "fixture_path":FIXTURE_RELATIVE,"fixture_pin":FIXTURE_NEW,
    "full_tree_checked":False,"first_error":None,"IO":[],
    "proves_no_external_writer":False}


def compose(prior, expected, deadline):
    inputs.INPUTS["compile_resource"] = STATE
    before_io = dict(bio.IO)
    try:
        require(not STATE["started"] and cache_repair_epoch.STATE["admitted"] and
                cache_repair_epoch.STATE["rules_admitted"] and
                inputs.INPUTS["retained_v12_failure_before"]["complete"] and
                inputs.INPUTS["retained_v13_cancelled_before"]["complete"],
                "one_existing_resource_after_repair_and_cancelled_v13_admission")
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
                RELATIVE not in expected and expected[MACRO_RELATIVE] == dict(MACRO_OLD,mode="100644") and
                expected[FIXTURE_RELATIVE] == dict(FIXTURE_OLD,mode="100644"),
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
        found, macro, _ = read_file(bio.SOURCE/"observed_path_tests.rs",deadline,MACRO_NEW["bytes"],keep=True)
        require(found == MACRO_NEW and blob_id(macro) == MACRO_BLOB, "fixed_installed_macro_source")
        actual, _, metadata = read_file(inputs.TREE/MACRO_RELATIVE,deadline,MACRO_NEW["bytes"])
        STATE["installed_macro_before"] = {"pin":actual,"metadata":metadata}
        require(actual == MACRO_NEW, "existing_6810_byte_macro_no_reapplication")
        found, fixture, _ = read_file(bio.SOURCE/"audio_text_completion_tests.split.rs",
                                     deadline,FIXTURE_NEW["bytes"],keep=True)
        require(found == FIXTURE_NEW and blob_id(fixture) == FIXTURE_BLOB,
                "fixed_installed_fixture_source")
        actual, _, metadata = read_file(inputs.TREE/FIXTURE_RELATIVE,deadline,FIXTURE_NEW["bytes"])
        STATE["fixture_before"] = {"pin":actual,"metadata":metadata}
        require(actual == FIXTURE_NEW, "existing_18646_byte_fixture_no_reapplication")
        successor = dict(expected)
        successor[RELATIVE] = dict(PIN,mode="100644")
        successor[MACRO_RELATIVE] = dict(MACRO_NEW,mode="100644")
        successor[FIXTURE_RELATIVE] = dict(FIXTURE_NEW,mode="100644")
        path = inputs.RETAINED_V13/"validation_run_v1/PATCHED_TREE_MANIFEST.json"
        found, raw, metadata = read_file(path,deadline,inputs.V13_TREE["bytes"],keep=True)
        STATE["actual_v13_tree"] = {"path":str(path),"pin":found,"metadata":metadata}
        require(found == inputs.V13_TREE and json.loads(raw) == successor and
                len(successor) == 10461 and sum(x["bytes"] for x in successor.values()) == 110392201,
                "complete_actual_v13_installed_tree_no_replacement")
        STATE.update(readback_completed=True,before_tree_files=10461,before_tree_bytes=110392201)
        return successor
    except BaseException as exc:
        STATE["first_error"] = STATE["first_error"] or {"type":type(exc).__name__,"message":str(exc)}
        raise
    finally:
        STATE["IO"].append({k:bio.IO[k]-before_io[k] for k in before_io})


def verify_installed(expected, deadline):
    before_io = dict(bio.IO)
    try:
        require(STATE["readback_completed"] and not STATE["full_tree_checked"],
                "one_complete_installed_tree_manifest")
        require(len(expected) == 10461 and sum(x["bytes"] for x in expected.values()) == 110392201 and
                expected[FIXTURE_RELATIVE] == dict(FIXTURE_NEW,mode="100644"),
                "same_installed_10461_tree")
        # warm_state.admit has already checked the whole current host tree.
        # Keep the inherited second whole-tree pass; there is no edit between them.
        observed = bio.tree_identities(inputs.TREE,expected,deadline)
        require(observed == expected, "full_10461_installed_tree_readback")
        manifest_pin = inputs.metadata(inputs.OUTPUT/"PATCHED_TREE_MANIFEST.json",expected)
        require(manifest_pin == inputs.V13_TREE and
                bio.pinned_json(inputs.OUTPUT/"PATCHED_TREE_MANIFEST.json",manifest_pin,deadline) == expected,
                "whole_installed_tree_manifest_readback")
        STATE.update(full_tree_checked=True,tree_manifest=manifest_pin,
                     after_tree_files=10461,after_tree_bytes=110392201)
        return observed
    except BaseException as exc:
        STATE["first_error"] = STATE["first_error"] or {"type":type(exc).__name__,"message":str(exc)}
        raise
    finally:
        STATE["IO"].append({k:bio.IO[k]-before_io[k] for k in before_io})


def after(deadline):
    before_io = dict(bio.IO)
    try:
        require(STATE["readback_completed"], "existing_installed_resources_were_read")
        for name, relative, pin in (("resource",RELATIVE,PIN),
                ("installed_macro",MACRO_RELATIVE,MACRO_NEW),
                ("fixture",FIXTURE_RELATIVE,FIXTURE_NEW)):
            found, _, metadata = read_file(inputs.TREE/relative,deadline,pin["bytes"])
            STATE[name+"_after"] = {"pin":found,"metadata":metadata}
            require(STATE[name+"_after"] == STATE[name+"_before"],
                    "installed_first_last_no_write:"+name)
        STATE["after_completed"] = True
    except BaseException as exc:
        STATE["first_error"] = STATE["first_error"] or {"type":type(exc).__name__,"message":str(exc)}
        raise
    finally:
        STATE["IO"].append({k:bio.IO[k]-before_io[k] for k in before_io})
