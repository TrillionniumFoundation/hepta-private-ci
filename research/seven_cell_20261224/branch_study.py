"""Evaluate a conditional binary cell across whole held-out simulation tasks."""
from collections import Counter
from fractions import Fraction
import gzip
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

from action_study import DATA, projection, read
from branch_model import Branch, DEPTH, NAMES, Q, Tree, ensure, route

HERE = Path(__file__).resolve().parent
BASE = "b49fcf209b0a87eeda306d49cbab4fd17df00ab6edd5d8893012bb8ca252e139"


def compress(groups):
    # Sorted paths allow storage without messages, task IDs, names or order within task.
    obs = []
    for records in groups.values():
        c = Counter(route(x) for x,_ in records)
        s = Counter(route(x) for x,y in records if y)
        obs.append([(p,n,s[p]) for p,n in sorted(c.items())])
    return obs


def restore(tree):
    b = Tree()
    serialized = json.dumps([(p,n,s) for p,(n,s) in sorted(tree.data.items()) if len(p)==DEPTH])
    for p,n,s in json.loads(serialized):
        b.add(tuple(p),n,s)
    ensure(b.data==tree.data and b.edges==tree.edges and b.evidence()==tree.evidence(),
           "lossless restoration from leaf counts")
    return b


def predict(tree, task, kernel):
    tree.evidence()
    # No outcome or count enters the route. Opening an unseen path leaves stored state unchanged.
    return [tree.predict(path,kernel) for path,_,_ in task]


def study(obs, baseline, lib, replay):
    tree = Tree()
    kernel = Branch(lib)
    counts = []
    code = []
    errs = [0.,0.]
    digest = sha256()
    marginal, joint = 0.,0.
    initial = 0.
    for task in obs:
        prev = tree.data.copy()
        block = predict(tree, task, kernel)
        ensure(tree.data==prev, "prediction should not change counts")
        if replay:
            flipped = [(p,n,n-s) for p,n,s in task]
            ensure(predict(tree,flipped,kernel)==block, "current label changed current outputs")
        digest.update(json.dumps([r[0] for r in block],separators=(",",":")).encode())
        loss = [0]*len(NAMES)
        for (p,n,s),(out,err,real) in zip(task,block,strict=True):
            ensure(0<real<1,"finite code lengths")
            marginal -= s*math.log(real)+(n-s)*math.log1p(-real)
            errs = [max(a,b) for a,b in zip(errs,err)]
            for j,u in enumerate(out):
                loss[j] += (n-s)*u*u+s*(Q-u)**2
        # Apply the complete feedback only after recording all predictions.
        for p,n,s in task:
            tree.add(p,n,s)
        loge,best = tree.evidence()
        joint += initial-loge
        initial = loge
        counts.append(sum(n for _,n,_ in task))
        code.append(loss)
        if replay and len(counts)==57:
            tree = restore(tree)
    ensure(len(counts)==114 and sum(counts)==baseline["steps"], "roster")
    ensure(abs(joint+loge)<1e-8 and joint<=-best+1e-8, "code bound")
    visited = sum(map(len,obs))
    calls = (2*DEPTH+1)*visited
    ensure(kernel.calls==calls*(1+int(replay)), "native calls")
    score = {}
    for j,name in enumerate(NAMES):
        v = sum(Fraction(c[j], n*Q**2) for c,n in zip(code,counts))/len(counts)
        total = sum(r[j] for r in code)
        score[name] = dict(task=float(v),step=total/(Q**2*sum(counts)),step_q44=total)
    v = score["mixture"]["task"]
    margins = {k:baseline["scores"][k]["task_brier"]-v for k in ("ridge","role_ridge")}
    return dict(scores=score,primary_margin=margins,passed=all(m>0 for m in margins.values()),
                tasks=len(counts),steps=sum(counts),nodes=len(tree.data),node_bytes=8*len(tree.data),
                leaves=sum(len(p)==DEPTH for p in tree.data),active_task_paths=visited,
                calls_per_run=calls,digest=digest.hexdigest(),max_error=dict(mixture=errs[0],shrink=errs[1]),
                log_score_nats=dict(joint=joint,marginal=marginal,gap=marginal-joint,
                                    best_coded_pruning=-best))


def unpack(data):
    return {k:[[(tuple(table["paths"][i]),n,s) for i,n,s in row] for row in table["tasks"]]
            for k,table in json.loads(data).items()}


def pack(obs):
    paths = sorted({p for task in obs for p,_,_ in task})
    index = {p:i for i,p in enumerate(paths)}
    return dict(paths=paths,tasks=[[(index[p],n,s) for p,n,s in row] for row in obs])


def baseline():
    raw = (HERE/"action_score.json").read_bytes()
    ensure(sha256(raw).hexdigest()==BASE,"same initial results")
    return json.loads(raw)["teachers"]


def main(folder, ref, lib, dest):
    base = baseline()
    source = projection(ref)
    summary, tables = {}, {}
    for entry in DATA:
        key = entry[-1].split("-")[0]
        groups, stamp = read(folder,entry,source)
        ensure(stamp==base[key]["source"],"source consistency")
        obs = compress(groups)
        a = study(obs,base[key],lib,False)
        b = study(obs,base[key],lib,True)
        ensure(a==b,"recovery at task 57 and intervention")
        print(key,a["nodes"],a["leaves"],a["primary_margin"],flush=True)
        tables[key] = pack(obs)
        summary[key] = a
    data = json.dumps(tables,sort_keys=True,separators=(",",":")).encode()
    report = dict(panels=summary, tables_sha256=sha256(data).hexdigest(),
                  passed=all(s["passed"] for s in summary.values()),
                  resume_after=57,label_intervention_tasks=sum(s["tasks"] for s in summary.values()))
    dest.mkdir()
    (dest/"branch_tables.json.gz").write_bytes(gzip.compress(data,mtime=0))
    (dest/"branch_score.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
