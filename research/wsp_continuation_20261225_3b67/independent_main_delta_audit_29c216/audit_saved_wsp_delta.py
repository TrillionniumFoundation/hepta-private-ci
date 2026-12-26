#!/usr/bin/env python3
"""Audit published and retained WSP records without importing scientific code."""
import argparse
import ast
from collections import Counter
import csv
from fractions import Fraction as F
import hashlib
import io
import json
import math
from pathlib import Path
import struct
import time
import zipfile

PREFIX = "research/wsp_continuation_20261225_3b67/"
COUNT_FIELDS = ("elements","finite","NaN","positive_infinity","negative_infinity",
                "zero","positive_zero","negative_zero")

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def j(path):
    return json.loads(path.read_bytes(),parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))

def exact(row):
    value=F(int(row["numerator"]),int(row["denominator"]))
    for key in ("display","display_float"):
        if key in row:
            assert float(value)==row[key]
    return value

def check_pin(path, expected):
    assert pin(path.read_bytes()) == {k:expected[k] for k in ("bytes","sha256")}, str(path.name)

def main():
    p=argparse.ArgumentParser()
    for name in ("snapshot-root","base-original","prior-header","output"):
        p.add_argument("--"+name,type=Path,required=True)
    opt=p.parse_args()
    if opt.output.exists():
        raise FileExistsError("create-only")
    began=time.monotonic()
    root=opt.snapshot_root
    src=root/"source"/PREFIX
    snapshot=j(root/"SOURCE_SNAPSHOT.json")
    assert len(snapshot["files"])==40
    parsed={}
    python_files=[]
    for row in snapshot["files"]:
        path=root/"source"/row["path"];raw=path.read_bytes()
        check_pin(path,row)
        assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==row["git_blob"]
        if path.suffix==".py":
            ast.parse(raw.decode(),filename=path.name)
            python_files.append(row["path"])
        if path.suffix==".json":
            parsed[row["path"]]=j(path)

    act=src/"act_rank1_machine_bound"
    ap=j(act/"PROTOCOL.json")
    for name,identity in ap["source_files"].items():
        check_pin(act/name,identity)
    ar=j(act/"RESULT.json")
    ae=j(act/"EXECUTION_RECEIPT.public.json")
    for name,identity in ae["source_and_result_files"].items():
        check_pin(act/name,identity)
    assert pin((act/"PROTOCOL.json").read_bytes())==ar["protocol"]
    assert ar["status"]=="passed" and ar["cases_completed"]==len(ar["cases"])==68
    variant_count=0
    for row in ar["cases"]:
        assert 1 <= row["dimension"] <= 64
        actual_b, universal=exact(row["actual_B_margin_bound"]),exact(row["universal_margin_bound"])
        assert 0<=actual_b<=universal and exact(row["merged_norm_squared"])>=0
        assert [c["order"] for c in row["checks"]]==ap["dot_orders"]
        for record in row["checks"]:
            assert 0<=exact(record["actual_margin_change"])<=actual_b
            assert record["margin_bound_contains_actual"] and record["action"] in (0,1)
            variant_count+=1
        for field,count in (("weight_block",2*row["dimension"]),("features",row["dimension"]),
                            ("base_logits",2),("factor_b",2)):
            assert row["inputs"][field]["bytes"]==4*count
    counterexample=ar["cases"][0]
    assert counterexample["label"]=="merged_zero_unmerged_nonzero"
    assert exact(counterexample["merged_norm_squared"])==0
    assert all(exact(c["actual_margin_change"])==F(1,1<<25) and c["action"]==1
               for c in counterexample["checks"])
    assert variant_count==ar["point_forward_variants"]==272
    assert ar["checkpoint_reads"]==ar["model_forward_backward_calls"]==ar["native_HIA_calls"]==0
    assert ar["actual_backend_arithmetic_qualification"] is False

    gate=src/"f32_norm_gate_bound"
    gp=j(gate/"PROTOCOL.json")
    for name,identity in gp["source_files"].items():
        check_pin(gate/name,identity)
    gr=j(gate/"RESULT.json");ge=j(gate/"EXECUTION_RECEIPT.public.json")
    for name,identity in ge["files"].items():
        check_pin(gate/name,identity)
    assert gr["passed"] and pin((gate/"PROTOCOL.json").read_bytes())==gr["protocol"]
    assert len(gr["cases"])==48
    by_fixture={}
    U=F(1,1<<53)
    def gamma(n):
        return n*U/(1-n*U)
    for row in gr["cases"]:
        N=row["words"];S=exact(row["exact_delta_squared"]);D=exact(row["exact_reference_squared"])
        n,d,q=exact(row["reference_n"]),exact(row["reference_d"]),exact(row["reference_q"])
        y=exact(row["verified_round_to_nearest_sqrt"])
        assert 1<=N<=1<<20 and S>=0 and D>0 and n>=(1-gamma(N+2))*S
        assert (1-gamma(N-1))*D<=d<=(1+gamma(N-1))*D
        assert q>=(1-U)*n/d and q<=(1+U)*n/d
        if not q:
            assert y==S==0 and row["enclosure_checks"]==24
        else:
            assert y>0 and row["enclosure_checks"]==32
            bits=struct.unpack("<Q",struct.pack("<d",float(y)))[0]
            left=F(struct.unpack("<d",struct.pack("<Q",bits-1))[0])
            right=F(struct.unpack("<d",struct.pack("<Q",bits+1))[0])
            assert ((left+y)/2)**2<=q<=((right+y)/2)**2
            if q in (((left+y)/2)**2,((right+y)/2)**2):
                assert bits%2==0
        by_fixture.setdefault(row["fixture"],[]).append(row["sum_order"])
    assert len(by_fixture)==16
    assert all(v==gp["sum_orders"] for v in by_fixture.values())
    assert sum(x["enclosure_checks"] for x in gr["cases"])==gr["enclosure_checks"]==1488
    assert sum(x["worst_case_error_contract_acceptances"] for x in gr["cases"])==gr["worst_case_error_contract_acceptances"]==1030
    assert gr["model_calls"]==gr["checkpoint_reads"]==gr["native_calls"]==0
    assert gr["actual_legacy_pow_contract_established"] is False
    assert gr["actual_torch_reduction_contract_established"] is False

    base=src/"base170_numeric_audit"
    zbytes=(opt.base_original/"COLLECTED.zip").read_bytes()
    assert pin(zbytes)=={"bytes":51595,"sha256":"e27d8c3a4b0042e85b8e51bcf1ebf65298a98f2da2cfee41abdf9bdff9b5e56a"}
    with zipfile.ZipFile(io.BytesIO(zbytes)) as z:
        assert z.testzip() is None
        assert set(z.namelist())=={"SOURCE.py","PROTOCOL.json","FREEZE.json","results/RESULT.json"}
        old={name:z.read(name) for name in z.namelist()}
    assert old["SOURCE.py"]==(base/"SOURCE.py").read_bytes()
    assert old["FREEZE.json"]==(base/"FREEZE.json").read_bytes()
    raw_result=old["results/RESULT.json"]
    result=json.loads(raw_result);protocol=json.loads(old["PROTOCOL.json"]);freeze=j(base/"FREEZE.json")
    assert pin(old["SOURCE.py"])==protocol["source"]==freeze["source"]==result["source"]
    assert pin(old["PROTOCOL.json"])==freeze["protocol"]==result["protocol"]
    assert pin(raw_result)=={"bytes":360481,"sha256":"d387d573daf806d66c5c85671542095d50208f7991bbf1ca8afb99e4543f87d3"}
    assert result["status"]=="completed_source_bound_numeric_audit"
    assert result["started_utc"]>protocol["frozen_utc"]
    assert result["stable_descriptor_and_path"]
    assert result["input_before"]==result["input_after"]==result["input_path_after"]
    for field in ("model_calls","GPU_calls","gradient_calls","parameter_writes","new_model_copy_bytes"):
        assert result[field]==0
    prior_bytes=opt.prior_header.read_bytes()
    audit=j(base/"RESULT_AUDIT.json")
    assert pin(prior_bytes)==audit["prior_header_receipt"]
    prior_envelope=json.loads(prior_bytes)
    prior=next(json.loads(line) for line in prior_envelope["stdout"].splitlines() if "tensor_count" in line)
    prior_selected={x["name"]:x for x in prior["selected"]}
    tensors=result["tensors"]
    assert len(tensors)==len({t["name"] for t in tensors})==170
    assert Counter(t["dtype"] for t in tensors)=={"F16":169,"F32":1}
    csv_rows=list(csv.DictReader(io.StringIO((base/"TENSOR_STATISTICS.csv").read_text())))
    assert len(csv_rows)==170
    csv_by={x["name"]:x for x in csv_rows}
    cursor=0;checked_previous=[];tensor_records=[]
    for tensor in tensors:
        name=tensor["name"];N=math.prod(tensor["shape"]);width=2 if tensor["dtype"]=="F16" else 4
        assert tensor["elements"]==N and tensor["bytes"]==N*width
        assert tensor["data_offsets"]==[cursor,cursor+N*width]
        cursor+=N*width
        assert tensor["finite"]+tensor["NaN"]+tensor["positive_infinity"]+tensor["negative_infinity"]==N
        assert tensor["zero"]==tensor["positive_zero"]+tensor["negative_zero"]
        if tensor["dtype"]=="F16":
            hist=tensor["stored_exponent_counts"]
            assert len(hist)==32 and sum(hist)==N and sum(hist[:31])==tensor["finite"]
            assert hist[0]==tensor["zero"]+tensor["subnormal_nonzero"]
            total=F(int(tensor["exact_finite_sum_scaled_2p24"]),1<<24)
            squared=F(int(tensor["exact_finite_sum_squares_scaled_2p48"]),1<<48)
        else:
            assert name=="temperature" and tensor["shape"]==[3]
            words=[int(x,16) for x in tensor["raw_words_hex"]]
            raw=struct.pack("<3I",*words)
            assert hashlib.sha256(raw).hexdigest()==tensor["sha256"]
            values=struct.unpack("<3f",raw)
            assert list(values)==tensor["values"]==[1,1,1]
            total=sum(map(F,values),F());squared=sum((F(v)*F(v) for v in values),F())
        stat=tensor["statistics"];n=tensor["finite"]
        mean,ms=exact(stat["mean"]),exact(stat["mean_square"])
        assert stat["count"]==n and mean==total/n and ms==squared/n
        assert ms-mean*mean>=0 and exact(stat["min"])<=mean<=exact(stat["max"])
        assert math.isclose(stat["RMS"],math.sqrt(float(ms)),rel_tol=2e-15,abs_tol=0)
        assert math.isclose(stat["standard_deviation"],math.sqrt(float(ms-mean*mean)),rel_tol=2e-15,abs_tol=0)
        c=csv_by[name]
        assert c["shape"]=="x".join(map(str,tensor["shape"]))
        for field in (*COUNT_FIELDS,"dtype","sha256"):
            assert c[field]==str(tensor[field])
        assert c["subnormal_nonzero"]==str(tensor.get("subnormal_nonzero",0))
        for field in ("mean","mean_square"):
            for term in ("numerator","denominator"):
                assert c[field+"_"+term]==stat[field][term]
        for field in ("min","max"):
            assert float(c[field])==stat[field]["display_float"]
        for field in ("RMS","standard_deviation","maximum_absolute_over_RMS"):
            assert float(c[field])==stat[field]
        if name in prior_selected:
            assert all(tensor[k]==prior_selected[name][k] for k in ("shape","dtype","bytes","sha256"))
            checked_previous.append(name)
        tensor_records.append({k:tensor[k] for k in ("name","dtype","shape","elements","sha256")})
    assert len(checked_previous)==11
    assert 8+result["header"]["bytes"]+cursor==643835514
    totals={k:sum(t[k] for t in tensors) for k in COUNT_FIELDS}
    assert totals==result["totals"]==audit["totals"]
    assert totals["elements"]==totals["finite"]==321908998
    assert totals["zero"]==161 and totals["positive_zero"]==74 and totals["negative_zero"]==87
    assert sum(t.get("subnormal_nonzero",0) for t in tensors)==339106
    assert tensor_records==audit["tensor_identities"]
    public=j(base/"PUBLIC_RESULT.json")
    for k in ("header","model_calls","GPU_calls","gradient_calls","new_model_copy_bytes","numeric_health",
              "parameter_writes","protocol","quality_improvement_claim","semantic_defect_diagnosis",
              "source","stable_descriptor_and_path","status","totals","whole_input"):
        assert public[k]==result[k]
    assert public["actual_environment"]=={k:v for k,v in result["environment"].items() if k!="executable"}
    assert set(result["environment"])-set(public["actual_environment"])=={"executable"}
    assert public["result"]==pin(raw_result)
    assert public["terminal"]==j(base/"TERMINAL.json")
    by_name={x["name"]:x for x in tensors}
    assert public["temperature"]==by_name["temperature"]
    for selected in public["selected_tensor_statistics"]:
        assert all(by_name[selected["name"]][key]==value for key,value in selected.items())
    half=[x for x in tensors if x["dtype"]=="F16"]
    assert public["F16_min"]==min(x["statistics"]["min"]["display_float"] for x in half)
    assert public["F16_max"]==max(x["statistics"]["max"]["display_float"] for x in half)
    assert public["F16_subnormal_nonzero"]==sum(x["subnormal_nonzero"] for x in half)
    public_protocol=j(base/"PUBLIC_PROTOCOL.json")
    derived=json.loads(old["PROTOCOL.json"])
    derived["input"]["path"]="<PRIVATE_MODEL_PATH>"
    derived["interpreter"]="<PRIVATE_INTERPRETER_PATH>"
    derived["schema"]=public_protocol["schema"]
    derived["public_derivative"]=public_protocol["public_derivative"]
    assert derived==public_protocol
    derivation=j(base/"PUBLICATION_DERIVATION.json")
    for name,row in derivation["unchanged_copies"].items():
        check_pin(base/name,row)
    check_pin(base/"PUBLIC_EXECUTION_RECEIPT.json",derivation["derived_execution_receipt"])
    check_pin(base/"PUBLIC_PROTOCOL.json",derivation["public_protocol"])
    assert j(base/"PUBLIC_REVIEW_ATTEMPT1.json")["exit_code"]==1
    assert j(base/"RESOURCE_REVIEW.json")["runtime_cgroup_values_retained"] is False

    pythia=src/"pythia_saved_diagnosis"
    diagnostic=j(pythia/"RESULT.json")
    original=j(root/"evidence/pythia_same_support/results.json")
    fixture=j(root/"evidence/pythia_same_support/fixture.json")
    for file, field in (("pythia_same_support/results.json","input_result"),
                        ("pythia_same_support/fixture.json","input_fixture"),
                        ("upstream/baselines.py","upstream_baselines")):
        check_pin(root/"evidence"/file,diagnostic[field])
    check_pin(pythia/"derive.py",diagnostic["script"])
    assert original["status"]=="completed" and original["tasks_evaluated"]==6
    assert [x["id"] for x in diagnostic["tasks"]]==[x["id"] for x in original["records"]]==[x["id"] for x in fixture["tasks"]]
    method_rows={m:[] for m in diagnostic["totals"]}
    for d,o in zip(diagnostic["tasks"],original["records"],strict=True):
        baseline=F(o["base_test"]["target_margin"])
        assert exact(d["original_margin"])==baseline
        for method,entry in d["methods"].items():
            original_method=o["candidates"][method]
            margin=F(original_method["test"]["target_margin"])
            assert original_method["rollback_exact"] and original_method["full_checkpoint_unchanged_outside_support"]
            assert exact(entry["margin"])==margin
            assert exact(entry["difference_from_original"])==margin-baseline
            assert entry["target_top1"]==original_method["test"]["target_top1"]
            assert entry["selected_L2"]==original_method["stats"]["L2"]
            assert entry["margin_strictly_improved"]==(margin>baseline)
            assert entry["margin_strictly_positive"]==(margin>0)
            method_rows[method].append(entry)
            if method.startswith("tp0_tau_"):
                grid=original_method["info"]["grid_margins"]
                assert entry["grid_points"]==len(grid)==10
                assert entry["maximum_queried_margin"]==max(grid)
                assert entry["all_queried_margins_negative"]==all(x<0 for x in grid)
        reader=d["reader_diagnostic"];info=o["candidates"]["tp0plus"]["info"]
        for dst,source in (("tau","tau"),("positive_min","pos_score_min"),
                           ("reported_hard_negative_max","neg_score_hard_max"),
                           ("negative_fraction_above_tau","neg_above_tau"),("no_window","no_window")):
            assert reader[dst]==info[source]
        assert reader["construction_positive_count"]==1+len(fixture["train_prefixes"])==4
        assert reader["construction_negative_count"]==len(fixture["dev_preservation"])==12
        assert reader["grid_count"]==len(info["grid_pos_share"])==10
        assert reader["all_grid_one_nat_positive_shares_zero"]==all(x==0 for x in info["grid_pos_share"])
    for method,rows in method_rows.items():
        t=diagnostic["totals"][method]
        assert t["tasks"]==len(rows)==6
        for total,field in (("strict_margin_improvements","margin_strictly_improved"),
                            ("strictly_positive_margins","margin_strictly_positive"),("target_top1","target_top1")):
            assert t[total]==sum(row[field] for row in rows)
        assert exact(t["mean_margin_change"])==sum((exact(row["difference_from_original"]) for row in rows),F())/6
        assert t["minimum_L2"]==min(row["selected_L2"] for row in rows)
        assert t["maximum_L2"]==max(row["selected_L2"] for row in rows)
    report={
        "schema":"hepta.wsp.main-delta.independent-saved-evidence-audit.v1",
        "status":"passed","source_head":snapshot["head"],"source_base":snapshot["base"],
        "source_files_verified":40,"source_bytes":sum(x["bytes"] for x in snapshot["files"]),
        "python_ast_parsed":python_files,"scientific_module_imports":0,"checkpoint_reads":0,
        "model_forward_backward_calls":0,"native_or_hia_calls":0,"original_files_modified":False,
        "act_rank_one":{"stored_cases":68,"stored_variants":272,"all_saved_inequalities_rechecked":True,
            "merged_zero_actual_margin_delta":"1/33554432","actual_backend_qualified":False,
            "raw_input_bytes_not_retained_in_result":"Only input hashes are in result. No fixture generator or RN oracle rerun."},
        "f64_norm_gate":{"saved_rows":48,"fixed_fixtures":16,"declared_enclosure_checks":1488,
            "saved_conditional_acceptances":1030,"saved_n_d_q_sqrt_relations_rechecked":True,
            "actual_pow_or_torch_contract_established":False,
            "coverage_limit":"Individual 1488 radii are not retained. Counts are summed from 48 saved rows; no fixture or bound program rerun."},
        "base170":{"original_collection":pin(zbytes),"original_result":pin(raw_result),
            "original_protocol":pin(old["PROTOCOL.json"]),"prior_header":pin(prior_bytes),
            "descriptor_moment_and_csv_rows":170,"earlier_selected_tensor_hash_matches":11,
            "totals":totals,"subnormal_nonzero":339106,"temperature":[1,1,1],
            "public_protocol_exact_declared_transform_verified":True,
            "public_result_exact_executable_only_environment_omission":True,
            "first_public_review_failure_retained":True,
            "running_cgroup_snapshot_retained":False,
            "coverage_limit":"No checkpoint scan; full per-word histograms were not retained, so arbitrary histogram counts cannot be reconstructed."},
        "pythia":{"tasks":6,"methods_per_task":6,"all_saved_task_method_fields_rechecked":True,
            "totals":diagnostic["totals"],"source_result":diagnostic["input_result"],
            "new_holdout":False,"equal_parameter_support_implies_equal_edit_norm":False,
            "continuous_class_impossibility_proved":False},
        "primary_source_observation":{"cpython_git_blob":"1b04696752993465e5c83a1798dbda67ab377ad3",
            "glibc_git_blob":"3d6933137c3558fd2f55972d76c8dd09003764f3",
            "ordinary_float_pow_calls_c_pow":True,"loaded_runtime_libm_identity_bound":False},
        "wall_seconds":time.monotonic()-began}
    opt.output.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({"status":"passed","files":40,"python_sources":len(python_files),
        "act_variants":272,"norm_rows":48,"base_tensor_rows":170,"pythia_method_rows":36,
        "scientific_execution":False,"wall_seconds":report["wall_seconds"],
        "result":pin(opt.output.read_bytes())}))
if __name__=="__main__":
    main()
