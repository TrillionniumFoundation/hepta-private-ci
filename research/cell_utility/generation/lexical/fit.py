"""Run with one CPU thread. Derive the training lock before evaluation."""
import hashlib
import json
from pathlib import Path
import sys
from time import process_time_ns as clock

import numpy as np

import prefix
from ..data import require
from . import records, language, student

HERE = Path(__file__).resolve().parent


def digest(arrays):
    stamp = hashlib.sha256()
    for item in arrays:
        a = np.ascontiguousarray(item)
        stamp.update(str((a.shape,str(a.dtype))).encode())
        stamp.update(a.tobytes())
    return stamp.hexdigest()


def fit_domain(repo,domain):
    start = clock()
    events,roster = records.collect(repo,domain,True)
    profile = json.loads((HERE.parent / "teachers/profile.json").read_text())[domain]
    for i,source in enumerate(records.SOURCES):
        one = records.describe([row for row in events if row.teacher==i])
        require(one["symbols"]==profile["targets"][i] and
                one["replies"]==profile["teachers"][i]["replies"], "historical text projection")
    splits = records.subsets(domain,events)
    manifest,models,elapsed = {},{},dict(input=clock()-start)
    for name,rows in splits.items():
        begin = clock()
        text = language.Text(rows)
        actions = records.catalog(domain,rows)
        data = student.encode(rows,text,actions,text.vocab,records.shuffle_sources(domain,rows))
        digest_inputs = digest([text.raw, data.actions.numpy(),data.labels.numpy(),
                               data.tag.numpy(),data.sham.numpy(),data.x.numpy()])
        prior = language.crossfit(text)
        elapsed[name+"_setup"] = clock()-begin
        detail = records.describe(rows)
        detail.update(words=len(text.parts), vocab=data.nw, catalog=data.na, steps=data.steps,
                      draws=dict(words=1024*data.steps, actions=128*data.steps),
                      events_by_teacher=[records.describe([r for r in rows if r.teacher==i])
                                       for i in range(2)],
                      input_digest=digest_inputs, prior_digest=digest([prior]), weights={})
        for variant in student.CANDIDATES[name]:
            runs = []
            detail["weights"][variant],elapsed[variant] = [],[]
            for seed in student.SEEDS:
                a = clock()
                model = student.train(data,variant,seed,prior)
                elapsed[variant].append(clock()-a)
                detail["parameters"] = sum(v.numel() for v in model.parameters())
                detail["weights"][variant].append(digest([
                    p.detach().numpy() for p in model.parameters()]))
                runs.append(model)
                print(domain,variant,seed,"cpu_s",round(elapsed[variant][-1]*1e-9,2),
                      file=sys.stderr,flush=True)
            models[variant] = runs
        manifest[name] = detail
        del text, data, prior
    return manifest,elapsed,(models,splits,roster)


def emit(obj):
    print(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False))


if __name__=="__main__":
    student.configure()
    domains = sys.argv[2:] or prefix.DOMAINS
    manifest = {}
    for domain in domains:
        manifest[domain],timing,_ = fit_domain(Path(sys.argv[1]),domain)
        print(json.dumps(timing,sort_keys=True),file=sys.stderr,flush=True)
    emit(manifest)
