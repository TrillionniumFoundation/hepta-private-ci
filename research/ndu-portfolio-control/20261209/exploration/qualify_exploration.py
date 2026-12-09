"""Rational, exhaustive qualification of action exploration over fixed three-step histories."""
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from pathlib import Path
import csv,hashlib,json,sys,time

V=(1,6,181,163806); S=(1,6,31,156)
D=2**48


def optimal_row(D,L):
    assert D>=6 and L>=1
    u=L*D/(1+5*L);tmax=(D-1)//5
    ts={max(1,min(tmax,j)) for j in (u.__floor__(),u.__ceil__(),1,tmax)}
    def score(t):return max(F(D,D-5*t),L*D/t)
    t=min(ts,key=lambda t:(score(t),t))
    return (D-5*t,)+(t,)*5,score(t)


def compositions(n,k):
    if k==1:
        if n>=1:yield (n,)
        return
    for i in range(1,n-k+2):
        for row in compositions(n-i,k-1):yield (i,)+row


def int_rows():
    rows={};v=F(1)
    for d in range(1,4):
        row,v=optimal_row(D,v);rows[d]=(tuple(F(x,D) for x in row),v,row)
    return rows


def reference(d,which,integers):
    if which=="dyadic":return integers[d][0]
    if which=="fair":return (F(1,6),)*6
    return (F(1,S[d]),)+(F(S[d-1],S[d]),)*5


def chance(i,a,k):
    if k==0:return F((i+3*a)%9,8)
    return F(1+(i*i+7*a)%10,11)


@lru_cache(maxsize=50000)
def branch(p,x,y,pa):
    return ((1-p)*x+p*y)/pa


def moments(d,i,k,which,integers):
    if not d:return [F(1)]
    row=reference(d,which,integers);out=[1/row[0]]
    for a in range(5):
        p=chance(i,a,k)
        L=moments(d-1,i*10+2*a+1,k,which,integers)
        R=moments(d-1,i*10+2*a+2,k,which,integers)
        out.extend(branch(p,x,y,row[a+1]) for x in L for y in R)
    assert len(out)==V[d]
    return out


def mean_length(q):
    # product of surviving probabilities; all reference proposals here are homogeneous in depth.
    ans=F(0);alive=F(1)
    for d in (3,2,1):
        alive*=1-q[d][0];ans+=alive
    return ans


def writej(p,x):
    with p.open("x") as w:json.dump(x,w,default=str,sort_keys=True,indent=2);w.write("\n")


def main(out):
    if not __debug__:raise RuntimeError("checked qualification only")
    assert not out.exists();out.mkdir();tic=time.monotonic()
    rows=int_rows();brute=0
    for den in range(6,17):
        m=F(1)
        for d in range(1,4):
            numerator,best=optimal_row(den,m)
            truth=None
            for z in compositions(den,6):
                val=max(F(den,z[0]),m*den/min(z[1:]))
                truth=val if truth is None else min(truth,val)
                brute+=1
            assert best==truth and sum(numerator)==den
            m=best
    assert F(156)<rows[3][1]<F(156)+F(1,10**9)
    cols=[];extrema={}
    for k in (0,1):
        for name in ("balanced_terminal","fair","dyadic"):
            vals=moments(3,1,k,name,rows);cols.append(vals)
            mn,mx=min(vals),max(vals);extrema[str(k)+":"+name]=[mn,mx]
            if name=="balanced_terminal":assert mn==mx==156
            if name=="fair":assert mx==216 and mn==6
            if name=="dyadic":assert mx<=rows[3][1] and mx>=156
    with (out/"complete_vertices.csv").open("x",newline="") as f:
        w=csv.writer(f);w.writerow(["vertex","kernel0_balanced","kernel0_fair","kernel0_dyadic","kernel1_balanced","kernel1_fair","kernel1_dyadic"])
        for i in range(V[3]):w.writerow([i]+[str(x[i]) for x in cols])
    # Independently reconstruct probability for every complete open-loop string.
    strings=0
    for e in range(4):
        for sequence in product(range(5),repeat=e):
            mass=F(1)
            for i,a in enumerate(sequence):mass*=reference(3-i,"balanced_terminal",rows)[a+1]
            if e<3:mass*=reference(3-e,"balanced_terminal",rows)[0]
            assert mass==F(1,156);strings+=1
    assert strings==156
    lengths={s:mean_length({d:reference(d,s,rows) for d in (1,2,3)}) for s in ("balanced_terminal","fair","dyadic")}
    assert lengths["balanced_terminal"]==F(215,78) and lengths["fair"]==F(455,216)
    assert 156*lengths["balanced_terminal"]==430 and 216*lengths["fair"]==455
    # Counterexample to changing the NDU prior together with the behavior:
    # with constant outcome/cost and tau>0, the unique optimum is exactly the prior.
    assert reference(3,"balanced_terminal",rows)!=reference(3,"fair",rows)
    # Alternative objective prior: terminal ratio and empirical correction differ.
    p=F(1,6);nu=F(1,156);w=1/nu;w0=p/nu
    assert w/w0==6 and w!=w/w0
    csvp=out/"complete_vertices.csv";blob=csvp.read_bytes()
    r=dict(schema="hepta.minimax-trajectory-exploration.v1.actual",status="PASS",source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
           structural_vertices=V[3],chance_laws=2,references=3,all_vertex_second_moments=V[3]*2*3,
           exhaustive_small_integer_rows_across_stages=brute,open_loop_strings=strings,levels=rows,
           continuous_minimax_second_moment=156,uniform_worst_second_moment=216,maxima_minima_as_min_max=extrema,
           mean_content_steps=lengths,unit_step_work_proxy=dict(fair=455,balanced_terminal=430),
           full_csv_bytes=len(blob),full_csv_sha256=hashlib.sha256(blob).hexdigest(),neural_calls=0,new_random_draws=0,
           seconds_before_result=time.monotonic()-tic)
    writej(out/"RESULT.json",r);print(json.dumps(r,default=str,sort_keys=True))


if __name__=="__main__":main(Path(sys.argv[1]))
