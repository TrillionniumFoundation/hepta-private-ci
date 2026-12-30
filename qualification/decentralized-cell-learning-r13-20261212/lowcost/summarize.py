"""Count transport bytes separately from storage and explicit migration."""
from run import *

def read():
    rows=sum((json.loads((HERE/f'folds_{j}.json').read_bytes()) for j in range(4)),[])
    rank=np.array(json.loads((HERE/'ranks.json').read_bytes()))
    preds={a:np.load(HERE/(a+'.npz'))['p'] for a in METHODS}
    return rows,rank,preds
def stats(rows,mode,b,steps,replicas=1):
    tag=CHANNEL[mode]
    total=np.zeros(15,'i8')
    cache=[]
    cut=[]
    for r in rows:
        j=r['step']
        u,s,prep,count=r['wire'][tag]
        if j==0:members=count
        else:members+=count*(1 if j<=5 else -1)
        if j not in steps:continue
        _,solve,extra,backup,arms=r['methods'][mode]
        send,ok,fp,delta,install=arms[b]
        # To migrate live state once, copy each still-active owner frame, seed if
        # needed, and current inference packet. Each copy also gets a 32-byte ACK.
        serving=send-ACK
        cold=s+members*ACK+backup+replicas*send
        actual=u+replicas*send
        trainer=s+extra
        persistent=trainer+replicas*serving
        cache.append(persistent)
        if j==5:cut.append(cold)
        total+=np.array([u,send*replicas,actual,cold,actual+cold,(1+replicas)*u,
                         prep,solve,install,ok,fp,delta,trainer,serving,r['test']])
    names=('uplink','publish','online','migration_each','online_plus_all_migrations','locally_fit_replica_online',
           'prepare_ns','fit_ns','install_ns','ok','false_tools','changed','trainer_sum','serving_sum','n')
    res=dict(zip(names,map(int,total)))
    res.update(peak_active_bytes=int(max(cache)),avg_active_bytes=float(np.mean(cache)),
               online_plus_one_midstream_migration=int(res['online']+sum(cut)),events=len(cache))
    return res
def summary(rows,rank,preds):
    counts=np.bincount(owner)
    draws=np.random.default_rng(4302).integers(len(counts),size=(10000,len(counts)))
    def diff(a,b):
        delta=(a==y).astype('i2')-(b==y).astype('i2')
        totals=np.bincount(owner,weights=delta.mean(0))
        ci=np.quantile(totals[draws].sum(1)/counts[draws].sum(1),[.025,.975])
        return [float(delta.mean()),*ci.tolist()]
    rank_ok=rank[:,0]==rank[:,1]
    report={'branches':len(rank),'full_rank':int(rank_ok.sum()),'keys':int(rank[:,0].sum()),
            'keys_in_full_rank':int(rank[rank_ok,0].sum()),'lower_rank_sum':int(rank[:,1].sum()),'arms':{}}
    for mode in METHODS:
        res={}
        for b,bits in enumerate(BITS):
            s=stats(rows,mode,b,range(11))
            s['accuracy']=s['ok']/s['n']
            p=preds[mode][:11,b]
            s['tool_hits']=int(((p==y)&(y>0)).sum())
            s['minus_bp']=diff(p,preds['bp'][:11,b])
            s['minus_moments']=diff(p,preds['moments'][:11,b])
            for k,j in [('start',0),('peak',5),('founder_removed',11)]:
                t=stats(rows,mode,b,[j])
                s[k]=[t[v] for v in ('ok','n','uplink','publish','migration_each','peak_active_bytes')]
            res[str(bits)]=s
        report['arms'][mode]=res
    return report
if __name__=='__main__':
    report=summary(*read())
    (HERE/'totals.json').write_text(json.dumps(report,indent=1)+'\n')
    print({k:v for k,v in report.items() if k!='arms'})
    for bits in ('64','16','8'):
        print(bits,'arm accuracy counts disagreement upload publish primary one_migration all_migrations peak_state fit_ns times')
        for mode,r in report['arms'].items():
            s=r[bits]
            print(mode,round(s['accuracy']*100,4),s['ok'],s['changed'],*[s[k] for k in ['uplink','publish','online',
                'online_plus_one_midstream_migration','online_plus_all_migrations','peak_active_bytes']],
                [round(s[k]/1e9,3) for k in ['prepare_ns','fit_ns','install_ns']])
