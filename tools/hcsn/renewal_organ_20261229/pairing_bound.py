"""Exact permutation bounds, with explicit witnesses. No fitting or relabeling.

All model decisions are frozen before the matching analysis. In each block
a permutation pairs each of 10 observed images with exactly one spoken item.
The objective is correct proposals / proposals, undefined with no proposals.
"""
import argparse
from collections import defaultdict
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import pairing_bound_fixture as fixture
import pairing_bound_exhaustive as exhaustive

N=10
HOLD=10
INF=1000
FACT=math.factorial(N)


def check(ok,msg):
    if not ok:
        raise ArithmeticError(msg)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def edges(data,which):
    choose=slice(None) if which=="primary" else slice(None,None,2)
    output=data[which] if which!="first" else data["primary"][choose]
    v,a=data["vision_truth"][choose],data["voice_truth"][choose]
    v_wrong=data["image"][choose]!=v
    a_wrong=data["audio"][choose]!=a
    same=v[:,:,None]==a[:,None,:]
    correct=same&(output==v[:,:,None])
    proposed=output!=HOLD
    joint_error=v_wrong[:,:,None]&a_wrong[:,None,:]
    check(np.all(same.sum(axis=1)==1) and np.all(same.sum(axis=2)==1),"truth must be bijective")
    return np.stack((same,proposed,joint_error,correct),axis=-1).astype(int),int(v_wrong.sum()),int(a_wrong.sum())


def local_dp(block):
    # Per (used columns, true matches, proposals, joint modality errors) retain
    # [min correct, max correct, count, sum correct, argmin, argmax].
    states=[{} for _ in range(1<<N)]
    states[0][(0,0,0)]=[0,0,1,0,0,0]
    vals=block.tolist()
    for mask,table in enumerate(states[:-1]):
        i=mask.bit_count()
        for j in range(N):
            if mask&(1<<j):
                continue
            next_table=states[mask|(1<<j)]
            m,u,z,c=vals[i][j]
            for (a,b,k),(lo,hi,num,total,left,right) in table.items():
                key=(a+m,b+u,k+z)
                if key not in next_table:
                    next_table[key]=[lo+c,hi+c,num,total+num*c,left*16+j,right*16+j]
                else:
                    row=next_table[key]
                    if lo+c<row[0]:
                        row[0],row[4]=lo+c,left*16+j
                    if hi+c>row[1]:
                        row[1],row[5]=hi+c,right*16+j
                    row[2]+=num
                    row[3]+=total+num*c
    table=states[-1]
    check(sum(r[2] for r in table.values())==FACT,"permutation count")
    check(sum(r[3] for r in table.values())==math.factorial(9)*int(block[:,:,3].sum()),"first moment")
    check(sum(u*r[2] for (_,u,_),r in table.items())==math.factorial(9)*int(block[:,:,1].sum()),"second marginal")
    return table


def unpack(w):
    return tuple((w>>(4*i))&15 for i in range(N-1,-1,-1))


def tally(blocks,permutations):
    check(len(blocks)==len(permutations),"incomplete witness")
    combined=np.zeros(4,dtype=int)
    for block,p in zip(blocks,permutations):
        check(sorted(p)==list(range(N)),"not one-to-one")
        combined+=block[np.arange(N),p].sum(axis=0)
    return tuple(map(int,combined))


class Reach:
    def __init__(self,blocks,pieces,per_block=None):
        self.blocks=blocks
        self.pieces=pieces if per_block is None else [
            {k:w for k,w in block.items() if k[0]==per_block} for block in pieces]
        self.layers=[(np.zeros((1,1,1),dtype=np.int16),np.zeros((1,1,1),dtype=np.int16))]
        for terms in self.pieces:
            old_min,old_max=self.layers[-1]
            h,w,b=old_min.shape
            shape=(h+N,w+N,b+max(k[2] for k in terms))
            lo=np.full(shape,INF,dtype=np.int16)
            hi=np.full(shape,-INF,dtype=np.int16)
            feasible=old_min<INF
            for (m,u,z),info in terms.items():
                ix=np.s_[m:m+h,u:u+w,z:z+b]
                np.minimum(lo[ix],old_min+info[0],out=lo[ix],where=feasible)
                np.maximum(hi[ix],old_max+info[1],out=hi[ix],where=feasible)
            check(np.array_equal(lo<INF,hi>=0),"reachability")
            check((lo[lo<INF]<=hi[lo<INF]).all(),"extrema ordering")
            self.layers.append((lo,hi))
        self.lo,self.hi=self.layers[-1]

    def cells(self,m=None,u=None,z=None):
        if m is not None:
            indices=((m,int(i),int(j)) for i,j in np.argwhere(self.lo[m]<INF))
        else:
            indices=(tuple(map(int,v)) for v in np.argwhere(self.lo<INF))
        return [(a,b,k,int(self.lo[a,b,k]),int(self.hi[a,b,k])) for a,b,k in indices
                if (u is None or b==u) and (z is None or k==z)]

    def witness(self,key,side):
        m,u,z=key
        result=[]
        value=int(self.layers[-1][side][m,u,z])
        for step in reversed(range(len(self.blocks))):
            old=self.layers[step][side]
            current=int(self.layers[step+1][side][m,u,z])
            for (a,b,k),row in self.pieces[step].items():
                if not (0<=m-a<old.shape[0] and 0<=u-b<old.shape[1] and 0<=z-k<old.shape[2]):
                    continue
                before=int(old[m-a,u-b,z-k])
                if 0<=before<INF and before+row[side]==current:
                    result.append(unpack(row[4+side]))
                    m,u,z=m-a,u-b,z-k
                    break
            else:
                raise ArithmeticError("no witness")
        result.reverse()
        check(tally(self.blocks,result)==(*key,value),"witness replay")
        return result

    def limits(self,cells,save=False):
        if not cells:
            return None
        issued=[v for v in cells if v[1]>0]
        ans=dict(proposals=[min(v[1] for v in cells),max(v[1] for v in cells)],
                 correct=[min(v[3] for v in cells),max(v[4] for v in cells)],
                 false_proposals=[min(v[1]-v[4] for v in cells),max(v[1]-v[3] for v in cells)],
                 empty_possible=any(v[1]==0 for v in cells))
        if not issued:
            ans.update(minimum=None,maximum=None)
            return ans
        low=min(issued,key=lambda v:(Fraction(v[3],v[1]),-v[1],v[2],v[0]))
        high=max(issued,key=lambda v:(Fraction(v[4],v[1]),v[1],-v[2],-v[0]))
        for name,side,case in (("minimum",0,low),("maximum",1,high)):
            m,u,z=case[:3]
            correct=case[3+side]
            permutations=self.witness((m,u,z),side)
            r=dict(matches=m,issued=u,both_wrong=z,correct=correct,
                   precision=str(Fraction(correct,u)))
            if save:
                # Encoded indices in the original independently shuffled item
                # order. No labels, paths or media are written into witnesses.
                r["witness"]=["".join(str(v) for v in p) for p in permutations]
            ans[name]=r
        return ans


def derangements(k):
    a,b=1,0
    for n in range(2,k+1):
        a,b=b,(n-1)*(a+b)
    return 1 if k==0 else b


def multiplicities(pieces):
    # Exact probability under independent uniform bijections in each block.
    # For an additive numerator, the sum over Cartesian products of groups is
    # sumC(left)*count(right) + count(left)*sumC(right).
    states={(0,0):(1,0)}
    one=[math.comb(N,m)*derangements(N-m) for m in range(N+1)]
    poly=[1]
    for terms in pieces:
        local=defaultdict(lambda:[0,0])
        for (m,u,z),r in terms.items():
            x=local[m,u]
            x[0]+=r[2]
            x[1]+=r[3]
        dest=defaultdict(lambda:[0,0])
        for (m,u),(nr,sr) in local.items():
            for (a,b),(nl,sl) in states.items():
                x=dest[m+a,u+b]
                x[0]+=nl*nr
                x[1]+=sl*nr+sr*nl
        states=dest
        p=[0]*(len(poly)+N)
        for i,x in enumerate(poly):
            for j,y in enumerate(one):
                p[i+j]+=x*y
        poly=p
    check(sum(x[0] for x in states.values())==FACT**len(pieces),"global count")
    for m,expected in enumerate(poly):
        check(sum(row[0] for (a,_),row in states.items() if a==m)==expected,"rencontres count")
    return states


def uniform_stats(states,matched=None):
    subset=[(u,n,s) for (m,u),(n,s) in states.items() if matched is None or m==matched]
    count=sum(n for u,n,s in subset)
    empty=sum(n for u,n,s in subset if not u)
    total_c=sum(s for u,n,s in subset)
    total_u=sum(u*n for u,n,s in subset)
    cond=sum((Fraction(s,u) for u,n,s in subset if u),Fraction(0))
    return dict(assignments=str(count),no_proposal_count=str(empty),
                mean_issued=str(Fraction(total_u,count)),mean_correct=str(Fraction(total_c,count)),
                pooled_precision=str(Fraction(total_c,total_u)) if total_u else None,
                mean_assignment_precision_given_nonempty=float(cond/(count-empty)) if count>empty else None)


def corr(n,wrong_i,wrong_a,z):
    # Simultaneously complementing both correctness indicators preserves rho.
    den=math.sqrt(wrong_i*(n-wrong_i)*wrong_a*(n-wrong_a))
    return (n*z-wrong_i*wrong_a)/den if den else None


def analyze(data,arm,whole=False):
    block,v_err,a_err=edges(data,arm)
    g=len(block)
    pieces=[local_dp(e) for e in block]
    reach=Reach(block,pieces)
    states=multiplicities(pieces)
    check(set(states)=={r[:2] for r in reach.cells()},"counts and supports differ")
    exact1=Reach(block,pieces,1)
    cartesian=block.sum(axis=(0,1,2))
    uniform=uniform_stats(states)
    check(Fraction(uniform["pooled_precision"])==Fraction(int(cartesian[3]),int(cartesian[1])),
          "pooling invariant")
    ans=dict(groups=g,items=g*N,incorrect_image=v_err,incorrect_voice=a_err,
             cartesian=dict(pairs=g*N*N,matches=int(cartesian[0]),proposals=int(cartesian[1]),
                            correct=int(cartesian[3])),uniform=uniform,uniform_fixed_m=uniform_stats(states,g),
             fixed_m=reach.limits(reach.cells(m=g),True),
             one_match_in_each_group=exact1.limits(exact1.cells(m=g),True),
             fixed_matches_and_proposals=reach.limits(reach.cells(m=g,u=g),True))
    if whole:
        # Strengthen both constraints locally and then fix a common count of
        # jointly incorrect recognitions. This changes no candidate output.
        one_and_one=Reach(block,[{k:v for k,v in t.items() if k[:2]==(1,1)} for t in pieces])
        ans["one_match_each_total_12_proposals_z2"]=exact1.limits(exact1.cells(m=g,u=g,z=2),True)
        ans["one_match_and_one_proposal_each_z2"]=one_and_one.limits(one_and_one.cells(m=g,u=g,z=2),True)
        spectra=[]
        for m in range(g*N+1):
            r=reach.limits(reach.cells(m=m))
            if r is None:
                continue
            spectra.append([m,*r["proposals"],*r["correct"],*r["false_proposals"],
                            *[r[k][t] if r[k] is not None else None
                              for k in ("minimum","maximum") for t in ("correct","issued")]])
        ans["columns"]=["m","u_low","u_high","c_low","c_high","false_low","false_high",
                        "min_ratio_correct","min_ratio_issued","max_ratio_correct","max_ratio_issued"]
        ans["conditional_spectrum"]=spectra
        ans["unattainable_matches"]=sorted(set(range(g*N+1))-{v[0] for v in spectra})
        ans["fixed_m_u_by_joint_error"]=[
            dict(both_wrong=z,rho=corr(g*N,v_err,a_err,z),bounds=reach.limits(reach.cells(m=g,u=g,z=z),True))
            for z in sorted({r[2] for r in reach.cells(m=g,u=g)})]
        ans["any_assignment"]=reach.limits(reach.cells(),True)
    return ans


def run(data):
    base=fixture.c.HERE
    result=dict(schema="hepta.cross-modal.matching-extrema.v1",
        prior_sha256=sha(base/"cross_organ.json"),recheck_sha256=sha(base/"cross_organ_recheck.json"),
        sources={p.name:sha(p) for p in [Path(__file__),Path(fixture.__file__),Path(exhaustive.__file__)]},
        scope="post-hoc pairing sensitivity on fixed prior decisions, no new data",
        fixed_prediction_sha256=fixture.c.arr_sha(data["primary"]),
        review=dict(first_stage_pairs=600,slots_with_requests=int(data["ask"].any(axis=0).sum()),
                    new_image_requests=int(data["ask"][0].sum()),new_audio_requests=int(data["ask"][1].sum()),
                    both_requested=int(data["ask"].all(axis=0).sum()),future_replacement_mask_equal=True))
    for arm in ("primary","first","active","both"):
        print("exact bounds",arm,flush=True)
        result[arm]=analyze(data,arm,whole=arm=="primary")
    tables=np.concatenate([edges(data,m)[0] for m in ("primary","active","both")])
    result["exhaustive"]=exhaustive.audit(tables,local_dp)
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("root","field","weights","support","query","images","elf","out"):
        p.add_argument("--"+key,type=Path,required=True)
    args=p.parse_args()
    check(not args.out.exists(),"new output path required")
    data=fixture.collect(args)
    result=run(data)
    with args.out.open("x") as out:
        json.dump(result,out,indent=2,allow_nan=False)
        out.write("\n")
