"""Deploy one aggregated measurement panel into two explicitly chosen nuisance families."""
import argparse
from dataclasses import asdict,replace
import json
from pathlib import Path

import numpy as np

from compile_contract import calibrate_contract
from kernel import cdf
from native import load

HERE=Path(__file__).resolve().parent


def run(source):
    pricing,put=load(source)
    data=json.loads((HERE/"measurements.json").read_text())
    selected=[r for r in data["records"] if r["n"]==4096 and r["width"]==.6]
    counts=np.array([r["counts"] for r in selected],dtype=int).sum(axis=0)
    quotes=np.exp(np.mean([r["measured_log_quotes"]["0.5"] for r in selected],axis=0))
    records=[]
    for template in (pricing.Contract(r=.06,payout=.03,sigma=.35,principal=100,coupon=4,maturity=.8,premium=.018,tax=.22,recovery=.55),
                     pricing.Contract(r=.12,payout=.06,sigma=.30,principal=80,coupon=8.5,maturity=1.35,premium=.007,tax=.30,recovery=.65)):
        updated=calibrate_contract(template,pricing.Prices,start=.23,early_time=.7,late_time=1.3,counts=counts[1],
                                   quote_margins=(.1,.5),measured_puts=quotes)
        p=pricing.Prices(updated)
        fitted=[cdf(p.mu/p.var,p.var,.23,t)[0] for t in (.7,1.3)]
        actual=np.cumsum(counts[1])[:2]/counts[1].sum()
        prices=put.common_wall_put(np.array([.1,.5]),p.boundary,p.gamma)
        held=[]
        for ix in (0,2):
            x=data["starts"][ix]
            actual_other=np.cumsum(counts[ix])[:2]/counts[ix].sum()
            got=[cdf(p.mu/p.var,p.var,x,t)[0] for t in (.7,1.3)]
            held.append({"x":x,"predicted":list(got),"unfitted_observed":actual_other.tolist()})
        records.append({"template":asdict(template),"calibrated_contract":asdict(updated),"boundary":p.boundary,
                        "equity_at_calibrated_margin":p.equity(.23),"new_issue_bond_at_margin":p.bond(.23),
                        "crossing_probe_error":float(np.max(np.abs(fitted-actual))),
                        "absolute_put_probe_error":float(np.max(np.abs(prices-quotes))),
                        "held_out_margins":held})
        assert records[-1]["absolute_put_probe_error"]<1e-9 and records[-1]["crossing_probe_error"]<1e-11
    assert abs(records[0]["equity_at_calibrated_margin"]-records[1]["equity_at_calibrated_margin"])>.05
    doc={"post_registered_deployment_demo":True,"paths_at_calibration_margin":int(counts[1].sum()),
         "counts_early_middle_censored":counts[1].tolist(),"average_absolute_quotes_geometric":quotes.tolist(),
         "cohorts_pooled":len(selected),"measured_start":.23,"measured_times":[.7,1.3],"families":records}
    (HERE/"deployment.json").write_text(json.dumps(doc,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source",type=Path)
    run(p.parse_args().source)
