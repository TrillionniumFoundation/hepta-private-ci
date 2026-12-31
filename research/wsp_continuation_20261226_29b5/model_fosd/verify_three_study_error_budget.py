"""Exact log-factor accounting for three prospective study families."""
import argparse, hashlib, json
from fractions import Fraction as F
from pathlib import Path


def check():
    specs = (("shared_head",9090,14,F(1,60)),
             ("clock_scope",15150,15,F(1,60)),
             ("model_fosd_scope",21210,15,F(1,60)))
    rows=[]
    for name,family,log,allowance in specs:
        term=partial=F(1)
        for k in range(1,25):
            term*=F(log,k);partial+=term
        need=2*family/allowance
        assert partial>need
        rows.append({"family":name,"coordinates":family,"fixed_log_factor":log,
            "allocated_failure_allowance":str(allowance),"exp_positive_partial_sum":str(partial),
            "required_threshold":str(need),"strict_upper_on_failure_from_fixed_factor":str(2*family/partial)})
    total=sum((a for _,_,_,a in specs),F())
    assert total==F(1,20)
    return {"schema":"hepta.wsp.three-study-error-accounting.v1","passed":True,
        "rows":rows,"combined_failure_allowance":str(total),"prior_reported_alpha_fields_changed":False,
        "prior_numeric_bounds_changed":False,"new_data_read":False,
        "scope":"Exactly these three frozen prospective families; not all historical research.",
        "conditions":["Each fixed log factor gives valid simultaneous bounds under its full sampling assumptions.",
            "Each next family and procedure is frozen before its independent fresh pairs, conditional on all earlier history.",
            "All outcomes and attempted trials are retained; no hidden restarts or selection among fresh samples."],
        "interpretation":"Earlier fixed factors were already conservative enough for these smaller error allowances. This arithmetic consequence does not rewrite the original protocol or claim retrospective preregistration."}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    r=check();r['source_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    a.output.write_text(json.dumps(r,indent=2,sort_keys=True)+'\n');print(json.dumps(r))
