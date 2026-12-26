"""Read demonstration teachers only. Freeze student, calibration and count layout."""
from dataclasses import dataclass
import json
from pathlib import Path
import sys
from time import process_time_ns as clock

import numpy as np

from ...data import require
from .. import language,student
from ..fit import digest,emit
from . import corpus,weights

HERE = Path(__file__).resolve().parent


def design(data):
    return np.c_[np.ones(len(data.actions)),data.x.numpy()[data.actions.numpy()]]


def ridge_fit(data):
    require(np.all(data.labels.numpy()>=0),"training actions")
    x = design(data)
    y = np.eye(data.na)[data.labels.numpy()]
    return np.linalg.solve(x.T@x+4*np.eye(x.shape[1]),x.T@y)


def ridge_scores(data,params):
    logits = 5.*(design(data)@params)
    p = np.exp(logits-logits.max(1,keepdims=True))
    return p/p.sum(1,keepdims=True)


def outputs(model,data,text,prior):
    stream = student.infer(model,data,"joint")
    actions = next(stream)
    target = data.words.numpy()
    gate = np.empty(len(target))
    q = np.zeros(len(target))
    initial = []
    i = 0
    for p in stream:
        ix = slice(i,i+len(p))
        initial.append(p[text.offset[ix]==0])
        gate[ix] = p[:,-1]
        q[ix] = np.where(target[ix]==data.nw,0.,p[np.arange(len(p)),target[ix]])
        i += len(p)
    opening = np.vstack(initial)
    require(i==len(target) and len(opening)==len(text.events),"full lexical scoring")
    return language.mix(prior,q,gate),gate,actions,opening


@dataclass(repr=False)
class Frozen:
    roster: list
    mapping: dict
    catalog: list
    source: language.Text
    kn: dict
    ridge: np.ndarray
    nets: list
    coefficients: list


def prepare(repo):
    start = clock()
    episodes,meta,roster = corpus.stage(repo,"fit")
    mapping = corpus.first_map(episodes)
    fit,_ = corpus.encode(episodes,meta,mapping)
    del episodes
    tuning,summary,_ = corpus.stage(repo,"calibrate",roster)
    validation,_ = corpus.encode(tuning,summary,mapping)
    del tuning
    train = language.Text(fit)
    held = language.Text(validation)
    catalog = [()]+sorted({r.action for r in fit if r.action})
    learn = student.encode(fit,train,catalog,train.vocab)
    check = student.encode(validation,held,catalog,train.vocab)
    times = dict(read_encode_ns=clock()-start)
    start = clock()
    priors = language.crossfit(train)
    table = language.fit(train.raw)
    prior = dict(language.rates(table,held,False))["kn90_half"]
    ridge = ridge_fit(learn)
    r = ridge_scores(check,ridge)
    times["counts_ridge_ns"] = clock()-start
    def teacher_coverage(rows):
        tasks = [{r.task for r in rows if r.teacher==i} for i in range(2)]
        return dict(both=len(tasks[0]&tasks[1]),any=len(tasks[0]|tasks[1]))
    lock = dict(fit=meta,calibration=summary,fit_tasks=teacher_coverage(fit),
                calibration_tasks=teacher_coverage(validation),
                training_digest=digest([train.raw,learn.x.numpy(),learn.labels.numpy(),learn.tag.numpy(),
                                        priors,ridge]),
                calibration_digest=digest([held.raw,check.x.numpy(),check.labels.numpy(),
                                           check.tag.numpy(),prior,r]),
                calibration_unknown=int((check.labels<0).sum()),
                catalog=learn.na,known_history=len(mapping),vocab=learn.nw,
                kn_bytes=language.kn.layout_size(table),ridge_bytes=ridge.nbytes,
                steps=learn.steps,word_draws=learn.steps*1024,action_draws=learn.steps*128,
                blocks=len(train.parts),calibration_blocks=len(held.parts),runs=[])
    networks,coefficients = [],[]
    times.update(train_ns=[],calibrate_ns=[])
    for seed in student.SEEDS:
        start = clock()
        net = student.train(learn,"joint",seed,priors)
        times["train_ns"].append(clock()-start)
        start = clock()
        lognet,gate,actions,_ = outputs(net,check,held,prior)
        fitted = weights.fit(validation,check,held,prior,lognet,gate,r,actions)
        times["calibrate_ns"].append(clock()-start)
        lock["parameters"] = sum(p.numel() for p in net.parameters())
        lock["runs"].append(dict(seed=seed,weights=fitted,
                            parameters=digest([p.detach().numpy() for p in net.parameters()])))
        networks.append(net)
        coefficients.append(fitted)
        print("trained and calibrated",seed,file=sys.stderr,flush=True)
    return lock,times,Frozen(roster,mapping,catalog,train,table,ridge,networks,coefficients)


if __name__=="__main__":
    student.configure()
    lock,timing,_ = prepare(Path(sys.argv[1]))
    print(json.dumps(timing,sort_keys=True),file=sys.stderr)
    emit(lock)
