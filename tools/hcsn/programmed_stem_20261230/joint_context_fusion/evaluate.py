"""No labels or source boundaries reach the byte-stream executables."""
from pathlib import Path
import sys,json,tempfile,math
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import corpus,audit,runner as r
from runner import ARMS,check,sha,run
COMPARE=['share10','copy','dictionary','gated_attention']
def source():
    raw=(D/'SOURCE.sha256').read_bytes()
    for row in raw.decode().splitlines():
        digest,name=row.split()
        assert name==Path(name).name
        check(D/name,digest)
    return sha(raw)
def as_bytes(b):return sha(memoryview(b).cast('B'))

def pairs(seq,rows,cost,brier,pick):
    y=np.frombuffer(seq,dtype='u1')
    def table(ix,group=None):
        def total(v):return int(v.sum())
        pred=pick[ix]
        hit=pred==y[ix,None]
        ok=hit[:,0,None]
        metrics={}
        ref={}
        comparisons={}
        new=hit[:,-1]
        if group is not None:
            start=np.cumsum([0]+[row['width'] for row in group[:-1]])
            exact=np.logical_and.reduceat(hit,start,axis=0)
            bytes_ok=np.add.reduceat(hit.astype('i4'),start,axis=0)
            n=(len(group)//2)*2
            pair_hits=bytes_ok[:n].reshape(n//2,2,-1).sum(axis=1)
            pair_ok=exact[:n].reshape(n//2,2,-1).sum(axis=1)
            ref['pairs']=n//2
        losses=cost[ix].sum(axis=0)
        bs=brier[ix].sum(axis=0)
        for j,name in enumerate(ARMS):
            yes=hit[:,j]
            changed=pred[:,j]!=pred[:,0]
            e=dict(hits=total(yes),gained=total(yes&~ok[:,0]),lost=total(~yes&ok[:,0]),
                   changed=total(changed),wrong_after_change=total(changed&~yes),
                   nll=float(losses[j]),brier=float(bs[j]))
            if group is not None:
                e.update(complete=total(exact[:,j]),broken=total(~exact[:,j]&exact[:,0]),
                         fixed=total(exact[:,j]&~exact[:,0]))
            metrics[name]=e
            c=dict(gained=total(new&~yes),lost=total(~new&yes))
            if group is not None:
                c.update(fixed=total(exact[:,-1]&~exact[:,j]),broken=total(exact[:,j]&~exact[:,-1]))
                bad=(pair_hits[:,-1]>pair_hits[:,j])&(pair_ok[:,-1]<pair_ok[:,j])
                c['opposite_pairs']=total(bad)
                if bad.any():
                    i=int(np.flatnonzero(bad)[0])
                    c['example']=dict(index=i,t=[z['target']for z in group[2*i:2*i+2]],
                          width=[z['width']for z in group[2*i:2*i+2]],
                          reference=bytes_ok[2*i:2*i+2,j].tolist(),fusion=bytes_ok[2*i:2*i+2,-1].tolist())
            comparisons[name]=c
        info=dict(n=len(pred),arms=metrics,against=comparisons,**ref)
        if group is not None:info['spans']=len(group)
        return info
    def words(items):
        index=np.concatenate([np.arange(it['target'],it['target']+it['width'])for it in items])
        assert (index[:-1]<index[1:]).all()
        return table(index,items)
    groups={'stream':table(slice(None)),'all':words(rows)}
    for kind in ('first','recent','distant'):
        groups[kind]=words([it for it in rows if it['mode']==kind])
    return groups

def segments(seq,parts,nll,brier,pick,prior):
    y=np.frombuffer(seq,dtype='u1')
    def summarize(ix):
        return [[int(h),float(c),float(b)]for h,c,b in zip(
            (pick[ix]==y[ix,None]).sum(axis=0),nll[ix].sum(axis=0),brier[ix].sum(axis=0),strict=True)]
    output=[]
    for part in parts:
        t=part['start']
        n=part['hi']-part['lo']
        assert sha(seq[t:t+n])==part['sha256']
        output.append(dict(source=part['source'],t=t,n=n,leader=int(prior[t].argmax()),
                   weight=float(prior[t].max()),full=summarize(slice(t,t+n)),start256=summarize(slice(t,t+256))))
    return output

def evaluate(root,temp,plan,seq,items):
    data,live=r.invoke(temp,seq,'live')
    ctrl,baseline=r.invoke(temp,seq,'control')
    assert np.array_equal(data,ctrl)
    del ctrl
    old,cost=r.old.evaluate(temp,seq,'control')
    assert np.array_equal(data[:,:55],old)
    old_hash=as_bytes(old)
    del old
    changed,_=r.invoke(temp,seq[:16384]+b'X'*139,'control')
    assert np.array_equal(data[:16384],changed[:16384])
    del changed
    ref=r.run.decode(run.invoke(temp,seq,'control'))
    assert np.array_equal(ref[:,17,:2],data[:,:2])
    assert np.array_equal(ref[:,17,2],data[:,2]==np.frombuffer(seq,dtype='u1'))
    before=len(r.resume.records)
    snapshots=r.resume.checked(root,temp,seq,ref,points=(32768,131072,len(seq)))
    checks=r.resume.records[before:]
    assert len(checks)==6
    del ref
    assert np.isfinite(data).all()
    nll,brier,pick=[np.column_stack((data[:,i:50:5],data[:,55+i:76:3]))for i in range(3)]
    assert pick.min()>=0 and pick.max()<256 and np.array_equal(pick,pick.astype('u1'))
    pick=pick.astype('u1')
    prior=data[:,80:96]
    audit1=audit.bound(np,nll,prior)
    audit2=audit.causal(seq,data,nll)
    g=pairs(seq,items,nll,brier,pick)
    slices=segments(seq,plan['segments'],nll,brier,pick,prior)
    return dict(length=len(seq),sequence=sha(seq),trace=as_bytes(data),old_trace=old_hash,control=True,
                old_equal=True,tail=16384,snapshots=snapshots,joins=checks,bound=audit1,
                causal=audit2,groups=g,segments=slices),dict(live=live,control=baseline,previous=cost)

def combine(groups):
    arms={a:{k:sum(g['arms'][a][k]for g in groups)for k in groups[0]['arms'][a]}for a in ARMS}
    against={a:{k:sum(g['against'][a][k]for g in groups)for k in groups[0]['against'][a]if k!='example'}for a in ARMS}
    return dict(arms=arms,against=against,**{k:sum(g[k]for g in groups)for k in ('n','spans','pairs') if k in groups[0]})
def judge(groups):
    stream=groups['stream']['arms']
    recent=groups['recent']['arms']
    a,b=stream['fusion'],stream['gated_attention']
    v=dict(spans=recent['fusion']['complete']>recent['dictionary']['complete'],
           stream=a['hits']>b['hits'] and a['nll']<b['nll'] and a['brier']<b['brier'],
           retention=a['lost']<=stream['copy']['lost'])
    return dict(triple=all(v.values()),**v)
def main(root,out):
    global np
    seal=source()
    reg=json.loads((D/'REGISTER.json').read_bytes())
    _,streams=corpus.prepare(root/D.name/'sources',reg)
    out.mkdir()
    runs={};cost={};checks={}
    with tempfile.TemporaryDirectory(dir=root/D.name)as tmp:
        stage=Path(tmp)
        np=r.build(root,stage)
        for tag,(seq,items)in streams.items():
            dest=out/(tag+'.json')
            clock=out/('cost_'+tag+'.json')
            report,t=evaluate(root,stage,reg['streams'][tag],seq,items)
            runs[tag]=report['groups']
            checks[tag]=judge(runs[tag])
            run.write(out,dest.name,report)
            run.write(out,clock.name,t)
    aggregate={k:combine([r[k]for r in runs.values()])for k in ('stream','all','first','recent','distant')}
    checks['total']=judge(aggregate)
    run.write(out,'aggregate.json',dict(arms=ARMS,source=seal,groups=aggregate,gates=checks))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable checks')
    main(*(Path(s).resolve()for s in sys.argv[1:]))
