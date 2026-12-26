"""Rebuild hidden support from integer sets, without the text generator, projection code or fitter."""
from collections import defaultdict
from hashlib import sha256
from itertools import combinations

import numpy as np

from ..student_teacher_crossmix import independent as alt

check=alt.check
SLICES=("equipment","equipment_changed","library","library_changed","equal")


def recover(n):
    # This independent evaluator infers Boolean semantics from the public generator design.
    # The online extraction in field.py reads only the user's words.
    panel=np.zeros((16384,24,8),np.int64)
    for task,weight,p,m,t,s,verb,many,desired in alt.situations(n):
        code=(p&7)|((m&7)<<3)|((t&7)<<6)|((s&7)<<9)|(alt.COUNT[m>>3]<<12)
        one_of=int(n==5 and task in (1,7))
        omit=int(n==5 and task in (2,5,6))
        label=np.broadcast_to(8*verb+4*many+2*one_of+omit,code.shape)
        weight=np.broadcast_to(weight,code.shape)*60
        if many:
            target=np.array([alt.ORDER.index(x) if x in alt.ORDER else 7 for x in range(32)])
            np.add.at(panel,(code,label,target[desired]),weight)
        else:
            for i in range(n):
                found=(desired&(1<<i))>0
                np.add.at(panel,(code[found],label[found],i if i<3 else 7),
                          weight[found]//alt.COUNT[desired[found]])
    for u,j in zip(*np.nonzero(panel.sum(axis=2)),strict=True):
        j=int(j)
        status=j//8
        many=j//4%2
        other=j//2%2
        omit=j%2
        for k,flags in enumerate((status+4*many,0)):
            raw,default=alt.translate(n,int(u)+(flags<<14))
            yield k,raw,default,(status,many,other,omit),panel[u,j]


def inventory(data,bill):
    atoms=sorted(tuple(a) for a in data["atoms"])
    check(len(atoms)==9 and len(set(atoms))==len(atoms))
    check(atoms==list(map(tuple,data["atoms"])))
    den=data["limits"]["equipment"]["denominator"]
    history=defaultdict(lambda:np.zeros((9,4,8),np.int64))
    observed={}
    for idx,n in enumerate((4,5)):
        audit=bill["counts"][SLICES[2*idx]]
        rate=den//audit["summary"]["mass"]
        for k,word,default,atom,row in recover(n):
            history[word][atoms.index(atom),idx*2+k]+=rate*row
            check(observed.setdefault(word,default)==default)
        for i,meta in enumerate(audit["variants"]):
            digest=sha256()
            for word,events in sorted(history.items()):
                mass=events[:,2*idx+i].sum(axis=0)
                if mass.sum():
                    check(not (mass%rate).any())
                    digest.update(word)
                    digest.update(np.array([*(mass//rate),observed[word]],dtype="<i8").tobytes())
            check(digest.hexdigest()==meta["digest"])
    rows=sorted(history)
    mass=np.stack([history[k] for k in rows])
    check((mass.sum(axis=(0,1,3))==den).all())
    return rows,mass,[observed[k] for k in rows]


def values(mass):
    selector=((np.arange(512)[:,None]>>np.arange(9))&1)
    out=np.zeros((512,5),np.int64)
    for at in range(0,len(mass),48):
        block=mass[at:at+48,:,:,:7].transpose(1,0,2,3).reshape(9,-1)
        score=(selector@block).reshape(512,-1,4,7)
        out[:,:4]+=score.max(axis=3).sum(axis=1)
        out[:,4]+=score.sum(axis=2).max(axis=2).sum(axis=1)
    return out


def partitions():
    def insert(parts,atom):
        if atom==9:
            yield parts
        else:
            bit=1<<atom
            for j in range(len(parts)):
                yield from insert([*parts[:j],parts[j]+bit,*parts[j+1:]],atom+1)
            yield from insert([*parts,bit],atom+1)
    yield from insert([1],1)


def cliques(keys,support):
    possible=support[:,:,:7]
    maxima=possible.max(axis=2)
    eligible=possible==maxima[:,:,None]
    edges={}
    for i,j in combinations(range(9),2):
        conflicts=np.flatnonzero(~(eligible[:,i]&eligible[:,j]).any(axis=1))
        if len(conflicts):
            t=int(conflicts[0])
            edges[i,j]=dict(matrix=sha256(keys[t]).hexdigest(),
                            left=possible[t,i].tolist(),right=possible[t,j].tolist())
    for k in range(9,0,-1):
        for group in combinations(range(9),k):
            if all(pair in edges for pair in combinations(group,2)):
                return dict(indices=group,edges=[(i,j,edges[i,j]) for i,j in combinations(group,2)])
    raise AssertionError("no clique")


def verify(keys,mass,data):
    gains=values(mass)
    best=np.zeros((9,5),np.int64)
    count=0
    for blocks in partitions():
        count+=1
        idx=len(blocks)-1
        best[idx]=np.maximum(best[idx],gains[blocks].sum(axis=0))
    check(count==21147)
    exhibits={}
    for j,name in enumerate(SLICES):
        report=data["limits"][name]
        check(report["base"]==gains[-1,j] and report["grammar"]==best[-1,j])
        check(report["symbols"]==int(np.argmax(best[:,j]==best[-1,j]))+1)
        for key,m in data["masks"].items():
            check(report["named"][key]==gains[m,j]+gains[511-m,j])
        for k,(value,blocks) in enumerate(report["partitions"]):
            check(len(blocks)==k+1 and sum(blocks)==511)
            check(all(not (a&b) for a,b in combinations(blocks,2)))
            check(value==best[k,j]==int(gains[blocks,j].sum()))
        projection=mass.sum(axis=2) if j==4 else mass[:,:,j]
        exhibits[name]=cliques(keys,projection)
    return dict(partitions=count,examples=exhibits)
