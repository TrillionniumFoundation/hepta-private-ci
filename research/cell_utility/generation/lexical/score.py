"""Rebuild the frozen student, then score the separate task and teacher panel."""
from collections import Counter
import json
from pathlib import Path
import sys
from time import process_time_ns as clock

import numpy as np

import prefix
from ..data import require
from .fit import HERE, emit, fit_domain
from . import records, language, student

KN = ("kn75","kn75_half","kn90","kn90_half")
LOG2 = np.log(2.)


class Actions:
    def __init__(self, rows):
        self.rows = [r for r in rows if r.action is not None]
        self.group = np.array([r.task for r in self.rows])
        self.first = np.array([r.first for r in self.rows],bool)
        self.tool = np.array([bool(r.action) for r in self.rows])
        self.episode = np.array([r.trial for r in self.rows])
        self.count = np.bincount(self.group)
        self.x = np.c_[np.ones(len(self.rows)),np.array([r.state for r in self.rows],float)]

    def truth(self, actions):
        ids = {a:i for i,a in enumerate(actions)}
        return np.array([ids.get(r.action,-1) for r in self.rows])

    def reduce(self, hits):
        by_task = np.bincount(self.group,weights=hits) / self.count
        complete = np.bincount(self.episode,weights=1-hits)==0
        stats = dict(accuracy=float(by_task.mean()), hit=float(hits.sum()),
                     first=float(hits[self.first].sum()), tool=float(hits[self.tool].sum()),
                     complete=float(complete.sum()))
        return stats,by_task


def action_controls(rows, panel, labels):
    fit = Actions(rows)
    y = fit.truth(labels)
    matrix = fit.x.T @ fit.x + 4*np.eye(fit.x.shape[1])
    reg = np.linalg.solve(matrix,fit.x.T @ np.eye(len(labels))[y])
    def features(r):
        return (r.state[0],r.state[8:24],r.state[1:5])
    counts = Counter()
    for row,target in zip(fit.rows,y,strict=True):
        for j in range(4):
            counts[features(row)[:j],target] += 1
    def choose(row):
        p = np.full(len(labels),1/len(labels))
        for j in range(4):
            z = np.array([counts[features(row)[:j],i] for i in range(len(labels))])
            p = (z+8*p)/(8+z.sum())
        return int(p.argmax())
    return dict(always=np.zeros(len(panel.rows),np.int64),
                ridge=(panel.x@reg).argmax(1),
                hierarchical=np.array([choose(r) for r in panel.rows]))


class Words:
    def __init__(self, training_rows, train, rows, test):
        self.test = test
        self.weight = np.bincount(test.tasks,weights=test.size)
        known = {r.text for r in training_rows if r.text is not None}
        new = np.array([rows[i].text not in known for i in test.events])
        freq = np.fromiter((train.frequency[w] for w in test.parts),np.int64)
        self.groups = dict(unseen_reply=new[test.message], opening=(test.offset==0),
                           terminal=np.fromiter((w[-1]==256 for w in test.parts),bool),
                           absent=freq==0, rare=(freq>0)&(freq<=5), frequent=freq>5)
        require(np.array_equal(self.groups["terminal"].nonzero()[0],test.n.cumsum()-1),
                "terminal coverage")
        self.meta = dict(blocks=len(test.parts), unseen=int(new.sum()), symbols=int(test.size.sum()))
        require(np.all(self.weight>0),"missing test replies")

    def reduce(self, logp, outside=None, gate=None):
        require(len(logp)==len(self.test.parts) and np.isfinite(logp).all() and np.all(logp<1e-9),
                "invalid block score")
        bits = -logp/LOG2
        group = self.test.tasks[self.test.message]
        by_task = np.bincount(group,weights=bits)/self.weight
        stats = dict(language=float(by_task.mean()), micro=float(bits.sum()/self.weight.sum()))
        groups = dict(self.groups)
        if outside is not None:
            groups["oov"] = outside
        for name,mask in groups.items():
            if not mask.any():
                stats[name] = dict(blocks=0)
                continue
            n = int(self.test.length[mask].sum())
            stats[name] = dict(blocks=int(mask.sum()),symbols=n,
                               bits_per_block=float(bits[mask].mean()),
                               bits_per_symbol=float(bits[mask].sum()/n))
            if gate is not None:
                stats[name]["gate"] = float(gate[mask].mean())
        if gate is not None:
            stats["gate"] = float(gate.mean())
        return stats,by_task


def run_student(model, data, variant, test, train, kernel, logkn, rows, act, words):
    stream = student.infer(model,data,variant)
    p = next(stream)
    require(np.allclose(p.sum(1),1,atol=1e-10,rtol=0.), "action probabilities")
    hits = p.argmax(1)==data.labels.numpy()
    action_score, accuracy = act.reduce(hits)
    token = data.words.numpy()
    outside = token==data.nw
    q, gate = np.zeros(len(token)), np.empty(len(token))
    position, replies = 0, []
    for mass in stream:
        n = len(mass)
        require(np.allclose(mass.sum(1),1,atol=1e-10,rtol=0.), "word probabilities")
        ix = slice(position,position+n)
        q[ix] = np.where(outside[ix],0.,mass[np.arange(n),token[ix]])
        gate[ix] = mass[:,-1]
        for j in np.flatnonzero(test.offset[ix]==0):
            # Decode solely from the predicted mass and the frozen byte distribution.
            chosen = language.opening(train.vocab,mass[j],kernel)
            replies.append(chosen==test.parts[position+j])
        position += n
    require(position==len(token) and len(replies)==len(test.events), "complete replies")
    opening = np.zeros(len(rows),bool)
    opening[test.events] = replies
    first_reply = act.first & ~act.tool
    joint = hits & (act.tool | opening[data.actions.numpy()])
    action_score.update(opening_hits=int(sum(replies)),first_with_opening=int(joint[act.first].sum()),
                        first_reply_with_opening=int(joint[first_reply].sum()))
    logp = language.mix(logkn,q,gate)
    text_score, by_task = words.reduce(logp,outside,gate)
    require(np.allclose(logp[outside]-logkn[outside],np.log(gate[outside]),
                        rtol=1e-9,atol=1e-10), "escape accounting")
    return dict(**action_score,**text_score),accuracy,by_task


def average(values):
    if isinstance(values[0],dict):
        return {k:average([item[k] for item in values]) for k in values[0]}
    if all(isinstance(v,int) for v in values) and len(set(values))==1:
        return values[0]
    return float(np.mean(values))


def tests(domain, rates):
    comparisons = [("basic","language","joint",k) for k in (*KN,"block_count")]
    comparisons += [("basic","accuracy","joint",k) for k in ("hierarchical","ridge")]
    for metric in ("language","accuracy"):
        comparisons += [("source",metric,"joint",k) for k in ("pooled","sham")]
        comparisons += [("matched",metric,"matched",k) for k in ("gpt","claude")]
    require(len(comparisons)==15,"test family")
    paired = np.column_stack([(1 if m=="accuracy" else -1)*(rates[m][a]-rates[m][b])
                              for _,m,a,b in comparisons])
    n = len(paired)
    rng = np.random.default_rng(24122930+prefix.DOMAINS.index(domain))
    boot = np.empty((20000,len(comparisons)))
    for i in range(0,len(boot),200):
        boot[i:i+200] = paired[rng.integers(0,n,(200,n))].mean(axis=1)
    lo,hi = np.quantile(boot,[.025/30,1-.025/30],axis=0)
    output = []
    for j,(family,metric,student,baseline) in enumerate(comparisons):
        diff = paired[:,j]
        output.append(dict(family=family,metric=metric,student=student,baseline=baseline,
                           difference=float(diff.mean()),interval=[float(lo[j]),float(hi[j])],
                           wins=int((diff>0).sum()),ties=int((diff==0).sum()),
                           losses=int((diff<0).sum()),passed=bool(lo[j]>0)))
    verdict = {k:all(row["passed"] for row in output if row["family"]==k)
               for k in ("basic","source","matched")}
    return output,verdict


def evaluate(repo,domain,archive):
    start = clock()
    models,splits,roster = archive
    rows,_ = records.collect(repo,domain,False,roster)
    test = language.Text(rows)
    panel = Actions(rows)
    stats = records.describe(rows)
    stats["first_reply"] = int((panel.first & ~panel.tool).sum())
    stats["first_tool"] = int((panel.first & panel.tool).sum())
    require(len(panel.count)==(17,38)[prefix.DOMAINS.index(domain)] and
            np.all(np.bincount(panel.group[panel.first])==4),"all held tasks")
    rates = dict(accuracy={},language={})
    metrics, timings, missing = {},dict(input=clock()-start),{}
    published = json.loads((HERE.parent/"discount/results.json").read_text())
    reference = published["panels"][domain+"_o4"]["metrics"]
    for name,train_rows in splits.items():
        start = clock()
        train = language.Text(train_rows)
        table = language.fit(train.raw)
        actions = records.catalog(domain,train_rows)
        data = student.encode(rows,test,actions,train.vocab)
        missing[name] = int((data.labels<0).sum())
        kernel = language.kernel(table)
        if name=="full":
            words = Words(train_rows,train,rows,test)
            stats.update(words.meta)
            y = panel.truth(actions)
            for k,choice in action_controls(train_rows,panel,actions).items():
                metrics[k],rates["accuracy"][k] = panel.reduce(choice==y)
        scores = dict(language.rates(table,test,name=="full"))
        if name=="full":
            for k,value in scores.items():
                metrics[k],rates["language"][k] = words.reduce(value)
                external = k.replace("kn75","KN").replace("kn90","KN90")
                require(abs(metrics[k]["language"]-reference[external]["macro"])<1e-9,
                        "published word loss")
            require(set(scores)==set(KN),"all KN baselines")
            count_score = language.counts(train,test,scores["kn90_half"])
            metrics["block_count"],rates["language"]["block_count"] = words.reduce(count_score)
        timings[name+"_setup"] = clock()-start
        for variant in student.CANDIDATES[name]:
            start = clock()
            runs = [run_student(model,data,variant,test,train,kernel,scores["kn90_half"],
                                rows,panel,words) for model in models[variant]]
            outcomes,accuracy,text = zip(*runs,strict=True)
            metrics[variant] = average(outcomes)
            metrics[variant]["seeds"] = [{k:m[k] for k in ("language","accuracy","opening_hits",
                                        "first_with_opening")} for m in outcomes]
            rates["accuracy"][variant] = np.mean(accuracy,axis=0)
            rates["language"][variant] = np.mean(text,axis=0)
            timings[variant] = clock()-start
            print(domain,variant,"inference_cpu_s",round(timings[variant]*1e-9,2),
                  file=sys.stderr,flush=True)
        kernel.cache_clear()
        del data,train,table,kernel
    comparisons,verdict = tests(domain,rates)
    return dict(panel=stats,unknown_actions=missing,metrics=metrics,
                tests=comparisons,passed=verdict),timings


def main(repo,domains):
    lock = json.loads((HERE/"lock.json").read_text())
    result = {}
    for domain in domains:
        manifest,fit_cpu,archive = fit_domain(repo,domain)
        require(manifest==lock[domain], "model lock changed")
        result[domain],score_cpu = evaluate(repo,domain,archive)
        print(json.dumps(dict(domain=domain,train_ns=fit_cpu,evaluate_ns=score_cpu),
                         sort_keys=True),file=sys.stderr,flush=True)
    emit(result)


if __name__=="__main__":
    student.configure()
    main(Path(sys.argv[1]),sys.argv[2:] or prefix.DOMAINS)
