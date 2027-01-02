"""Read saved records only: no candidate imports, gates, graphs, models or inverse solves."""
import argparse,hashlib,json,struct
from decimal import Context,Decimal,ROUND_FLOOR
from fractions import Fraction as F
from pathlib import Path
def main():
 p=argparse.ArgumentParser();p.add_argument("--run",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
 raw=(a.run/"results/RESULT.json").read_bytes();r=json.loads(raw)
 events=[json.loads(x) for x in (a.run/"results/EVENTS.jsonl").read_bytes().splitlines()]
 before=json.loads((a.run/"results/IDENTITY_BEFORE.json").read_bytes())
 after=json.loads((a.run/"results/IDENTITY_AFTER.json").read_bytes())
 ex=json.loads((a.run/"EXIT.json").read_bytes())
 assert r["status"]=="PASSED" and r["identities_unchanged"] and before==after
 assert ex["exit_code"]==0 and ex["echild"] and not ex["timed_out"]
 assert len(events)==22 and [e["sequence"] for e in events]==list(range(22))
 assert [{k:v for k,v in e.items() if k!="sequence"} for e in events]==r["cases"]
 assert len(before["original_source"])==165 and len(before["new_source"])==10
 assert r["guards"]["forbidden_attempts"]==0
 assert all(r[k]==0 for k in ("native_invocations","neural_calls","inverse_solves","owner_instances"))
 for group,fields in r["expected_work"].items():
  for key,value in fields.items():assert r["work"][group][key]==value
 actual=r["cases"][0]["value"]["record"];words=actual["profile_words"]
 assert words==["3ff0000000000000","3f947ae147ae147b","3f747ae147ae147b","3fb999999999999a","4010000000000000","3fa0000000000000"]
 delta,rho,lam,beta,M,R=[F.from_float(struct.unpack(">d",bytes.fromhex(w))[0]) for w in words]
 d,K=1/(1+rho+lam),1/(1+rho-lam);S=10**10
 assert delta==1 and 0<d<=K<=1 and beta*M<=1 and R<=(rho-lam)*M
 frac=lambda row:F(*map(int,row))
 assert frac(actual["prefix_bounds"]["derivative_lower"])==d and frac(actual["prefix_bounds"]["derivative_upper"])==K
 ctx=Context(prec=60,rounding=ROUND_FLOOR);margins=[]
 for k,row in enumerate(actual["prefix_bounds"]["margins"]):
  dk=F(31*(4-k),256);penalty=sum((K**(t+1)*f/S for t,f in enumerate(row["positive_full_minus_prefix_fee_ticks"])),F(0));m=dk*d**8-penalty
  assert m==frac(row["strict_generation_advantage_lower"])>0 and row["passed"]
  assert frac(row["fee_penalty_upper"])==penalty and frac(row["terminal_contribution_lower"])==dk*d**8
  assert dk*S==row["minimum_terminal_gain_ticks"] and actual["integer_quantization_bridges"][k]["verified"]
  lower=ctx.divide(Decimal(m.numerator),Decimal(m.denominator));assert F(lower)<=m
  margins.append(dict(key=row["key"],exact=[str(m.numerator),str(m.denominator)],decimal_lower=str(lower)))
 gl=(d*3924640+d*d*1583680)/S;ga=d**8*(F(1,2)+F(100000,S))-K*K*131360/S
 for edge in actual["dominance_edges"]:
  key=edge["omitted_key"];k=int(key[-1]);later=frac(margins[k]["exact"]) if k<4 else F(0)
  first=gl if key.startswith("learned") else ga if key.startswith("absent") else F(0)
  assert frac(edge["strict_generation_advantage_lower"])==first+later>0 and edge["mapped_key"]=="copy_video4"
 assert [e["omitted_key"] for e in actual["dominance_edges"]]==actual["full_catalog_keys"][:-1]
 out=dict(schema="hepta.copy5-prefix-actual-readback.v1",passed=True,result_identity=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()),exact_original_margins=margins,actual_work=r["work"],saved_cases=22,strict_edges=14,zero_new_gate_graph_native_model_owner_calls=True,scope="saved-record arithmetic and event identity only")
 with a.output.open("x") as f:json.dump(out,f,sort_keys=True,indent=2);f.write("\n")
 print(json.dumps(dict(passed=True,decimal_lower=[m["decimal_lower"] for m in margins])))
if __name__=="__main__":main()
