"""All perturbations are local transforms of already delivered frequency tables."""
from collections import Counter
from dataclasses import dataclass

import numpy as np

from ..adapt.study import BUDGETS, SEEDS, collect, selection
from ..adapt.weights import Donors, blend, conditional, estimate, posterior, likelihood
from ..adapt.wire import HEADER, Local, TAG
from ..horizon.predict import CLASSES, train
from ..source import DOMAINS, END, WORDS, check


DRAWS = tuple(range(2412657,2412673))
NULLS = ("labels","sources")
PATH = ("local","background","pooled","equal","routed")
ARMS = (*PATH,"uniform","marginal","phase","root","current","prior_only")


def join(parts):
    return Local(sum((p.inputs for p in parts),()),np.concatenate([p.paths for p in parts]))


def control(parts,kind,seed,domain):
    check(kind in NULLS,"randomization")
    rng = np.random.default_rng([seed,DOMAINS.index(domain),NULLS.index(kind)])
    if kind=="labels":
        changed = tuple(Local(p.inputs,rng.permutation(p.paths)) for p in parts)
        for a,b in zip(parts,changed,strict=True):
            check(a.inputs==b.inputs and Counter(a.paths)==Counter(b.paths),"marginal change")
        return changed
    all_rows = join(parts)
    ids = rng.permutation(len(all_rows.inputs))
    k = len(parts[0].inputs)
    changed = tuple(Local(tuple(all_rows.inputs[i] for i in take),all_rows.paths[take])
                    for take in (ids[:k],ids[k:]))
    after = join(changed)
    check(Counter(zip(all_rows.inputs,all_rows.paths,strict=True))==
          Counter(zip(after.inputs,after.paths,strict=True)),"pooled law changed")
    check(tuple(len(p.paths) for p in parts)==tuple(len(p.paths) for p in changed),"source size")
    return changed


def standalone(source):
    def bill(tag,table):
        check(table.min()>=0 and table.max()<=65535,"counter range")
        body = table.astype("<u2").tobytes()
        raw = HEADER.pack(tag,TAG[1],TAG[2],len(table),len(source.paths),len(body))+body
        received = np.frombuffer(raw[HEADER.size:],dtype="<u2").reshape(table.shape)
        check(np.array_equal(table,received),"control decode")
        return len(raw)
    sparse = np.array(sorted(Counter(source.paths).items()),dtype=int)
    targets = WORDS[source.paths]
    position = np.array([np.bincount(targets[targets[:,j-1]!=END,j] if j else targets[:,j],
                          minlength=9) for j in range(3)])
    return dict(path=bill(b"MP",sparse),phase=bill(b"PH",position))


@dataclass(frozen=True)
class LocalRows:
    m: int
    x: tuple
    p: np.ndarray


def calibration(repo,d,queries):
    ids,rows = collect(repo,d,True)
    outputs = {}
    for seed in SEEDS:
        order = selection(d,ids,seed)
        for m in BUDGETS:
            used = [rows[i] for i in order[:m] if i in rows]
            x = tuple(item[0] for item in used)
            y = np.array([item[1] for item in used],dtype=int)
            check(len(y)==m,"changed target coverage")
            local = train(Local(x,y)) if m else ()
            outputs[m,seed] = LocalRows(m,x,conditional(local,queries))
    return set(ids),outputs


@dataclass(frozen=True)
class View:
    densities: tuple
    a: np.ndarray
    b: np.ndarray
    likelihood: np.ndarray
    fixed: dict

    @classmethod
    def compile(cls,parts,queries,full=True):
        aggregate = join(parts)
        pooled = train(aggregate)
        donors = Donors.fit(parts)
        a,b,p,independent = donors.read(queries)
        fixed = dict(pooled=conditional(pooled,queries),equal=independent["equal"])
        if full:
            global_counts = pooled[0][()]+1
            background = conditional(pooled,aggregate.inputs).mean(axis=0)
            fixed.update(background=background,root=global_counts/global_counts.sum(),
                         **{k:independent[k] for k in ("uniform","marginal","phase","current")})
        return cls(donors.densities,a,b,p,fixed)

    def issue(self,local):
        w = 4/(local.m+4)
        fraction = estimate(np.column_stack([likelihood(t,local.x) for t in self.densities]))
        predictions = {k:blend(row,local.p,w) for k,row in self.fixed.items()}
        predictions["routed"] = blend(blend(self.a,self.b,posterior(self.likelihood,fraction)),local.p,w)
        if "background" in self.fixed:
            predictions["local"] = local.p
            predictions["prior_only"] = blend(blend(self.a,self.b,fraction),local.p,w)
        return predictions


def freeze(repo,d,source,hidden):
    queries = sorted(set(hidden.inputs))
    lookup = {x:i for i,x in enumerate(queries)}
    mappings = np.array([lookup[x] for x in hidden.inputs])
    check(hidden.paths is None,"unmasked")
    identities,local = calibration(repo,d,queries)
    main = View.compile(source,queries)
    randomized = {}
    for kind in NULLS:
        randomized[kind] = []
        for seed in DRAWS:
            view = View.compile(control(source,kind,seed,d),queries,False)
            if kind=="sources":
                check(np.array_equal(main.fixed["pooled"],view.fixed["pooled"]),"pool disagreement")
            else:
                check(np.array_equal(main.likelihood,view.likelihood),"density changed")
            randomized[kind].append(view)
    return identities,local,main,randomized,mappings
