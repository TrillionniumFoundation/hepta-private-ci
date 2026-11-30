"""Rebuild conditional firing and gradient messages on the published HCSN wheel.

python replay.py cohort.npz results.json
"""
import argparse
import hashlib
import itertools
import json
from functools import lru_cache
from pathlib import Path

import numpy as np
import torch
from scipy.linalg import expm_frechet
from scipy.optimize import linprog
from sklearn.linear_model import Ridge
from hepta_continuous_spiking import HeptaContinuousSpikingNetwork


def schedules(levels, horizons):
    words = set()
    for n in horizons:
        for a, b in itertools.product(levels, repeat=2):
            words.add((a,) * n)
            words.add(tuple(a if i < n//2 else b for i in range(n)))
            words.add(tuple(a if i % 2 == 0 else b for i in range(n)))
    return sorted(words)


def sender(seed):
    torch.manual_seed(seed)
    return HeptaContinuousSpikingNetwork(12, 2, 6, layers=1, atoms=12).cells[0]


def response_family(cell):
    @lru_cache(maxsize=128)
    def transition(mu):
        mu = torch.tensor(mu, dtype=torch.float64)
        gen, tangent = torch.autograd.functional.jvp(cell.generator, mu, torch.ones_like(mu))
        matrix, derivative = expm_frechet(cell.dt * gen.numpy(), cell.dt * tangent.numpy())
        matrix[0] = np.r_[0., cell.reset_weights.detach().numpy()]
        derivative[0] = 0.
        assert np.abs(matrix.sum(axis=1) - 1).max() < 1.e-12
        assert matrix.min() >= -1.e-13
        return matrix, derivative

    def query(word):
        value = np.eye(len(cell.grid) + 1)[0]
        derivative = np.zeros_like(value)
        for drift in reversed(word):
            matrix, tangent = transition(drift)
            derivative = matrix @ derivative + tangent @ value
            value = matrix @ value
        return value, derivative
    return query


def make_ports(cell, query):
    training = schedules((-.6, 0., .6), (1, 2, 4, 8))
    rows, gradients = np.transpose([query(w) for w in training], (1, 0, 2))
    def svd(a):
        return np.linalg.svd(a - a.mean(1, keepdims=True), full_matrices=False)[2][:3]
    def price(table):
        return np.r_[0., table.mean(0).detach().numpy()]
    grid = cell.grid.detach().numpy()
    rest = np.r_[1., np.zeros(len(grid))]
    candidates = {
        "moments": [np.r_[0., grid], np.r_[0., grid**2], rest],
        "reference_prices": [price(cell.equity_quotes), price(cell.loss_quotes), rest],
        "zero_drift": [query((0.,)*n)[0] for n in (1, 2, 8)],
        "value_svd": svd(rows),
        "value_gradient_svd": svd(np.vstack((rows, .3*gradients))),
    }
    ports = {}
    for name, values in candidates.items():
        values = np.asarray(values)
        matrix = (values - values.min(1, keepdims=True))/np.ptp(values, axis=1)[:, None]
        design = np.vstack((np.ones(len(rest)), matrix))
        assert np.linalg.matrix_rank(design) == 4
        ports[name] = design
    return ports


def minimax(q, design, noise):
    # Fit a+b.m under the sup loss; abs auxiliaries penalize uncertain message slopes.
    n, k = design.T.shape
    d = k - 1
    positive = np.column_stack((design.T, -np.ones(n), np.zeros((n, d))))
    negative = np.column_stack((-design.T, -np.ones(n), np.zeros((n, d))))
    slopes = np.column_stack((np.zeros(d), np.eye(d), np.zeros(d), -np.eye(d)))
    slopes2 = np.column_stack((np.zeros(d), -np.eye(d), np.zeros(d), -np.eye(d)))
    fit = linprog(np.r_[np.zeros(k), 1., np.full(d, noise)],
                  A_ub=np.vstack((positive, negative, slopes, slopes2)),
                  b_ub=np.r_[q, -q, np.zeros(2*d)], bounds=[(None,None)]*k+[(0,None)]*(d+1))
    diff = np.column_stack((design[1:], -design[1:]))
    witness = linprog(np.r_[-q, q], A_ub=np.vstack((diff, -diff)), b_ub=np.full(2*d, 2*noise),
                      A_eq=np.kron(np.eye(2), np.ones(n)), b_eq=[1, 1], bounds=(0,None))
    assert fit.success and witness.success
    assert abs(fit.fun + .5*witness.fun) < 2.e-7
    return dict(radius=fit.fun, duality_gap=abs(fit.fun+.5*witness.fun),
                affine=fit.x[:k].tolist(), witness=witness.x.tolist())


def physical(ports, query, words):
    values, gradients = np.transpose([query(w) for w in words], (1,0,2))
    eps = 1.e-6
    finite = np.array([(query(tuple(v+eps for v in w))[0]-query(tuple(v-eps for v in w))[0])/(2*eps)
                       for w in words])
    errors = {}
    for name, design in ports.items():
        projection = np.linalg.pinv(design, rcond=1.e-13) @ design
        err = values @ projection - values
        ger = gradients @ projection - gradients
        info = dict(vertex_max=float(abs(err).max()), gradient_vertex_max=float(abs(ger).max()),
                    derivative_check=float(abs((finite-gradients) @ projection).max()))
        for noise in (0., 1/30):
            results = [minimax(q, design, noise) for q in values]
            idx = int(np.argmax([p["radius"] for p in results]))
            info["minimax_"+str(noise)] = dict(worst=results[idx], query=words[idx],
                    max_duality_gap=max(s["duality_gap"] for s in results))
        errors[name] = info
    return values, gradients, {"count":len(words), "fd_error":float(abs(finite-gradients).max()), "ports":errors}


def panel_rows(data, split, limit):
    persons = data[split + "_subject"]
    labs = data[split + "_activity"]
    ix = np.concatenate([np.flatnonzero((persons==s)&(labs==c))[:limit]
                          for s in np.unique(persons) for c in np.unique(labs)])
    x = np.concatenate([data[split+"_"+k][ix] for k in ("acc","gyro")], axis=-1)
    return x, labs[ix], persons[ix]


@torch.no_grad()
def traverse(cell, data):
    states, walls = [], []
    for batch in torch.tensor(data, dtype=torch.float64).split(32):
        row = cell.initial_state(len(batch))
        records, marks = [], []
        for frame in batch.unbind(1):
            row = cell.step(frame, row)
            records.append(torch.cat((row.refractory.unsqueeze(-1), row.active), dim=-1))
            marks.append(row.log_boundary)
        states.append(torch.stack(records, dim=1).numpy())
        walls.append(torch.stack(marks, dim=1).numpy())
    states = np.concatenate(states)
    assert abs(states.sum(-1)-1).max()<1.e-11
    return states, np.concatenate(walls)


def activity(f, test, y, truth, persons, development):
    fit = ~development
    f, test = [z.reshape(len(z),-1) for z in (f,test)]
    mean, sd = f[fit].mean(0), np.maximum(f[fit].std(0),.001)
    f, test = (f-mean)/sd,(test-mean)/sd
    classes = np.unique(y)
    target = np.eye(len(classes))[np.searchsorted(classes,y)]
    choices = []
    for alpha in (.01,1,100):
        model = Ridge(alpha=alpha).fit(f[fit],target[fit])
        mse = np.square(model.predict(f[development])-target[development]).mean()
        choices.append((mse,alpha,model))
    _,alpha,model=min(choices,key=lambda x:x[0])
    correct=classes[model.predict(test).argmax(1)]==truth
    by={str(s):float(correct[persons==s].mean()) for s in np.unique(persons)}
    return {"alpha":alpha,"test_subject_macro":float(np.mean(list(by.values()))),"subjects":by}


def run(panel):
    torch.set_num_threads(1)
    cell=sender(71)
    query=response_family(cell)
    ports=make_ports(cell,query)
    q,g,inside=physical(ports,query,schedules((-.45,-.2,.2,.45),(1,3,6,10)))
    _,_,outside=physical(ports,query,schedules((-.9,.9),(1,3,6,10)))
    with np.load(panel) as data:
        x,y,s=panel_rows(data,"train",5)
        xt,yt,t=panel_rows(data,"test",4)
    dev=np.isin(s,np.unique(s)[16:])
    mu=x[~dev].mean((0,1));sd=np.maximum(x[~dev].std((0,1)),1.e-6)
    result={"cohort_sha256":hashlib.sha256(panel.read_bytes()).hexdigest(),
            "counts":[int((~dev).sum()),int(dev.sum()),len(xt)],"within":inside,"beyond":outside,
            "raw_input":activity(x,xt,y,yt,t,dev),"seeds":{}}
    for seed in (71,137,263):
        cell=sender(seed); a,aw=traverse(cell,(x-mu)/sd); b,bw=traverse(cell,(xt-mu)/sd)
        probs=b.reshape(-1,b.shape[-1]); gold=probs@q.T
        record={}
        for name,design in ports.items():
            inv=np.linalg.pinv(design,rcond=1.e-13)
            values=probs@design[1:].T
            codes=np.rint(15*values).astype(np.uint8)
            stream=np.column_stack(((codes[:,0]<<4)|codes[:,1],codes[:,2]<<4)).astype(np.uint8)
            decoded=np.column_stack((stream[:,0]>>4,stream[:,0]&15,stream[:,1]>>4))
            assert np.array_equal(decoded,codes)
            def physical_read(v):
                return np.column_stack((np.ones(len(v)),v)) @ (q@inv).T
            def features(s,w):
                return np.concatenate((w[...,None],s@design[1:].T),axis=-1)
            record[name]={"prob_mae":float(abs(physical_read(values)-gold).mean()),
                          "four_bit_mae":float(abs(physical_read(decoded/15)-gold).mean()),
                          "gradient_mae":float(abs(probs@(g@inv@design-g).T).mean()),
                          "activity":activity(features(a,aw),features(b,bw),y,yt,t,dev)}
        record["wall_only"]=activity(aw,bw,y,yt,t,dev)
        record["full_state"]=activity(np.concatenate((aw[...,None],a),-1),
                    np.concatenate((bw[...,None],b),-1),y,yt,t,dev)
        result["seeds"][str(seed)]=record
    return result


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("cohort",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    args.output.write_text(json.dumps(run(args.cohort),indent=2,allow_nan=False)+"\n")
