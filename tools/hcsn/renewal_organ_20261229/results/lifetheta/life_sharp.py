"""Sharp controller-aware projection bounds and original-parser extremal witnesses."""
from pathlib import Path
import itertools,sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from life_capture import E,L,setup,digest,capture,dot
from life_law import POLICY,permits,feasible
from life_edit import signals,Edited

def domain_ok(head,tag,x,online):
    if not permits(head,tag,x):return False
    if online:
        if head=='E'and x&(4|32|256|1024):return False
        if head=='L'and x&(2|4|1024):return False
        if head=='L'and tag=='M'and x&512:return False
    # A matching typed raw candidate, confirmed at the next mention, forces
    # the original base gate positive when the latest entity has not ended.
    if head=='L'and tag=='M'and (x&6)==6:return False
    return True

def projection(online):
    spec={}
    for h,w in (('E',E),('L',L)):
        z={}
        for tag,sgn in POLICY[h].items():
            xs=[x for x in range(2048,4096) if domain_ok(h,tag,x,online)]
            m=min(dot(w,x)*sgn for x in xs)
            z[tag]=dict(count=len(xs),minimum=m,required=1-m,sign=sgn)
        spec[h]=z
    return spec

def optimum(spec):
    # Enumerate all integer coefficients including odd ones. This relaxation
    # cannot increase the best cost and has an even optimal representative.
    solutions=[]
    bound=108
    coeff=range(-bound,bound+1)
    for d,r,m in itertools.permutations((1,2,3)):
        code=dict(D=d,R=r,M=m)
        pair={}
        for h in ('E','L'):
            rows=spec[h]
            def ok(a,b):
                v=(0,a,b,a+b)
                return all(v[code[k]]*p['sign']>=p['required']for k,p in rows.items())
            choices=[(a,b)for a,b in itertools.product(coeff,repeat=2)if ok(a,b)]
            if not choices:break
            best=min(choices,key=lambda z:sum(map(abs,z)))
            assert all(abs(a)>=abs(best[0])and abs(b)>=abs(best[1])for a,b in choices)
            pair[h]=best
        if len(pair)==2:
            mass=sum(abs(q)for row in pair.values() for q in row)
            shared=sum(max(abs(a),abs(b))for a,b in zip(pair['E'],pair['L']))
            assert mass<=bound
            solutions.append(dict(code=code,absolute=mass,shared=shared,**pair))
        else:
            assert d==3
    assert len(solutions)==4
    key=lambda v:(v['absolute'],v['code']['D'])
    chosen=min(solutions,key=key)
    assert chosen['shared']==min(row['shared']for row in solutions)
    one=dict(code={'D':1,'R':2,'M':4})
    for h in ('E','L'):
        one[h]=tuple(spec[h][k]['required']*spec[h][k]['sign']
                     if k in spec[h]and spec[h][k]['required']>0 else 0 for k in 'DRM')
    one['absolute']=sum(abs(x)for k in ('E','L')for x in one[k])
    one['shared']=sum(max(abs(a),abs(b))for a,b in zip(one['E'],one['L']))
    return dict(chosen=chosen,one_hot=one,feasible_codes=solutions,bound=bound)
def cases():
    start='Copper is in the pad.'
    move='It moves from the pad while marble stays.'
    bell='The bell rings.'
    return [([start,'Copper disappears.','Copper moves from the box into the shelf.'],2,'D'),
            ([bell,start,bell],3,'R'),([bell,start,'It moves.'],3,'M'),
            ([start,move,start],2,'M')]
def solve(ctx,online):
    table=projection(online)
    answer=optimum(table)
    if online:
        assert answer['chosen']['E']==(-10,8)and answer['chosen']['L']==(-12,6)
    else:
        assert answer['chosen']['E']==(-28,28)and answer['chosen']['L']==(-26,6)
    edits=[Edited(ctx,answer[k])for k in ('chosen','one_hot')]
    witnesses={}
    checks=0
    for lines,t,tag in cases():
        row=dict(sentence_texts=lines,participants=['copper','marble'])
        g=capture(ctx,row,not online)
        tags=signals(ctx,row,g)
        assert tags[0][t]==tag
        e,l,v,old,item=g[0][t]
        for h,w,x in (('E',E,e),('L',L,l)):
            if x is None or tag not in table[h]:continue
            rec=table[h][tag]
            assert domain_ok(h,tag,x,online)
            if dot(w,x)*rec['sign']==rec['minimum']:witnesses[h+'_'+tag]=x
        for alt in edits:alt.update(e,l,v,tag)
    assert len(witnesses)==5
    for j,(h,w) in enumerate((('E',E),('L',L))):
        for tag,s in POLICY[h].items():
            for x in range(2048,4096):
                if domain_ok(h,tag,x,online):
                    old=int(ctx[-1][j][x])
                    for model in edits:
                        new=old+int(model.side[j][2048+model.codes[tag]])
                        assert s*new>=1 and new%2
                    checks+=1
    return dict(proof=answer,spec=table,witnesses=witnesses,
                projection_rows=checks,heads=[m.notes for m in edits])
def run(root):
    ctx=setup(root)
    return dict(source=digest(Path(__file__).read_bytes()),forward=solve(ctx,True),both=solve(ctx,False))
if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1]).resolve()),sort_keys=True,separators=(',',':')))
