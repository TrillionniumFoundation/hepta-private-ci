"""Constructed-only qualification; never open any original scientific input role."""
from collections import defaultdict
from fractions import Fraction as F
from itertools import product
import argparse
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time
import traceback
import types

HERE = Path(__file__).resolve().parent
import retained_io as rio
import policy_core as core
import resume_ir as resume

def need(ok, message):
    if not ok:
        raise AssertionError(message)

def expect_error(call, kind=Exception, contains=None):
    try:
        call()
    except kind as error:
        need(contains is None or contains in str(error), "unexpected refusal:" + str(error))
        return str(error)
    raise AssertionError("expected refusal did not occur")

def retally(worlds):
    """Independent direct terminal outcome table used only to construct fixtures."""
    for w in worlds:
        for data in w["laws"].values():
            table, reward, fee = {}, F(0), F(0)
            for i, state in enumerate(w["states"]):
                action = w["old"]["actions"]["A"][i]
                if action not in core.ACTIONS:
                    continue
                mass, q, charge = F(data["occupancy"][i]), F(data["posteriors"][i]), F(state["charges"])
                if action == 0:
                    outcomes = [(-charge, F(1))]
                else:
                    probability = q if action == 5 else 1 - q
                    outcomes = [(1-charge, probability), (-1-charge, 1-probability)]
                for y, p in outcomes:
                    if mass * p:
                        table[y] = table.get(y, F(0)) + mass*p
                reward += mass * F(data["rewards"][i][action])
                fee += mass * charge
            data.update(baseline_root=str(reward-fee), baseline_fee=str(fee), baseline_eta="0",
                        baseline_distribution=[[str(y), str(p)] for y, p in sorted(table.items())])
    return worlds

def simple_worlds(classes=(101,), masses=(F(1),), old_action=0, charge=F(1,4),
                  q_learned=F(127,128), q_independent=F(63,64)):
    result = []
    for world in core.WORLDS:
        states = [{"tick": 0, "charges": 0.0}] + [
            {"tick": 6, "charges": float(charge)} for _ in classes]
        actions = [1] + [old_action] * len(classes)
        laws = {}
        for law, q in zip(core.LAWS, (q_learned, q_independent), strict=True):
            qs = [F(1,2)] + [q] * len(classes)
            laws[law] = {"occupancy": [str(F(1)), *map(str, masses)],
                         "posteriors": list(map(float, qs)),
                         "rewards": [[0.0, 0.0, 0.0, 0.0, float(1-2*p), float(2*p-1)]
                                     for p in qs]}
        result.append({"world": world, "states": states,
                       "masks": [[True]*6] + [[True,False,False,False,True,True]
                                             for _ in classes],
                       "class_ids": [0, *classes], "old": {"actions": {"A": actions}},
                       "laws": laws})
    return retally(result)

def option(action, vector, ordinal=0):
    v = tuple(F(x) for x in vector)
    return {"ordinal": ordinal, "actions": (action,), "group_deltas": v,
            "objective": sum(v, F(0))/4}

def part(cid, options):
    return {"classes": [cid], "options": options, "tuples_examined": 3,
            "tuples_planned": 3, "all_options_retained": True}

def main(args):
    start = time.monotonic()
    protocol_raw = (HERE/"PROTOCOL.json").read_bytes()
    protocol = rio.parse(protocol_raw)
    caps = protocol["caps"]
    names = ("policy_core.py", "retained_io.py", "resume_ir.py", "run_policy.py", "qualify.py",
             "PROTOCOL.json", "PROTOCOL_V1.json", "PARENT_SOURCE_LOCK.json", "PARENT_QUALIFICATION.json")
    source_sha = {name: hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in names}
    rows, counters = [], defaultdict(int)
    def run(name, function):
        before = time.monotonic()
        detail = function()
        rows.append({"case": name, "status": "PASS", "seconds": time.monotonic()-before,
                     **(detail or {})})
    original = rio.source_bundle(args.original_source, protocol)
    with tempfile.TemporaryDirectory(prefix=".qualification-source-", dir=HERE) as td:
        snapshot = Path(td)
        for name, raw in original.items():
            path = snapshot/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        modules = rio.bind_modules(original, snapshot)
        ops = modules["terminal_substitution"]
        # Reuse only the old constructed fixture generator, never its old main/suite.
        old_sweep = types.ModuleType("exact_sweep")
        old_sweep.__file__ = str(snapshot/"exact_sweep.py")
        sys.modules["exact_sweep"] = old_sweep
        exec(compile(original["exact_sweep.py"], old_sweep.__file__, "exec"), old_sweep.__dict__)
        fixture = {"__name__": "verified_old_constructed_fixture",
                   "__file__": str(snapshot/"qualify_sweep.py")}
        exec(compile(original["qualify_sweep.py"], fixture["__file__"], "exec"), fixture)

        def oracle_all(worlds, ir, actions):
            seen = {}
            records = []
            for w in worlds:
                old = w["old"]["actions"]["A"]
                new = [actions.get(w["class_ids"][i], 0) if s["tick"] == 6 else old[i]
                       for i, s in enumerate(w["states"])]
                for law in core.LAWS:
                    data = w["laws"][law]
                    result = ops.evaluate_T6_root(
                        w["states"], w["masks"], data["occupancy"], data["posteriors"],
                        data["rewards"], old, new, data["baseline_root"],
                        data["baseline_fee"], data["baseline_eta"], data["baseline_distribution"])
                    counters["independent_original_full_law_replays"] += 1
                    seen[(w["world"], law)] = result
                    records.append({"mode": "PROJECTED_BELIEF", "world": w["world"],
                                    "law": law, "result": result})
            for root in ir["roots"]:
                got = core.evaluate_root(root, actions, caps)
                want = seen[(root["world"], root["law"])]
                need(got["delta"] == F(want["delta_primary_exact"]), "exact stored-primary equality")
                need(got["cvar"] == F(want["candidate_risk"]["lower_CVaR_5_percent"]),
                     "exact whole-root CVaR")
                need(got["negative_probability"] ==
                     F(want["candidate_risk"]["negative_probability"]), "exact P(R<0)")
                need(got["table"] == {F(y):F(p) for y,p in want["candidate_root_distribution"]},
                     "whole atom table equality independent of risk scalar")
            return modules["objective"].summarize_primary(records)

        def full_fixture():
            data = fixture["worlds"]()
            for w in data:
                for law in core.LAWS:
                    data_reward = w["laws"][law]["rewards"][2]
                    data_reward[5] += 2.0**-44
            retally(data)
            ir = core.build_ir(data, ops, caps)
            need(ir["active_classes"] == [101,102] and ir["terminal_classes"] == [101,102,103],
                 "zero-occupancy class removed only from root optimization")
            need(all(root["prefix"] == {F(-1,4):F(1,4)} for root in ir["roots"]),
                 "all preT6 STOP mass retained")
            topology = core.components(ir, caps)
            need(len(topology["components"]) == 1 and topology["total_local_tuples"] == 9,
                 "shared classes and both laws stay one component")
            feasible = {}
            correction_seen = False
            for a,b in product(core.ACTIONS, repeat=2):
                acts = {101:a,102:b}
                gate = oracle_all(data, ir, acts)
                for root in ir["roots"]:
                    got = core.evaluate_root(root, acts, caps)
                    old_mean = sum((y*p for y,p in root["baseline_table"].items()), F(0))
                    new_mean = sum((y*p for y,p in got["table"].items()), F(0))
                    correction_seen |= got["delta"] != new_mean-old_mean
                if gate["all64_root_lower_CVaR5_nondecreasing"] and gate["all64_root_negative_probability_nonincreasing"]:
                    feasible[(a,b)] = tuple(F(gate["groups"][g]["mean_delta_primary_exact"])
                                             for g in core.GROUPS)
            enumerated, work = core.enumerate_components(ir, topology, caps)
            actual = {o["actions"]:o["group_deltas"] for o in enumerated[0]["options"]}
            need(actual == feasible, "retain all and only root-risk-feasible local tuples")
            need(correction_seen, "stored reward correction actually exercised")
            need(data[0]["old"]["actions"]["A"][2] != data[1]["old"]["actions"]["A"][2],
                 "incumbent varies inside common class")
            return {"tuples":9, "independent_root_replays":576,
                    "all_root_laws_and_primary_exact":True,
                    "stored_reward_roundoff_exercised":True,
                    "risk_feasible_options":len(feasible), **work}
        run("all_ternary_policies_match_original64_with_prefix_roundoff_and_zero_occupancy", full_fixture)

        def positive_fixture():
            data = simple_worlds()
            ir = core.build_ir(data, ops, caps)
            parts, _ = core.enumerate_components(ir, core.components(ir,caps), caps)
            got = core.master(parts, caps)
            need(got["status"] == "EXACT_COMMON_POLICY_OPTIMUM" and
                 got["policy_optimum"] == F(125,128) and got["witness"] == {101:5},
                 "common CALL is exact finite optimum")
            validated = rio.validate_witness(data, ir, got["witness"], modules, lambda:None)
            counters["independent_original_full_law_replays"] += 64
            need(validated["gate"]["development_gate"], "original positive full64 gate")
            need(F(validated["gate"]["equal_weight64_mean_delta_exact"]) == got["policy_optimum"],
                 "independent positive objective")
            return {"independent_root_replays":64, "policy_optimum_exact":"125/128",
                    "weight_representability_claimed":False}
        run("positive_anchor_counterexample_policy_optimum_and_original64_validation", positive_fixture)

        def zero_fixture():
            data = simple_worlds(old_action=5, charge=F(0),
                                 q_learned=F(1,2), q_independent=F(1,2))
            ir = core.build_ir(data, ops, caps)
            parts,_ = core.enumerate_components(ir,core.components(ir,caps),caps)
            need(len(parts[0]["options"]) == 3, "retain all three equal-primary risk options")
            got = core.master(parts,caps)
            need(got["policy_optimum"] == 0 and not got["development_gate"]
                 and got["strict_improvement_possible"] is False,
                 "strict gate not replaced by weak nonnegative")
            return {"all_three_actions_retained":True, "zero_not_counted_as_strict_gain":True}
        run("zero_optimum_and_three_terminal_actions",zero_fixture)

        def topology_refusal():
            data = simple_worlds(classes=tuple(range(100,111)), masses=(F(1,11),)*11)
            ir = core.build_ir(data,ops,caps)
            topology = core.components(ir,caps)
            need(topology["status"] == "TOPOLOGY_CAP" and
                 topology["policy_evaluations_started"] == 0, "cap before enumeration")
            expect_error(lambda:core.enumerate_components(ir,topology,caps), ValueError,
                         "no enumeration")
            return {"active_classes":11,"largest_component":11,"policy_evaluations":0,
                    "infeasibility_claimed":False}
        run("oversize_component_refused_before_policy_search",topology_refusal)

        def tiny_edge():
            epsilon = F(1,2**2000)
            data = simple_worlds(classes=(101,202), masses=(1-epsilon,epsilon),
                                 old_action=5, charge=F(0),
                                 q_learned=F(1,2),q_independent=F(1,2))
            ir = core.build_ir(data,ops,caps)
            topology = core.components(ir,caps)
            need(len(topology["components"]) == 1 and
                 topology["components"][0]["classes"] == [101,202],
                 "tiny exact positive edge must connect graph")
            need(ir["roots"][0]["classes"][202]["mass"] == epsilon, "no occupancy clipping")
            return {"positive_edge":"1/2^2000","edge_retained":True}
        run("tiny_positive_probability_not_dropped",tiny_edge)

        def non_dyadic_statistics():
            data = simple_worlds(classes=(101,202), masses=(F(1,3),F(2,3)),
                                 q_learned=F(3,4), q_independent=F(3,4))
            ir = core.build_ir(data,ops,caps)
            stats = core.rational_statistics(ir,caps)
            target = stats["targets"]["equal_weight64_objective"]["coefficient_LCM_after_common_class_aggregation"]
            need(target["exact"] and not target["dyadic"] and target["bits"] == 3,
                 "common-class target coefficient LCM is exactly6, not binary power")
            need(stats["domains"]["occurrence_incoming_probability"]["non_dyadic_denominator_occurrences"] == 128,
                 "all constructed 1/3 and2/3 probabilities counted")
            safe = stats["per_root"][0]["CVaR_all_threshold_safe_multiplier"]
            need(safe["exact_safe_multiplier_bit_length"] == 6 and
                 safe["actual_threshold_rows_expanded"] is False,
                 "CVaR sufficient multiplier48 not falsely called minimal")
            denominator, saturated = core.denominator_lcm([F(1,2**65536)])
            need(denominator is None and saturated["exact"] is False and
                 saturated["lower_bound_bits"] == 65537,
                 "LCM statistic cap retains rigorous lower bound")
            return {"target_coefficient_LCM_bits":3,"non_dyadic":True,
                    "CVaR_sufficient_multiplier_bits":6,"native_i64_claimed":False}
        run("non_dyadic_IR_statistics_and_bounded_LCM",non_dyadic_statistics)

        def compensate():
            parts = [part(10,[option(0,[F(1,2),F(-1,4),0,0])]),
                     part(20,[option(0,[F(-1,4),F(1,2),0,0])])]
            got = core.master(parts,caps)
            need(got["policy_optimum"] == F(1,8) and
                 got["group_deltas"] == (F(1,4),F(1,4),F(0),F(0))
                 and got["development_gate"], "components may compensate negative group contribution")
            return {"optimum_exact":"1/8"}
        run("global_group_compensation_not_locally_filtered",compensate)

        def tied():
            parts = [part(10,[option(0,[F(1,2),F(-1,4),0,0]),
                              option(4,[F(-1,4),F(1,2),0,0],1)]),
                     part(20,[option(0,[F(1,2),F(-1,4),0,0])])]
            got = core.master(parts,caps)
            need(got["witness"] == {10:4,20:0} and got["policy_optimum"] == F(1,8),
                 "different tied local choice restores global group feasibility")
            return {"master_combinations":got["master_combinations_examined"]}
        run("tied_local_argmax_requires_non_greedy_combination",tied)

        def suboptimal_local():
            choices = [part(10,[option(0,[1,F(-1,2),0,0]),
                                option(4,[0,F(1,4),0,0],1)])]
            got = core.master(choices,caps)
            need(got["upper_bound"] == F(1,8) and got["policy_optimum"] == F(1,16)
                 and got["witness"] == {10:4} and got["master_search_complete"],
                 "exact master may need a locally suboptimal option")
            return {"upper_bound_exact":"1/8","policy_optimum_exact":"1/16"}
        run("full_master_can_sacrifice_local_sum_for_four_groups",suboptimal_local)

        def impossible_groups():
            parts=[part(10,[option(0,[F(1,2),F(-1,4),0,0]),
                            option(4,[F(-1,4),F(1,2),0,0],1)])]
            got=core.master(parts,caps)
            need(got["status"]=="NO_FOUR_GROUP_FEASIBLE_COMMON_POLICY"
                 and got["master_search_complete"] and got["weak_feasible"] is False,
                 "global infeasibility distinct from nonempty local risk sets")
            return {"complete_master":True}
        run("nonempty_local_risk_sets_can_have_no_four_group_policy",impossible_groups)

        def unresolved_master():
            parts=[part(c,[option(0,[F(1,2),F(-1,4),0,0]),
                           option(4,[F(-1,4),F(1,2),0,0],1)]) for c in (10,20)]
            small=dict(caps,master_combinations=1)
            got=core.master(parts,small)
            need(got["status"]=="MASTER_CAP_UNRESOLVED" and
                 got["strict_improvement_possible"] is None and got["policy_optimum"] is None
                 and got["witness"] is None, "master cap cannot claim infeasibility/optimum")
            return {"synthetic_cap_override":1,"real_protocol_unchanged":True}
        run("master_budget_refusal_is_unresolved",unresolved_master)

        def malformed():
            data=simple_worlds()
            ir=core.build_ir(data,ops,caps)
            expect_error(lambda:core.evaluate_root(ir["roots"][0],{101:6},caps),ValueError,
                         "public legal action")
            broken=copy.deepcopy(data)
            broken[0]["laws"]["learned"]["baseline_distribution"]=[["100","1"]]
            expect_error(lambda:core.build_ir(broken,ops,caps),ValueError,
                         "negative atom")
            empty=part(1,[])
            got=core.master([empty],caps)
            need(got["status"]=="NO_ROOT_RISK_FEASIBLE_COMMON_POLICY" and
                 not got["strict_improvement_possible"], "no fallback assumption that A is class-measurable")
            return {"late_invalid_action_refused":True,"negative_prefix_refused":True,
                    "empty_local_set_not_replaced_with_A":True}
        run("invalid_action_negative_prefix_and_empty_local_set",malformed)

        def byte_boundaries():
            cache=rio.CachedClasses(modules)
            raw=bytes(680);hidden=bytes(384);pz=struct.pack("<2d",.5,0.)
            need(cache.add("iid_00",0,b"fixture",raw,hidden,pz)==0,"first synthetic class")
            need(cache.add("iid_00",1,b"fixture",raw,hidden,pz)==0,"same synthetic class")
            changed=hidden[:-8]+struct.pack("<d",1.)
            expect_error(lambda:cache.add("iid_00",2,b"fixture",raw,changed,pz),
                         ValueError,"bit equality")
            nan=hidden[:-8]+struct.pack("<d",math.nan)
            expect_error(lambda:cache.add("iid_00",2,b"new",raw,nan,pz),
                         ValueError,"finite cached")
            expect_error(lambda:rio.bind_modules(original,snapshot),ValueError,"fresh pinned")
            corrupt=snapshot/"vendor"/"projection.py"
            saved=corrupt.read_bytes()
            corrupt.write_bytes(saved+b"\n")
            expect_error(lambda:rio.source_bundle(snapshot,protocol),ValueError,
                         "bounded exact regular source")
            corrupt.write_bytes(saved)
            return {"hidden_word_mismatch_rejected":True,"NaN_rejected":True,
                    "module_cache_rejected":True,"source_mutation_rejected_before_data":True}
        run("cached_class_words_and_pinned_source_boundaries",byte_boundaries)

        def optimize_refused():
            command=[sys.executable,"-O",str(HERE/"qualify.py"),
                     "--original-source",str(args.original_source),"--output",str(HERE/"SHOULD_NOT_EXIST.json")]
            done=subprocess.run(command,capture_output=True,text=True,timeout=10)
            need(done.returncode!=0 and "PYTHON_OPTIMIZE_FORBIDDEN" in done.stderr,
                 "optimized qualification entry must refuse")
            need(not (HERE/"SHOULD_NOT_EXIST.json").exists(),"no optimized fake-PASS output")
            return {"optimized_entry_returncode":done.returncode}
        run("optimized_qualification_entry_rejected",optimize_refused)


        def hidden_fixture(data,ir):
            rows=[]
            for cid in ir["active_classes"]:
                raw=struct.pack("<48d",*[cid/1024.0]*48)
                members=[[w["world"],i] for w in data
                         for i,c in enumerate(w["class_ids"])
                         if c==cid and w["states"][i]["tick"]==6]
                rows.append({"class_id":cid,"CB_key_sha256":hashlib.sha256(str(cid).encode()).hexdigest(),
                    "projected_input_sha256":hashlib.sha256(("projected"+str(cid)).encode()).hexdigest(),
                    "members":members,"hidden48":{**rio.identity(raw),
                    "format":"48 little-endian IEEE F64 words",
                    "words_le_hex":[raw[i:i+8].hex() for i in range(0,384,8)]},
                    "original_projected_p_z_words_le_hex":struct.pack("<2d",.5,0.).hex()})
            return {"source":"Original pinned projected hidden48 bytes; no forward","active_classes":rows}

        def amendment_scope():
            previous=rio.parse((HERE/"PROTOCOL_V1.json").read_bytes())
            resume.validate_amendment(protocol,previous,protocol["continuation"])
            for mutate in (
                lambda p:p["caps"].__setitem__("total_local_ternary_tuples",100001),
                lambda p:p["policy"]["risk"].append("ES0_nondecreasing"),
                lambda p:p["caps"].__setitem__("classes_per_component",11),
            ):
                bad=copy.deepcopy(protocol);mutate(bad)
                expect_error(lambda:resume.validate_amendment(bad,previous,bad["continuation"]),
                             ValueError,"only admitted")
            parent=rio.parse((HERE/"PARENT_SOURCE_LOCK.json").read_bytes())
            need(all(rio.identity((HERE/name).read_bytes())==parent["files"][name]
                     for name in ("policy_core.py","retained_io.py")),
                 "v1 qualified policy algebra and original reader are byte-identical")
            return {"only_resource_cap8to10":True,"science_or_total_cap_changes_rejected":3,
                    "v1_core_and_original_reader_unchanged":True}
        run("v2_resource_only_amendment_contract",amendment_scope)

        def cap_boundary():
            observed=[]
            for count in (9,10,11):
                data=simple_worlds(classes=tuple(range(100,100+count)),masses=(F(1,count),)*count)
                # Only the first world reaches T6. The other62 roots are fixed.
                for w in data[1:]:
                    w["old"]["actions"]["A"][0]=0
                    for law in core.LAWS:
                        w["laws"][law]["occupancy"]=["1"]+["0"]*count
                retally(data)
                ir=core.build_ir(data,ops,caps)
                new=core.components(ir,caps)
                old=core.components(ir,dict(caps,classes_per_component=8))
                need(old["status"]=="TOPOLOGY_CAP","old8 budget refuses9/10/11")
                need(new["status"]==("TOPOLOGY_ADMITTED" if count<=10 else "TOPOLOGY_CAP"),
                     "new10 boundary is exact")
                need(new["policy_evaluations_started"]==0,"topology test performs no local search")
                observed.append({"classes":count,"old":old["status"],"new":new["status"],
                                 "tuples":3**count})
            return {"constructed_boundaries":observed,"real_policy_evaluations":0}
        run("v2_accepts9_and10_but_refuses11_before_enumeration",cap_boundary)

        def roundtrip_ir():
            data=fixture["worlds"]()
            ir=core.build_ir(data,ops,caps)
            records=[core.export_root(r) for r in ir["roots"]]
            hidden=hidden_fixture(data,ir)
            restored=resume.restore_ir(records,hidden,core,ops,caps)
            need([core.export_root(r) for r in restored["roots"]]==records,
                 "all64 exact root records roundtrip")
            need(restored["terminal_classes"] is None and
                 restored["inactive_class_extension_requires_original_reader"],
                 "imported active IR cannot impersonate full original state membership")
            old_parts,_=core.enumerate_components(ir,core.components(ir,caps),caps)
            new_parts,_=core.enumerate_components(restored,core.components(restored,caps),caps)
            need(old_parts==new_parts and core.master(old_parts,caps)==core.master(new_parts,caps),
                 "import preserves complete local options and exact master result")
            return {"constructed_roots_roundtripped":64,"all_options_and_master_equal":True,
                    "inactive_extension_requires_original302":True}
        run("sealed_IR_format_roundtrip_preserves_full_exact_solver",roundtrip_ir)

        def corrupt_coefficients():
            data=fixture["worlds"]();ir=core.build_ir(data,ops,caps)
            records=[core.export_root(r) for r in ir["roots"]]
            hidden=hidden_fixture(data,ir)
            changed=copy.deepcopy(records)
            old=F(changed[0]["classes"][0]["actions"][0]["stored_primary"])
            changed[0]["classes"][0]["actions"][0]["stored_primary"]=str(old+F(1,2))
            expect_error(lambda:resume.restore_ir(changed,hidden,core,ops,caps),
                         ValueError,"rebuilt from occurrences")
            changed=copy.deepcopy(records);changed[0]["positive_occurrences"][0]["posterior"]="1/3"
            expect_error(lambda:resume.restore_ir(changed,hidden,core,ops,caps),
                         ValueError,"exact finite F64")
            changed=copy.deepcopy(records);changed[0]["fixed_prefix_atoms"][0][1]="1/2"
            expect_error(lambda:resume.restore_ir(changed,hidden,core,ops,caps),
                         ValueError,"whole T6 mass")
            changed=copy.deepcopy(records);changed[0]["classes"][0]["actions"][0]["action"]=False
            expect_error(lambda:resume.restore_ir(changed,hidden,core,ops,caps),
                         ValueError,"three terminal")
            return {"independent_coefficient_corruptions_refused":4}
        run("import_rebuild_rejects_primary_posterior_prefix_and_action_corruption",corrupt_coefficients)

        def corrupt_membership():
            data=fixture["worlds"]();ir=core.build_ir(data,ops,caps)
            records=[core.export_root(r) for r in ir["roots"]]
            hidden=hidden_fixture(data,ir)
            removed=copy.deepcopy(hidden)
            removed["active_classes"][0]["members"]=removed["active_classes"][0]["members"][1:]
            expect_error(lambda:resume.restore_ir(records,removed,core,ops,caps),
                         ValueError,"original class membership")
            bad=copy.deepcopy(hidden);bad["active_classes"][0]["hidden48"]["words_le_hex"][-1]="000000000000f07f"
            expect_error(lambda:resume.restore_ir(records,bad,core,ops,caps),
                         ValueError,"finite hidden48")
            bad=copy.deepcopy(records);bad[0]["positive_occurrences"][0]["incoming_probability"]="01/2"
            expect_error(lambda:resume.restore_ir(bad,hidden,core,ops,caps),
                         ValueError,"canonical Fraction")
            return {"member_loss_hidden_corruption_and_noncanonical_fraction_refused":True}
        run("import_preserves_original_membership_and_exact_words",corrupt_membership)

        def aggregate_fixture():
            epsilon=F(1,2**2000+1)
            data=simple_worlds(classes=(101,202),masses=(epsilon,1-epsilon),
                               old_action=0,q_learned=F(3,4),q_independent=F(3,4))
            for w in data:
                w["old"]["actions"]["A"][1]=5
            retally(data)
            ir=core.build_ir(data,ops,caps)
            pins={f"private/roots/{i:02d}.json":rio.identity(
                json.dumps(core.export_root(r),sort_keys=True,separators=(",",":")).encode())
                for i,r in enumerate(ir["roots"])}
            got=resume.native_aggregate_fixture(ir,{"source_directory":"/constructed-only",
                                                   "input_pins":pins},core,caps)
            primary=got["max_global_coefficient_including_constant"]
            value=F(int(primary["rational"]["numerator"]),int(primary["rational"]["denominator"]))
            need(primary["term"]=="constant" and value==-epsilon/2
                 and primary["rational"]["denominator_bits"]==2002,
                 "maximum-bit constant selected without F64 coercion")
            need(len(primary["original_IR_sources"])==64
                 and len(got["original64_baseline_pairs"])==64
                 and got["native_execution_performed"] is False,
                 "aggregate-only precise originalIR provenance")
            need("hidden48" not in json.dumps(got),"no feature words in public native fixture")
            return {"exact_constant_denominator_bits":2002,"all64_source_pins":True,
                    "native_execution_claimed":False}
        run("public_aggregate_fixture_keeps_large_non_dyadic_integers_and_provenance",aggregate_fixture)

        need(not any(name in sys.modules for name in rio.FORBIDDEN_IMPORTS),
             "qualification imported no model/numeric package")
        need(source_sha=={name:hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in names},
             "qualification source bytes stayed fixed")
        result={"schema":"hepta.wsp.r22.t6-cb-policy-qualification.v1","status":"PASS",
                "source_sha256":source_sha,
                "original_source_lock":protocol["original_source"]["source_lock"],
                "source_code_only_read":True,"scientific_input_files_read":0,
                "real_policy_evaluations":0,"model_calls":0,"new_DP_calls":0,
                "training_steps":0,"qualification_cases":len(rows),"cases":rows,
                "independent_original_full_law_replays":counters["independent_original_full_law_replays"],
                "all_replays_constructed":True,"python":sys.version,
                "seconds":time.monotonic()-start}
        raw=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        with Path(args.output).open("xb") as f:
            f.write(raw);f.flush();os.fsync(f.fileno())
        print(json.dumps({"status":"PASS","qualification":rio.identity(raw),
                          "cases":len(rows),"independent_constructed_root_replays":
                          counters["independent_original_full_law_replays"],
                          "seconds":result["seconds"]},sort_keys=True),flush=True)

if __name__=="__main__":
    if sys.flags.optimize:
        raise RuntimeError("PYTHON_OPTIMIZE_FORBIDDEN")
    parser=argparse.ArgumentParser()
    parser.add_argument("--original-source",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    try:
        main(args)
    except BaseException as error:
        failure={"status":"FAIL","error_type":type(error).__name__,"error":str(error),
                 "traceback":traceback.format_exc(),"model_calls":0,
                 "scientific_input_files_read":0,"all_attempted_cases_constructed":True}
        failure_path=Path(str(args.output)+".FAILED.json")
        with failure_path.open("x") as f:
            json.dump(failure,f,sort_keys=True,indent=2);f.write("\n")
        print(json.dumps(failure,sort_keys=True),flush=True)
        raise

