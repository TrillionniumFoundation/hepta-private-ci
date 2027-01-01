"""Same-input original CPU gate, exact private restore, then fixed full-image HIA."""
from __future__ import annotations
import importlib,json,sys,types
from pathlib import Path
from fullnorm_common import need,sha,wire,create,LAYERS
from sql_custody import readonly_baseline,preserve_closed_store
from native_pages import run_complete

def original_modules(b):
    root=b.owner_root/"upstream_pocket"/"original_source";name="fullnorm582_original"
    need(name not in sys.modules,"FRESH_PRIVATE_ORIGINAL_PACKAGE")
    package=types.ModuleType(name);package.__path__=[str(root)];package.__package__=name
    sys.modules[name]=package
    model=importlib.import_module(name+".model");resident=importlib.import_module(name+".resident_model")
    oracle=importlib.import_module("deployed_oracles");parser=importlib.import_module("act_contract")
    for module,path in ((model,root/"model.py"),(resident,root/"resident_model.py"),
       (oracle,b.owner_root/"upstream_pocket"/"bridge"/"deployed_oracles.py"),
       (parser,b.owner_root/"upstream_pocket"/"bridge"/"act_contract.py")):
        need(Path(module.__file__).resolve()==path,"ORIGINAL_LOADED_FILE_IDENTITY")
    return model,resident,oracle,parser.Adapter

def snapshots(b):
    directory=b.input_root/"snapshot";raw=b.bytes(directory/"MANIFEST.json")
    value=json.loads(raw);snap={}
    need(len(value["tensors"])==9,"ORIGINAL_NINE_SNAPSHOT_TENSORS")
    parts_read=0
    for row in value["tensors"]:
        parts=[];offset=0
        for part in row["parts"]:
            need(part["offset"]==offset and Path(part["name"]).name==part["name"],
              "ORIGINAL_ORDERED_TOP_LEVEL_PARTS")
            content=b.bytes(directory/part["name"]);parts_read+=1
            need(len(content)==part["bytes"] and sha(content)==part["sha256"],"EXACT_ORIGINAL_PART")
            parts.append(content);offset+=len(content)
        content=b"".join(parts)
        need(offset==row["bytes"] and sha(content)==row["sha256"],"FULL_PARENT_BASE_BIAS_IMAGE")
        need(row["name"] not in snap,"UNIQUE_ORIGINAL_SNAPSHOT_NAME");snap[row["name"]]=content
    need(parts_read==11,"ELEVEN_PARTS_NINE_TENSORS")
    return raw,snap

def run(b):
    b.activate_import_paths()
    from image_capture import capture_same_original_images,persist_capture
    import torch
    need(torch.__version__=="2.9.1+cpu","SAME_ORIGINAL_TORCH_CPU")
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    need(torch.get_num_threads()==torch.get_num_interop_threads()==1,"ONE_TORCH_THREAD")
    from pocket_scorer3_bytes import make_fixed_plan,PARSER_SHA
    from original_norm_receiver import make_original_norm_receiver
    model,resident,oracle,parser=original_modules(b)
    manifest,snap=snapshots(b)
    child=b.bytes(b.input_root/"CHILD.adapter.safetensors")
    selected=b.bytes(b.input_root/(b.config["selection"]+".adapter.safetensors"))
    plan=make_fixed_plan(parser,child,selected,b.config["selection"],manifest,parser_source_sha256=PARSER_SHA)
    context=make_original_norm_receiver(torch,model,resident,oracle,parser,plan,snap)
    need(sys.getprofile() is None,"NO_SDK_PROFILE_DURING_ORIGINAL_NORM_OBSERVATION")
    captured=capture_same_original_images(torch,context,oracle,plan,
               deadline=b.deadline_ns/1e9,counters=b.capture_counts)
    b.counts["original_norm_calls"]=b.capture_counts["original_norm_returns"]
    capture,descriptor=persist_capture(captured,b.out/"captured_images",deadline=b.deadline_ns/1e9)
    b.counts["effective_F32_image_files"]=6
    # Private receiver has been restored and is never called after this point.
    receiver_counts=dict(context["receiver_counts"])
    del context,model,resident,oracle,parser,snap,child,selected,plan,captured
    base={"schema":"hepta.full-image-exact-norm582.result.v1",
      "source_freeze_sha256":b.config["source_freeze"]["sha256"],"selection":b.config["selection"],
      "capture":descriptor,"original_norm_report":capture["original_norm_report"],
      "same_image_observation":capture["same_image_observation"],
      "private_A_and_all_original_state_restored_before_native":True,
      "original_norm_calls":1,"full_effective_calls":3,"receiver_counts":receiver_counts,
      "original_gate_replaced":False,"original_parent_rebased":False,
      "new_A_parameter_patch_native_calls":0,"new_model_forward_calls":0,
      "new_model_or_layer_constructors":0,"new_training_steps":0,"new_candidates_selected":0,
      "labels_features_old72_or_future_WATCH_rows_read":0,
      "scientific_sampler_calls":0,"all_runtime_entropy_or_import_RNG_calls_claimed_zero":False,
      "native_general_refinement_claimed":False,"model_quality_improvement_claimed":False,
      "production_adoption_count":0,"historical_r5_or_90_requalified":False,
      "cache_scope":"same captured bytes are exactly consumed once per prescribed page; no cross-run numeric cache"}
    if not capture["original_cpu_gate_accepted"]:
        base.update(status="completed_original_gate_rejection",old_and_new_budget_gates_pass=False,
          exact_additional_gate_pass=None,all_582_outputs_equal_independent_integer_reference=False,
          new_native_calls=0,new_VM_reference_cases=0,new_compiler_calls=0,
          all_new_leases_released=True,original_gate_failure_blocks_every_HIA_target=True)
        return base
    b.bound_open_guard.register_completed_capture(capture)
    baseline,custody_before=readonly_baseline(b)
    sys.setprofile(b.profile)
    try:
        b.make_service()
        result=run_complete(b,capture,baseline)
        b.close_service()
        custody_after=preserve_closed_store(b)
    finally:
        sys.setprofile(None)
        b.close_service()
    base.update(result)
    base.update(new_native_calls=582,installation=b.new_installation,
      SQL_baseline_custody=custody_before,retained_store_after=custody_after,
      old_cpu_gate_pass=True,exact_native_gate_is_additional=True,
      all_current_original_budget_inputs_are_same_full_F32_images=True)
    return base
