"""Independent exact checker for a frozen signed-hidden Gordan certificate."""
from pathlib import Path
from fractions import Fraction as F
import argparse,hashlib,json
import numpy as np

def verify(matrix_path,certificate_path):
    b=Path(matrix_path).read_bytes();cert=json.loads(Path(certificate_path).read_text())
    digest=hashlib.sha256(b).hexdigest()
    if digest!=cert["matrix_sha256"]:raise ValueError("matrix identity mismatch")
    A=np.load(matrix_path,allow_pickle=False)
    if A.ndim!=2 or A.shape[1]!=49 or A.dtype!=np.float64 or not np.isfinite(A).all():
        raise ValueError("exact frozen binary64 signed-hidden matrix required")
    idx=cert["indices"];lam=[F(x) for x in cert["multipliers"]]
    if not idx or len(idx)!=len(lam) or len(set(idx))!=len(idx):raise ValueError("support extent")
    if any(type(i) is not int or not 0<=i<len(A) for i in idx):raise ValueError("support domain")
    if any(x<0 for x in lam) or sum(lam,F(0))!=1:raise ValueError("nonnegative normalized certificate required")
    balance=[sum((v*F(float(A[j,k])) for j,v in zip(idx,lam)),F(0)) for k in range(A.shape[1])]
    if any(balance):raise ValueError("Gordan requires exact zero, not a tolerance")
    return dict(schema="joint196-gordan-independent-exact-verification-v1",
        passed=True,rows=len(A),dimension=49,certificate_support=len(idx),
        strictly_positive_multipliers=sum(x>0 for x in lam),multiplier_sum_exact="1",
        maximum_absolute_balance_exact="0",matrix_sha256=digest,
        certificate_sha256=hashlib.sha256(Path(certificate_path).read_bytes()).hexdigest(),
        checker_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        implication="No real-affine Belief49 vector has positive signed logit at every row of this chosen-action cell, regardless of norm. Alternative safe action choices are not excluded.",
        candidate_forward_calls=0,new_seed_draws=0,test_worlds_read=0)
def main():
    p=argparse.ArgumentParser();p.add_argument("--matrix",type=Path,required=True);p.add_argument("--certificate",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    result=verify(a.matrix,a.certificate)
    with a.output.open("x") as f:json.dump(result,f,sort_keys=True,indent=2);f.write("\n")
    print(json.dumps(result))
if __name__=="__main__":main()

