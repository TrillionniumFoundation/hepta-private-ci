"""Join already projected public GET snapshots to the preregistered forecasts."""
from datetime import datetime, timezone
from collections import Counter
from statistics import mean
from math import comb
import argparse
from forecast import ROOT,START,END,CUTOFF,read,save,sha,check,Path
from window import evaluate, page_url

SEAL='ec61fd5e204da70f31a3eed5930a8a7d6f7bdb0f4e6c15261183f69aa3d81efc'
PUBLICATION='e1e6b2f40953213c06946c07e15711524e72a64a'
PUBLISHED_AT='2026-12-29T08:20:59Z'


def frozen():
    check(PUBLISHED_AT<START and sha(ROOT/'LOCK.sha256')==SEAL,'lock identity or publication')
    for s in (ROOT/'LOCK.sha256').read_text().splitlines():
        h,path=s.split()
        check(sha(ROOT/path)==h,path)
    table=read(ROOT/'predictions'/'forecasts.json')
    check((table['start'],table['end_exclusive'],table['adjudication_exclusive'])==
          (START,END,CUTOFF),'window')
    return table


def paired(values):
    win=sum(v<-1e-10 for v in values)
    loss=sum(v>1e-10 for v in values)
    n=win+loss
    tail=sum(comb(n,i) for i in range(min(win,loss)+1))/(2**n)
    omit=[mean(values[:i]+values[i+1:]) for i in range(len(values))] if len(values)>1 else []
    return dict(mean=mean(values),win=win,tie=len(values)-n,loss=loss,sign_p=min(1.,2*tail),
                omit_range=[min(omit),max(omit)] if omit else None,
                robust=bool(omit and max(omit)<-1e-10 and mean(values)<-1e-10))


def policy(risks,labels):
    pairs=list(zip(risks,labels,strict=True))
    brier=[(p-y)**2 for p,y in pairs]
    result={'brier':mean(brier)}
    for c in (1,20,5):
        fp=[int((1+c)*p>=1 and y==0) for p,y in pairs]
        fn=[int((1+c)*p<1 and y==1) for p,y in pairs]
        costs=[a+c*b for a,b in zip(fp,fn)]
        result['c'+str(c)]=dict(false_positive=sum(fp),false_negative=sum(fn),
            hit=sum(labels)-sum(fn),correct_silence=len(labels)-sum(labels)-sum(fp),mean=mean(costs))
    return result,dict(brier=brier,cost5=costs)


def score(rows,labels,cohort):
    check(len(rows)==len(labels)<=cohort and all(type(v)==int and v in (0,1) for v in labels),
          'target alignment')
    if not rows:
        return dict(n=0,eligible=False,reason='no_binary_outcomes')
    metrics={}
    records={}
    for k in sorted(rows[0]['p_failure']):
        metrics[k],records[k]=policy([r['p_failure'][k] for r in rows],labels)
    comparisons={}
    for k in ['0.1B','jeffreys_transition']:
        for metric in ('brier','cost5'):
            delta=[v-u for v,u in zip(records['hcsn_modes'][metric],records[k][metric])]
            comparisons[k+'_'+metric]=dict(**paired(delta),delta_by_source=dict(zip(
                   [r['repo'] for r in rows],delta)))
    eligibility=(5*len(labels)>=4*cohort and min(sum(labels),len(labels)-sum(labels))>=5)
    return dict(n=len(rows),failures=sum(labels),successes=len(rows)-sum(labels),
        comparisons=comparisons,metrics=metrics,eligible=eligibility,
        meets_observational_rule=eligibility and all(r['robust'] for r in comparisons.values()))


def join(table,snapshot,now,prior=None):
    panel=table['rows']
    names={r['repo'] for r in panel}
    check(set(snapshot)==names and len(names)==len(panel),'one entry per frozen source required')
    previous=(prior or {}).get('facts',{})
    if prior is not None:
        check(prior.get('seal')==SEAL and set(previous)==names,'prior')
    facts={}
    ids=set()
    rows=[]
    targets=[]
    for source in panel:
        key=source['repo']
        s=snapshot[key]
        check(s['observed_at']<=now,'future observations')
        f=evaluate(source,s.get('pages'),s['observed_at'],s.get('attempts'),previous.get(key))
        facts[key]=f
        if f['status']=='observed':
            i=f['run']['run_id']
            check(i not in ids,'duplicate target')
            ids.add(i)
            rows.append(source)
            targets.append(f['y'])
    final=now>=CUTOFF and not any(f['interim'] for f in facts.values())
    return dict(seal=SEAL,publication=PUBLICATION,as_of=now,final_window=final,facts=facts,
                coverage=dict(Counter(f['status'] for f in facts.values())),
                observations=len(rows),eligible_sources=len(panel),
                evaluation=score(rows,targets,len(panel)) if final else None,
                actions=0,authority='DENY_ALL')


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--pages',type=Path)
    cli.add_argument('--prior',type=Path)
    cli.add_argument('--out',type=Path)
    args=cli.parse_args()
    table=frozen()
    now=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    if args.pages:
        check(now>=START and args.out is not None and not args.out.exists(),'time or output')
        result=join(table,read(args.pages),now,read(args.prior) if args.prior else None)
        save(args.out,result)
        print(result['coverage'],result['final_window'])
    else:
        print(PUBLICATION, len(table['rows']), 'sources, start',START, 'adjudication',CUTOFF)
        if args.out:
            check(not args.out.exists(),'output')
            save(args.out,{r['repo']:page_url(r) for r in table['rows']})
