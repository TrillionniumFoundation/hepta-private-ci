"""Compile the two-state H3 readout into a minimal Moore machine, with exact certificates."""
from pathlib import Path
from bisect import bisect_left
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
HERE=Path(__file__).resolve().parent
SOURCE='fa99812438a7e05a3f3a29f2bc17560dedb26e8c48389f8f09805f1474700e95'
Q=1<<24

def check(ok):
    if not ok:raise ValueError('certificate failed')

def get():
    raw=(HERE.parent/'bayes'/'bayes_inputs.json').read_bytes()
    check(sha256(raw).hexdigest()==SOURCE)
    doc=json.loads(raw)
    w=[list(map(F,doc['event_weights'][i:i+4]))for i in range(0,16,4)]
    for a,b,c,d in w:check(min(a,b,c,d)>0 and a*d>b*c)
    return doc,w

def envelope(doc):
    # Solve 128 separate systems of linear inequalities, accounting for ties.
    al=list(map(F,doc['alpha_3']))
    actions=doc['action_3']
    check(len(al)==256 and len(actions)==128 and set(actions)=={0,1})
    lines=[(b,e-b)for b,e in zip(al[::2],al[1::2])]
    regions=[]
    for i,(b,m) in enumerate(lines):
        lo,hi=F(0),F(1)
        for u,v in lines:
            if m==v and b<u:lo,hi=F(1),F(0)
            if m>v:lo=max(lo,(u-b)/(m-v))
            if m<v:hi=min(hi,(u-b)/(m-v))
            if hi<lo:break
        if lo<=hi:regions.append((lo,hi,i))
    knots=sorted({x for lo,hi,i in regions for x in [lo,hi]})
    def choose(x):
        return actions[max(range(128),key=lambda i:lines[i][0]+x*lines[i][1])]
    check(knots[0]==0 and knots[-1]==1)
    mid=[(x+y)/2 for x,y in zip(knots,knots[1:])]
    t=max(x for x in knots if choose(x)==0)
    check(0<t<1 and all(choose(x)==int(x>t) for x in knots+mid))
    return t,[[i,actions[i],str(a),str(b)]for a,b,i in regions]

def forward(x,w):
    a,b,c,d=w
    return (b+(d-b)*x)/(a+b+(c+d-a-b)*x)

def extend(cuts,T,weights,feedback):
    out={T}
    for k,w in enumerate(weights):
        xl=T if feedback and k>=2 else F(0)
        xr=T if feedback and k<2 else F(1)
        lo,hi=forward(xl,w),forward(xr,w)
        check(lo not in cuts and hi not in cuts)
        a,b,c,d=w
        for y in cuts:
            if lo<y<hi:
                u=y*(a+b)-b
                v=d-y*(c+d)
                x=u/(u+v)
                check(xl<x<xr and forward(x,w)==y)
                out.add(x)
    check(out.issuperset(cuts))
    return sorted(out)

def grid(cuts):
    c=[int(t*Q)+1 for t in cuts]
    check(len(c)==len(set(c)) and 0<c[0]<=c[-1]<=Q)
    return c

def transitions(cuts,T,w):
    table=[]
    actions=[]
    right=cuts+[F(1)]
    left=[F(0)]+cuts
    for i,(l,r)in enumerate(zip(left,right)):
        action=int(r>T)
        check((r<=T and action==0)or(l>=T and action==1))
        actions.append(action)
        row=[]
        for o in range(2):
            k=2*action+o
            a,b=forward(l,w[k]),forward(r,w[k])
            j=bisect_left(cuts,b)
            # F maps (l,r] to (a,b]; only the very first l is included.
            check(left[j]<=a<b<=right[j] and (i>0 or j==0 or left[j]<a))
            row.append(j)
        table.append(row)
    return actions,table

def distinguish(actions,table,counts):
    n=len(actions)
    pairs=[(i,j)for i in range(n)for j in range(i+1,n)]
    words={(i,j):''for i,j in pairs if actions[i]!=actions[j]}
    for depth in range(1,len(counts)):
        new={}
        for i,j in pairs:
            if (i,j)in words:continue
            for o in range(2):
                pair=tuple(sorted((table[i][o],table[j][o])))
                if pair in words:
                    new[i,j]=str(o)+words[pair]
                    break
        words.update(new)
        if not new:break
    check(len(words)==len(pairs))
    for (i,j),s in words.items():
        for c in s:
            check(actions[i]==actions[j])
            i,j=table[i][int(c)],table[j][int(c)]
        check(actions[i]!=actions[j])
    # Cross-check against Moore refinement, with no geometric assumptions.
    parts=actions[:]
    for want in counts:
        check(len(set(parts))==want)
        parts=[(parts[i],parts[x],parts[y])for i,(x,y)in enumerate(table)]
        rank={k:j for j,k in enumerate(sorted(set(parts)))}
        parts=[rank[k]for k in parts]
    i,j=max(words,key=lambda p:len(words[p]))
    return dict(total=len(words),histogram=sorted(Counter(map(len,words.values())).items()),
                longest=dict(pair=[i,j],observations=words[i,j]))

def compile_table():
    doc,w=get()
    T,lines=envelope(doc)
    cuts=[T];counts=[2]
    for depth in range(1,27):
        old=cuts
        cuts=extend(cuts,T,w,True)
        grid(cuts)
        counts.append(1+len(cuts))
        if cuts==old:break
    check(cuts==old and depth==25 and len(cuts)==42)
    c=grid(cuts)
    actions,table=transitions(cuts,T,w)
    cert=distinguish(actions,table,counts)
    forced=[T];sizes=[2]
    for _ in range(8):
        forced=extend(forced,T,w,False)
        grid(forced)
        sizes.append(len(forced)+1)
    n=len(table)
    h=sha256('\n'.join(map(str,cuts)).encode()).hexdigest()
    return dict(input_sha256=SOURCE,threshold=str(T),active_lines=lines,prior_cuts=c,action=actions,
        transition=table,depth_counts=counts,forced_counts=sizes,min_bits=(n-1).bit_length(),
        max_denominator_bits=max(x.denominator.bit_length()for x in cuts),exact_cuts_sha256=h,
        distinguish=cert,continuation_classes=len(set(map(tuple,table))),
        smallest_grid_class=min(y-x for x,y in zip([0]+c,c+[Q+1])))

if __name__=='__main__':print(json.dumps(compile_table(),indent=1,sort_keys=True))
