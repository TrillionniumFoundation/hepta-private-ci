"""Eight finite NEW controls. No scientific input and no old-suite replay."""
import argparse
import copy
import json
from pathlib import Path
import struct
import sys
import time

BASE = Path(__file__).resolve().parent
sys.path.insert(0,str(BASE))
from audit_common import ROWS, V, new_trace, require, write_json
from audit_sparse import exact_three_row_bounds
from audit_arrays import greedy_actual
from audit_runtime import observed_limits, self_cost
from new_audit_test_helpers import (Checks, path_identity, request_pins, outer_shell,
                                    new_npz_layout, partial_record_counter)


def profile(checks,out,details):
    details["limits"] = checks.yes("actual_child_profile",observed_limits)
    require(sys.flags.isolated == 1 and sys.dont_write_bytecode,"isolated_qualification_no_pyc")


def three_row_geometry(checks,out,details):
    before,trace = b"\0"*12,new_trace()
    details["three_row_trace"] = trace
    def row(values):
        raw = bytearray(4*V)
        for index,bits in zip(ROWS,values):
            struct.pack_into("<I",raw,4*index,bits)
        return bytes(raw)
    def fraction(n,d):
        return {"numerator":str(n),"denominator":str(d)}
    cases = (("opposite_edits",(0x3f800000,0xbf800000,0),(fraction(1,2),)*3),
             ("common_edits",(0x3f800000,)*3,(fraction(1,8),fraction(3,16),fraction(3,4))),
             ("signed_zero",(0x80000000,0,0),(fraction(0,1),)*3))
    for label,bits,oracle in cases:
        value = checks.yes(label,lambda b=bits:exact_three_row_bounds(before,row(b),trace))
        require(tuple(value[k] for k in ("oscillation_kl_upper_exact","centered_Q_kl_upper_exact","uncentered_kl_upper_exact")) == oracle,
                "hand_computed_sparse_geometry")


def greedy_chain(checks,out,details):
    generated = [[2502,4797,0],[0],[4797,2502,4797],[2502,4797,0]]
    targets = [{"id":"s"+str(i),"prompt_ids":[100+i],"target_ids":[2502,4797,0]} for i in range(4)]
    records,metrics,summaries = [],[],[]
    for seq,tokens in zip(targets,generated):
        prefix,steps = list(seq["prompt_ids"]),[]
        for step,token in enumerate(tokens):
            call,wanted = len(records)+1,seq["target_ids"][step]
            m = {"target":wanted,"argmax":token,"competitor":1,
                 "margin_exact":{"numerator":"2" if token == wanted else "-2","denominator":"1"},
                 "margin_at_least_one":token == wanted,"compressed_margin_exactly_matches":True}
            records.append({"label":seq["id"]+"_step_"+str(step),"input_ids":list(prefix),
                            "call_id":call,"expected_hidden_compared":False})
            metrics.append(m)
            steps.append({"step":step,"call_id":call,"input_length":len(prefix),
                          "matched_target_prefix_before_step":tokens[:step] == seq["target_ids"][:step],**m})
            prefix.append(token)
        summaries.append({"id":seq["id"],"generated_ids":tokens,"target_ids":seq["target_ids"],"steps":steps,
                          "forward_calls":len(tokens),"stopped_on_eos":tokens[-1] == 0,
                          "exact_sequence_including_eos":tokens == seq["target_ids"],"generation_cap":3,
                          "other_early_stop_conditions_used":False})
    capsule = {"targets":targets,"target_prefixes":[]}
    def call(r=records,m=metrics,s=summaries):
        trace,output = new_trace(),{}
        greedy_actual({}, {"kl_free":m},{"kl_free":r},{"kl_free":s},capsule,{},trace,output)
        return trace,output
    trace,output = checks.yes("actual_prefix_eos_and_cap",call)
    require([r["exact_sequence_including_eos"] for r in output["kl_free"]] == [True,False,False,True]
            and trace["new_greedy_sequences"] == 4,"manual_greedy_oracle")
    details["greedy_chain_trace"] = trace
    bad = copy.deepcopy(records)
    bad[1]["input_ids"] = [999]
    checks.no("actual_prefix_mismatch",lambda:call(r=bad),"actual_greedy_prefix_target_chain")
    bad = copy.deepcopy(summaries)
    bad[1]["exact_sequence_including_eos"] = True
    checks.no("premature_eos_not_complete",lambda:call(s=bad),"independent_greedy_eos_summary")
    checks.no("unused_extra_call",lambda:call(r=records+[records[-1]],m=metrics+[metrics[-1]]),"no_unconsumed_greedy_calls")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out",required=True)
    args = p.parse_args()
    out = Path(args.out)
    out.mkdir(parents=False,exist_ok=False)
    result = {"schema":"pft.kl-new-audit-controls.v1","completed":False,"group_count":8,"groups_passed":0,
              "groups":[],"details":{},"scientific_files_opened":0,"old_suite_runs":0,"model_forwards":0,
              "scope":"new adapter boundaries only; one tiny synthetic NPZ / three NPY, not seven scientific captures"}
    checks = Checks()
    result["helper_calls"],result["helper_counts"] = checks.records,checks.counts
    wall,cpu = time.monotonic(),time.process_time()
    functions = (profile,path_identity,request_pins,partial_record_counter,outer_shell,new_npz_layout,three_row_geometry,greedy_chain)
    for function in functions:
        row = {"name":function.__name__,"status":"entered"}
        result["groups"].append(row)
        try:
            function(checks,out,result["details"])
            row["status"] = "passed"
            result["groups_passed"] += 1
        except BaseException as error:
            row.update(status="failed",type=type(error).__name__,message=str(error)[:2048])
    result["completed"] = result["groups_passed"] == result["group_count"]
    result["cost"] = self_cost(wall,cpu,result)
    write_json(out/"CONTROLS.json",result,524288)
    print(json.dumps({"completed":result["completed"],"groups_passed":result["groups_passed"],"helper_counts":checks.counts},sort_keys=True))
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
