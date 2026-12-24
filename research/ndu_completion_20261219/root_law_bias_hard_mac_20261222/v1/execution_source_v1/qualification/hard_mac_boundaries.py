"""Finite S3 logic qualification source: synthetic scalars/states only, no model/NPZ/LP."""
import argparse
import ctypes
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

CASES=(
 "positive_integer_MAC","negative_integer_MAC","zero_integer_MAC","mixed_prefix_cancellation",
 "changed_upstream_counts_rejected","used_I_mask_rejected","all_141_saved_node_tables",
 "duplicate_saved_node_rejected","missing_saved_node_rejected","boolean_count_rejected",
 "full_actual_five_gates","positive_MAC_gate_rejects","zero_root_gate_rejects",
 "quality_gate_rejects","pixel_gate_rejects","Armijo_gate_rejects","contradictory_integer_mean_rejected",
 "unverified_integer_identity_rejected","missing_MAC_check_rejected","all_three_first_acceptance",
 "all_24_synthetic_rejections","exact_zero_reference_disposition","mixed_zero_accepted_rejected_dispositions",
 "none_failure_cannot_resume","structured_failure_blocks_resume","second_failure_rejected",
 "unlaunched_completion_rejected","unrestored_completion_rejected","unclosed_evidence_rejected",
 "late_failure_provisional_only","no_physical_attempt_for_unqualified","zero_trial_work_registry",
 "unreserved_physical_record_rejected","reference_work_rejected","second_active_reservation_rejected",
 "incomplete_trial_cannot_finish","fixed_MAC_proof_counter_required","unknown_proof_field_rejected",
 "dynamic_reward_upper_bound","dynamic_reward_lower_bound","all_complete_synthetic_work",
 "altered_stored_word_rejected")
RAISE={
 "changed_upstream_counts_rejected","used_I_mask_rejected","duplicate_saved_node_rejected",
 "missing_saved_node_rejected","boolean_count_rejected","contradictory_integer_mean_rejected",
 "unverified_integer_identity_rejected","missing_MAC_check_rejected","none_failure_cannot_resume",
 "structured_failure_blocks_resume","second_failure_rejected","unlaunched_completion_rejected",
 "unrestored_completion_rejected","unclosed_evidence_rejected","unreserved_physical_record_rejected",
 "reference_work_rejected","second_active_reservation_rejected","incomplete_trial_cannot_finish",
 "fixed_MAC_proof_counter_required","unknown_proof_field_rejected","dynamic_reward_upper_bound",
 "dynamic_reward_lower_bound","altered_stored_word_rejected"}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--manifest-sha256",required=True)
    parser.add_argument("--cache",type=Path,required=True)
    parser.add_argument("--runtime",type=Path,required=True)
    parser.add_argument("--runtime-sha256",required=True)
    a=parser.parse_args()
    wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    raw=(a.root/"MANIFEST.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=a.manifest_sha256:
        raise ValueError("fixed_S3_review_manifest")
    manifest=json.loads(raw)
    def pins():
        found={}
        for name,pin in manifest["files"].items():
            path=a.root/name
            if path.resolve(strict=True)!=path or not path.is_file() or path.lstat().st_nlink!=1:
                raise ValueError("canonical_ordinary_boundary_source")
            value=path.read_bytes()
            current=dict(bytes=len(value),sha256=hashlib.sha256(value).hexdigest())
            if current!={key:pin[key] for key in ("bytes","sha256")}:
                raise ValueError("complete_boundary_source_bytes")
            found[name]=current
        return found
    before=pins()
    runtime_raw=a.runtime.read_bytes()
    if hashlib.sha256(runtime_raw).hexdigest()!=a.runtime_sha256:
        raise ValueError("fixed_boundary_runtime")
    runtime=json.loads(runtime_raw)
    if runtime["schema"]!="hepta.hard-mac.stdlib-runtime.v1" or runtime["interpreter"]!=str(Path(sys.executable).resolve(strict=True)):
        raise ValueError("fixed_boundary_interpreter")
    def runtime_pins():
        result={}
        for name,pin in runtime["files"].items():
            path=Path(name)
            if not path.is_absolute() or path.resolve(strict=True)!=path or path.lstat().st_nlink!=1:
                raise ValueError("canonical_boundary_runtime_file")
            before_stat=path.stat()
            digest=hashlib.sha256()
            with path.open("rb") as stream:
                for block in iter(lambda:stream.read(1<<20),b""):
                    digest.update(block)
            after_stat=path.stat()
            if (before_stat.st_size,before_stat.st_mtime_ns,before_stat.st_ctime_ns)!=(after_stat.st_size,after_stat.st_mtime_ns,after_stat.st_ctime_ns):
                raise ValueError("stable_boundary_runtime_file")
            observed=dict(bytes=after_stat.st_size,sha256=digest.hexdigest())
            if observed!=pin:
                raise ValueError("complete_boundary_runtime_bytes")
            result[name]=observed
        return result
    runtime_before=runtime_pins()
    library=ctypes.CDLL(None)
    library.fegetround.restype=ctypes.c_int
    if library.fegetround()!=0:
        raise ValueError("boundary_FE_TONEAREST")
    if not (__debug__ and sys.flags.isolated==sys.flags.no_site==1 and sys.flags.dont_write_bytecode==1
            and sys.pycache_prefix==str(a.cache) and not a.cache.exists() and not a.cache.is_symlink()):
        raise ValueError("fresh_isolated_boundary_cache")
    if not a.output.is_absolute() or a.output.is_relative_to(a.root) or a.cache.parent.resolve(strict=True)!=a.cache.parent:
        raise ValueError("separate_boundary_output_cache")
    a.cache.mkdir()
    a.output.mkdir(exist_ok=False)
    sys.path[:0]=[str(a.root/"source"),str(a.root/"execution")]
    from backtrack_math import assess,candidate,match_saved,need,record
    from backtrack_state import Search,CHECKS
    from backtrack_work import Work,PROOF,UNIT,DYNAMIC,FIELDS
    from exact_cost import Q,counts
    from hard_mac_actual import FAMILIES,from_tables,trace
    def vec(value=0):
        return (F(value),)+(F(0),)*63
    def proposal(seed=7103,k=0,positive=True):
        return candidate(dict(seed=seed,original_bias_hex=["0x0.0p+0"]*64,
            direction=vec(F(1,16)),gradients=[vec(1),vec(),vec(),vec(-1)],positive=positive),k)
    def tables(zero=(),unqualified=()):
        out={s:[proposal(s,k,s not in zero) for k in range(8)] for s in (7103,8207,9301)}
        for s in unqualified:
            for row in out[s]:
                row["qualified"]=False
        return out
    def decision(accept=True):
        checks={key:True for key in CHECKS}
        checks["mean_path_MAC_nonincrease"]=accept
        return dict(checks=checks,accepted=accept)
    def summary(macs=F(0),root=1<<160,quality=F(0),pixel=F(0)):
        old=dict(root_net_CE_strict_increase=root>0,mean_quality_nondecrease=quality>=0,
                 mean_pixel_error_nonincrease=pixel<=0)
        return dict(seed=7103,rows=512,input_ids=list(range(512)),
            root_net_CE_gain=dict(lo=str(root),hi=str(root),denominator_power=160),
            mean_delta={k:record(v) for k,v in dict(quality=quality,reward=F(0),correct=F(0),
                pixel_error=pixel,macs=macs).items()},independent_acceptance_checks=old,
            accepted_for_retained_training_domain=all(old.values()),integer_MAC_identity_verified=True,
            mean_integer_MAC_delta=record(macs))
    def costs(delta=0,mixed=False):
        before={}
        for name,(length,width) in FAMILIES.items():
            before[name]=[[Q]+[0]*(width-1) for _ in range(length)]
        before["actor_0"]=[[0,0,Q] for _ in range(10)]
        before["actor_2"]=[[Q//2,Q//2,0] for _ in range(10)]
        after=json.loads(json.dumps(before))
        after["actor_2"][0]=[Q//2-delta,Q//2+delta,0]
        if mixed:
            before["physical_p0"][0]=[Q//2,Q//2]+[0]*8
            after["physical_p0"]=json.loads(json.dumps(before["physical_p0"]))
            after["actor_2"][1]=[Q//2+delta,Q//2-delta,0]
        return before,after
    def cost(delta,mixed=False):
        value=from_tables(0,0,*costs(delta,mixed))
        return value["expected_MAC_delta"]==record(F(0) if mixed else F(3200*delta,Q))
    def changed_counts():
        a,b=costs(1);b["actor_0"][0]=[1,0,Q-1]
        return from_tables(0,0,a,b)
    def changed_mask():
        a,b=costs(1);b["actor_2"][0]=[Q//2-1,Q//2,1]
        return from_tables(0,0,a,b)
    def node_fixture():
        t,_=costs()
        return dict(nodes=[dict(family=name,position=i,returned=True,compiled=dict(counts=row))
                          for name,rows in t.items() for i,row in enumerate(rows)])
    def all_nodes():
        return trace(node_fixture())==costs()[0]
    def bad_nodes(duplicate):
        item=node_fixture()
        if duplicate:
            item["nodes"][-1]=item["nodes"][-2]
        else:
            item["nodes"].pop()
        return trace(item)
    def altered_summary(field,value):
        item=summary();item[field]=value
        return assess(item,proposal())
    def complete_search(zero=(),accept=None):
        search=Search(tables(zero))
        while True:
            item=search.next()
            if item is None:
                break
            search.launched()
            search.complete(decision(False if accept is None else item["seed"] in accept),True,True)
        return search.report()
    fail=dict(type="SyntheticFailure",message="fixture",traceback="fixture")
    def failure_case(kind):
        search=Search(tables());search.next()
        if kind=="none":
            search.fail(None)
        search.fail(fail)
        return search.fail(fail) if kind=="second" else search.next()
    def bad_completion(restored=True,closed=True,launched=True,missing=False):
        search=Search(tables());search.next()
        if launched:
            search.launched()
        value=decision()
        if missing:
            del value["checks"]["mean_path_MAC_nonincrease"]
        return search.complete(value,restored,closed)
    def late():
        search=Search(tables());search.next();search.launched();search.complete(decision(),True,True)
        search.next();search.fail(fail);value=search.report()["seeds"]["7103"]
        return value["selection_provisional"] and not value["accepted_for_retained_training_domain"]
    def no_physical():
        search=Search(tables(unqualified=(7103,8207,9301)))
        return search.next() is None and search.report()["physical_attempts"]==0
    def fresh_work():
        work=Work();work.check(0)
        return set(work.proof)==set(PROOF)|{DYNAMIC} and not any(work.proof.values())
    def reserved_work():
        work=Work();work.reserve(7103,0);return work
    def synthetic_complete(change=None):
        work=reserved_work()
        for phase,unit in UNIT.items():
            for name in ("attempts","completed"):
                work.phases[phase][name]=unit["attempts"]
            for name in ("dense_attempted","dense_returned","dense_validated"):
                work.phases[phase][name]=unit["dense"]
            for name in ("macs_attempted","macs_returned","generator_macs"):
                work.phases[phase][name]=unit["macs"]
            for name in ("nodes_attempted","nodes_returned"):
                work.phases[phase][name]=unit["nodes"]
        work.proof.update(PROOF);work.proof[DYNAMIC]=512
        work.rows,work.volumes=512,16
        if change is not None:
            change(work)
        work.finish();work.check(1)
        return True
    def altered_word():
        p=proposal();wrong=dict(p);wrong["proposed_bias_hex"]=list(p["proposed_bias_hex"])
        wrong["proposed_bias_hex"][0]="0x0.0p+0"
        return match_saved(p,wrong)
    actions={
 "positive_integer_MAC":lambda:cost(1),"negative_integer_MAC":lambda:cost(-1),
 "zero_integer_MAC":lambda:cost(0),"mixed_prefix_cancellation":lambda:cost(1,True),
 "changed_upstream_counts_rejected":changed_counts,"used_I_mask_rejected":changed_mask,
 "all_141_saved_node_tables":all_nodes,"duplicate_saved_node_rejected":lambda:bad_nodes(True),
 "missing_saved_node_rejected":lambda:bad_nodes(False),"boolean_count_rejected":lambda:counts([True,Q-1],2),
 "full_actual_five_gates":lambda:assess(summary(),proposal())["accepted"],
 "positive_MAC_gate_rejects":lambda:not assess(summary(F(1,Q)),proposal())["accepted"],
 "zero_root_gate_rejects":lambda:not assess(summary(root=0),proposal())["accepted"],
 "quality_gate_rejects":lambda:not assess(summary(quality=F(-1,Q)),proposal())["accepted"],
 "pixel_gate_rejects":lambda:not assess(summary(pixel=F(1,Q)),proposal())["accepted"],
 "Armijo_gate_rejects":lambda:not assess(summary(root=1),proposal())["accepted"],
 "contradictory_integer_mean_rejected":lambda:altered_summary("mean_integer_MAC_delta",record(F(1))),
 "unverified_integer_identity_rejected":lambda:altered_summary("integer_MAC_identity_verified",False),
 "missing_MAC_check_rejected":lambda:bad_completion(missing=True),
 "all_three_first_acceptance":lambda:complete_search(accept=(7103,8207,9301))["completed_trials"]==3,
 "all_24_synthetic_rejections":lambda:complete_search()["completed_trials"]==24,
 "exact_zero_reference_disposition":lambda:all(v["status"]=="no_positive_reference_direction"
     for v in complete_search(zero=(7103,8207,9301))["seeds"].values()),
 "mixed_zero_accepted_rejected_dispositions":lambda:[v["status"] for v in
     complete_search(zero=(7103,),accept=(8207,))["seeds"].values()]==
     ["no_positive_reference_direction","accepted","all_rejected"],
 "none_failure_cannot_resume":lambda:failure_case("none"),
 "structured_failure_blocks_resume":lambda:failure_case("next"),
 "second_failure_rejected":lambda:failure_case("second"),
 "unlaunched_completion_rejected":lambda:bad_completion(launched=False),
 "unrestored_completion_rejected":lambda:bad_completion(restored=False),
 "unclosed_evidence_rejected":lambda:bad_completion(closed=False),"late_failure_provisional_only":late,
 "no_physical_attempt_for_unqualified":no_physical,"zero_trial_work_registry":fresh_work,
 "unreserved_physical_record_rejected":lambda:Work().observe("witness",{}),
 "reference_work_rejected":lambda:reserved_work().observe("reference",{}),
 "second_active_reservation_rejected":lambda:reserved_work().reserve(7103,1),
 "incomplete_trial_cannot_finish":lambda:reserved_work().finish(),
 "fixed_MAC_proof_counter_required":lambda:synthetic_complete(lambda w:w.proof.update(mac_integer_identity_rows=511)),
 "unknown_proof_field_rejected":lambda:synthetic_complete(lambda w:w.proof.update(unregistered=0)),
 "dynamic_reward_upper_bound":lambda:synthetic_complete(lambda w:w.proof.update(new_reward_exp_keys=512*640+1)),
 "dynamic_reward_lower_bound":lambda:synthetic_complete(lambda w:w.proof.update(new_reward_exp_keys=511)),
 "all_complete_synthetic_work":synthetic_complete,"altered_stored_word_rejected":altered_word}
    outcomes=[];failure=None
    try:
        need(set(actions)==set(CASES),"complete_fixed_S3_boundary_plan")
        for index,name in enumerate(CASES):
            need(time.perf_counter_ns()-wall<100000000000,"bounded_S3_boundary_time")
            value=None;rejected=None
            try:
                value=actions[name]()
            except ValueError as error:
                rejected=dict(type=type(error).__name__,message=str(error))
            passed=rejected is not None if name in RAISE else rejected is None and value is True
            outcomes.append(dict(index=index,name=name,passed=passed,
                expected="raises_ValueError" if name in RAISE else "predicate_true",rejection=rejected))
            need(passed,"finite_S3_boundary:"+name)
        need(before==pins() and runtime_before==runtime_pins() and library.fegetround()==0,
             "complete_boundary_source_runtime_and_rounding_unchanged")
        for name,module in sys.modules.items():
            value=getattr(module,"__file__",None)
            if value is not None:
                path=Path(value).resolve(strict=True)
                need(path.is_relative_to(a.root) or str(path) in runtime_before,
                     "boundary_module_in_frozen_closure:"+name)
        need("numpy" not in sys.modules and "torch" not in sys.modules,"no_scientific_package_import")
    except BaseException as error:
        failure=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
    result=dict(schema="hepta.hard-mac.S3-boundary-result.v1",passed=failure is None,failure=failure,
        cases=outcomes,source_manifest_sha256=a.manifest_sha256,source_files=before,
        runtime_identity=dict(bytes=len(runtime_raw),sha256=a.runtime_sha256),runtime_files=runtime_before,
        model_calls=0,reverse_API_calls=0,LP_solves=0,NPZ_decodes=0,original_inputs_read=0,
        real_endpoint_calls=0,synthetic_state_transitions_only=True,
        cpu_before_result_ns=time.process_time_ns()-cpu,wall_before_result_ns=time.perf_counter_ns()-wall)
    raw=(json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    with (a.output/"RESULT.json").open("xb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    if (a.output/"RESULT.json").read_bytes()!=raw:
        raise ValueError("complete_boundary_result_bytes")
    print(json.dumps(dict(passed=result["passed"],cases=len(outcomes),
        bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()),sort_keys=True))
    return 0 if result["passed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
