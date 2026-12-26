"""Five real-N2 Walsh trees and one full recursive-native-NDU pullback."""
import math
import numpy as np
import qvi_batch as q
import ndu_weighted_driver as driver
import hcsn_weighted_adapter as old_adapter
import natural400_core as old_core
import natural400_bank as bank
import natural400_input as inp
import natural400_media as media
import natural400_terminal as terminal
import memory_codec as memory
import neural_media_codecs as codec
import natural400_walsh_core as core
import natural400_walsh_adjoint as adjoint
import natural400_objective_walsh_native as objective
import initial_walsh_field as initial
import walsh_tree_parameters as parameters
from natural400_common import owned
from nobj_support import Meter as BaseMeter,Patch
from native_walsh_entry import NativeWalshScope
from walsh_tree_inputs import load
from walsh_tree_math import (H,directions,shifted_owner,make_extension,extension,
    attach_leaf_bars,pair_gradient,finite_difference,references,once_chain_check,fee_check)

# These two prices are declared numerical inputs, not measured hardware prices.
EXTRA_INITIAL_FEE=(1/2000,2/2000)

class Meter(BaseMeter):
    def __init__(self,store):
        super().__init__(store)
        self.native_rows=[];self.first_bar=None;self.bridge_bar=None;self.input_seed=None
    def snapshot(self,label,value,completed_call=None):
        name=super().snapshot(label,value,completed_call)
        if label=="native_numeric_original":self.native_rows.append(value)
        return name
    def call(self,label,function,*args,**kwargs):
        value=super().call(label,function,*args,**kwargs)
        if label=="walsh_initial_pullback":
            if self.first_bar is not None:raise ValueError("Exactly one aggregate root initial pullback")
            self.first_bar={k:owned(value[k]) for k in ("embedding","missing","encoded")}
        elif label=="input_pullback":
            if self.bridge_bar is not None:raise ValueError("Exactly one old input bridge pullback")
            self.input_seed=owned(args[1])
            self.bridge_bar={k:owned(value[k]) for k in ("embedding","missing")}
        return value

def _guard(patch):
    for owner,name in ((codec,"decode"),(memory,"admit"),(memory,"serialize_integers"),
        (media,"compose"),(media,"exact_reward"),(old_core,"emit"),(old_core,"emit_all"),
        (core,"emit"),(core,"emit_all"),(terminal,"score_leaf"),(terminal,"score_tree"),
        (terminal,"make_proposal_pair"),(terminal,"compose_proposal"),
        (bank.Bank,"observations"),(bank.Bank,"reward_targets")):
        original=getattr(owner,name)
        def denied(*args,_label=owner.__name__+"."+name,**kwargs):
            raise RuntimeError("Outside frozen continuous-NDU qualification: "+_label)
        patch.originals.append((owner,name,original));setattr(owner,name,denied)

def _bind(patch):
    rows=((core,"make_owner","walsh_core_owner"),(core,"forward","tree_forward"),
          (core,"actor","actor"),(adjoint,"proposal_pullback","tree_pullback"),
          (initial,"make_owner","walsh_initial_owner"),(initial,"forward","walsh_initial_forward"),
          (initial,"project","walsh_project"),(initial,"work","walsh_work"),
          (initial,"pullback","walsh_initial_pullback"),
          (initial,"project_pullback","walsh_project_pullback"))
    for row in rows:patch.bind(*row)
    _guard(patch)

def check(meter,name,row):
    meter.keep(name+"_return_before_assert",row)
    if row.get("passed") is not True:raise AssertionError("Frozen Walsh tree check: "+name)

def count_summary(meter):
    totals={}
    for key,row in meter.calls.items():
        name=key.split(":",1)[1]
        dest=totals.setdefault(name,{k:0 for k in row})
        for k,v in row.items():dest[k]+=v
    expected={"tree_forward":5,"input_forward":5,"walsh_initial_forward":5,
      "walsh_project":5,"walsh_work":5,"readout_forward":105,"composed_forward":105,
      "actor":105,"kernel_forward":50,"q_rollout":100,"q_step":1600,
      "native_objective_independent":5,"c0_forward":50,"native_objective_cotangents":1,
      "c0_reverse":10,"tree_pullback":1,"head_pullback":21,"readout_pullback":21,
      "kernel_pullback":10,"q_pullback":20,"walsh_initial_pullback":1,
      "walsh_project_pullback":1,"input_pullback":1,"walsh_core_owner":4,
      "walsh_initial_owner":4,"input_owner":4,"head_owner":4,
      "restore_compact_input":1,"fixed_joint_direction":1,"fixed_continuous_extension":1,
      "attach_continuous_leaf_bars":1,"flatten_twenty_block_gradient":1,
      "full_direction_pairing":1,"new_saved_word_native_reference":1,"single_root_chain":1,
      "declared_root_cost_check":1,"shifted_twenty_block_owner":4,
      "continuous_leaf_extension":4,"new_full_NDU_central_difference":2}
    bad=[]
    if set(totals)!=set(expected):
        bad.append({"actual_role_membership":sorted(totals),"expected_role_membership":sorted(expected)})
    for name,n in expected.items():
        row=totals.get(name,{})
        if any(row.get(k)!=n for k in ("requested","attempted","returned")) or any(
                row.get(k)!=0 for k in ("failed","refused_before_call")):
            bad.append({"operation":name,"expected":n,"actual":row})
    for key,row in meter.calls.items():
        if (row["requested"]!=row["attempted"] or row["attempted"]!=row["returned"]
            or row["failed"] or row["refused_before_call"]
            or meter.retained_by_role.get(key,0)!=row["returned"]):
            bad.append({"actual_call_prefix_not_complete":key})
    if meter.stack or meter.logging_errors:bad.append({"ledger_not_closed":True})
    forbidden=("q_initial","q_initial_pullback","compose","emit_all","decode","serialize",
               "score_leaf","score_tree","conditional_actual","proposal_pair",
               "proposal_compose","bank_targets","bank_observations")
    for name in forbidden:
        if totals.get(name,{}).get("attempted",0):
            bad.append({"forbidden_operation":name,"actual":totals[name]})
    wanted_measured={"c0_scalar_forwards_returned":100,"c0_scalar_reverses_returned":20,
             "qvi_step_examples_returned":3200,"complete_head_examples_returned":210,
             "complete_tree_examples_returned":10}
    for key,value in wanted_measured.items():
        if meter.measured.get(key)!=value:bad.append({"measured":key,"expected":value,
                                                     "actual":meter.measured.get(key)})
    command_counts={}
    for row in meter.native_rows:
        if row.get("operation")=="native_numeric" and row.get("phase")=="request":
            name=row["command"];command_counts[name]=command_counts.get(name,0)+1
    if command_counts!={"HELLO":1,"LINEARIZE":100,"VJP":20,"QUIT":1}:
        bad.append({"native_commands":command_counts})
    ends=[r for r in meter.native_rows if r.get("operation")=="native_worker_terminal"]
    if (len(ends)!=1 or ends[0].get("exit_code")!=0 or ends[0].get("failed")
        or ends[0].get("stdout_tail_hex") or ends[0].get("stderr_hex")):
        bad.append({"native_terminal":ends})
    return {"passed":not bad,"mismatch":bad,"expected_all_calls":expected,"expected_total_actual_named_calls":2267,
       "actual_calls":totals,"all_actual_named_calls":sum(r["returned"] for r in totals.values()),
       "last_call_id_is_not_a_call_count":meter.serial,
       "measured":dict(meter.measured),"native_commands":command_counts,
       "old_qualifications_replayed":0,"new_bank_targets_encoder_or_hardcodec_calls":0}

def run(meter,input_binding,build_binding,output,source_manifest_sha256):
    meter.phase="retained_input";meter.case="same_two_rows_and_saved_first_Walsh_parameters"
    fixture=meter.call("restore_compact_input",lambda binding,out:load(
        binding,out,lambda row:meter.snapshot("original_input_read",row)),input_binding,output)
    meter.phase="walsh_native_ndu";meter.case="fixed_joint_direction"
    direction=meter.call("fixed_joint_direction",directions,fixture)
    fee=owned(np.array(EXTRA_INITIAL_FEE,dtype="<f8"))
    original_adapter=old_adapter.HcsnWeightedAdapter(q,driver)
    with Patch(meter,original_adapter) as patch:
        _bind(patch)
        with NativeWalshScope(meter,patch,build_binding,before_compute=meter.store.gate) as native:
            base=core.forward(fixture["owner"],fixture["embedding"],fixture["packets"],
                fixture["kernel"],source_manifest_sha256=source_manifest_sha256,
                qualification_initial_fee=fee)
            coefficients=meter.call("fixed_continuous_extension",make_extension,base)
            obj=objective.evaluate_independent_inputs(base,fixture["gross"],fixture["moments"],
                native.adapter,retain_c0=meter.c0_retainer(),native_profile=True)
            bars=native.recursive_cotangents(base,obj)
            bars=meter.call("attach_continuous_leaf_bars",attach_leaf_bars,bars,coefficients)
            gradient,upstream,reverse_counts=adjoint.proposal_pullback(base,bars["head_bars"],
                bars["actor_logit_bars"],bars["signal_probability_bars"],bars["state_bars"])
            flat=meter.call("flatten_twenty_block_gradient",parameters.flatten_gradient,gradient)
            pairing=meter.call("full_direction_pairing",pair_gradient,flat,upstream,direction)
            exact=meter.call("new_saved_word_native_reference",references,obj,tuple(meter.native_rows))
            check(meter,"actual_native_law_VJP",exact)
            if meter.first_bar is None or meter.bridge_bar is None:
                raise ValueError("Both independently retained chain components required")
            chain=meter.call("single_root_chain",once_chain_check,
                             upstream,meter.first_bar,meter.bridge_bar)
            check(meter,"single_root_and_embedding_chain",chain)
            if (reverse_counts["complete_edge_reverse_sweeps"]!=20
                or reverse_counts["initial_reverse_sweeps"]!=1
                or reverse_counts["input_bridge_reverse_sweeps"]!=1
                or reverse_counts["legacy_initial_reverse_sweeps"]!=0):
                raise ValueError("Twenty edges, one Walsh initial and one input bridge")
            cost=meter.call("declared_root_cost_check",fee_check,obj,base,bars)
            check(meter,"extra_cost_once",cost)
            trials=[]
            for h in (H,H/2):
                values=[]
                for sign in (1,-1):
                    owner=meter.call("shifted_twenty_block_owner",shifted_owner,
                                     fixture,direction,sign*h)
                    embedding=owned(fixture["embedding"]+sign*h*direction["embedding"])
                    tree=core.forward(owner,embedding,fixture["packets"],fixture["kernel"],
                        source_manifest_sha256=source_manifest_sha256,qualification_initial_fee=fee)
                    gross=meter.call("continuous_leaf_extension",extension,tree,base,fixture,coefficients)
                    trial=objective.evaluate_independent_inputs(tree,gross,fixture["moments"],
                        native.adapter,retain_c0=meter.c0_retainer(),native_profile=True)
                    row={"h":h,"sign":sign,"tree_identity":tree.identity,
                         "objective_identity":trial.identity,"recursive_ndu":float(trial.recursive_ndu),
                         "declared_fee":EXTRA_INITIAL_FEE,"gross":gross,"moments":fixture["moments"]}
                    meter.keep("actual_joint_scalar",row);values.append(row)
                    del trial,tree,owner
                fd=meter.call("new_full_NDU_central_difference",finite_difference,
                    values[0]["recursive_ndu"],values[1]["recursive_ndu"],pairing["analytic"],h)
                trials.append(fd);check(meter,"joint_h_"+h.hex().replace("-","m").replace(".","p"),fd)
            scope={"source_manifest_sha256":source_manifest_sha256,
                "native_binding":native.adapter.native_binding,
                "original_owner":fixture["original_owner"].identity,"new_owner":base.owner.identity,
                "original_inputs":fixture["provenance"],"original_array_words":fixture["original_words"],
                "base_tree":base.identity,"base_objective":obj.identity,
                "base_recursive_ndu":float(obj.recursive_ndu),
                "base_external_ce_independent_moment_diagnostic":float(obj.external_ce),
                "parameter_words":826119,"parameter_blocks":parameters.NAMES,
                "initial_parameter_words":792,"physical_reverse_counts":reverse_counts,
                "embedding_bar_shape":upstream["embedding"].shape,
                "missing_bar_shape":upstream["missing"].shape,
                "continuous_leaf_definition":"G_saved + fixed full-head linear perturbation around this Walsh base",
                "saved_G_is_new_hard_quality":False,"hard_codec_gradient_claimed":False,
                "external_CE_gradient_qualified":False,"cost_calibrated":False,
                "training_or_adoption":False,"authority":"DENY_ALL"}
    counts=count_summary(meter);check(meter,"complete_fixed_work_matrix",counts)
    result={"schema":"ndu.walsh-native-real-tree.result.v1","passed":True,"scope":scope,
       "exact_reference":exact,"single_chain":chain,"root_cost":cost,"direction_pairing":pairing,
       "full_NDU_fd":tuple(trials),"complete_counts":counts,
       "remaining_scope":"One fixed continuous leaf extension on real retained N2; no hard-score improvement",
       "negative_outcomes_retained":True}
    meter.keep("complete_result_return_before_assert",result)
    return result
