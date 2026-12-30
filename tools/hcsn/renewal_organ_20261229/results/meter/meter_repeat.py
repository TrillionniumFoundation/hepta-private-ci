"""Fresh ABBA or BAAB crossover. Same frozen bank, chronological blocks, symmetric collection."""
from pathlib import Path
import gc,os,sys,resource
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import meter_run as r
from meter_run import e,q,need,now,diff
q.pin('METER_MARGIN_PLAN_ZH.md','89af28f824ac893d54a8f2400b99bd123b080b77149b0dff52d8471f42280b81')
q.pin('meter_run.py','6dc57024351e76113d097919f6473f91c4cc30f92b2a5d4eecbc33ca5227dc12')
q.pin('meter_policy.py','02fcda9a79ac6c53ebd38be56e594738068ba480beb3d0d2214bdd26bd8dd916')
q.pin('meter_score.json','22e2d632b7dc718b60b477b5b66d3f9a8fc9eb6cb79127d5131d3662f47d1d12')
def schedule(occupied):
    keys=[(channel,d,i) for channel,d in (('wire','icons'),('wire','level'),('tone','icons')) for i in range(24)]
    e.rng('repeat8-slots',occupied).shuffle(keys)
    for c,d,i in keys:
        pair=['prior','bank']
        e.rng('random8',occupied,c,d,i).shuffle(pair)
        yield c,d,i,pair+pair[::-1]
def run():
    boot=r.initialize()
    records=[]
    c0=resource.getrusage(resource.RUSAGE_CHILDREN)
    for occupied in (0,1):
        with r.competition(occupied,boot):
            for index,(chan,d,i,order) in enumerate(schedule(occupied)):
                head,steps=e.cases('repeat8-'+chan,d,'mimic',i)
                cells=[]
                for name in order:
                    before=now()
                    n=gc.collect()
                    gc_cost=diff(before)
                    x=r.one(name,chan,d,head,steps)
                    key=e.digest([v[:2] for v in x['paid']])
                    service=[sum(v[t] for v in x['paid']) for t in (2,3)]
                    cells.append((name,key,x['total'],service,gc_cost,n))
                records.append(([occupied,chan,d,i],cells))
                if index%12==11:print(occupied,index+1,file=sys.stderr,flush=True)
    c1=resource.getrusage(resource.RUSAGE_CHILDREN)
    boot['helper_cpu_ns']=int(1e9*((c1.ru_utime+c1.ru_stime)-(c0.ru_utime+c0.ru_stime)))
    return dict(boot=boot,records=records)
if __name__=='__main__':
    if len(sys.argv)!=2 or Path(sys.argv[1]).exists():raise ValueError('use new output path')
    affinity=os.sched_getaffinity(0)
    try:
        os.sched_setaffinity(0,{min(affinity)})
        doc=run()
    finally:os.sched_setaffinity(0,affinity)
    with open(sys.argv[1],'xb') as f:f.write(e.code(doc)+b'\n')
