"""Recoverability of frozen integer taps from two-sided winner comparisons."""
from itertools import combinations_with_replacement
from math import gcd
from fractions import Fraction
from pathlib import Path
import json,sys
from scoring import B,Q,R


def add(basis,first,second):
    row={}
    for indexes,sign in ((first,1),(second,-1)):
        for i in indexes:row[i]=row.get(i,0)+sign
    row={i:x for i,x in row.items() if x}
    while row:
        k=min(row)
        if k not in basis:
            basis[k]=row
            return True
        a,b=basis[k][k],row[k]
        row={j:a*row.get(j,0)-b*basis[k].get(j,0) for j in row.keys()|basis[k].keys()}
        g=gcd(*row.values())
        row={j:v//g for j,v in row.items() if v}
    return False


def identify(ticks):
    basis={}
    selected=[]
    ranks=[]
    for count in (2,3):
        representative={}
        scanned=0
        for p in combinations_with_replacement(range(129),count):
            if p.count(p[0])>2:continue
            scanned+=1
            s=sum(ticks[i] for i in p)
            if s not in representative:
                representative[s]=p
                continue
            q=representative[s]
            if add(basis,p,q):selected.append((p,q))
            if len(basis)==127 and count>2:break
        assert all(sum(row.values())==0 and sum(ticks[i]*x for i,x in row.items())==0
                   for row in basis.values())
        if ticks==B[0].tolist() and count==2:
            assert all(0 not in row and 1 not in row for row in basis.values())
        ranks.append(dict(count=count,rank=len(basis),scanned=scanned,
            free=[i for i in range(129) if i not in basis]))
    assert len(basis)==127
    return ranks,selected


def paragraph(pair,number):
    # Every lag can occur on each side once. Fillers are stop words.
    n=max(pair)+1
    a=['the']*n
    b=['the']*n
    for i in pair:
        side=b if a[n-1-i]=='amber' else a
        k=i if side is b else n-1-i
        assert side[k]=='the'
        side[k]='amber'
    return ' '.join(a+[number]+b)+'.'


def replay(p,q,arm,strict):
    answers=[]
    for u,v in ((p,q),(q,p)):
        # For triples, isolate ten tokens in disjoint sentences so 1/sqrt(df)
        # is exactly 1/4. For pairs the same weight is already exactly 1/2.
        extra=10 if len(p)==3 else 0
        doc=paragraph(u,'17')+' '+paragraph(v,'29')+' amber.'*extra
        reader=R.Passage(doc)
        assert reader.df['amber']==(16 if extra else 4)
        ans=reader.predict('How many amber?')[1][R.ARMS.index(arm)]
        answers.append(doc[slice(*ans)])
    assert answers==(['17','29'] if strict else ['17','17']),(p,q,arm,answers)


def recover(ties,strict,outside):
    """Conditional on the replayed outcomes. Uses no basis ticks or floating scores."""
    assert strict==[((0,12),(3,5)),((1,14),(0,39)),((2,13),(1,35))]
    assert outside==((10,129),(11,24))
    basis={}
    for u,v in ties:
        if not add(basis,u,v):raise ValueError("dependent comparison")
    assert set(basis)==set(range(2,123))|set(range(124,128))
    assert all(0 not in row and 1 not in row for row in basis.values())
    # A unit change at 123 versus 128 spans the non-constant direction.
    z={123:1,128:0}
    for k,row in sorted(basis.items(),reverse=True):
        value=Fraction(-sum(v*z[i] for i,v in row.items() if i!=k),row[k])
        assert value.denominator==1
        z[k]=int(value)
    assert z[2]>4096//2
    # 123 outranks 128 by construction only if this orientation is certified.
    # The three strict inequalities imply m*(z[2]+z[13]-z[35]
    # -z[0_lower]-z[39]+z[14])>=3, so m must be positive.
    lower=z[3]+z[5]-z[12]
    upper=z[2]+z[13]-z[35]
    assert upper-lower-z[39]+z[14]==3
    # m=1. The out-of-window tie then fixes the intercept.
    b=z[10]-z[11]-z[24]
    z[0],z[1]=lower+1,upper-1
    assert z[1]+z[14]==z[0]+z[39]+1
    result=[z[i]+b for i in range(129)]
    assert min(result)>=0 and max(result)<=4096
    return result


def run():
    assert Q==4096
    f=B[0].tolist()+[0]
    allranks={}
    for arm,row in zip(('flow','fast','theta'),B.tolist()):
        ranks,selected=identify(row)
        for p,q in selected:replay(p,q,arm,False)
        allranks[arm]=ranks
        if arm=='flow':primary=selected
    assert allranks['flow'][0]==dict(count=2,rank=125,scanned=8385,free=[0,1,123,128])
    assert (f[123],f[128])==(8,7) and f[2]-f[128]>Q//2
    # Two source contrasts sufficient beyond a basis of 125 ties.
    ties=primary[:125]
    inequalities=[((0,12),(3,5)),((1,14),(0,39)),((2,13),(1,35))]
    outside=((10,129),(11,24))
    value=lambda p:sum(f[i] for i in p)
    for p,q in inequalities:
        replay(p,q,'flow',True)
        assert value(p)==value(q)+1
    replay(*outside,'flow',False)
    assert value(outside[0])==value(outside[1])
    # Count ambiguity after all two-source comparisons restricted to the window.
    allowed=[-min(f[:-1]),Q-max(f[:-1])]
    reconstructed=recover(ties,inequalities,outside)
    assert reconstructed==f[:-1]
    return dict(ranks=allranks,binary_weight_tie_comparisons_replayed=3*127,
        actual_reader_calls=2*(3*127+len(inequalities)+1),
        flow_certificate=dict(ticks_recovered=len(reconstructed),independent_ties=ties,strict=inequalities,
         out_of_window_tie=outside,extra_continuous_triples=primary[125:],
         admissible_integer_offsets=allowed,total_offsets=allowed[1]-allowed[0]+1,
         comparisons_for_unique_taps=len(ties)+len(inequalities)+1))


if __name__=='__main__':
    assert __debug__
    result=run()
    with Path(sys.argv[1]).open('x') as out:
        out.write(json.dumps(result,indent=1,sort_keys=True)+'\n')
