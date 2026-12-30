"""Secondary accounting identities over the committed receipts. No model or recommendation selection."""
from collections import Counter
from fractions import Fraction
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_confirm import check,overlap as H


def accounting(write=False):
    check.verify()
    panels=check.read('RESULTS')['panels']
    out={}
    for name,p in panels.items():
        n=p['support'].get('full',0)
        if not n or not name.endswith(('.complete','.novel')):
            continue
        costs={}
        for method,raw in p['methods'].items():
            c=Counter(raw)
            need_help=c['complete_deficit']
            # Each incomplete case has at least one empty address and at most three.
            if not c['missing']<=need_help<=3*c['missing']:
                raise ValueError('invalid missing slot count')
            costs[method]=dict(wrong=c['wrong'],missing=c['missing'],
                deficit=need_help,loss={str(v):v*c['wrong']+c['missing'] for v in (1,2,5,10)})
        base=costs['strict']
        delta={}
        for method,c in costs.items():
            if method=='strict':
                continue
            a=base['missing']-c['missing']
            b=base['wrong']-c['wrong']
            delta[method]=dict(extra_missing=a,extra_wrong=b,
                               equal_cost_ratio=str(Fraction(-a,b)) if b else None)
        out[name]=dict(full=n,methods=costs,strict_minus=delta)
    return H.save('COST',write,results=H.digest('RESULTS.json'),panels=out,
                  definition='missing + ratio * full_wrong',classification='unfitted_secondary_accounting')


if __name__=='__main__':
    accounting()
