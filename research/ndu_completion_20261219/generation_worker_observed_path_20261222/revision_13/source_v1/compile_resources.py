"""Read the complete v12 tree; replace only its fixed audio test fixture."""
from pathlib import Path
import json
import os
import stat
import byte_inputs as bio
from byte_inputs import require, check_time, read_file, file_identity, blob_id, write_new, stamp, exact_patch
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
FIXTURE_PATCH_PIN = {"bytes":2592,"sha256":"1984ca8eccceee394bc109bf2860522bed612ba7d67dd305c96e4124322d3f67"}
FIXTURE_PATCH = br"""--- a/codex-rs/hepta-infer-worker-host/src/audio_text_completion_tests.rs
+++ b/codex-rs/hepta-infer-worker-host/src/audio_text_completion_tests.rs
@@ -48,7 +48,7 @@
         "completed":true,"macs":1,"in_channels":1,"out_channels":1,"groups":1,"kernel_size":[1]});
     let resources = json!({"VmRSS_bytes":1024,"VmHWM_bytes":1024,"ru_maxrss_process_bytes":1024,
         "cuda_allocated":1024,"cuda_reserved":1024,"cuda_peak_allocated":1024,"cuda_peak_reserved":1024});
+    let chunks = [json!({
-    json!({
         "schema":"hepta.omni.real-audio-text-request.v1","passed":true,
         "model_revision":"2233ee1ae2aa2b63e00466197afdeea0ca9e0901",
         "seed":20261220,"max_new_tokens":32,"requested_denoising_steps":8,
@@ -59,6 +59,7 @@
         "non_mac_model_and_preprocessing_operations_in_request_wall":true,
         "request_wall_excludes_final_evidence_write":true,
         "owner_binding":serde_json::from_str::<Value>(&v.binding_json().unwrap()).unwrap(),
+    }), json!({
         "owner_checkpoint":{"all_shards_verified":true,"tensor_keys":1260,"audio_keys":921,
             "original_shard_bytes":16075690238_u64,"shards":[
             {"name":"model-00001-of-00004.safetensors","bytes":4992396112_u64,"sha256":"8b35dfdb5e496fd487d09b57b993bfd42726f8883d8b248c72a9c3e4aa623089"},
@@ -80,6 +81,7 @@
         "core_calls":[{"kind":"frontend","index":0,"completed":true},
             {"kind":"audio_encoder","index":0,"completed":true,"output_shape":[1,5,512]},{"kind":"audio_projection","index":0,"completed":true,"output_shape":[1,5,3584]},
             {"kind":"lm_head","index":0,"completed":true}],
+    }), json!({
         "backbone_calls":[{"index":0,"shape":[1,40,3584],"linear_begin":282,"linear_end":479,"completed":true}],
         "call_counts":{"frontend":1,"audio_encoder":1,"audio_projection":1,"lm_head":1},
         "completed_linear_macs":479,"completed_conv1d_macs":70,"incomplete_operator_calls":0,
@@ -87,7 +89,13 @@
         "request_wall_ns":100,"request_cpu_ns":50,"payload_completion_is_not_asr_accuracy":true,
         "owner_binding_wall_ns":1,"owner_binding_cpu_ns":1,
         "owner_payload_projection_wall_ns":1,"owner_payload_projection_cpu_ns":1,
+    })];
+    let mut report = serde_json::Map::new();
+    for chunk in chunks {
+        let Value::Object(fields) = chunk else { unreachable!("fixture object literal"); };
+        report.extend(fields);
+    }
+    Value::Object(report)
-    })
 }
 fn write_report(path: &PathBuf, value: &Value) -> String {
     let mut raw = serde_json::to_vec(value).unwrap(); raw.push(b'\n');
"""
STATE = {"schema":"ndu.worker.existing-v12-tree-audio-fixture.v13",
    "commit":COMMIT,"resource_path":RELATIVE,"resource_pin":PIN,
    "started":False,"readback_completed":False,"after_completed":False,
    "resource_write_calls":0,"macro_write_calls":0,"cache_write_calls":0,"directories_created":[],
    "source_tree_copies":0,"fixture_started":False,"fixture_write_completed":False,
    "fixture_path":FIXTURE_RELATIVE,"fixture_pin":FIXTURE_NEW,"fixture_patch_pin":FIXTURE_PATCH_PIN,
    "rename_attempted":False,"rename_returned":False,"directory_synced":False,
    "full_tree_checked":False,"first_error":None,"IO":[],
    "external_namespace_exclusion":None,"automatic_rollback":False}


def compose(prior, expected, deadline):
    inputs.INPUTS["compile_resource"] = STATE
    before_io = dict(bio.IO)
    try:
        require(not STATE["started"] and cache_repair_epoch.STATE["admitted"] and
                cache_repair_epoch.STATE["rules_admitted"] and
                inputs.INPUTS["retained_v12_failure_before"]["complete"],
                "one_existing_resource_after_repair_and_v12_admission")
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
        successor = dict(expected)
        successor[RELATIVE] = dict(PIN,mode="100644")
        successor[MACRO_RELATIVE] = dict(MACRO_NEW,mode="100644")
        path = inputs.RETAINED_V12/"validation_run_v1/PATCHED_TREE_MANIFEST.json"
        found, raw, metadata = read_file(path,deadline,inputs.V12_TREE["bytes"],keep=True)
        STATE["actual_v12_tree"] = {"path":str(path),"pin":found,"metadata":metadata}
        require(found == inputs.V12_TREE and json.loads(raw) == successor and
                len(successor) == 10461 and sum(x["bytes"] for x in successor.values()) == 110391927,
                "complete_actual_v12_tree_before_only_fixture_replacement")
        STATE.update(readback_completed=True,before_tree_files=10461,before_tree_bytes=110391927)
        return successor
    except BaseException as exc:
        STATE["first_error"] = STATE["first_error"] or {"type":type(exc).__name__,"message":str(exc)}
        raise
    finally:
        STATE["IO"].append({k:bio.IO[k]-before_io[k] for k in before_io})


def apply_fixture(expected, deadline):
    before_io = dict(bio.IO)
    target = inputs.TREE/FIXTURE_RELATIVE
    temporary = target.with_name(".ndu_v13_audio_text_completion_tests.tmp")
    backup = inputs.OUTPUT/"AUDIO_FIXTURE_BEFORE.rs"
    STATE.update(target=str(target),temporary=str(temporary),backup=str(backup))
    try:
        require(STATE["readback_completed"] and not STATE["fixture_started"],
                "single_fixed_fixture_replacement")
        STATE["fixture_started"] = True
        require(len(expected) == 10461 and sum(x["bytes"] for x in expected.values()) == 110391927 and
                expected[FIXTURE_RELATIVE] == dict(FIXTURE_OLD,mode="100644"),
                "all_current_tree_was_checked_before_fixture")
        before, old, old_metadata = read_file(target,deadline,FIXTURE_OLD["bytes"],keep=True)
        STATE["fixture_before"] = {"pin":before,"metadata":old_metadata}
        require(before == FIXTURE_OLD and len(FIXTURE_PATCH) == FIXTURE_PATCH_PIN["bytes"] and
                bio.sha256(FIXTURE_PATCH).hexdigest() == FIXTURE_PATCH_PIN["sha256"],
                "fixed_fixture_old_file_and_exact_four_hunk_patch")
        found, new, _ = read_file(bio.SOURCE/"audio_text_completion_tests.split.rs",deadline,FIXTURE_NEW["bytes"],keep=True)
        require(found == FIXTURE_NEW and blob_id(new) == FIXTURE_BLOB and
                new == exact_patch(old,FIXTURE_PATCH,FIXTURE_RELATIVE), "only_equivalent_44_field_fixture_split")
        require(target.parent.resolve(strict=True) == target.parent and
                not os.path.lexists(temporary) and old_metadata[3] == os.getuid() == 1000 and
                old_metadata[4] == os.getgid() == 1000, "owned_canonical_fixture_parent_and_fresh_temp")
        check_time(deadline)
        write_new(backup,old)
        STATE["backup_written"] = len(old)
        require(file_identity(backup,deadline,FIXTURE_OLD["bytes"]) == FIXTURE_OLD,
                "whole_original_fixture_saved_before_replacement")
        write_new(temporary,new)
        STATE["fixture_write_completed"] = True
        os.chmod(temporary,stat.S_IMODE(old_metadata[2]))
        temp_pin, _, temp_metadata = read_file(temporary,deadline,FIXTURE_NEW["bytes"])
        STATE["temporary_before_rename"] = {"pin":temp_pin,"metadata":temp_metadata}
        require(temp_pin == FIXTURE_NEW and temp_metadata[3:6] == old_metadata[3:6],
                "temporary_content_owner_and_single_link")
        require(list(stamp(target.lstat())) == old_metadata and
                target.resolve(strict=True) == target and temporary.resolve(strict=True) == temporary,
                "fixture_observed_before_rename_not_atomic_CAS")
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
        actual, _, metadata = read_file(target,deadline,FIXTURE_NEW["bytes"])
        STATE["fixture_after"] = {"pin":actual,"metadata":metadata}
        require(actual == FIXTURE_NEW and metadata[:8] == temp_metadata[:8] and not os.path.lexists(temporary),
                "exact_installed_fixture_no_remaining_temp")
        successor = dict(expected)
        successor[FIXTURE_RELATIVE] = dict(FIXTURE_NEW,mode="100644")
        require(len(successor) == 10461 and sum(x["bytes"] for x in successor.values()) == 110392201,
                "same_10461_with_only_274_added_fixture_bytes")
        observed = bio.tree_identities(inputs.TREE,successor,deadline)
        require(observed == successor, "full_10461_tree_after_fixture")
        manifest_pin = inputs.metadata(inputs.OUTPUT/"PATCHED_TREE_MANIFEST.json",successor)
        require(bio.pinned_json(inputs.OUTPUT/"PATCHED_TREE_MANIFEST.json",manifest_pin,deadline) == successor,
                "whole_new_tree_manifest_readback")
        STATE.update(full_tree_checked=True,tree_manifest=manifest_pin,
                     after_tree_files=10461,after_tree_bytes=110392201)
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
        found, _, metadata = read_file(inputs.TREE/MACRO_RELATIVE,deadline,MACRO_NEW["bytes"])
        STATE["installed_macro_after"] = {"pin":found,"metadata":metadata}
        require(STATE["installed_macro_after"] == STATE["installed_macro_before"],
                "installed_macro_first_last_no_write")
        if STATE["rename_returned"]:
            found, _, metadata = read_file(inputs.TREE/FIXTURE_RELATIVE,deadline,FIXTURE_NEW["bytes"])
            STATE["fixture_final"] = {"pin":found,"metadata":metadata}
            require(STATE["full_tree_checked"] and STATE["fixture_final"] == STATE["fixture_after"],
                    "fixture_final_exact_identity")
        STATE["after_completed"] = True
    except BaseException as exc:
        STATE["first_error"] = STATE["first_error"] or {"type":type(exc).__name__,"message":str(exc)}
        raise
    finally:
        STATE["IO"].append({k:bio.IO[k]-before_io[k] for k in before_io})
