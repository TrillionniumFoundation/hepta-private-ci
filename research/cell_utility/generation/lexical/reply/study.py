"""Rebuild only the locked parents. Output summaries and timing separately."""
import json
from pathlib import Path
import sys
from time import process_time_ns as clock

import numpy as np

import prefix
from ...data import require
from .. import records, language, student
from ..fit import digest, emit, HERE
from ..score import Words, average
from .online import sequential, fixed, verify, compare

PARENTS = {"A":("kn90_half","joint"),"B":("gpt","claude")}


def locked_models(domain,rows,name,lock):
    variant = "joint" if name=="full" else name
    start = clock()
    text = language.Text(rows)
    actions = records.catalog(domain,rows)
    data = student.encode(rows,text,actions,text.vocab,records.shuffle_sources(domain,rows))
    actual = digest([text.raw,data.actions.numpy(),data.labels.numpy(),
                     data.tag.numpy(),data.sham.numpy(),data.x.numpy()])
    require(actual==lock["input_digest"],"training input")
    prior = language.crossfit(text)
    require(digest([prior])==lock["prior_digest"],"training prior")
    timing = dict(train_setup_ns=clock()-start,fits_ns=[])
    models = []
    for seed,expected in zip(student.SEEDS,lock["weights"][variant],strict=True):
        start = clock()
        model = student.train(data,variant,seed,prior)
        timing["fits_ns"].append(clock()-start)
        require(digest([p.detach().numpy() for p in model.parameters()])==expected,"parent state")
        models.append(model)
    return models,timing


def score_head(model,data,variant,prior):
    stream = student.infer(model,data,variant)
    # The existing inference interface emits the action probabilities first.
    next(stream)
    token = data.words.numpy()
    out = np.empty(len(token))
    i = 0
    for mass in stream:
        ix = slice(i,i+len(mass))
        q = mass[np.arange(len(mass)),token[ix]]
        q[token[ix]==data.nw] = 0.
        out[ix] = language.mix(prior[ix],q,mass[:,-1])
        i += len(mass)
    require(i==len(out),"all lexical blocks")
    return out


def score_parents(domain,splits,models,rows):
    t = clock()
    test = language.Text(rows)
    costs = dict(test_projection_ns=clock()-t)
    logp, sizes = {},{}
    for name,networks in models.items():
        variant = "joint" if name=="full" else name
        timing = costs[variant] = {}
        t = clock()
        source = splits[name]
        train = language.Text(source)
        timing["train_projection_ns"] = clock()-t
        if name=="full":
            words = Words(source,train,rows,test)
        t = clock()
        table = language.fit(train.raw)
        timing["build_kn_ns"] = clock()-t
        t = clock()
        prior = dict(language.rates(table,test,False))["kn90_half"]
        timing["kn_scoring_ns"] = clock()-t
        if name=="full":
            logp["kn90_half"] = [prior]*len(networks)
        t = clock()
        data = student.encode(rows,test,records.catalog(domain,source),train.vocab)
        timing["context_ns"] = clock()-t
        sizes[variant] = dict(kn_bytes=language.kn.layout_size(table),
                              parameter_bytes=sum(x.numel()*x.element_size() for x in networks[0].parameters()),
                              vocabulary_symbols=sum(len(w) for w in train.vocab))
        logp[variant] = []
        timing["network_ns"] = []
        for net in networks:
            t = clock()
            logp[variant].append(score_head(net,data,variant,prior))
            timing["network_ns"].append(clock()-t)
        del data,train,table
    return logp,words,sizes,costs


def participants(pair,logp,words,published):
    names = PARENTS[pair]
    metrics = {k:[] for k in ("left","right","fixed","online")}
    task = {k:[] for k in metrics}
    costs = dict(fixed_ns=[],online_ns=[])
    proof = []
    test = words.test
    for j,(a,b) in enumerate(zip(*(logp[k] for k in names),strict=True)):
        start = clock()
        static = fixed(a,b)
        costs["fixed_ns"].append(clock()-start)
        start = clock()
        mix,weight = sequential(a,b,test.n)
        costs["online_ns"].append(clock()-start)
        first = test.offset==0
        require(np.all(weight[first]==.5) and np.allclose(static[first],mix[first],rtol=0.,atol=1e-12),
                "first-block reset")
        detail = verify(a,b,mix,test.n,test.tasks,test.size)
        detail["mean_right"] = float(weight.mean())
        detail["right_after_first"] = float(weight[~first].mean())
        proof.append(detail)
        for name,scores in zip(metrics,(a,b,static,mix),strict=True):
            summary,by_task = words.reduce(scores)
            metrics[name].append(summary)
            task[name].append(by_task)
            if name in ("left","right"):
                parent = published[names[int(name=="right")]]
                reference = parent["seeds"][j] if "seeds" in parent else parent
                require(abs(summary["language"]-reference["language"])<1.e-9,
                        "published parent loss")
    means = {k:average(v) for k,v in metrics.items()}
    for k in means:
        means[k]["seeds"] = [s["language"] for s in metrics[k]]
    rates = {k:np.mean(v,axis=0) for k,v in task.items()}
    return dict(parents=names,metrics=means,decomposition=average(proof),
                worst_identity_error=max(z["max_error_bits"] for z in proof)),rates,costs


def evaluate(repo,domain):
    t = clock()
    lock = json.loads((HERE/"lock.json").read_text())[domain]
    published = json.loads((HERE/"results.json").read_text())[domain]["metrics"]
    training,roster = records.collect(repo,domain,True)
    splits = records.subsets(domain,training)
    costs = dict(collect_train_ns=clock()-t)
    models = {}
    for k in ("full","gpt","claude"):
        models[k],costs[k] = locked_models(domain,splits[k],k,lock[k])
        print(domain,k,"parameters match",file=sys.stderr,flush=True)
    t = clock()
    rows,_ = records.collect(repo,domain,False,roster)
    costs["collect_test_ns"] = clock()-t
    logp,words,sizes,costs["scoring"] = score_parents(domain,splits,models,rows)
    pairs,rates = {},{}
    for pair in PARENTS:
        pairs[pair],rates[pair],costs[pair] = participants(pair,logp,words,published)
    tests = compare(rates,prefix.DOMAINS.index(domain))
    for pair,item in pairs.items():
        item["tests"] = tests[pair]
        item["beats_both"] = all(tests[pair][k]["passed"] for k in ("left","right"))
        item["beats_all"] = item["beats_both"] and tests[pair]["fixed"]["passed"]
    return dict(pairs=pairs,storage=sizes,prior_controls={
        k:published[k]["language"] for k in ("mixed","matched","joint","block_count")}),costs


if __name__=="__main__":
    student.configure()
    data = {}
    for domain in (sys.argv[2:] or prefix.DOMAINS):
        data[domain],costs = evaluate(Path(sys.argv[1]),domain)
        print(json.dumps({domain:costs},sort_keys=True),file=sys.stderr,flush=True)
    emit(data)
