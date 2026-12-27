"""Shadow policies under one-to-one spelling changes. No writes to live models."""
from dataclasses import dataclass
import numpy as np

from moments import solve
from prefix import Q
from ..freeze import category
from ..score import decide
from .integer import exact
from .consensus import Index,train
from .support import outside
from .fit import quant,require

VERBS = ("get","change","cancel","book","transfer","calculate","invoke")


def blind(x):
    z = x.copy()
    z[:,49:56] = z[:,57:64] = 0
    return z


def rename(x,word):
    """Sufficient since equality, class 0 and all mechanical counts are invariant."""
    cls = category(word+"_id")
    require(word in VERBS and cls==VERBS.index(word)+1,"class map")
    z = blind(x)
    z[:,48+cls] = x[:,49:56].any(axis=1)
    z[:,56+cls] = x[:,57:64].any(axis=1)
    return z


@dataclass(frozen=True)
class Policy:
    parent: np.ndarray
    old: np.ndarray
    first: np.ndarray
    arms: list

    def apply(self,x):
        parent = x@self.parent
        u = x[:,23]==1
        allowed = np.zeros(len(x),dtype=bool)
        candidate = np.empty_like(parent)
        for i,w in enumerate(self.arms):
            take = u==i
            allowed[take] = ~outside(x[take],w.null)
            candidate[take] = x[take]@w.anchored
        off = outside(x,self.old)
        scoped = off&allowed&(~u|~outside(x,self.first))
        def select(mask):
            return np.where(mask[:,None],candidate,parent),mask.astype(int)*(1+u)
        return dict(parent=select(np.zeros(len(x),dtype=bool)),exact=select(scoped),
                    loose=select(~u|(x[:,63]==1)),all=select(np.ones(len(x),dtype=bool)))


def fit(anchor,y,first,data,project):
    a = project(anchor)
    p0 = quant(solve(a.T@a,a.T@y))
    batch = Index(project(data.x),data.y,data.task,data.gpt,data.valid)
    return Policy(p0,exact(a)[0],exact(project(first))[0],train(batch,a,p0))


def lower_bound(x,actions):
    require(len(x)==len(actions) and x.ndim==2 and actions.ndim==1,"prefix counts")
    unique,idx = np.unique(x,axis=0,return_inverse=True)
    labels,cols = np.unique(actions,return_inverse=True)
    counts = np.zeros((len(unique),len(labels)),dtype=np.int64)
    np.add.at(counts,(idx.reshape(-1),cols.reshape(-1)),1)
    losses = counts.sum(axis=1)-counts.max(axis=1)
    return dict(prefixes=len(unique),conflicts=int((losses>0).sum()),minimum=int(losses.sum()),
                worst=int(losses.max()))


def mismatches(reference,predicted):
    z0,r0 = reference
    z,r = predicted
    return dict(route=int((r!=r0).sum()),score=int((z!=z0).any(axis=1).sum()),
                action=int((decide(z)!=decide(z0)).sum()))
