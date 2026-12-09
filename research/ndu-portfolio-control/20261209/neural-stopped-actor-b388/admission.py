"""Actual same-backend complete actor qualification and immutable source gates."""

import platform

from common import read,require,sha,verify_source
from plan import identity,protocol,registration


def dependencies(args,root):
    p=protocol()
    frozen=read(root/"REGISTRATION.json")
    require(frozen==registration(),"The complete preregistered cases/innovations/bounds changed")
    pins={"source_manifest_sha256":verify_source(root),"protocol_sha256":sha(root/"PROTOCOL.json"),
        "population_sha256":frozen["population_sha256"],
        "parent_manifest_sha256":verify_source(args.source,p["parent_manifest_file"],p["parent_manifest_sha256"]),
        "cv_manifest_sha256":verify_source(args.cv_source,"SOURCE_MANIFEST.json",p["cv_manifest_sha256"]),
        "actor_manifest_sha256":verify_source(args.actor_source,"SOURCE_MANIFEST.json",p["actor_source_manifest_sha256"]),
        "stopped_theory_manifest_sha256":sha(root/"stopped"/"MANIFEST.json")}
    require(pins["stopped_theory_manifest_sha256"]==p["stopped_theory_manifest_sha256"],"Original exact STOP theory changed")
    files=read(root/"stopped"/"MANIFEST.json")["files"]
    require({path.name for path in (root/"stopped").iterdir()}=={row["path"] for row in files}|{"MANIFEST.json"},"Copied exact STOP source population differs")
    require(all(sha(root/"stopped"/row["path"])==row["sha256"] and (root/"stopped"/row["path"]).stat().st_size==row["bytes"]
                for row in files),"Copied original exact component/source changed")
    return pins


def environment():
    import numpy as np
    import torch
    return {"python":platform.python_version(),"torch":torch.__version__,"numpy":np.__version__,
            "device":"cpu","dtype":"float64","threads":torch.get_num_threads()}


def preceding_actor(directory,actor_source,p):
    names=("RESULTS.json","ADMISSION.json","COMPONENTS.json","ZERO_UPDATE_RESTORE.json")
    result,admitted,component,restored=[read(directory/name) for name in names]
    pins=result["source_pins"]
    old_protocol=read(actor_source/"PROTOCOL.json")
    old_registration=read(actor_source/"REGISTRATION.json")
    require(pins==admitted["source_pins"] and pins["source_manifest_sha256"]==p["actor_source_manifest_sha256"]
            and pins["parent_manifest_sha256"]==p["parent_manifest_sha256"]
            and pins["cv_manifest_sha256"]==p["cv_manifest_sha256"]
            and pins["dynamic_manifest_sha256"]==p["dynamic_manifest_sha256"]
            and pins["protocol_sha256"]==sha(actor_source/"PROTOCOL.json")
            and pins["population_sha256"]==old_registration["population_sha256"]
            and pins["training_manifest_sha256"]==old_protocol["training_manifest_sha256"],"Preceding actor source/population/profile changed")
    require(result["status"]=="complete_actor_information_qualification" and result["complete_paths"]==18
            and result["media_files"]==72 and result["actual_actor_gradient_vectors"]==6 and result["optimizer_updates"]==0
            and result["original_live_path_parity_pairs"]==3 and result["input_history_four_particle_cases"]==3
            and len(result["original_live_parity"])==len(result["input_history_cases"])==3
            and all(row["status"]=="passed" for row in result["original_live_parity"])
            and all(row["actor_gradient_bit_equal_blocks"]==[True]*4 for row in result["input_history_cases"])
            and result["zero_update_actual_actor_optimizer_restore_passed"]
            and result["zero_update_restore_receipt_sha256"]==sha(directory/"ZERO_UPDATE_RESTORE.json"),
            "Complete original18-path/6-gradient qualification is required")
    require(admitted["environment"]==environment()
            and result["model_unchanged_sha256"]==admitted["model_sha256"]==restored["model_sha256"]==p["imported_model_sha256"]
            and admitted["only_actor_derivatives_requested"] and admitted["generator_requires_grad_profile_unchanged"],
            "Prior actual environment or common original model differs")
    require(component["status"]=="passed" and component["actual_neural_calls"]==component["actual_random_draws"]==component["optimizer_updates"]==0
            and component["equal_cost_action_order_distinguished"] and restored["actor_parameter_blocks"]==4
            and restored["actual_optimizer_updates"]==0 and len(restored["optimizer_step_counts"])==4
            and set(restored["optimizer_step_counts"].values())=={0}
            and restored["full_model_buffers_and_optimizer_restored_in_second_instance"],"Missing original complete information/actual empty-Adam restore gate")
    require([row["mask"] for row in result["original_live_parity"]]==p["masks"]
            and set(admitted["updated_parameter_order"])==set(restored["optimizer_step_counts"]),"Prior actor population changed")
    return {"actual_same_environment_receipts":{name:sha(directory/name) for name in names},
            "prior_source_pins":pins,"environment":admitted["environment"],
            "parameter_order":admitted["updated_parameter_order"],"complete_paths":18,
            "real_optimizer_restore_is_preceding_evidence_not_a_new_update":True}
