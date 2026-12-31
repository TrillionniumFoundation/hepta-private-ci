"""One fixed saved-TRAIN qualification for the exact sparse head compiler."""
import argparse
import ast
from datetime import datetime,timezone
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import platform
import struct
import time
import uuid
import zipfile

import sparse_head

TRAIN_SHA="7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9"
POST_SHA="19307dbe9abad7dfecdfb759d32b4a977bc0682eba7f4ef6c414d0bab682309d"
FIELD_SHA="b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade"
U=F(1,2**53)
GAMMA99=99*U/(1-99*U)
TINY=F(196,2**1074)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def rat(value):
    return F.from_float(float(value))
def outward(value,direction):
    result=float(value)
    if (direction>0 and rat(result)<value) or (direction<0 and rat(result)>value):
        result=math.nextafter(result,math.inf if direction>0 else -math.inf)
    return result
def array(raw,name,dtype,shape):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        data=z.read(name+".npy")
    if data[:6]!=b"\x93NUMPY":
        raise ValueError("NPY magic")
    major,minor=data[6:8]
    if (major,minor)==(1,0):
        start=10; length=int.from_bytes(data[8:10],"little")
    elif (major,minor)==(2,0):
        start=12; length=int.from_bytes(data[8:12],"little")
    else:
        raise ValueError("Unsupported fixed NPY version")
    header=ast.literal_eval(data[start:start+length].decode("latin1"))
    assert header=={"descr":dtype,"fortran_order":False,"shape":shape}
    code="f" if dtype=="<f4" else "d"
    values=struct.unpack("<"+str(math.prod(shape))+code,data[start+length:])
    assert all(math.isfinite(v) for v in values)
    return [list(values[i*shape[1]:(i+1)*shape[1]]) for i in range(shape[0])]

def run(args):
    started=time.perf_counter()
    output=Path(args.output_directory)
    output.mkdir(parents=True,exist_ok=False)
    report=dict(schema="hepta.hcsn.sparse-head-saved-qualification.v1",
        execution_id=str(uuid.uuid4()),utc=datetime.now(timezone.utc).isoformat(),
        python=platform.python_version(),status="running",models={},
        new_lp_calls=0,new_core_calls=0,new_filter_replays=0,new_observations=0,
        new_task_weights=0,unseen_data_decoded=False,deployment_adopted=False)
    try:
        posterior=Path(args.posterior_archive).read_bytes()
        train=Path(args.train_archive).read_bytes()
        assert sha(posterior)==POST_SHA and sha(train)==TRAIN_SHA
        root=Path(__file__).resolve().parent
        protocol=json.loads((root/"PROTOCOL.json").read_text())
        assert protocol["budget_seconds"]==30 and protocol["rows"]==384 and protocol["candidates"]==2
        report["source_sha256"]={p.name:sha(p.read_bytes()) for p in
            (Path(__file__),root/"sparse_head.py",root/"PROTOCOL.json",root/"THEORY_ZH.md")}
        report["input_sha256"]={"posterior_archive":POST_SHA,"training_archive":TRAIN_SHA,"fields":FIELD_SHA}
        with zipfile.ZipFile(io.BytesIO(posterior)) as z:
            fields=z.read("results/science/FIELDS.npz")
            joint=z.read("results/science/POSTERIOR.npz")
            result=json.loads(z.read("results/science/RESULTS.json"))
        assert sha(fields)==FIELD_SHA
        with zipfile.ZipFile(io.BytesIO(train)) as z:
            train_member=z.read("results/TRAIN_EPISODES.jsonl.gz")
        assert sha(train_member)==result["training_member_sha256"]
        rows=[json.loads(line) for line in gzip.decompress(train_member).splitlines()]
        assert len(rows)==384 and all(r["split"]=="train" for r in rows)
        q=array(joint,"joint","<f8",(384,24))
        heads={}
        for name in ("hcsn","ewma"):
            field=array(fields,name+"_posterior_probe","<f4",(2,48))
            prior=array(fields,name+"_prior","<f4",(2,48))
            head=sparse_head.compile_head(field)
            saved=result["probes"][name]
            assert head["field_f32le_sha256"]==saved["stored_field_sha256"]
            assert [v["hypothesis"] for v in head["belief_terms"]]==[0,2,7]
            assert len(head["legacy_terms"])==(3 if name=="hcsn" else 4)
            weights=[rat(b)-rat(a) for a,b in zip(*field)]
            prior_weights=[rat(b)-rat(a) for a,b in zip(*prior)]
            rms=[rat(v) for v in saved["rms"]]
            cost=sum(r*abs(w-p) for r,w,p in zip(rms,weights,prior_weights))
            assert outward(cost,1)==saved["stored_check"]["stored_rms_coordinate_l1_update"]<4
            actual_scores=[]; bounds=[]; errors=[]; exact_scores=[]
            dense_stable=0
            for row,qi in zip(rows,q):
                if time.perf_counter()-started>30:
                    raise TimeoutError("Fixed saved-only budget exhausted")
                h=row["features"][name]
                x=list(h)+qi
                exact=sum(w*rat(v) for w,v in zip(weights,x))
                algebra=sum(rat(float.fromhex(t["coefficient_hex"]))*rat(h[t["index"]])
                            for t in head["legacy_terms"])
                algebra+=sum(rat(float.fromhex(t["coefficient_hex"]))*
                             (rat(qi[2*t["hypothesis"]])-rat(qi[2*t["hypothesis"]+1]))
                             for t in head["belief_terms"])
                assert exact==algebra
                value,bound=sparse_head.evaluate_with_saved_roundoff(head,h,qi)
                assert sparse_head.evaluate(head,h,qi)==value
                assert abs(rat(value)-exact)<=bound
                assert ((rat(value)-bound>0) if value>0 else (rat(value)+bound<=0))
                assert (value>0)==(exact>0)
                dense_error=GAMMA99*sum(abs(rat(v))*(abs(rat(field[0][j]))+abs(rat(field[1][j])))
                                       for j,v in enumerate(x))+TINY
                dense_stable+=int(abs(exact)>dense_error)
                actual_scores.append(value); bounds.append(bound); errors.append(abs(rat(value)-exact))
                exact_scores.append(exact)
            assert dense_stable==384
            indices=saved["old_constraint_row_indices"]
            signs=saved["constraint_signs"]; margins=saved["required_margins"]
            excess=[rat(sign)*rat(actual_scores[i])-bounds[i]-rat(margin)
                    for i,sign,margin in zip(indices,signs,margins)]
            assert len(excess)==354 and min(excess)>0
            report["models"][name]=dict(rows=384,constraints=354,all_real_functions_equal=True,
                all_sparse_roundoff_checks=True,all_sparse_margins_pass=True,
                all_decisions_stable_for_sparse_and_original_dense_bound=True,
                maximum_sparse_error_upper=outward(max(errors),1),
                maximum_propagated_error_upper=outward(max(bounds),1),
                minimum_signed_margin_excess_lower=outward(min(excess),-1),
                original_fixed_metric_cost_upper=outward(cost,1),
                field_f32le_sha256=head["field_f32le_sha256"],
                original_coefficient_bytes=384,
                reduced_coefficient_bytes=head["numeric_f32_coefficient_bytes"],
                coefficient_count=len(head["legacy_terms"])+len(head["belief_terms"]),
                operation_counts_on_stored_features=head["operation_counts_on_stored_features"])
            heads[name]=head
        report["status"]="completed"
        report["all_passed"]=True
        report["compiled_heads"]=heads
        (output/"SPARSE_HEADS.json").write_text(json.dumps(heads,indent=2)+"\n")
    except Exception as error:
        report.update(status="failed",all_passed=False,error=type(error).__name__+": "+str(error))
        raise
    finally:
        report["elapsed_seconds"]=time.perf_counter()-started
        (output/"RESULTS.json").write_text(json.dumps(report,indent=2)+"\n")
        print(json.dumps({k:report[k] for k in ("execution_id","status","models","elapsed_seconds")},indent=2))
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("posterior-archive","train-archive","output-directory"):
        parser.add_argument("--"+name,required=True)
    run(parser.parse_args())
