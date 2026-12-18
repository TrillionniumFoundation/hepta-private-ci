"""Exact post-fit algebra on frozen POLICY; no content, policy rollout, model or fit."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct

POLICY_SHA="fabca726ff6ebeec06a38b5260e038e107d0e8d9c3640bf27f1f8bc74c7ac274"
COEFFICIENT_SHA="a0516ad2de34fcabdab133597c8c6a733cdf32db017075b8feeb4c44ceb6bc16"


def entry(v):
    return {"numerator":str(v.numerator),"denominator":str(v.denominator),"approximate":float(v)}


def main(policy_path,output):
    raw=policy_path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=POLICY_SHA:
        raise ValueError("Exact pre-new8 policy required")
    policy=json.loads(raw)
    flat=[x for name in ("head0","head1") for row in policy[name] for x in row]
    if hashlib.sha256(b"".join(struct.pack("<d",v) for v in flat)).hexdigest()!=COEFFICIENT_SHA:
        raise ValueError("Exact little-endian coefficient bits required")
    rows=[]
    for name,width in (("head0",3),("head1",2)):
        weights=[[F.from_float(float(v)) for v in row] for row in policy[name]]
        if len(weights)!=12 or any(len(row)!=width for row in weights):
            raise ValueError("Registered fixed feature geometry required")
        for column in range(1,width):
            delta=[row[0]-row[column] for row in weights]
            margin=delta[0]-sum(map(abs,delta[1:]),F(0))
            sums=[sum((abs(row[j]) for row in weights),F(0)) for j in (0,column)]
            envelope=F(1,2**40)*(2+sum(sums,F(0)))
            rows.append({"head":name,"continue_column":column,"ideal_gap_lower":entry(margin),
                         "two_dot_error_envelope":entry(envelope),"remaining_gap":entry(margin-envelope),
                         "ideal_strict_finish_dominance":margin>0,
                         "float_dominance_under_stated_rounding":margin>envelope})
    result={"schema":"hepta.three-node-postfit-fraction-dominance.v1","rows":rows,
            "policy_sha256":POLICY_SHA,"coefficient_sha256":COEFFICIENT_SHA,
            "complete":all(r["ideal_strict_finish_dominance"] and
                           r["float_dominance_under_stated_rounding"] for r in rows),
            "content_reads":0,"new_policy_calls":0,"fit_calls":0,"model_calls":0,
            "scope":"Exact ideal fixed-head dominance; floating implication assumes documented dot envelope. No new-content return claim."}
    output.mkdir(parents=True,exist_ok=False)
    with (output/"RESULT.json").open("x") as stream:
        json.dump(result,stream,indent=2,allow_nan=False)
        stream.write("\n")
    print(json.dumps(result,allow_nan=False))
    return 0 if result["complete"] else 4


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--policy",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    raise SystemExit(main(args.policy,args.output))
