"""Offline cross-checks and explicit cost envelopes, stdlib only."""
import csv,json,sys,hashlib,math,io
from statistics import median
from pathlib import Path
from forecast import estimates,HELD
HERE=Path(__file__).resolve().parent
GAPS=[0,60000,250000]
COPIES=[1,2,4,8]
def read(t,name):
    with (t/(name+'.csv')).open()as f:
        return [{k:int(x)if x.isdigit()and len(x)<32 else x for k,x in r.items()}for r in csv.DictReader(f)]
def csv_text(rows):
    f=io.StringIO();w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader();w.writerows(rows)
    return f.getvalue()
def ms(v):
    return round(v/1e6,4)
def mib(v):
    return round(v/1024,3)
def sequence(records,**where):
    return sorted([r for r in records if all(r[k]==v for k,v in where.items())],key=lambda r:r['rep'])
def mid(rows,key):
    return median(r[key]for r in rows)
def expect(rows,n):
    assert [v['rep']for v in rows]==list(range(n))
def setup(r):
    return r['boot_ns']+r['warm_ns']
def running(r):
    return r['parent_cpu_ns']+r['worker_cpu_ns']
def matched(t):
    cfg=json.loads((t/'build.json').read_text())
    predicted=json.loads((t/'forecast.json').read_text())
    assert predicted==estimates(t)
    boot=read(t,'startup');pool=read(t,'pool');held=read(t,'outside');fresh=read(t,'fresh')
    assert (len(boot),len(pool),len(held),len(fresh))==(40,120,48,24)
    buckets=[];economics=[];err=[];extra={}
    for task in ['wiki','ins']:
        profile=cfg['tasks'][task]
        one=sequence(read(t,'first'),task=task);expect(one,24)
        direct=sequence(read(t,'direct'),task=task);expect(direct,5)
        extra[task]=dict(first_median_ms=ms(mid(one,'first_ns')),first_p95_ms=ms(sorted(x['first_ns']for x in one)[22]),
          direct_p95_ms=ms(mid(direct,'p95_ns')),direct_wall_ms=ms(mid(direct,'wall_ns')),
          direct_first_budget=round(profile['hits']-.02*profile['paid'],3),
          same_shape_records=sum(r['n']for r in direct))
        assert all(r['ready_ns']<r['first_ns']for r in one)
        for n in COPIES:
            starts=sequence(boot,task=task,workers=n);expect(starts,5)
            jitter=sequence(fresh,task=task,workers=n);expect(jitter,3)
            assert all(r['response_sha']==profile['response_sha']for r in jitter)
            for gap in GAPS+HELD:
                origin=held if gap in HELD else pool
                here=sequence(origin,task=task,workers=n,gap_ns=gap)
                expect(here,3 if origin is held else 5)
                for q in here:
                    assert q['n']==profile['n'] and q['response_sha']==profile['response_sha']
                    assert q['end_sum_ns']==q['wait_sum_ns']+q['service_sum_ns']+q['ipc_sum_ns']
                    assert q['service_sum_ns']<=n*q['wall_ns'] and q['wall_ns']>=(q['n']-1)*gap
                    assert q['smallest_worker_load']<=q['n']/n<=q['largest_worker_load']
                    for kind in ('end','wait','service','ipc'):
                        assert 0<=q[kind+'_50_ns']<=q[kind+'_95_ns']<=q[kind+'_99_ns']
                d=dict(task=task,workers=n,interval_us=gap//1000,reps=len(here),
                    span_ms=ms(mid(here,'wall_ns')),throughput=round(profile['n']*1e9/mid(here,'wall_ns'),2),
                    cpu_ms=ms(median(map(running,here))),pss_mib=mib(mid(here,'worker_pss_kib')),
                    master_mib=mib(mid(here,'master_pss_kib')),
                    **{k+'_p95_ms':ms(mid(here,k+'_95_ns'))for k in ('end','wait','service','ipc')})
                buckets.append(d)
                if origin is held:
                    f=next(p for p in predicted if (p['task'],p['workers'],p['gap_ns'])==(task,n,gap))
                    a=abs(f['span_prediction_ns']/mid(here,'wall_ns')-1)
                    b=abs(f['p95_prediction_ns']/mid(here,'end_95_ns')-1)
                    err.append(dict(task=task,n=n,interval_us=gap//1000,span_est_ms=ms(f['span_prediction_ns']),
                        span_ms=d['span_ms'],span_ape=round(a,5),span_within_20=int(a<=.2),
                        end_p95_est_ms=ms(f['p95_prediction_ns']),end_p95_ms=d['end_p95_ms'],p95_ape=round(b,5),
                        p95_within_20=int(b<=.2)))
                if origin is pool and n>1:
                    base=sequence(pool,task=task,workers=1,gap_ns=gap)
                    from_one=sequence(boot,task=task,workers=1)
                    delta=[b['wall_ns']-r['wall_ns']for b,r in zip(base,here)]
                    fixed=[setup(b)-setup(r)for b,r in zip(from_one,starts)]
                    cpu=[running(b)-running(r)for b,r in zip(base,here)]
                    cpu0=[b['boot_warm_cpu_ns']-r['boot_warm_cpu_ns']for b,r in zip(from_one,starts)]
                    entry=dict(task=task,workers=n,interval_us=gap//1000,
                       setup_extra_ms=ms(-median(fixed)),pss_extra_mib=mib(median(b['idle_pss_kib']-a['idle_pss_kib']for a,b in zip(from_one,starts))),
                       min_p95_gain_ms=ms(min(b['end_95_ns']-r['end_95_ns']for b,r in zip(base,here))))
                    for weight,tag in [(0,'wall'),(1,'combined')]:
                        inc=[v+weight*w for v,w in zip(delta,cpu)]
                        debt=[-v-weight*w for v,w in zip(fixed,cpu0)]
                        first_run=[v-w for v,w in zip(inc,debt)]
                        # Sufficient for every integer number of equally costly batches at or above this count.
                        floor=max([1]+[int(b//a+1)for a,b in zip(inc,debt)]) if min(inc)>0 else None
                        if floor:
                            assert all(floor*v>w for v,w in zip(inc,debt))
                            assert floor==1 or any((floor-1)*v<=w for v,w in zip(inc,debt))
                        entry.update({tag+'_min_warm_ms':ms(min(inc)),tag+'_median_warm_ms':ms(median(inc)),
                            tag+'_min_incl_setup_ms':ms(min(first_run)),tag+'_median_incl_setup_ms':ms(median(first_run)),
                            tag+'_positive_incl_setup':sum(x>0 for x in first_run),
                            tag+'_batches_all':floor if floor else 'none'})
                    economics.append(entry)
            extra[task][str(n)]=dict(boot_ms=ms(mid(starts,'boot_ns')),warm_ms=ms(mid(starts,'warm_ns')),
                   idle_pss_mib=mib(mid(starts,'idle_pss_kib')),idle_rss_mib=mib(mid(starts,'idle_rss_kib')),
                   cold_burst_ms=ms(mid(jitter,'first_burst_ns')),repeat_burst_ms=ms(mid(jitter,'second_burst_ns')))
    return buckets,economics,err,extra
def check_handoff(t):
    seq=read(t,'handoff')
    req=json.loads((HERE/'ref9/requests.json').read_text())
    truth=list(csv.DictReader((HERE/'ref9/truth.csv').read_text().splitlines()))
    assert len(seq)==72 and len(req)==len(truth)==36
    old=new=0;choices=[]
    for tsk,a in zip(req,truth):
        assert tsk['id']==a['id']
        f=tsk['facts']
        prev=max(f,key=lambda x:x[1]+2*x[2]+x[3]+x[4]//3)[0]
        best=max(f,key=lambda x:x[1]+2*x[2]+7*x[3])[0]
        assert prev==int(a['old']) and prev!=best
        choices.append(best)
        old+=int(prev==int(a['true']));new+=int(best==int(a['true']))
    summaries=[];pairs=[]
    for m in ('static','idle_pair','warm_move','cold_move','before_ack','after_ack'):
        group=sequence(seq,mode=m);expect(group,12)
        swap=m not in ('static','idle_pair')
        fault=m in ('before_ack','after_ack')
        body=[[i,k,i//12 if swap else 0,1]for i,k in enumerate(choices)]
        digest=hashlib.sha256(json.dumps(body,separators=(',',':')).encode()).hexdigest()
        for q in group:
            assert q['ledger_digest']==digest and q['old']==old and q['hits']==new
            assert q['moves']==2*swap and q['crashes']==4*fault and q['unconfirmed_denied']==2*fault
            assert q['charges']==q['readbacks']==36
            assert q['service_ns']+q['initial_ns']==q['initial_service_ns']<=q['gross_ns']
            assert q['freeze_ns']+q['activate_ns']==q['outage_ns']<=q['service_ns']
            assert q['request_p50_ns']<=q['request_p95_ns']<=q['request_max_ns']
        metrics='initial service initial_service gross life_cpu freeze activate outage worst_gap request_p95 replay_p95'.split()
        summaries.append(dict(mode=m,reps=len(group),**{k+'_ms':ms(mid(group,k+'_ns'))for k in metrics},
               pss_mib=mib(mid(group,'final_pss_kib')),handoff_bytes=mid(group,'snapshot_wire')))
        for compare in ['static','cold_move']:
            if compare==m:continue
            paired=list(zip(sequence(seq,mode=compare),group))
            entry=dict(baseline=compare,alternative=m)
            for metric in ('service_ns','initial_service_ns','gross_ns','request_p95_ns','life_cpu_ns','combined_ns'):
                def value(z):
                    return z[metric] if metric!='combined_ns'else z['gross_ns']+z['life_cpu_ns']
                gain=[value(a)-value(b)for a,b in paired]
                entry[metric[:-3]+'_min_ms']=ms(min(gain))
                entry[metric[:-3]+'_median_ms']=ms(median(gain))
                entry[metric[:-3]+'_positive']=sum(x>0 for x in gain)
            pairs.append(entry)
    return summaries,pairs
def report(path):
    capacity,gain,errors,service=matched(path)
    owners,compare=check_handoff(path)
    return {'capacity.csv':csv_text(capacity),'envelope.csv':csv_text(gain),'holdout.csv':csv_text(errors),
        'service.json':json.dumps(service,indent=2,sort_keys=True)+'\n',
        'movement.csv':csv_text(owners),'move_pairs.csv':csv_text(compare)}
if __name__=='__main__':
    dest=Path(sys.argv[1]) if len(sys.argv)>1 else HERE
    for file,content in report(dest).items():
        target=dest/file
        if '--write' in sys.argv and not target.exists():target.write_text(content)
        else:assert target.read_text()==content,file
    print('measurements, class readout and ledger models verified')
