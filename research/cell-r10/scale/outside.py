"""Out-of-calibration offered loads plus exact first burst before and after prewarm."""
from measure import *
from forecast import HELD

def run_loop(t,out):
    rates=[];fresh=[]
    for task in ('wiki','ins'):
        q,a=dataset(t,task)
        for rep in range(3):
            for n in (SIZES if rep!=1 else SIZES[::-1]):
                workers,ready,c=start(t,task,n)
                try:
                    socks=[s for p,s in workers]
                    tag=dict(task=task,rep=rep,workers=n)
                    cold=schedule(socks,q,a,0)
                    again=schedule(socks,q,a,0)
                    fresh.append(dict(**tag,setup_ns=ready,first_burst_ns=cold['wall_ns'],second_burst_ns=again['wall_ns'],
                        first_p95_ns=cold['end_95_ns'],second_p95_ns=again['end_95_ns'],response_sha=cold['response_sha']))
                    for gap in (HELD if rep!=1 else HELD[::-1]):
                        stats=schedule(socks,q,a,gap)
                        rates.append(dict(**tag,gap_ns=gap,**stats))
                finally:
                    for item in workers:stop(item)
            print(task,rep,flush=True)
    save(out/'outside.csv',rates);save(out/'fresh.csv',fresh)
if __name__=='__main__':
    run_loop(*[Path(p).resolve()for p in sys.argv[1:3]])
