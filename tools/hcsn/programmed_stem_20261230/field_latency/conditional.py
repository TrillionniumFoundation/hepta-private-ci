"""Nested conditioning and a direct pairwise audit, independent of any fitted readout."""
from panel import *
def paired(records,labels,coarse,fine):
    buckets=defaultdict(list)
    for i,(a,r) in enumerate(records):buckets[r[coarse]].append(i)
    same=split=0
    representatives=[]
    for ids in buckets.values():
        pos=[j for j in ids if labels[j]]
        neg=[j for j in ids if not labels[j]]
        for i in pos:
            for j in neg:
                if records[i][1][fine]==records[j][1][fine]:same+=1
                else:
                    split+=1
                    if not representatives:representatives.append((i,j))
    assert bounds(records,labels,[coarse])['opposed_pairs']==same+split
    assert bounds(records,labels,[coarse,fine])['opposed_pairs']==same
    return dict(conflicts_before=same+split,separated=split,remaining=same),representatives
def example(root,tag,pair,kind):
    u,v=pair
    w={i:(baseline,items) for i,(baseline,items) in enumerate(public(root,tag)) if i in (u,v)}
    assert w[u][0]==w[v][0]
    h,g=w[u][1],w[v][1]
    key='relative' if kind=='allocation' else 'tokens'
    if kind=='allocation':
        assert h[0]==g[0] and sum(h[1])==sum(g[1]) and h[1]!=g[1]
    else:
        assert merged(h[0],clock(key,h[1]))==merged(g[0],clock(key,g[1]))
    def impulse(x):return visible(run(x[0],[float(y)*T for y in clock(key,x[1])]))
    dv=abs(impulse(h)-impulse(g)).max(axis=1)
    if kind=='allocation':assert max(dv[:3])>1/2**20
    else:assert max(dv[:3])<1e-12 and dv[3]>1/2**20
    return dict(masks=[h[0],g[0]],gaps=[h[1],g[1]],max_channel_distance=dv.tolist())
def check(root,tag):
    records,obs=encode(root,tag)
    assert pack(obs)==pack(json.loads((D/'OBSERVATIONS.json').read_bytes())['sources'][tag])
    labels=receipts(root,tag,records)
    result={}
    for coarse,fine in [('bag','order'),('order','order_span'),('order_span','relative_joint'),
        ('order_span','relative_theta'),('order_span','relative_state'),('order_span','order_gap'),
        ('tokens_wave','tokens_right'),('tokens_wave','tokens_joint')]:
        pairs,w=paired(records,labels,coarse,fine)
        old=bounds(records,labels,[coarse])
        full=bounds(records,labels,[coarse,fine])
        detail=dict(pairs=pairs,old_floor=old['floor'],new_floor=full['floor'],old_classes=old['classes'],new_classes=full['classes'])
        if w and fine in ('relative_joint','tokens_right'):
            detail['witness']=example(root,tag,w[0],'allocation' if fine=='relative_joint' else 'false_resolution')
        result[coarse+'_'+fine]=detail
    return result
if __name__=='__main__':
    if not __debug__:raise RuntimeError('checks required')
    root=Path(sys.argv[1]).resolve()
    print(pack({t:check(root,t) for t in ['dev','new']}).decode())
