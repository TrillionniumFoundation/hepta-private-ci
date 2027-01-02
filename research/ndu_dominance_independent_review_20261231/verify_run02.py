"""Independently check retained covers and old outputs; no compiler or actors."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct

import numpy as np

PROTOCOL_SHA="2b46794fd4bf1a6a9f93cd82e150aa0f7d0c4dfb9a3d7c235b3e53ea0832adec"
RESULT_SHA="b1e3bd14aea44e3f42d79983a99ca47be7035bb0d240bbf7dc4381a0c58a5d16"
Q24,Q30=1<<24,1<<30
BIAS=8*Q24


def sha(raw):return hashlib.sha256(raw).hexdigest()


def rational(text):
    # Independent small-chunk parser; never changes Python's integer limit.
    if type(text) is not str or not 1<=len(text)<=131073:
        raise ValueError("bounded retained rational required")
    pieces=text.split("/")
    if len(pieces) not in (1,2):raise ValueError("rational layout")
    numbers=[]
    for index,piece in enumerate(pieces):
        negative=index==0 and piece.startswith("-")
        digits=piece[1:] if negative else piece
        if not digits or len(digits)>65536 or any(c not in "0123456789" for c in digits):
            raise ValueError("bounded decimal")
        number=0
        for offset in range(0,len(digits),200):
            block=digits[offset:offset+200]
            number=number*10**len(block)+int(block)
        numbers.append(-number if negative else number)
    if len(numbers)==2 and numbers[1]<=0:raise ValueError("positive denominator")
    return F(numbers[0],numbers[1] if len(numbers)==2 else 1)


def run(retained,original,source_root):
    protocol_raw=(retained/"PROTOCOL.json").read_bytes()
    result_raw=(retained/"RESULT.json").read_bytes()
    assert sha(protocol_raw)==PROTOCOL_SHA and sha(result_raw)==RESULT_SHA
    protocol,result=json.loads(protocol_raw),json.loads(result_raw)
    assert result["status"]=="passed" and result["protocol_sha256"]==PROTOCOL_SHA
    for name,digest in protocol["sources"].items():
        assert sha((retained/"source"/name).read_bytes())==digest
        assert sha((source_root/"research/ndu_exact_row_reduction_20261231"/name).read_bytes())==digest
    for name,digest in protocol["inputs"].items():
        assert sha((original/name).read_bytes())==digest
    checks={};total_rows=total_kept=total_edges=0
    config_bytes_full=config_bytes_reduced=0
    for item in result["tables"]:
        name,table=item["head"],item["table"]
        assert sha((retained/name).read_bytes())==protocol["inputs"][name]
        with np.load(retained/name,allow_pickle=False) as z:
            matrix=z[table].copy();delta=z[table+"_rounding"].copy();policy=z[table+"_policy"].copy()
        n,d=matrix.shape
        stem=name.removesuffix(".npz")+"_"+table
        plan=json.loads((retained/(stem+".plan.json")).read_bytes())
        assert plan["original_matrix_sha256"]==sha(matrix.tobytes())
        assert plan["original_rounding_sha256"]==sha(delta.tobytes())
        assert plan["original_policy_sha256"]==sha(policy.tobytes())
        assert (plan["original_rows"],plan["dimension"])==(n,d)
        rows=[tuple(F(float(x)) for x in row) for row in matrix]
        errors=[F(float(x)) for x in delta]
        spans=[max(row)-min(row) for row in rows]
        integers=[]
        for row in rows:
            scaled=[x*Q24 for x in row]
            assert all(x.denominator==1 for x in scaled)
            integers.append([int(x) for x in scaled])
        assert integers==plan["coefficients_q24"]
        assert errors==[rational(x) for x in plan["rounding_fraction"]]
        assert rational(plan["max_projection_l1"])==F(2*d,Q30)
        keep=plan["kept_original_rows"];cover=plan["covering_retained_original_row"]
        assert keep==sorted(set(keep)) and len(cover)==n
        assert all(type(i) is int and 0<=i<n for i in keep)
        assert keep==item["kept_original_rows"] and len(keep)==item["kept_rows"]
        parents=list(range(n));seen_removed=set()
        for edge in plan["edges"]:
            i,j=edge["removed"],edge["dominator"]
            assert i not in seen_removed and i!=j and 0<=i<n and 0<=j<n
            seen_removed.add(i);parents[i]=j
            margin=min(b-a for a,b in zip(rows[i],rows[j]))
            bound=max(abs(errors[j]-errors[i]),abs(errors[j]-errors[i]+(spans[j]-spans[i])*F(d,Q30)))
            assert margin==rational(edge["minimum_margin"])
            assert bound==rational(edge["radius_difference_bound"])
            assert margin>=bound and (j<i or margin>0) and policy[i,0]==policy[j,0]
        assert seen_removed==set(range(n))-set(keep)
        for i,j in enumerate(cover):
            assert j in keep and policy[i,0]==policy[j,0]
            differences=[b-a for a,b in zip(rows[i],rows[j])]
            assert min(differences)>=0 and (i==j or j<i or min(differences)>0)
            for half_epsilon in (F(0),F(d,Q30)):
                radius_difference=errors[j]-errors[i]+(spans[j]-spans[i])*half_epsilon
                assert all(x>=abs(radius_difference) for x in differences)
            cursor=i
            for _ in range(n):
                if parents[cursor]==cursor:break
                cursor=parents[cursor]
            else:raise AssertionError("cover cycle")
            assert cursor==j
        config=(retained/(stem+".nac")).read_bytes()
        assert sha(config)==item["reduced_config_sha256"] and config[:4]==b"NAC1"
        assert len(config)==16+4*d*len(keep)==item["reduced_config_bytes"]
        assert struct.unpack_from("<III",config,4)==(d,len(keep),int(table.startswith("ordinary")))
        packed=struct.unpack_from("<"+"I"*(d*len(keep)),config,16)
        assert list(packed)==[v+BIAS for i in keep for v in integers[i]]
        key=(protocol["inputs"][name],table)
        assert key not in checks
        checks[key]=(rows,errors,spans,policy,keep,integers)
        total_rows+=n;total_kept+=len(keep);total_edges+=len(plan["edges"])
        config_bytes_full+=16+4*d*n;config_bytes_reduced+=len(config)
    original_decisions=[dict(name=r["name"],decision=r["decision"])
        for r in json.loads((original/"DECISIONS.json").read_bytes())]
    original_decisions.append(dict(name="cold-retained-query",
        decision=json.loads((original/"COLD_RESULT.json").read_bytes())["decision"]))
    derived=json.loads((retained/"DECISIONS_DERIVED.json").read_bytes())
    assert derived==original_decisions and len(derived)==18 and len(checks)==20
    payloads={}
    for name in ("ALPHA_PAYLOADS.json","COLD_ALPHA_PAYLOADS.json"):
        for digest,value in json.loads((original/name).read_bytes()).items():
            data=bytes.fromhex(value);assert sha(data)==digest
            assert digest not in payloads or payloads[digest]==data
            payloads[digest]=data
    cases=[]
    for item,reported in zip(derived,result["retained_decisions"]):
        decision=item["decision"];rows,errors,spans,policy,keep,integers=checks[(decision["head_archive"],decision["table"])]
        n,d=len(rows),len(rows[0]);raw=payloads[decision["alpha_output_sha256"]]
        assert len(raw)==16+4*d+8*n+4 and raw[:4]==b"NAS1"
        assert struct.unpack_from("<III",raw,4)==(d,n,decision["cursor"])
        q=struct.unpack_from("<"+"I"*d,raw,16);mass=sum(q)
        assert Q30-d<mass<=Q30 and mass==decision["projected_mass_units"]
        assert Q30-mass==decision["projected_mass_deficit"]
        full=[sum((word+BIAS)*m for word,m in zip(row,q)) for row in integers]
        assert tuple(full)==struct.unpack_from("<"+"Q"*n,raw,16+4*d)
        winner=min(range(n),key=lambda i:(-full[i],i))
        compact=min(range(len(keep)),key=lambda j:(-full[keep[j]],j))
        assert winner==keep[compact]==decision["selected_row"]==struct.unpack_from("<I",raw,len(raw)-4)[0]
        epsilon=rational(decision["projection_l1_error_fraction"])
        assert 0<=epsilon<=F(2*d,Q30)
        values=[sum((coefficient*F(m,mass) for coefficient,m in zip(row,q)),F(0)) for row in rows]
        radius=[err+span*epsilon/2 for err,span in zip(errors,spans)]
        lo=[v-r for v,r in zip(values,radius)];hi=[v+r for v,r in zip(values,radius)]
        for action in set(int(v) for v in policy[:,0]):
            all_ids=[i for i in range(n) if policy[i,0]==action]
            kept_ids=[i for i in keep if policy[i,0]==action]
            for scores in (values,lo,hi):assert max(scores[i] for i in all_ids)==max(scores[i] for i in kept_ids)
        assert [max(lo),max(hi)]==[rational(v) for v in decision["optimal_value_interval_at_exact_belief"]]
        assert max(F(0),max(hi)-lo[winner])==rational(decision["selected_policy_regret_bound_fraction"])
        action=int(policy[winner,0])
        stable=max(lo[i] for i in keep if policy[i,0]==action)>max(hi[i] for i in keep if policy[i,0]!=action)
        assert stable==decision["action_stable_at_exact_belief"]
        assert (reported["name"],reported["selected_original_row"],reported["selected_compact_row"])==(item["name"],winner,compact)
        cases.append(dict(name=item["name"],original_row=winner,compact_row=compact,
            action=action,intervals_and_regret_identical=True,
            exact_epsilon_denominator_bits=epsilon.denominator.bit_length()))
    return dict(schema="hepta.ndu-row-reduction-independent-read-review.v1",status="passed",
        protocol_sha256=PROTOCOL_SHA,result_sha256=RESULT_SHA,
        reviewed_source_hashes=protocol["sources"],original_input_hashes=protocol["inputs"],
        tables=20,covered_rows=total_rows,retained_rows=total_kept,removed_edges=total_edges,
        original_config_bytes=config_bytes_full,reduced_config_bytes=config_bytes_reduced,
        retained_queries=cases,all_final_covers_verified_at_both_error_endpoints=True,
        original_index_order_and_full_policy_children_preserved=True,
        model_calls=0,native_calls=0,scientific_samples=0,
        review_mode="independent arithmetic on retained arrays and native outputs; no build/qualify import",
        trusted_internal_config_builder_only=True,
        not_an_admission_api_for_external_mutable_plan_json=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("retained","original","source-root","output"):
        parser.add_argument("--"+name,type=Path,required=True)
    args=parser.parse_args();report=run(args.retained,args.original,args.source_root)
    report["reviewer_source_sha256"]=sha(Path(__file__).read_bytes())
    with args.output.open("x",encoding="utf-8") as out:
        json.dump(report,out,sort_keys=True,indent=2,allow_nan=False);out.write("\n")
    print(json.dumps(report,sort_keys=True,indent=2))
