"""One fixed real N2 retained-law integration; no codec, targets or optimizer."""
import math
import numpy as np
import qvi_batch as q
import ndu_weighted_driver as driver
import hcsn_weighted_adapter as old_adapter
import natural400_core as core
import natural400_input as inp
import natural400_media as media
import natural400_bank as bank
import natural400_terminal as terminal
import memory_codec as memory
import neural_media_codecs as codec
import natural400_adjoint as adjoint
import natural400_objective_native as objective
import ntrain_parameters as parameters
from natural400_common import owned
from nobj_support import Meter as BaseMeter,Patch
from native_recursive_entry import NativeRecursiveScope
from integration_inputs import load
from integration_compact import retain_fixture
from integration_math import (H,directions,shifted_owner,make_extension,extension,
    attach_leaf_bars,pair_gradient,finite_difference,saved_base_comparison,references)

class Meter(BaseMeter):
    def __init__(self,store):
        super().__init__(store)
        self.native_rows=[];self.input_seed=None;self.input_bar=None
    def snapshot(self,label,value,completed_call=None):
        name=super().snapshot(label,value,completed_call)
        if label=="native_numeric_original":
            self.native_rows.append(value)
        return name
    def call(self,label,function,*args,**kwargs):
        value=super().call(label,function,*args,**kwargs)
        if label=="input_pullback":
            if self.input_seed is not None:raise ValueError("Initial input pullback must be unique")
            self.input_seed=owned(args[1])
            self.input_bar={name:owned(a) for name,a in value.items()}
        return value

def deny_science_outside_contract(patch):
    # Guard old hard-generation, target and bank routes before any actual call.
    for owner,name in ((codec,"decode"),(memory,"admit"),(memory,"serialize_integers"),
        (media,"compose"),(media,"exact_reward"),(core,"emit"),(core,"emit_all"),
        (terminal,"score_leaf"),(terminal,"score_tree"),(terminal,"make_proposal_pair"),
        (terminal,"compose_proposal"),(bank.Bank,"observations"),(bank.Bank,"reward_targets")):
        original=getattr(owner,name)
        def fail(*args,_name=owner.__name__+"."+name,**kwargs):
            raise RuntimeError("Outside real-tree integration contract: "+_name)
        patch.originals.append((owner,name,original))
        setattr(owner,name,fail)

def check(meter,name,row):
    meter.keep(name+"_return_before_assert",row)
    if row.get("passed") is not True:
        raise AssertionError("Frozen integration check failed: "+name)

def pooled_value(obj):
    return float(obj.recursive_ndu)

def count_summary(meter):
    totals={}
    for key,row in meter.calls.items():
        name=key.split(":",1)[1]
        dest=totals.setdefault(name,{k:0 for k in row})
        for k,v in row.items():dest[k]+=v
    wanted={"tree_forward":5,"input_forward":9,"q_initial":5,
        "readout_forward":105,"composed_forward":105,"actor":105,"kernel_forward":50,
        "q_rollout":100,"q_step":1600,"native_objective_independent":5,"c0_forward":50,
        "native_objective_cotangents":1,"c0_reverse":10,"tree_pullback":1,
        "head_pullback":21,"readout_pullback":21,"kernel_pullback":10,
        "q_pullback":20,"q_initial_pullback":1,"input_pullback":1}
    mismatch=[]
    for name,n in wanted.items():
        row=totals.get(name,{})
        if any(row.get(k)!=n for k in ("requested","attempted","returned")) or any(
                row.get(k)!=0 for k in ("failed","refused_before_call")):
            mismatch.append({"operation":name,"expected":n,"actual":row})
    measured=meter.measured
    for key,n in {"c0_scalar_forwards_returned":100,"c0_scalar_reverses_returned":20,
                  "qvi_step_examples_returned":3200,"complete_head_examples_returned":210,
                  "complete_tree_examples_returned":10}.items():
        if measured.get(key)!=n:mismatch.append({"operation":key,"expected":n,"actual":measured.get(key)})
    forbidden=("compose","emit_all","decode","serialize","score_leaf","score_tree",
               "conditional_actual","proposal_pair","proposal_compose","bank_targets")
    if any(totals.get(name,{}).get("attempted",0) for name in forbidden):
        mismatch.append({"unexpected_science":True})
    commands=[x for x in meter.native_rows
              if x.get("operation")=="native_numeric" and x.get("phase")=="request"]
    command_counts={}
    for row in commands:command_counts[row["command"]]=command_counts.get(row["command"],0)+1
    if command_counts!={"HELLO":1,"LINEARIZE":100,"VJP":20,"QUIT":1}:
        mismatch.append({"native_commands":command_counts})
    terminal=[x for x in meter.native_rows if x.get("operation")=="native_worker_terminal"]
    if len(terminal)!=1 or terminal[0].get("exit_code")!=0 or terminal[0].get("failed") or terminal[0].get("stderr_hex") or terminal[0].get("stdout_tail_hex"):
        mismatch.append({"native_terminal":terminal})
    return {"passed":not mismatch,"mismatch":mismatch,"actual_calls":totals,
        "expected_selected_actual_calls":wanted,"measured":dict(measured),
        "protocol_request_records":len(commands),"native_command_counts":command_counts,
        "new_codec_targets_eval_encoder_training_calls":0,
        "old25_or10_tests_replayed":0}

def run(meter,input_binding,build_binding,output):
    meter.phase="retained_input";meter.case="paired372_first_two_train_rows"
    fixture=meter.call("restore_train_only",lambda binding:load(binding,
        lambda row:meter.snapshot("original_input_read",row)),input_binding)
    compact=meter.call("compact_N2_input",retain_fixture,fixture,output)
    # The restore above uses only explicit word factories and validators.
    # It does not import a captured class or reconstruct a Tree.
    meter.phase="fixed_integration"
    original_adapter=old_adapter.HcsnWeightedAdapter(q,driver)
    direction=meter.call("fixed_direction",directions,fixture)
    if direction["word_count"]!=825327 or len(direction["blocks"])!=17:
        raise ValueError("Original complete parameter layout required")
    with Patch(meter,original_adapter) as patch:
        deny_science_outside_contract(patch)
        with NativeRecursiveScope(meter,patch,build_binding,before_compute=meter.store.gate) as native:
            base=core.forward(fixture["owner"],fixture["embedding"],fixture["packets"],fixture["kernel"])
            coeff=meter.call("leaf_extension_coefficients",make_extension,base)
            obj=objective.evaluate_independent_inputs(base,fixture["gross"],fixture["moments"],
                native.adapter,retain_c0=meter.c0_retainer(),native_profile=True)
            base_comparison=meter.call("saved_base_comparison",saved_base_comparison,base,fixture,obj)
            check(meter,"saved_base_and_C0",base_comparison)
            bars=native.recursive_cotangents(base,obj)
            bars=meter.call("attach_continuous_leaf_bars",attach_leaf_bars,bars,coeff)
            gradient,upstream,reverse_counts=adjoint.proposal_pullback(base,bars["head_bars"],
                bars["actor_logit_bars"],bars["signal_probability_bars"],bars["state_bars"])
            flat=meter.call("flatten_full_gradient",parameters.flatten_gradient,gradient)
            pairing=meter.call("full_direction_pairing",pair_gradient,flat,upstream,direction)
            exact=meter.call("exact_population_and_VJP_reference",references,obj,tuple(meter.native_rows))
            check(meter,"exact_saved_word_reference",exact)
            if (reverse_counts["complete_edge_reverse_sweeps"]!=20 or
                reverse_counts["initial_reverse_sweeps"]!=1 or meter.input_seed is None):
                raise ValueError("One full carry aggregation and one root/input pullback required")
            trials=[]
            for h in (H,H/2):
                values=[]
                for sign in (1,-1):
                    t=sign*h
                    owner=meter.call("shifted_full_owner",shifted_owner,fixture,direction,t)
                    embedding=owned(fixture["embedding"]+t*direction["embedding"])
                    tree=core.forward(owner,embedding,fixture["packets"],fixture["kernel"])
                    gross=meter.call("continuous_leaf_extension",extension,tree,base,fixture,coeff)
                    trial=objective.evaluate_independent_inputs(tree,gross,fixture["moments"],
                        native.adapter,retain_c0=meter.c0_retainer(),native_profile=True)
                    returned={"h":h,"sign":sign,"tree_identity":tree.identity,
                        "objective_identity":trial.identity,"recursive_ndu":pooled_value(trial),
                        "gross":gross,"unchanged_moments":fixture["moments"]}
                    meter.keep("mixed_direction_actual_scalar",returned);values.append(returned)
                    del trial,tree,owner
                fd=meter.call("full_graph_central_difference",finite_difference,
                    values[0]["recursive_ndu"],values[1]["recursive_ndu"],pairing["analytic"],h)
                trials.append(fd);check(meter,"mixed_graph_h_"+h.hex().replace("-","m").replace(".","p"),fd)
            # This validates the continuous input bridge using the one actual
            # global seed. It never changes ObservedPacket/mask or calls a tree.
            missing_analytic=float(np.sum(upstream["missing"]*direction["missing"]))
            missing=[]
            for h in (H,H/2):
                values=[]
                for sign in (1,-1):
                    fraction=owned(fixture["missing"]+sign*h*direction["missing"])
                    out,tape=inp.forward(fixture["owner"].input_weights,fixture["embedding"],fraction)
                    scalar=float(np.sum(out*meter.input_seed))
                    meter.keep("local_missing_scalar",{"h":h,"sign":sign,"missing":fraction,
                        "output":out,"fixed_global_seed":meter.input_seed,"scalar":scalar})
                    values.append(scalar)
                fd=meter.call("local_missing_central_difference",finite_difference,
                              values[0],values[1],missing_analytic,h)
                missing.append(fd);check(meter,"local_missing_h_"+h.hex().replace("-","m").replace(".","p"),fd)
            scope={"native_binding":native.adapter.native_binding,
                "compact_N2_input":compact,"base_owner":base.owner.identity,"base_tree":base.identity,
                "base_objective":obj.identity,"input_capture":fixture["provenance"],
                "base_recursive_ndu":pooled_value(obj),"base_external_ce_diagnostic":float(obj.external_ce),
                "full_parameter_words":825327,"physical_reverse_counts":reverse_counts,
                "parameter_block_names":parameters.NAMES,"embedding_bar_shape":upstream["embedding"].shape,
                "missing_bar_shape":upstream["missing"].shape,"hard_codec_gradient_claimed":False,
                "actual_training_or_adoption":False,"authority":"DENY_ALL"}
    # QUIT and worker actual exit are already retained when the scope exits.
    counts=count_summary(meter)
    check(meter,"fixed_complete_work_counts",counts)
    result={"schema":"ndu.native-c0.real-tree.result.v1","passed":True,
        "scope":scope,"base_comparison":base_comparison,"exact_reference":exact,
        "direction_pairing":pairing,"full_graph_fd":tuple(trials),"local_missing_fd":tuple(missing),
        "complete_counts":counts,"negative_outcomes_retained":True,
        "remaining_scope":"One real N2 graph; not the 4-microbatch pool, not hardcodec differentiation"}
    meter.keep("complete_result_return_before_assert",result)
    return result
