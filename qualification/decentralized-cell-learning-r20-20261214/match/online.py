"""Exact, removable one-coordinate expert updates. Only fitting partitions produce the packet stream."""
from threshold import *
import struct
from collections import Counter

def bias_free(m):
    W=head(m)
    W[3,:128]=W[:3,:128].mean(0).astype('f4')
    W[3,128]=0.
    return W

def codes(H,W):
    assert W[3,128]==0.
    blocks=[]
    choices=[]
    for i in range(0,len(H),384):
        X=H[i:i+384].reshape(-1,128)
        z=score(X,W)
        raw=z[:,3].copy()
        z[:,3]=-np.inf
        rival=z.astype('f4')
        other=rival.argmax(1)
        cuts,n=fast_cuts(raw,rival.max(1),other)
        blocks.append(cuts.reshape(-1,48))
        choices.append(other.reshape(-1,48).astype('u1'))
    return np.vstack(blocks),np.vstack(choices)

def span(view,labels):
    lo,hi,bad=intervals(*view,labels)
    return np.column_stack([lo,hi]).astype('<u4')

def guard(bounds):
    v=np.array([bounds[:,0].max(),bounds[:,1].min()],dtype='<u4')
    assert v[0]<v[1]
    return v

def raw(cuts,other,bias):
    return np.where(cuts<=order32(bias),3,other).astype('u1')

def packet(old,new):
    return np.vstack([guard(old),new]).astype('<u4').tobytes()

def unpack_packet(b):
    assert len(b)%8==0 and len(b)>8
    arr=np.frombuffer(b,dtype='<u4').reshape(-1,2)
    assert arr[0,0]<arr[0,1]
    return arr

def resolve(packets):
    arr=[unpack_packet(b) for b in packets]
    boundary=guard(np.vstack([v[:1] for v in arr]))
    pool=np.vstack([boundary]+[v[1:] for v in arr])
    bias,d=sweep(pool[:,0],pool[:,1],1,True)
    return bias,d['hits']-1

def packet_stream(old,new,assignment):
    a,b=assignment
    assert len(a)==32 and len(b)==32
    return [packet(old[i],new[j]) for i,j in zip(a,b)]

def fitting_plan(args,md,W):
    t=clock()
    data=Material(args.work,['trainold','trainnew'])
    costs={'load_train':elapsed(t)}
    t=clock()
    def boundaries(key):
        H,y=data.data(key,'embed')
        return span(codes(H,W),y)
    old,new=map(boundaries,('trainold','trainnew'))
    costs['derive_train']=elapsed(t)
    rng=np.random.default_rng(112233)
    split=tuple(np.array_split(rng.permutation(len(part)),32) for part in (old,new))
    t=clock()
    packets=packet_stream(old,new,split)
    costs['packets']=elapsed(t)
    rows=[]
    counts=[]
    traces=[]
    steps=[]
    for case in (0,1):
        incoming=np.arange(32) if not case else rng.permutation(32)
        outgoing=incoming[::-1] if not case else rng.permutation(32)
        group={}
        history=[]
        for action,order in [('add',incoming),('remove',outgoing)]:
            for who in order:
                stamp=clock()
                if action=='add':
                    assert int(who) not in group
                    group[int(who)]=packets[who]
                else:group.pop(int(who))
                if not group:
                    assert action=='remove'
                    history.append(None)
                    continue
                bias,hits=resolve(group.values())
                spent=elapsed(stamp)
                refs=[]
                for table,ids in zip((old,new),split):
                    refs.append(np.vstack([table[ids[k]] for k in group]))
                combined=np.vstack(refs)
                b,d=sweep(combined[:,0],combined[:,1],len(refs[0]),True)
                assert b==bias and d['hits']==hits+len(refs[0])
                history.append(bias)
                counts.append(len(group))
                rows.append(dict(case=case,action=action,shard=int(who),
                                 n=len(group),hits=hits,new_count=len(refs[1]),bias=bias))
                steps.append(spent)
        if not case:assert history[:-1]==history[-2::-1]
        assert history[-1] is None
        traces.append(history)
    assert traces[0][31]==traces[1][31]
    ref=read_json('scalar')['results']['embed']['mean']['interval']
    assert traces[0][31]==ref['candidates'][1]['bias']
    costs['step']=steps
    return dict(new=len(new),old=len(old),size=sum(map(len,packets)),sizes=list(map(len,packets)),
        packets_sha256=[sha(b) for b in packets],rows=rows),costs

def check_committed(args,md,W,plan,bill):
    # All 126 candidates are decided before viewing or scoring any other group.
    t=clock()
    data=Material(args.work,GROUPS)
    bill['load_all']=elapsed(t)
    t=clock()
    fixed={k:codes(data.data(k,'embed')[0],W) for k in GROUPS}
    lock=guard(np.vstack([span(fixed[k],data.arrays[k]['oldref']) for k in GROUPS if k.endswith('old')]))
    bill['derive_all']=elapsed(t)
    keys=[]
    costs=[]
    groups=[]
    for i,q in enumerate(plan['rows']):
        b=q['bias']
        t=clock()
        bits=int(order32(b))
        preserved=bool(int(lock[0])<=bits<int(lock[1]))
        lookup=elapsed(t)
        t=clock()
        updated=W.copy()
        updated[3,128]=b
        child=assign(md['embed'],updated)
        model=canonical(child)
        write=elapsed(t)
        t=clock()
        short={k:raw(*v,b) for k,v in fixed.items()}
        quick=elapsed(t)
        t=clock()
        direct={}
        for k in GROUPS:
            direct[k]=assess(*data.data(k,'embed'),head(child))[1]
        full=elapsed(t)
        assert all(np.array_equal(short[k],direct[k]) for k in GROUPS)
        changes=int(sum(np.count_nonzero(direct[k]!=data.arrays[k]['oldref'])
                      for k in GROUPS if k.endswith('old')))
        assert preserved==(changes==0)
        tnew=int((direct['testnew']==data.arrays['testnew']['target']).all(1).sum())
        saved=dict(model=model,pred=canonical(direct),old_changes=changes,new_test=tnew,ok=preserved)
        q.update(saved)
        groups.append(saved)
        costs.append(dict(lock=lookup,write=write,reconstruct=quick,readout=full))
        if i%16==0:print(i+1,'of',len(plan['rows']),flush=True,file=sys.stderr)
    assert groups[:63]==groups[:63][::-1] and groups[31]==groups[94]
    bill['checks']=costs
    plan['lock']=lock.tolist()
    plan['lock_bytes']=lock.nbytes
    plan['tested_positions']=20910*48*len(groups)
    plan['new_scores']=dict(sorted(Counter(str(g['new_test']) for g in groups).items()))
    plan['changes']=dict(sorted(Counter(str(g['old_changes']) for g in groups).items()))
    plan['unique_models']=len(set(g['model'] for g in groups))

def run_online(args):
    start=clock()
    md=models(args)
    W=bias_free(md['embed'])
    setup=elapsed(start)
    plan,bill=fitting_plan(args,md,W)
    bill['model']=setup
    check_committed(args,md,W,plan,bill)
    bill['total']=elapsed(start)
    bill['peak_rss_kib']=rss()
    return dict(results=plan,timing=bill)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    a=CLI().parse_args()
    emit('online',run_online(a),a.verify,['timing'])
