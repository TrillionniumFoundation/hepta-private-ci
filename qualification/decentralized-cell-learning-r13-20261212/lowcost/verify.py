"""Inspect the 240 version records and recompute a held-out packet/withdrawal path."""
from summarize import *
from temporal import tx,rx
from frontier import frontier
def test():
    rows,rank,p=read()
    old=np.load(d.D/'purged.npz')
    ref=json.loads((d.D/'purged.json').read_bytes())['events']
    assert len(rows)==240 and rank.shape==(2784,2)
    assert np.all(rank[:,0]>=rank[:,1])
    assert np.array_equal(old['direct'],p['moments'][:11,0])
    assert np.array_equal(old['anchor'],p['bp'][:11,0])
    for a,b in [('moments','pair4'),('hist16','pair16')]:
        assert np.array_equal(p[a],p[b])
    for m in METHODS:
        assert p[m].shape==(12,3,15607) and p[m].max()<27
    z=json.loads((HERE/'temporal.json').read_bytes())
    fair=json.loads((HERE/'fairbp.json').read_bytes())
    sortedbp=np.load(HERE/'fairbp.npz')['p']
    assert sortedbp.shape==p['bp'].shape
    for fold,blocks,te in d.splits(True):
        for j in range(12):
            a=12*fold+j
            r=rows[a]
            assert r['step']==j and r['fold']==fold
            assert r['test']==len(te)
            for name in METHODS:
                entry=r['methods'][name]
                if j<11 and name in ('bp','moments'):
                    key='anchor' if name=='bp' else 'direct'
                    assert entry[0]==ref[11*fold+j]['digest'][key]
                for b in range(3):
                    pred=p[name][j,b,te]
                    assert entry[-1][b][1:4]==[(pred==y[te]).sum(),((pred>0)&(y[te]==0)).sum(),(pred!=p[name][j,0,te]).sum()]
            for b in range(3):
                q=fair['records'][a][2][b]
                assert q[1]<=q[0] and q[-1]==(sortedbp[j,b,te]==y[te]).sum()
            for i,name in enumerate(['pair4','pair16','bp']):
                for b in range(2):
                    assert z['records'][a][2*i+b]<=r['methods'][name][-1][b+1][0]
            for u,v in [('moments','pair4'),('hist16','pair16')]:
                assert r['methods'][u][0]==r['methods'][v][0]
            if j==10:
                for name in METHODS:assert r['methods'][name][0]==rows[12*fold]['methods'][name][0]
    assert summary(rows,rank,p)==json.loads((HERE/'totals.json').read_bytes())
    for name,idx in [('moments',0),('pair4',0),('pair16',2),('hist16',2),('bp',4)]:
        for b in (0,1):
            q=stats(rows,name,b+1,range(11))
            s=z['totals'][name][str(BITS[b+1])]
            fee=sum(w[idx+b] for i,w in enumerate(z['records']) if i%12<11)
            assert s['online']==q['uplink']+fee
            assert s['plus_all_migrations']==s['online']+q['migration_each']+q['publish']
    for b in range(3):
        a=fair['totals'][str(BITS[b])]
        t=[r for i,r in enumerate(fair['records']) if i%12<11]
        assert a['ok']==int((sortedbp[:11,b]==y).sum())
        assert a['online']==sum(u+m[b][0] for u,dt,m in t)
        assert a['temporal']==sum(u+m[b][1] for u,dt,m in t)
        assert a['full_with_all']==a['online']+sum(m[b][2] for _,_,m in t)
        if b:assert a['temporal_with_all']==a['temporal']+sum(m[b][2]+m[b][0] for _,_,m in t)
    assert frontier()==json.loads((HERE/'frontier.json').read_bytes())
    # Recompute one entire owner rollout without fourth-order tables.
    i,blocks,te=next(d.splits(True))
    reg=Registry('hist',i)
    prev={}
    for j,op in enumerate(OPS):
        r=blocks[abs(op)]
        for o in np.unique(owner[r]):
            u=r[owner[r]==o] if op>=0 else []
            msg=frame(UPLINK.index('hist'),i,j,int(o),len(u),encode('hist',u) if len(u) else b'')
            reg.update(msg,j)
        m=compressed(reg,16)
        assert digest(m,'hist16')==rows[j]['methods']['hist16'][0]
        for b,bits in enumerate(BITS):
            payload=pack_model(m,'hist16',bits)
            assert np.array_equal(receive(payload,'hist16',bits,te),p['hist16'][j,b,te])
            if bits<64 and j:
                q=tx(payload,prev[bits],'hist16',bits)
                assert rx(q,prev[bits],'hist16',bits)==payload
            prev[bits]=payload
    print('PASS 240 versions, 8 policies, 3 precisions, rank and traffic summaries, first-fold withdrawal replay')
if __name__=='__main__':test()
