"""Exact quotient by common label renaming. Unweighted directed-edge consensus on 24^5 states."""
from pathlib import Path
from itertools import permutations,product,combinations
import json,math,hashlib
import numpy as np

root=Path(__file__).resolve().parent
read=lambda f:json.loads((root/f).read_bytes())
sha=lambda p:hashlib.sha256((root/p).read_bytes()).hexdigest()
orders=list(permutations(range(4)))
which={p:i for i,p in enumerate(orders)}
alphabet=list(product(range(4),repeat=4))
groups=range(6)
def multimaps(align):
    # All candidates are derivatives of relative permutations, never class labels.
    maps={(e['donor'],e['target']):e['assignment'] for e in align['ordered_transfers']}
    scores=np.zeros((6,6,24,24),dtype=np.int8)
    for (s,g),relative in maps.items():
        if relative is None: continue
        for u,p in enumerate(orders):
            v=which[tuple(p[t] for t in relative)]
            scores[s,g,u,v]=1
    return maps,scores
def optimize(scores):
    # Enumerate the last four vertices jointly and the second vertex one state at a time.
    z=np.arange(24**4,dtype=np.int32)
    tail=[((z//24**k)%24).astype(np.int8) for k in (3,2,1,0)]
    c=np.broadcast_to(np.int8(0),len(z))
    q=scores+scores.transpose(1,0,3,2)
    static=sum(q[i+2,j+2,a,b] for (i,a),(j,b) in combinations(enumerate(tail),2))
    static+=sum(q[0,i+2,0,a] for i,a in enumerate(tail))
    counts=np.zeros(31,dtype=np.int64)
    top=-1
    witness=None
    for k in range(24):
        candidate=static+q[0,1,0,k]+sum(q[1,i+2,k,a] for i,a in enumerate(tail))
        counts+=np.bincount(candidate,minlength=31)
        if candidate.max()>top:
            j=int(candidate.argmax())
            top=int(candidate[j])
            witness=(0,k)+tuple(int(a[j]) for a in tail)
    assert sum(counts)==24**5
    assert sum(scores[s,g,witness[s],witness[g]] for s,g in permutations(groups,2))==top
    runner=top if counts[top]>1 else next((i for i in range(top-1,-1,-1) if counts[i]),None)
    return dict(agreements=top,n_optimal=int(counts[top]),runner_up=runner,states=int(counts.sum()),histogram=counts.tolist(),
                canonical_candidate=witness if counts[top]==1 else None)
def evaluate(order,clean):
    if order is None:return {'rejected_before_naming':True}
    code=np.array([[alphabet.index(tuple(p[k] for k in orders[z])) for z in order] for p in orders])
    dist=[int(sum(a!=b)) for a,b in combinations(code,2)]
    assert min(dist)==6
    clean_distance=(code!=clean).sum(1)
    target=np.flatnonzero(clean_distance==0)
    # A 4/6 vote is equivalent to Hamming distance <= 2 to exactly one word.
    # Sum neighborhood intersections exactly as integer coefficients by group:
    # x counts errors from clean, y counts distance from codeword;
    # equal symbols contribute 1+255xy, different ones x+y+254xy.
    def near(d):
        terms={(0,0):1}
        for j in groups:
            options=[(1,0,1),(0,1,1),(1,1,254)] if j<d else [(0,0,1),(1,1,255)]
            nxt={}
            for (e,h),w in terms.items():
                for a,b,k in options:
                    if max(e+a,h+b)>2:continue
                    z=(e+a,h+b)
                    nxt[z]=nxt.get(z,0)+w*k
            terms=nxt
        return [sum(terms.get((e,h),0) for h in range(3)) for e in range(3)]
    inter=[near(d) for d in clean_distance]
    stats=[]
    for e in range(3):
        total=math.comb(6,e)*255**e
        accepted=sum(x[e] for x in inter)
        restored=0 if not len(target) else inter[int(target[0])][e]
        assert 0<=restored<=accepted<=total
        stats.append(dict(changed_groups=e,total=total,restored=restored,wrong_accept=accepted-restored,rejected=total-accepted))
    # Independent exhaustive verification by updating each codeword's Hamming distance.
    hist=np.zeros((3,3),dtype=np.int64)
    for e in range(3):
        for S in combinations(groups,e):
            base=clean_distance-(code[:,S]!=clean[list(S)]).sum(1)
            alter=np.asarray(list(product(*(np.flatnonzero(np.arange(256)!=clean[s]) for s in S))),dtype=np.int16)
            d=np.tile(base.astype(np.int8),(len(alter),1))
            for i,s in enumerate(S):d+=alter[:,i,None]!=code[:,s]
            yes=d<=2
            assert np.all(yes.sum(1)<=1)
            hist[e,0]+=int(yes[:,target].sum())
            hist[e,1]+=int(yes.sum()-yes[:,target].sum())
            hist[e,2]+=int((yes.sum(1)==0).sum())
        assert hist[e].tolist()==[stats[e][k] for k in ('restored','wrong_accept','rejected')]
    return dict(rejected_before_naming=False,clean_distance_to_code=int(min(clean_distance)),clean_distance_list=clean_distance.tolist(),
                code_size=24,min_distance=min(dist),trajectory=stats,independent_enumeration_matches=True)
def main():
    align=read('ALIGNMENT.json')
    maps,scores=multimaps(align)
    res=optimize(scores)
    star=[0]+[which[tuple(maps[0,i])] if maps[0,i] is not None else None for i in range(1,6)]
    if None in star:star=None
    # Only now read the action names to assess these candidates.
    rows={r['key']:r for r in read('PANEL.json') if r['split']=='train'}
    order=align['original_anchor_keys']
    y=[['sum','count','maximum','minimum'].index(rows[k]['action']) for k in order]
    clean=np.array([alphabet.index(tuple(y[k:k+4])) for k in range(0,24,4)])
    out=dict(source_sha256=sha('sync.py'),alignment_sha256=sha('ALIGNMENT.json'),protocol_sha256=sha('SYNC_PROTOCOL.json'),
             quotient=res,synchronized=evaluate(res['canonical_candidate'],clean),star=evaluate(star,clean))
    print(out)
    with (root/'SYNC.json').open('x') as f:json.dump(out,f,indent=2)
if __name__=='__main__':main()
