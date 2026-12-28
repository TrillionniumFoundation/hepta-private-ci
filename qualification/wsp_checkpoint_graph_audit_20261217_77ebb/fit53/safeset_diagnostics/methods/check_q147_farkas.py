"""Exact checker for fixed-B Q147 witness Farkas proof, including zero-margin relaxation."""
from pathlib import Path
from fractions import Fraction as F
import gzip,hashlib,json,argparse
def verify(constraints_path,certificate_path,margin):
    raw=Path(constraints_path).read_bytes();cert=json.loads(Path(certificate_path).read_text())
    if hashlib.sha256(raw).hexdigest()!=cert["constraints_sha256"]:raise ValueError("constraint identity mismatch")
    allrows=json.loads(gzip.decompress(raw));rows=[r for r in allrows if r["coeff"]]
    indices=cert["indices"];lam=[F(x) for x in cert["multipliers"]]
    if not indices or len(indices)!=len(lam) or len(set(indices))!=len(indices):raise ValueError("support extent")
    if any(type(i)is not int or not 0<=i<len(rows) for i in indices):raise ValueError("support index")
    if any(v<0 for v in lam) or sum(lam,F(0))!=1:raise ValueError("lambda normalization")
    balance=[F(0)]*147;rhs=F(0);zero=F(0)
    for i,v in zip(indices,lam):
        row=rows[i]
        for column,value in row["coeff"]:
            if not 0<=column<147:raise ValueError("Q coordinate")
            balance[column]+=v*F(value)
        r=F(row["rhs"]);rhs+=v*r;zero+=v*(r-(margin if row["strict_lower_index"] else 0))
    if any(balance):raise ValueError("requires exact coefficient balance")
    return dict(schema="fixed-B-Q147-independent-Farkas-verification-v1",balance_exact_max="0",
        lambda_sum_exact="1",strictly_positive_multipliers=sum(v>0 for v in lam),support=len(indices),
        fixed_margin_rhs_exact=str(rhs),zero_margin_rhs_exact=str(zero),
        certified_fixed_margin_infeasible=rhs>0,certified_zero_margin_infeasible=zero>0,
        constraints_sha256=hashlib.sha256(raw).hexdigest(),
        certificate_sha256=hashlib.sha256(Path(certificate_path).read_bytes()).hexdigest(),
        checker_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        scope="Only frozen Belief and selected safe-witness system. Does not exclude other witnesses, Belief values, or all safe policies.",
        new_model_calls=0,new_seed_draws=0,test_worlds_read=0)
def main():
    a=argparse.ArgumentParser();a.add_argument("--constraints",type=Path,required=True);a.add_argument("--certificate",type=Path,required=True);a.add_argument("--margin",required=True);a.add_argument("--output",type=Path,required=True);p=a.parse_args()
    r=verify(p.constraints,p.certificate,F(p.margin))
    with p.output.open("x") as f:json.dump(r,f,sort_keys=True,indent=2);f.write("\n")
    print(json.dumps({k:v for k,v in r.items() if not k.endswith("rhs_exact")}))
if __name__=="__main__":main()

