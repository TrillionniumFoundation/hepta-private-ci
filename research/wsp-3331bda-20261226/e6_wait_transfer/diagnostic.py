"""Post-lock falsification only. No selection, optimizer or new test panel."""
from panel import *
from measure import laws,lower_tail,TOL,backward
from functools import lru_cache
import struct

SIGN=1<<63
MASK=(1<<64)-1


def word(v):
    k=struct.unpack('>Q',struct.pack('>d',v))[0]
    return k^MASK if k&SIGN else k^SIGN


def real(k):return struct.unpack('>d',struct.pack('>Q',k^SIGN if k&SIGN else k^MASK))[0]


def ranges(key,src):
    best=json.loads((PRIOR/('choices_'+key+'.json')).read_bytes())['best']
    base=best['commits'];target=best['anchored_components']
    b=float(head(src)[0,48])
    def edges(row):
        q=[F(b)+F(row[name])for name in ('lo_exact','hi_exact')]
        assert all(F(float(a))==a for a in q)
        return tuple(word(float(a))for a in q)
    origin=edges(base)
    assert base['feasible']==1 and origin[0]<=word(b)<=origin[1]
    edge=edges(target)
    assert base['index']!=target['index']
    assert abs(base['index']-target['index'])+1==target['feasible']
    if key=='E6':
        assert target['feasible']==3
        # Previous independent paired experiment certifies the one retained
        # intermediate segment between the unchanged and best segments.
        witness=json.loads((OLD/'paired.json').read_bytes())['E6']['raise_raw']
        assert all(witness[x]==0 for x in ('risk_worse','calls_worse','mean_worse'))
        assert base['flags']['plan']==0
        assert origin[1]<word(b+witness['step'])<edge[0]
    else:assert target['feasible']==2
    return min(origin[0],edge[0]),max(origin[1],edge[1]),word(b),edge


def actor_factory(t,src):
    base={k:src[k]for k in t.MODEL}
    clean=gzip.compress(t.codec.canonical(base),mtime=0)
    @lru_cache(6)
    def actor(k):
        tmp=bytearray(clean)
        try:
            candidate=copy.deepcopy(base)
            candidate['network']['b2'][0]=real(k)
            tmp[:]=gzip.compress(t.codec.canonical(candidate),mtime=0)
            restored=t.codec.decode(bytes(tmp))
            assert restored==candidate
            return t.CTX.deploy['NumpyPolicy'](restored)
        finally:
            tmp[:]=clean
            assert bytes(tmp)==gzip.compress(t.codec.canonical(base),mtime=0)
    return actor


def divide(tree,a,b):
    # A fixed complete action tree imposes an intersection of one-sided
    # inequalities in a single WAIT bias. Its matching positions form a run.
    entries=[]
    while a<=b:
        target=tree(a)
        if tree(b)==target:
            entries.append((a,b,target))
            break
        l=a;r=b
        while r-l>1:
            j=(r+l)//2
            if tree(j)==target:l=j
            else:r=j
        assert tree(l)==target and tree(r)!=target
        entries.append((a,l,target))
        a=r
    return entries


def losses(t,sc,public,base,other,source_laws):
    bad={}
    for label,law in source_laws:
        rows=sc.worldscores(public,law,{0:t.singleton(base),1:t.singleton(other)})
        observed=backward(t,public,law,(base,other))
        values=[]
        for j in range(2):
            z,r=rows[j]
            direct=np.array([z[0],-lower_tail(r),-z[3]])
            projected=Counter()
            for (x,c),mass in observed[j].items():projected[x]+=mass
            back=np.array([-sum(x*y for x,y in projected.items()),-lower_tail(projected),
                           -sum(c*y for (x,c),y in observed[j].items())])
            assert max(abs(back-direct))<TOL
            values.append(direct)
        damage=max(values[0]-values[1])
        if damage>TOL:bad[label]=float(damage)
    return bad


def summarize(t,sc,key,src,worlds,source_laws):
    a,b,origin,opt=ranges(key,src)
    actor=actor_factory(t,src)
    cuts={a,b+1}
    changes=[]
    data={}
    for group,collection in worlds.items():
        varied=inside=pieces=harm=0
        for p in collection:
            @lru_cache(None)
            def tree(v):
                seq=t.present(p,actor(v))
                t.check(p,seq)
                return seq
            pristine=tree(origin)
            if tree(a)==tree(b):
                assert tree(a)==pristine
                continue
            varied+=1
            paths=divide(tree,a,b)
            assert paths[0][0]==a and paths[-1][1]==b
            assert all(b0+1==a1 for (_,b0,_),(a1,_,_)in zip(paths,paths[1:]))
            inside+=int(any(r>=opt[0]and l<=opt[1]and v!=pristine for l,r,v in paths))
            for l,r,v in paths:
                cuts.update((l,r+1))
                if v!=pristine:
                    h=losses(t,sc,p,pristine,v,source_laws)
                    changes.append((l,r,group,h))
                    harm+=int(bool(h))
            pieces+=len(paths)
        data[group]=dict(varied=varied,changed_within_best=inside,local_pieces=pieces,
                          local_harmful=harm)
    points=sorted(cuts)
    all_rows=Counter()
    smallest=None
    for l,r in zip(points,points[1:]):
        active=[(g,h)for a0,a1,g,h in changes if a0<=l<=a1]
        labels=set(g for g,h in active)
        bad=[max(h.values())for g,h in active if h]
        reason='harm'if bad else ('unchanged_domain'if len(labels)<2 else 'open')
        all_rows[reason]+=1
        if bad:
            top=max(bad)
            smallest=top if smallest is None else min(smallest,top)
        all_rows['both_laws_harmed']+=int(any(len(h)==2 for g,h in active))
    return dict(details=data,subintervals=len(points)-1,reasons=dict(all_rows),
                min_witness=smallest,excluded=not bool(all_rows['open']))


def run():
    t,sc=public()
    assert freeze(t)==read('lock.json')
    assert read('decision.json')['verified']==digest(pack(read('sealed.json')))
    f,w=open_train()
    old={signature(t,o['public'])for _,o,_ in w.entries.values()}
    samples=panels(t,old,False)
    lawset=laws()
    out={}
    for k,m in sources(f).items():
        out[k]=summarize(t,sc,k,m,samples,lawset)
        print(k,out[k],flush=True)
    record=dict(candidates=digest(pack(read('selected.json'))),diagnostic=out)
    write('coverage.json',record)


if __name__=='__main__':run()
