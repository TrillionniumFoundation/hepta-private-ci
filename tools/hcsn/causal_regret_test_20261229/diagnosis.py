"""Post hoc accounting. Does not alter the registered scope or verdict."""
from collections import Counter
from math import fsum,log
from registry import HOME,DEV,ARMS,load,check,Path,save,argparse
from continue_mixture import EXPERTS


def run():
    report=load(HOME/'results/mixture.json')
    audit=load(HOME/'results/audit.json')
    base=load(DEV/'results/report.json')
    records={}
    for repo in ARMS:
        entries=report['repos'][repo]
        warm=entries['warm']
        t=warm['clock']
        m=len(EXPERTS)*(2**40)*t**2
        old=base['repos'][repo]
        rows=entries['files']
        arr={}
        for key,v in zip(EXPERTS,warm['wallet'],strict=True):
            sub=entries['terminal']['global']-warm['loss']['global']-entries['terminal'][key]+warm['loss'][key]
            total=entries['terminal']['global']-entries['terminal'][key]
            check(abs(sub+old['final_difference'][key]-total)<1e-8,'warm start')
            bound=log(m/int(v))+3/(2**40-1)
            peak=entries['withheld_prefix'][key]
            check(sub<=peak+1e-8 and peak<=bound+1e-8,'suffix bound')
            numbers=[r['n']*(r['nll']['global']-r['nll'][key]) for r in rows.values()]
            check(abs(fsum(numbers)-sub)<1e-7,'held only totals')
            arr[key]=dict(limit=bound,actual_peak=peak,held_total=sub,initial=old['final_difference'][key],
                          total=total)
        files=[r for r in audit[repo].values() if 'score' in r]
        sources=Counter(max([('prior',r['prior']['score']),('opposite',r['opposite']['score']),
                             ('prior_short',r['first_short']['score'])],key=lambda x:x[1])[0]
                         for r in files if r['score']>=.8)
        n=sum(r['n'] for r in rows.values())
        free=fsum(r['n']*r['free'] for r in rows.values())/n
        records[repo]=dict(conditional=arr,near_sources=dict(sources),mean_free=free,
               added_short=sum(r['score']>=.80 and r['standard']<.8 for r in files))
        print(repo,'near',dict(sources),'free',free,'max peak',max(a['actual_peak'] for a in arr.values()))
    return records


if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--out',type=Path)
    p=a.parse_args()
    data=run()
    if p.out:
        save(p.out,data)
    else:
        check(data==load(HOME/'analysis.json'),'post hoc accounting')
