"""Delete dates from a *fixed* retrospective witness. Never re-optimize."""
from slots import *


def run(archive,ticks):
    model,p,_=load(archive,ticks)
    report=json.loads(Path(__file__).with_name('axes.json').read_text())
    records={}
    for group in report['verification']:
        for name,obj in group['verification'].items():
            x=p[name]
            rule=Slots(group['rule_by_clock'][name[1]])
            z=rescore(model,x,rule,*group['offsets'],return_moves=True)
            v=fr.jc.summarize(x,z)
            n=len(np.unique(x.dates))
            passes=v['passes_del_012'][:n]
            check(passes[0]==12,'witness mismatch')
            records[name]=dict(dates=n,passes=passes,minimum=v['minima_del_012'][:n])
    totals={s:[sum(z['passes'][d]==12 for k,z in records.items()
                    if k.startswith(s) and len(z['passes'])>d)
               for d in range(max(z['dates'] for k,z in records.items() if k.startswith(s)))]
            for s in STAGES}
    return dict(per_clock=records,passed=totals)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),indent=1,allow_nan=False))
