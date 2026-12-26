"""Source rank gaps for full scores versus within-state candidate contrasts."""
from collections import Counter
from pathlib import Path
import json
import sys

from . import basis as b
from ..student_teacher_lines import train as t
from prefix import root

m,check=b.m,b.check
MODES=("scores","comparisons")
MAIN=("paired_1_0","paired_2_0","paired_4_0","matched_all","every_7")


def material(repo):
    source=t.material(repo)
    cases,_=t.slices(source)
    lock=json.loads((t.HERE/"lock.json").read_bytes())
    check(t.identity()==lock["files"] and set(cases)==set(lock["models"]))
    env=m.lines.u.environment(repo)
    targets=[z for z in m.examples(env) if len(z.state.seen)==3]
    return cases,targets,lock


def source_rows(parts):
    full=set()
    relative=set()
    for records in parts.values():
        for ep in records:
            for state in ep.steps:
                rows=tuple(m.r.features(state,j) for j in state.groups())
                full.update(rows)
                relative.update(b.contrasts(rows))
    return dict(scores=sorted(full),comparisons=sorted(relative))


def raw_weights(parts,name,lock):
    examples=[ep for rows in parts.values() for ep in rows]
    model=t.t.head(t.t.moments(examples))
    check(root(model)==lock["models"][name]["model"])
    return model


def assess(source,targets):
    basis=b.Basis(source)
    rank=len(basis.rows)
    kernel=basis.null(b.WIDTH)
    check(all(m.r.dot(z,x)==0 for z in kernel for x in source))
    cache={}
    counts={}
    projected=[]
    for c in targets:
        for v in b.contrasts(c.features):
            if v not in cache:
                cache[v]=b.project(v,kernel)
        vectors=tuple(cache[v] for v in b.contrasts(c.features))
        projected.append(vectors)
        missing=len(b.Basis(vectors).rows)
        status=counts.setdefault(c.label(),Counter())
        check(missing<=6)
        status.update(states=1,mass=c.mass,ambiguous=int(missing>0),
                      ambiguous_mass=c.mass*int(missing>0),rank_mass=c.mass*missing)
    extra=len(b.Basis(cache.values()).rows)
    together=b.Basis((*basis.rows.values(),*cache))
    check(len(together.rows)==rank+extra)
    row=dict(features=len(source),rank=rank,nullity=len(kernel),missing=extra,states=counts,
             kernel=root(kernel),canonical=root(basis.key()))
    return row,kernel,projected


def bound(weights,direction):
    return min((m.LIMIT-w)//v if v>0 else (m.LIMIT+w)//(-v)
               for w,v in zip(weights,direction,strict=True) if v)


def winner(values):
    return max(range(len(values)),key=lambda i:values[i])


def witness(source,weights,targets,kernel,mode):
    """Preselect by changed decisions on visible states only. No target success used."""
    original=[[m.r.dot(weights,v) for v in c.features] for c in targets]
    initial=list(map(winner,original))
    best=-1
    result=None
    for i,axis in enumerate(kernel):
        differences=[[m.r.dot(axis,v) for v in c.features] for c in targets]
        if not any(len(set(row))>1 for row in differences):
            continue
        for sign in (1,-1):
            vector=tuple(sign*v for v in axis)
            max_step=bound(weights,vector)
            if max_step==0:
                continue
            shifts=[winner([x+max_step*sign*f for x,f in zip(row,diff,strict=True)])
                    for row,diff in zip(original,differences,strict=True)]
            indices=[j for j,(x,y) in enumerate(zip(initial,shifts,strict=True)) if x!=y]
            if len(indices)<=best:
                continue
            best=len(indices)
            changed=Counter()
            for j in indices:
                changed[targets[j].label()]+=targets[j].mass
            patch=[(k,v*max_step) for k,v in enumerate(vector) if v]
            altered=tuple(w+max_step*z for w,z in zip(weights,vector,strict=True))
            check(all(abs(w)<=m.LIMIT for w in altered))
            check(all(m.r.dot(x,weights)==m.r.dot(x,altered) for x in source))
            for j in indices:
                state=targets[j]
                check(m.r.rank(state.state,weights)[0]==state.groups[initial[j]])
                check(m.r.rank(state.state,altered)[0]==state.groups[shifts[j]])
            result=dict(axis=i,scale=sign*max_step,patch=patch,changed=best,by_mass=dict(changed),
                        base=root(weights),edited=root(altered),mode=mode,
                        example=None if not indices else [indices[0],initial[indices[0]],shifts[indices[0]]])
    return result


def run(repo):
    start=m.a.tick()
    cases,targets,lock=material(repo)
    setup=m.a.elapsed(start)
    results={}
    proofs={}
    stamp=m.a.tick()
    for name,parts in cases.items():
        result={}
        rows=source_rows(parts)
        trained=raw_weights(parts,name,lock)
        for mode in MODES:
            summary,kernel,_=assess(rows[mode],targets)
            result[mode]=summary
            if name in MAIN:
                proofs[name+"/"+mode]=witness(rows[mode],trained,targets,kernel,mode)
        check(result["scores"]["rank"]>=result["comparisons"]["rank"])
        check(result["scores"]["missing"]<=result["comparisons"]["missing"])
        results[name]=result
    for data in MODES:
        for mask in t.MASKS:
            for j in range(3):
                other=mask|(1<<j)
                sm=results[f"every_{mask}"][data]
                big=results[f"every_{other}"][data]
                check(big["rank"]>=sm["rank"] and big["missing"]<=sm["missing"])
    return dict(results=results,witness=proofs,targets=len(targets)),dict(
        source=setup,rank=m.a.elapsed(stamp),total=m.a.elapsed(start))


if __name__=="__main__":
    m.p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
