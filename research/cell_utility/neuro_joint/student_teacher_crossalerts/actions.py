"""Precompute every legal response. Dispatch it when the last result in a batch arrives."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from prefix import encoded
from . import train
from ..student_teacher_crossturn import match_actions as prior

h,p,HOME = train.h,train.p,train.HOME
FILES = ("models.json","actions.py","score.py","test_score.py")


def seal(card):
    return sha256(json.dumps(card,sort_keys=True,separators=(",",":"),default=str).encode()).hexdigest()


def fixed():
    table = json.loads((HOME/"models.json").read_bytes())
    for key,digest in table["programs"].items():
        h.check(sha256((HOME/key).read_bytes()).hexdigest()==digest)
    h.check(sha256((h.HERE/"matched.json").read_bytes()).hexdigest()==table["base"])
    return table["tables"],{k:sha256((HOME/k).read_bytes()).hexdigest() for k in FILES}


def validate(base,target,new):
    past = p.cell.forecast(base["by_ordinal_and_owners"],target)
    for x,card in enumerate(new):
        for mode,members in p.GROUPS.items():
            if mode in p.BASELINES+p.TEACHERS or mode=="cycle":
                expected = past[x]["source" if mode=="cycle" else mode]
                h.check(tuple(expected)==tuple(card[k][0][0] for k in members))


def run(repo):
    tick = h.now()
    tables,programs = fixed()
    base,_,_,archive = prior.fixed()
    summaries,examples,policies = {},{},{}
    before = h.now()
    for d,cohorts in p.cohorts().items():
        block = {key:p.matrix(tables[key]) for key in cohorts}
        validate(base,d,block[cohorts[0]])
        policies[d] = block
    timing = dict(compilation=h.elapsed(before))
    for domain,items in policies.items():
        start = h.now()
        rows = [{key:matrix[x] for key,matrix in items.items()} for x in range(30)]
        codes = list(map(seal,rows))
        groups,meter = h.replay(repo,domain,False,rows.__getitem__)
        h.check(meter==archive["summary"][domain]["counts"])
        stream = sha256()
        episodes = []
        for n,(key,owner,jobs) in enumerate(groups):
            for t,job in enumerate(jobs):
                h.check(job is not None and len(job.actions)==len(job.prefix))
                for j,(x,event) in enumerate(job.prefix):
                    h.check(event is rows[x])
                    stream.update(encoded([n,t,j,x,codes[x]]))
                episodes.append((owner,t,key,job))
        summaries[domain] = dict(approved_sequenced=stream.hexdigest(),response_rows=codes,
            candidates=len(items)*len(p.ARM)*2,
            control_and_candidate_outputs=meter["forecasts"]*len(items)*(2*len(p.ARM)+3),
            labels=meter["forecasts"],frames=meter["frames"],bytes=meter["bytes"])
        examples[domain] = episodes
        timing[domain] = h.elapsed(start)
    timing["total"] = h.elapsed(tick)
    return dict(locks=programs,domains=summaries),examples,policies,timing


if __name__=="__main__":
    h.check(len(sys.argv)==3)
    data,_,_,runtime = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(runtime,sort_keys=True,indent=2),file=f)
    print(json.dumps(data,sort_keys=True,indent=2))
