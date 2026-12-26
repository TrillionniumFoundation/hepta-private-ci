"""Four balanced blocks for CPU and wall-clock comparisons. Run twice in fresh processes."""
from time import process_time_ns,perf_counter_ns
from hashlib import sha256
import os
import numpy as np
from ...dominance.replay import models
from ...reproduce import read,require
from ...shared.train import parse,save
from ..forest import HERE
from ..inverse.native import timed
from ..incremental.run import inputs,incremental,apply
from ..scan import best
from . import matrix as f
from .envelope import certify

ORDERS = ("ABDC","BCAD","CDBA","DACB")


def warm():
    import torch as t
    t.set_num_threads(1)
    data = f.tensor((np.eye(3),np.array([0.,1.,2.]),np.arange(3.)))
    z = t.zeros(3,dtype=t.float64,requires_grad=True)
    opt = t.optim.Adam([z],lr=.1)
    for flag in (True,False):
        f.step(t,data,z,opt,flag)
    return t


def total(*rows):
    return {k:sum(row[k] for row in rows) for k in ("cpu_ns","wall_ns")}


def train(t,method,batches,summary):
    keys = list(batches)
    if method=="A":
        (boxes,_),prep = timed(lambda:incremental(batches,summary))
        key,fit = timed(lambda:best(list(boxes.items())))
        return dict(word=key),dict(convert=prep,fit=fit),boxes
    if method=="B":
        data,prep = timed(lambda:f.dense(batches))
        def trial():
            scores = f.pure(*data)
            return keys[int(scores.argmax())],scores
        (key,scores),fit = timed(trial)
        return dict(word=key),dict(convert=prep,fit=fit),scores
    data,prep = timed(lambda:f.tensor(f.dense(batches)))
    first = {}
    def snap():
        first.update(cpu_ns=process_time_ns()-cpu,wall_ns=perf_counter_ns()-wall)
    cpu,wall = process_time_ns(),perf_counter_ns()
    (history,values),fit = timed(lambda:f.learn(t,data,method=="C",snap))
    return (dict(word=keys[history["256"]["level"]],first=keys[history["1"]["level"]],path=history),
            dict(convert=prep,fit=fit,through_first=first),values)


def check(batches,data,records):
    boxes = data["A"]
    keys = list(boxes)
    truth = np.array([float(box["J"][0]) for box in boxes.values()])
    err = float(np.max(np.abs(truth-data["B"])))
    require(err<1e-11,"dense vs reference")
    i,j = sorted(range(len(keys)),key=lambda k:-truth[k])[:2]
    optimum = boxes[keys[i]]["J"]
    second = max(box["J"][1] for k,box in boxes.items() if k!=keys[i])
    require(keys[i]==records["A"]["word"] and optimum[0]>second,"resolved maximum")
    cert = {}
    for m in ("C","D"):
        cert[m] = {}
        for n,w in data[m].items():
            estimate = records[m]["path"][str(n)]["score"]
            cert[m][str(n)] = certify(batches,boxes,w,estimate)
    diff = max(float(np.max(np.abs(w-data["D"][n]))) for n,w in data["C"].items())
    return dict(maximum=list(map(str,optimum)),runner_up=keys[j],margin_at_least=str(optimum[0]-second),
                pure_float_error=err,probability_error=diff,mixtures=cert)


def evaluate(a,t,assets,reverse):
    summary = assets[7].w.summary
    old = read(HERE,"training.json")
    word = old["controls"]["free"]
    prior = old["archive"][str(word)]
    expected = {k:prior[k] for k in ("trace","archive")}
    batches,common = timed(lambda:inputs(a,assets))
    require(len(batches)==490 and sum(map(len,batches.values()))==745,"input count")
    records,raw,blocks = {},{},[]
    orders = [s[::-1] for s in reversed(ORDERS)] if reverse else ORDERS
    for order in orders:
        clocks = {}
        for method in order:
            result,clock,work = train(t,method,batches,summary)
            for tag in ("word","first"):
                if tag not in result:
                    continue
                model,cost = timed(lambda:apply(a,assets,{tag:result[tag]})[tag])
                end = tag=="word"
                clock["save" if end else "first_save"] = cost
                clock["total" if end else "first_total"] = total(
                    common,clock["convert"],clock["fit" if end else "through_first"],cost)
                result[tag+"_material"] = model
                result[tag+"_matched"] = result[tag]==word and model==expected
            require(method not in records or records[method]==result,"repeated fit")
            records[method],raw[method],clocks[method] = result,work,clock
            print(order,method,result["word"],result["word_matched"],clock["total"],flush=True)
        blocks.append(dict(order=order,clocks=clocks))
    require(records["A"]["word_matched"],"reference archive")
    checks,verification = timed(lambda:check(batches,raw,records))
    result = dict(records=records,checks=checks,training=sha256((HERE/"training.json").read_bytes()).hexdigest(),
                  torch=str(t.__version__),numpy=np.__version__,threads=t.get_num_threads(),
                  levels=len(batches),worlds=len(batches[0]),unseen=0)
    return result,dict(reverse=reverse,inputs=common,blocks=blocks,certificates=verification)


if __name__=="__main__":
    a = parse()
    t,setup = timed(warm)
    def run():
        with models(a) as (assets,_):
            return evaluate(a,t,assets,os.environ["ORDER"]=="reverse")
    (r,c),overall = timed(run)
    save(a.out,"results.json",r)
    save(a.out,"times.json",dict(c,overall_excluding_warm=overall,warm=setup))
