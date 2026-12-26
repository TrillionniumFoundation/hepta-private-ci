"""Equal row and post-parallel budgets, paired source substitutions and frozen readouts."""
from dataclasses import dataclass
import numpy as np

from prefix import ACTIONS, DOMAINS, Q, root
from stream_owner import heads, require
from ..reader import catalog
from .dataset import FINE, TEACHERS

SOURCES = ("same","peer","mixed","other_domain","other_teachers","replace","half")
MODELS = ("five","host","structure","blend","abstain","strict","local")
SEEDS = range(51027,51059)


def alias(domain):
    return ACTIONS[domain].index(next(iter(catalog(domain).values())))


def ranked(data, seed):
    out = {}
    for key, rows in data.items():
        d, t, h, e = key
        rng = np.random.default_rng([seed, DOMAINS.index(d), TEACHERS.index(t), h, e])
        idx = rng.permutation(len(rows.y))
        post = rows.parallel[idx]
        out[key] = (idx[post],idx[~post])
    return out


def plans(domain,h,e):
    same = domain,"gpt",h,e
    peer = domain,"gpt",1-h,1-e
    other = DOMAINS[1-DOMAINS.index(domain)],"gpt",1-h,1-e
    foreign = [((domain,t,1-h,1-e),0,60) for t in ("claude","o4")]
    return dict(same=[(same,24,216)], peer=[(peer,24,216)],
                mixed=[(same,12,108),(peer,12,108)], other_domain=[(other,24,216)],
                other_teachers=[(k,0,120) for k,_,_ in foreign],
                replace=[(same,24,96),*foreign], half=[(same,12,108)])


def select(data, order, domain, plan):
    columns = []
    for key, p, n in plan:
        rows = data[key]
        post, rest = order[key]
        require(len(post) >= p and len(rest) >= n, "insufficient coverage")
        idx = np.r_[post[:p],rest[:n]]
        require(len(np.unique(idx)) == p+n and rows.parallel[idx].sum() == p, "budget mismatch")
        x = rows.x[idx]
        if key[0] != domain:
            # Only one fictional action is registered. Rename its two coordinates for the target.
            for offset in (8,24):
                i,j = offset+alias(key[0]), offset+alias(domain)
                x[:,[i,j]] = x[:,[j,i]]
        columns.append((x,rows.state[idx],rows.fine[idx],rows.y[idx]))
    return [np.concatenate(c) for c in zip(*columns)]


def table(idx, y, size):
    out = np.zeros((size,2), dtype=np.int64)
    np.add.at(out,(idx,y),1)
    return out


def ratio(positive,total):
    return ((positive+1)*Q+(total+2)//2)//(total+2)


def update(prior,positive,total):
    return (8*prior+Q*positive+(total+8)//2)//(total+8)


@dataclass
class Fitted:
    coarse: np.ndarray
    detail: np.ndarray
    margin: np.ndarray

    def digest(self):
        return root([v.tolist() for v in (self.coarse,self.detail,self.margin)])

    def predict(self, rows):
        basic = self.coarse[rows.state]
        fine = self.detail[rows.fine]
        n = basic.sum(axis=1)
        m = fine.sum(axis=1)
        five = ratio(basic[:,1], n)
        structure = update(five,fine[:,1],m)
        host = np.zeros(len(rows.y), dtype=np.int64)
        for i in (0,1):
            mask = rows.x[:,0] == i
            host[mask] = np.clip((Q+rows.x[mask]@self.margin[i]+1)//2, 0, Q)
        total = rows.no+rows.yes
        local = ratio(rows.yes,total)
        blend = update(structure,rows.yes,total)
        covered, enough = n > 0, m >= 3
        p = np.column_stack([five, host, structure, blend, np.where(covered,structure,local),
                             np.where(enough,structure,local), local])
        return p, covered, enough


def fit(domain, selected):
    x, state, fine, y = selected
    a = alias(domain)
    targets = np.eye(len(ACTIONS[domain]),dtype=np.int64)[y*a]
    stats = []
    for i in (0,1):
        mask = x[:,0] == i
        require(mask.any(), "empty head")
        stats.append(x[mask].T@np.column_stack([x[mask],targets[mask]]))
    weights = heads(np.asarray(stats))
    margin = []
    for kind in ("after_user","after_tool"):
        w = np.asarray(weights[kind],dtype=np.int64)
        margin.append(w[a]-w[0])
    return Fitted(table(state,y,5),table(fine,y,FINE),np.asarray(margin))
