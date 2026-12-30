"""Audit every generated projection, limited synthetic observations and rollback guards."""
from pathlib import Path
from itertools import combinations,product
from hashlib import sha256
from collections import Counter
from struct import pack
import sys,json,time
H=Path(__file__).resolve().parent
sys.path.insert(0,str(H))
from bank_core import check,pinned,sha,rows,BANK_PIN,EDITS,INITIAL,ZERO,IN,OUT,source,build
from bank_port import Port,Stream,pack as wire
def expected(b,w):
    z=[(v>>j)&1 for v in w[:2]for j in range(6)]
    out=[sum(x*y for x,y in zip(z,q))+(b['selector_bias']if k=='process.selector'else 0)
         for k,q in b['scores'].items()]
    a=[sum(((v>>i)&1)*d for i,d in enumerate((1,2,4,8,16,32,64,128,256,-512)))for v in w]
    return tuple(out+[sum(x*y for x,y in zip(q,a))for q in b['coords']])
def aliases(vals,names,e):
    z=list(vals)
    for i,(s,d)in enumerate(EDITS):
        if e>>i&1:z[names.index(s)]=vals[names.index(d)]
    return tuple(z)
def reference(b,w,v,st,n):
    # Independent five-beat implementation. Only the two locked matrices are shared.
    out=list(st)
    for t in range(5):
        M=b['pulse']if t==0 and v else b['cold']
        for i,(x,y)in enumerate(out):
            k,j=divmod(i,10);u,r,a,h,c=M[int(t==k and bool(w[k]&(1<<j)))]
            q=(x*u+y*r+255*a+127)//255+n[i][2*t]
            l=(y*h+255*c+127)//255+n[i][2*t+1]
            out[i]=max(0,min(255,q)),max(0,min(255,l))
    return tuple(out)
def stream(seed=191009):
    for k in range(4096):yield (k&63,k>>6,0,0),k&1,ZERO
    for t in range(4):
        for j in range(1024):
            w=[0]*4;w[t]=j
            yield tuple(w),(j>>1)&1,(((1 if j&1 else -1),)*10,)*40
    def gen():
        nonlocal seed
        seed=(1664525*seed+1013904223)&0xffffffff
        return seed
    for j in range(8192):
        w=tuple(gen()>>22 for _ in range(4));v=gen()>>31
        # The original JS drives time before lane before axis. Store in lane-major order.
        d=[[]for _ in range(40)]
        for t in range(5):
            for row in d:row.extend((gen()%3-1,gen()%3-1))
        yield w,v,tuple(map(tuple,d))
def invert(vals):
    a,b,c,d=(vals[i+26]for i in (0,2,4,6))
    check((a|c|d)&1==0,'integer coordinates')
    return tuple(x%1024 for x in (a//2,b-a//2,d//2,(c-d)//2))
def anchor_witness(b):
    # Every 3-coordinate subset has a nonzero short kernel preserving all 26 event scores.
    pending=set(combinations(range(9),3));seen={};base=expected(b,(0,0,0,0))
    for r in range(1,8):
        for v in product(range(-r,r+1),repeat=4):
            if max(map(abs,v))!=r:continue
            q=tuple((64*x)%1024 for x in v)
            p=expected(b,q);check(base[:26]==p[:26]and invert(p)==q,'low bits')
            for tri in tuple(pending):
                if all(p[26+i]==base[26+i]for i in tri):
                    pending.remove(tri);seen[tri]=v
            if not pending:return dict(triples=len(seen),max_integer_amplitude=r,
                    example=dict(held=[0,2,6],kernel=seen[(0,2,6)]))
    raise ValueError('incomplete separating proof')
def check_tree(bank):
    names,vs,edges=rows(bank)
    def info(l,r):
        nodes=set(range(l,r))|{-1}
        def distance(i,j):
            if i<0:return sum(x!=0 for x in vs[j])
            return sum(a!=b for a,b in zip(vs[i],vs[j]))
        # Kruskal and Prim use different orders.
        costs=sorted((distance(i,j),i,j)for i,j in combinations(sorted(nodes),2))
        leader={i:i for i in nodes};minimum=0
        for cost,i,j in costs:
            a=leader[i];c=leader[j]
            if a==c:continue
            minimum+=cost
            leader={v:(a if u==c else u)for v,u in leader.items()}
        count=sum(x!=0 for i,p,w in edges if l<=i<r for x in w)
        check(len(set(leader.values()))==1 and minimum==count,'mst')
        straight=sum(distance(-1,i)for i in range(l,r))
        return dict(tree=count,flat=straight)
    for i,p,d in edges:
        check([x+(0 if p<0 else vs[p][j])for j,x in enumerate(d)]==vs[i],'restore')
    # For all 32 simultaneous writes, verify the new edge differences and the exact inverse.
    changes=[]
    for e in range(32):
        ds=[[0]*len(w)for w in vs]
        for j,(x,y)in enumerate(EDITS):
            if e>>j&1:
                a=names.index(x);b=names.index(y)
                ds[a]=[v-u for u,v in zip(vs[a],vs[b])]
        restored={};cost=0
        for i,p,w in edges:
            edit=[ds[i][j]-(ds[p][j]if p>=0 else 0)for j in range(len(w))]
            new=[t+s for t,s in zip(w,edit)]
            cost+=sum(t!=0 for t in edit)
            restored[i]=[t+(restored[p][j]if p>=0 else 0)for j,t in enumerate(new)]
            check(restored[i]==[x+y for x,y in zip(vs[i],ds[i])],'rebase weights')
            check(tuple(t-s for t,s in zip(new,edit))==w,'rollback weights')
        changes.append(cost)
    return dict(events=info(0,26),coords=info(26,35),edge_rewrites=changes,
        parents={names[i]:names[p]if p>=0 else None for i,p,d in edges},order=names)
def continuous(port,b,names,prior):
    s=Stream(port);old=INITIAL;last=0;switches=0;hist=sha256()
    for f,(words,v,d)in enumerate(stream()):
        e=(f*13+7)%32
        old=reference(b,words,v,old,d)
        reads=s.step(words,v,d,e)
        check(old==s.state,'state trajectory')
        expected0=expected(b,words);expected1=aliases(expected0,names,e)
        check(invert(expected0)==words,'inverse')
        for tag,(q,a,c)in reads.items():
            check(q==words and a==expected0 and c==expected1,('mapping',tag,f))
        switches+=int(v!=last);last=v
        hist.update(pack('<4H80B70h',*words,*(x for row in old for x in row),*expected0,*expected1))
    final=[list(row)for row in old]
    check(f==16383 and switches==10178 and prior['full']['final_state']==final,'original traffic')
    return dict(frames=f+1,version_changes=switches,events_per_head=(f+1)*26,coordinates_per_head=(f+1)*9,
         three_heads_immutable_plus_edited=(f+1)*35*6,trajectory=hist.hexdigest(),
         matched_published_final_state=True,errors=0)
def sweep(good,bad,b,names):
    # All combinations of event mask and edits. One frame at a fixed common state.
    flips=Counter();wrong=Counter();fault=None;observed=0
    for m in range(4096):
        w=(m&63,m>>6,(m*13+511)%1024,(m*77+1)%1024)
        base=expected(b,w);raw=wire(w,m&1,INITIAL,ZERO,0)
        clean=good.run(raw)
        for e in range(32):
            x=raw[:-8]+pack('<q',e);y=good.run(x)
            check(y[:84]==clean[:84],'edits changed state')
            ideal=aliases(base,names,e)
            for j in range(84,306,74):
                check(y[j:j+4]==w and y[j+4:j+39]==base and y[j+39:j+74]==ideal,'sweep')
            observed+=1
        check(good.run(raw)==clean,'same-state rollback')
        # First edit only. Failure to cancel the parent delta contaminates previously frozen outputs.
        x=raw[:-8]+pack('<q',1)
        y=bad.run(x)
        check(y[:84]==clean[:84]and y[88:123]==base,'fault should preserve immutable copy')
        target=aliases(base,names,1)
        for j,(r,z)in enumerate(zip(target,y[123:158])):
            if r!=z:
                wrong[names[j]]+=1
                if (r>0)!=(z>0)and m>=2048:
                    flips[names[j]]+=1
                    if fault is None:fault=dict(mask=m,head=names[j],expected=r,observed=z)
    check(fault is not None,'no counterexample')
    return dict(mask_edit_pairs=observed,readouts_checked=observed*3*70,rollback_frames=4096,
        missing_child_correction=dict(changed_scores_all_masks=wrong,positive_gate_flips_on_bias_one=flips,example=fault))
def stress(port,b,names):
    data=[]
    for d in (2,3):
        s=Stream(port);counts=[Counter()for _ in range(3)]
        for f in range(256):
            w=((f*29)&1023,(f*317+11)&1023,(f*121+699)&1023,1023-f)
            n=tuple(((d if ((i+3*f)%5)<2 else -d),)*10 for i in range(40))
            obs=s.step(w,(f//3)&1,n,f%32)
            truth=expected(b,w)
            for j,(q,a,c)in enumerate(obs.values()):
                check(expected(b,q)==a and aliases(a,names,f%32)==c,'bad matrix under drift')
                check(invert(a)==q,'detector')
                counts[j]['frame']+=int(q!=w)
                counts[j]['event']+=sum(i!=t for i,t in zip(a[:26],truth[:26]))
                counts[j]['coordinate']+=sum(i!=t for i,t in zip(a[26:],truth[26:]))
        check(counts[-1]['frame']==0 and (d==3 or counts[1]['frame']==0),'radius')
        data.append(dict(radius=d,frames=256,heads_B_A_pair=counts))
    return data
def run(deps,bank,base,prior,target):
    target=Path(target);target.mkdir(exist_ok=False)
    history=json.loads(pinned(prior,'46689a2f22dec89a9e1224a6d0f3e7029cab4a8fa05487b52c69bca8e3fedbfe'))
    b=json.loads(pinned(bank,BANK_PIN))
    info=check_tree(bank);names=info['order']
    proof=anchor_witness(b)
    pins={};ports={}
    for tag in ('mapped','uncorrected'):
        raw=source(base,bank,tag=='mapped')
        (target/(tag+'.hepta')).write_text(raw)
        so=target/(tag+'.so')
        pins[tag]=build(deps,raw,so)
        ports[tag]=Port(so,pins[tag]['elf'])
    p=ports['mapped']
    replay=continuous(p,b,names,history)
    edit=sweep(p,ports['uncorrected'],b,names)
    failures=stress(p,b,names)
    return dict(pins=pins,tree=info,anchors=proof,replay=replay,edits=edit,stress=failures)
if __name__=='__main__':print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=1))
