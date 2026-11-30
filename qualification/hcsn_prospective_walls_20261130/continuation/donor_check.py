"""Audit the existing Allen cohort, paired donor results and held predictions without fitting."""
import argparse
import hashlib
import itertools
import json
from math import comb
from pathlib import Path

import numpy as np


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def paired(x, y):
    d = np.array(x)-np.array(y)
    n = len(d)
    smaller, larger = int(sum(d<0)),int(sum(d>0))
    n_nonzero = smaller+larger
    signs = np.array(list(itertools.product((-1,1),repeat=n)))
    sign_p = min(1,2*sum(comb(n_nonzero,i) for i in range(min(smaller,larger)+1))/2**n_nonzero)
    flip_p = np.mean(abs(signs@d/n)>=abs(d.mean())-1e-12)
    return {"mean_delta":float(d.mean()),"negative":smaller,"positive":larger,
            "exact_two_sided_sign_p":sign_p,"two_sided_signed_mean_flip_p":float(flip_p),
            "delete_one_donor_mean_range":[float(min((d.sum()-d)/(n-1))),float(max((d.sum()-d)/(n-1)))]}


def audit(source):
    base,follow=source/"ephys",source/"ephys-followup"
    primary,conventional,native,decisions=[read(p) for p in (base/"results/held.json",
        base/"results/conventional-held.json",follow/"results/native-held.json",follow/"results/decision-held.json")]
    cohort=read(base/"data/cohort.json")
    selected=cohort["selected"]
    all_donors={row["donor"] for row in selected}
    assert len(all_donors)==len(selected)==24
    assert not all_donors.intersection(cohort["excluded_previous_donors"]+[cohort["parser_donor"]])
    assert not {row["specimen"] for row in selected}.intersection(cohort["excluded_previous_specimens"])
    catalog=[]
    for row in selected:
        p=base/"data"/f"{row['donor']}-{row['specimen']}.npz"
        assert sha(p)==row["compressed_sha256"]
        with np.load(p,allow_pickle=False) as z:
            for i,s in enumerate(row["sweeps"]):
                assert len(z[f"current{i}"])==s["bins"] and int(z[f"counts{i}"].sum())==s["spikes"]
        catalog.append({k:row[k] for k in ("donor","specimen","nwb_file_id","nwb_sha256","nwb_bytes","split")})
    donor_ids=sorted(row["donor"] for row in selected if row["split"]=="held")
    assert len(donor_ids)==8
    table={**primary["by_donor"],**conventional["by_donor"],**native["by_donor"]}
    held=base/"results/held-predictions.npz"
    pnl=follow/"results/native-held.npz"
    assert sha(held)==primary["predictions"]==read(source/"ephys-replay/results/held.json")["predictions"]
    assert sha(pnl)==native["predictions"]
    maxerr=0
    with np.load(held,allow_pickle=False) as a, np.load(pnl,allow_pickle=False) as b:
        donor,truth,step=a["donor"],a["occupied"].astype(float),a["step"]
        bins=len(truth)
        for name in [*primary["by_donor"],*native["by_donor"]]:
            p=a[name] if name in a else b[name]
            for i in donor_ids:
                for stim,mask in (("all",donor==i),("noise",(donor==i)&(step==0)),("step",(donor==i)&(step==1))):
                    prob=p[mask]; y=truth[mask]
                    nll=-np.mean(y*np.log(prob)+(1-y)*np.log1p(-prob))/.005
                    maxerr=max(maxerr,abs(nll-table[name][str(i)][stim]["nll_per_second"]))
        assert maxerr<1e-9
    nll={m:[d[str(i)]["all"]["nll_per_second"] for i in donor_ids] for m,d in table.items()}
    f1={m:[d["by_donor"][str(i)]["f1"] for i in donor_ids] for m,d in decisions["methods"].items()}
    contrasts=[("single","logistic"),("single","probit"),("independent","single"),("positive","single"),
               ("american_put_augment","no_put_force_augment"),("american_put_augment","off_augment"),
               ("american_put_augment","single"),("american_put_augment","probit"),("american_put_augment","tanh_augment")]
    sources=[base/"PROTOCOL.md",base/"data/cohort.json",base/"results/held.json",base/"results/conventional-held.json",
             source/"ephys-replay/results/held.json",follow/"PROTOCOL.md",follow/"results/native-held.json",
             follow/"results/decision-held.json",follow/"results/thresholds.json",follow/"native-verification.json",
             follow/"results/leakage.json",follow/"results/verified-decisions.json",held,pnl]
    return {"input_digests":{str(p.relative_to(source)):sha(p) for p in sources},"allen_sources":catalog,
            "checked_held_bins":bins,"checked_donor_stimulus_nlls":(len(primary["by_donor"])+len(native["by_donor"]))*8*3,
            "max_replayed_nll_error":maxerr,"held_donor_order":donor_ids,"nll_by_donor":nll,"f1_by_donor":f1,
            "new_paired_checks":{a+" minus "+b:{"nll":paired(nll[a],nll[b]),"f1":paired(f1[a],f1[b])} for a,b in contrasts},
            "alarm_rate":{m:r["summary"]["mean_false_per_s"] for m,r in decisions["methods"].items()}}


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("source",type=Path,help="Study directory containing ephys, ephys-replay and ephys-followup")
    print(json.dumps(audit(parser.parse_args().source),indent=2))
