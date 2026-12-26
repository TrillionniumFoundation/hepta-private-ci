"""Two factors: which training tasks and which simulation-trial partition supply the second half."""
from dataclasses import dataclass

import numpy as np

from prefix import DOMAINS
from stream_owner import require
from ..support.dataset import Rows
from ..support.transfer import SEEDS, fit, plans, ranked, select

DESIGNS = ("exact","original","redraw","reshuffle")
CONDITIONS = ("same","swap","wider","both")


def seeds(design):
    return SEEDS if design == "original" else range(873041,873041+128)


@dataclass
class Training:
    d: str
    groups: dict

    def __post_init__(self):
        self.index = {}
        self.rows = Rows(*(np.concatenate([getattr(self.groups[k],attr) for k in sorted(self.groups)])
                           for attr in Rows.__annotations__))
        r = self.rows
        self.port = np.empty(len(r.y),dtype=np.int64)
        i = 0
        for key in sorted(self.groups):
            n = len(self.groups[key].y)
            self.index[key] = np.arange(i,i+n)
            self.port[i:i+n] = key[1]
            i += n
        self.tasks = np.arange(int(r.task.max()+1))
        self.block_candidates = {}
        for t in self.tasks:
            for e in (0,1):
                here = (r.task == t)&(self.port == e)
                self.block_candidates[t,e] = (np.flatnonzero(here&r.parallel),np.flatnonzero(here&~r.parallel))
        self.eligible = [t for t in self.tasks if all(len(self.block_candidates[t,e][0]) >= 2
                         and len(self.block_candidates[t,e][1]) >= 10 for e in (0,1))]

    def exact(self,seed):
        rng = np.random.default_rng([seed,DOMAINS.index(self.d),91])
        halves = rng.permutation(self.eligible)[:16].reshape(2,8)
        blocks = {}
        for h in (0,1):
            for e in (0,1):
                parts = []
                for t in halves[h]:
                    parallel,other = self.block_candidates[t,e]
                    parts.append(np.column_stack([rng.permutation(parallel)[:2],
                                                  rng.permutation(other)[:10].reshape(2,5)]))
                blocks[h,e] = np.concatenate(parts,axis=1)
        return blocks,0

    def resample(self,seed):
        rng = np.random.default_rng([seed,DOMAINS.index(self.d),119])
        rows = self.rows
        for missed in range(5000):
            halves = np.empty(len(self.tasks),dtype=int)
            halves[rng.permutation(self.tasks)] = self.tasks%2
            ranks = {}
            for h in (0,1):
                for e in (0,1):
                    idx = np.flatnonzero((halves[rows.task]==h)&(self.port==e))
                    perm = rng.permutation(idx)
                    mask = rows.parallel[perm]
                    ranks[h,e] = perm[mask],perm[~mask]
            if all(len(a)>=24 and len(b)>=216 for a,b in ranks.values()):
                return ranks,missed
        raise ValueError("too few balanced task splits")

    def original(self,seed):
        data = {(self.d,"gpt",*k):v for k,v in self.groups.items()}
        return {k[2:]:tuple(self.index[k[2:]][ix] for ix in ranks)
                for k,ranks in ranked(data,seed).items()}

    def blocks(self,design,seed):
        if design == "exact":
            return self.exact(seed)
        if design == "reshuffle":
            ranks,missed = self.resample(seed)
        else:
            ranks,missed = self.original(seed),0
        return {k:np.column_stack([a[:24].reshape(2,12),b[:216].reshape(2,108)])
                for k,(a,b) in ranks.items()},missed

    def choose(self,blocks,h,e,design):
        rows = self.rows
        first = blocks[h,e][0]
        selections, sizes = {}, []
        for name,(other,port) in zip(CONDITIONS,((h,e),(h,1-e),(1-h,e),(1-h,1-e)),strict=True):
            # In the original fixed-budget design only the already sampled pool needs its remainder.
            offset = int(design == "exact" or (other,port) == (h,e))
            second = blocks[other,port][offset]
            idx = np.r_[first,second]
            n,p = (96,16) if design == "exact" else (240,24)
            require(len(np.unique(idx)) == len(idx) == n and rows.parallel[idx].sum() == p, "budget")
            task_ids, counts = np.unique(rows.task[idx],return_counts=True)
            post = np.unique(rows.task[idx[rows.parallel[idx]]])
            if design == "exact":
                require(len(task_ids) == (8 if h == other else 16) and counts.min() == counts.max()
                        and np.array_equal(task_ids,post), "task balance")
                if port == e:
                    matched = task_ids
                else:
                    require(np.array_equal(task_ids,matched), "task mismatch")
            require((self.port[first] == e).all() and (self.port[second] == port).all(), "port")
            sizes.append([len(task_ids),len(post)])
            selections[name] = [rows.x[idx],rows.state[idx],rows.fine[idx],rows.y[idx]]
        return selections, sizes

    def verify_original(self,seed,h,e,models):
        data = {(self.d,"gpt",*k):v for k,v in self.groups.items()}
        assignments = plans(self.d,h,e)
        order = ranked(data,seed)
        for name, model in (("same",models[0]), ("mixed",models[3])):
            selected = select(data,order,self.d,assignments[name])
            require(fit(self.d,selected).digest() == model.digest(), "different original training draw")

    def build(self,design):
        fits, digests, inventory, retries = {}, [], [], []
        for seed in seeds(design):
            blocks,missed = self.blocks(design,seed)
            retries.append(missed)
            for h in (0,1):
                for e in (0,1):
                    chosen, sizes = self.choose(blocks,h,e,design)
                    inventory.append(sizes)
                    models = [fit(self.d,chosen[k]) for k in CONDITIONS]
                    if design == "original":
                        self.verify_original(seed,h,e,models)
                    fits[seed,h,e] = models
                    digests.append([m.digest() for m in models])
        summary = dict(draws=len(retries), rejected_partitions=sum(retries), max_rejected=max(retries),
                       mean_tasks_and_parallel_tasks=dict(zip(CONDITIONS,np.mean(inventory,axis=0).tolist())))
        return summary, fits, digests
