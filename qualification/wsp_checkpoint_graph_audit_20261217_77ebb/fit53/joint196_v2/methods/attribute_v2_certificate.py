"""Read-only support attribution for a frozen v2 norm certificate."""
from pathlib import Path
from fractions import Fraction as F
import json,gzip,hashlib,datetime,collections
import numpy as np
from joint196_exact_compiler import decode_rows,dot,norm_separation_certificate
ROOT=Path(__file__).resolve().parents[1];r=ROOT/"results_v2/design33"
parent=json.loads(gzip.decompress((ROOT/"private/source/private/fit_53_A.json.gz").read_bytes()))
theta=np.c_[parent["network"]["w2"],parent["network"]["b2"]].ravel()
lam=np.load(r/"INFEASIBILITY_MULTIPLIERS.npy")
enc=json.loads(gzip.decompress((r/"COMPILED_CONSTRAINTS.json.gz").read_bytes()))
support=[(i,decode_rows([x])[0],F(float(lam[i]))) for i,x in enumerate(enc) if lam[i]>0]
cats=collections.defaultdict(list)
for i,row,y in support:cats[row["kind"]].append((i,row,y))
results={}
for kind,items in cats.items():
    c=norm_separation_certificate([row for _,row,_ in items],theta,4,[y for _,_,y in items])
    results[kind]=dict(support=len(items),lambda_mass=float(sum((y for _,_,y in items),F(0))),L=float(F(c["L_exact"])),isolated_norm_certificate=c)
nonconservative=[x for x in support if x[1]["kind"] in ("continuation_vs_linear","terminal_interval_nonnegative","stop_vs_continuation","stop_vs_submit0","stop_vs_submit1")]
c=norm_separation_certificate([x[1] for x in nonconservative],theta,4,[x[2] for x in nonconservative])
out={"schema":"v2-posthoc-support-attribution","created_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
"source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
"constraints_sha256":hashlib.sha256((r/"COMPILED_CONSTRAINTS.json.gz").read_bytes()).hexdigest(),
"positive_support":len(support),"categories":results,"non_envelope_subset_certificate":c,
"linear_pairs":dict(collections.Counter(str((x[1]["selected"],x[1]["competitor"])) for x in support if x[1]["kind"]=="continuation_vs_linear")),
"scope":"Support attribution only. A failed subset certificate is not feasibility. No new model or world evaluation."}
with (r/"SUPPORT_ATTRIBUTION.json").open("x") as f:json.dump(out,f,sort_keys=True,indent=2);f.write("\n")
private=[dict(index=i,kind=row["kind"],tag=row["tag"],selected=row["selected"],competitor=row.get("competitor"),multiplier_exact=str(y)) for i,row,y in support]
with (r/"SUPPORT_PRIVATE.json").open("x") as f:json.dump(private,f,sort_keys=True,indent=2);f.write("\n")
print(json.dumps({"positive_support":len(support),"categories":{k:{q:v[q] for q in ("support","lambda_mass","L")} for k,v in results.items()},"linear_pairs":out["linear_pairs"],"non_envelope_still_separates":c["certified_infeasible_within_declared_ball"]}))

