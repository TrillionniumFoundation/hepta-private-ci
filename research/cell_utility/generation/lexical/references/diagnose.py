"""Post-hoc ceilings on the unchanged logged histories. No counterfactual execution."""
import json
from pathlib import Path
import sys

import numpy as np

from ...data import require
from ..telecom import corpus
from ..parallel import schema
from .fit import HERE,emit,forest,predict,hits
from .score import PRIMARY,OTHER,check_independent,workflow,metrics
from .state import Panel


def summarize(panel,method,joint):
    def trial_count(mask):
        return np.bincount(panel.trial,weights=mask.astype(int)).astype(int)
    def classify(active):
        n = trial_count(active)
        exact = n==0
        one = n==1
        third = trial_count(active&(panel.ordinal==2))>0
        first = np.flatnonzero(active)
        _,idx = np.unique(panel.trial[first],return_index=True)
        z = first[idx]
        query = z[(panel.ordinal[z]==2)&(z>0)]
        after_query = query[panel.y[query-1]==panel.phone]
        return dict(exact=int(exact.sum()),one=int(one.sum()),two=int((n==2).sum()),
                    three=int((n==3).sum()),four_plus=int((n>=4).sum()),
                    perfect_after_free_first=int((n<=1).sum()),
                    third_first=int((panel.ordinal[z]==2).sum()),
                    third_first_after_customer=int(len(after_query)),
                    third_only=int((one&third).sum()),
                    total_failures=int(n.sum()),median=float(np.median(n)))
    detail = trial_count(panel.y==panel.detail)
    calls = trial_count(panel.y!=0)
    steps = trial_count(np.ones(len(panel.y),bool))
    records = {}
    for name,hit in (("method",method),("with_details",joint)):
        item = classify(~hit)
        ok = trial_count(~hit)==0
        require(item["exact"]+item["one"]+item["two"]+item["three"]+item["four_plus"]==
                len(detail),"error histogram")
        item.update(perfect_with_details=int((ok&(detail>0)).sum()),
                    perfect_with_any_tool=int((ok&(calls>0)).sum()),
                    details_in_perfect=int(detail[ok].sum()),
                    calls_in_perfect=int(calls[ok].sum()),
                    steps_in_perfect=int(steps[ok].sum()))
        records[name] = item
    return dict(trials=len(detail),trials_with_details=int((detail>0).sum()),**records)


def refit(repo):
    roster_tools,_ = schema.official(repo)
    training,_,roster = corpus.stage(repo,"fit")
    mapping = corpus.first_map(training)
    source = Panel(training,mapping,roster_tools)
    x = source.x["full"]
    active,detail = source.y>=0,source.y==source.detail
    frozen = dict(full=(forest(x[active],source.y[active],24122980),
                        forest(x[detail],source.pointer[detail],24122981)))
    del training
    published = json.loads((HERE/"results.json").read_text())["panels"]
    results = {}
    for name in PRIMARY+OTHER:
        mode,teacher = name.split("_")
        items = (workflow(repo,teacher,roster) if mode=="workflow" else
                 corpus.stage(repo,"held",roster,teacher)[0])
        panel = Panel(items,mapping,roster_tools)
        check_independent(items,panel)
        predicted = predict(frozen,panel)["full"]
        item,_ = metrics(panel,predicted)
        require(item==published[name]["models"]["full"],"parent reproduction")
        method,both,_ = hits(panel,predicted)
        results[name] = summarize(panel,method,both)
    return results


if __name__=="__main__":
    emit(refit(Path(sys.argv[1])))
