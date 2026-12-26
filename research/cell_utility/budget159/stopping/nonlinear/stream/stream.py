"""Lock a two-source dictionary, play a later teacher, then measure transfer separately."""
from hashlib import sha256
from pathlib import Path
import json
import sys
from fractions import Fraction as F

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT), str(ROOT/"greedy"), str(ROOT/"memory"), str(ROOT/"paths")]
from cell import Cell, solve, moments, quantized
from history import expand
from sequence import fit
from replay import PIN, check, verified, sha, write
from replay_paths import path, pool, effect
from evaluate import compare

ARMS = ("linear","interaction","memory")
STUDY = "b0132b6f924cf8de8f01d67a931bf13a9321c1fed7accb6fee3c029e13b5b2f0"


def digest(a):
    return sha256(a.tobytes()).hexdigest()


def representations(panel, u, memory):
    x = expand(panel, "previous" if memory else "none")
    return np.column_stack([x,np.maximum(panel.x@u,0)]).astype(float)


def prior(folder, dom, reference):
    from compact import batch, features, identity
    from prefix import load
    candidates = load(folder/"taudata", dom, ("train",))
    source = candidates.subset((candidates.source < 2) & candidates.success)
    columns = features(source)
    check(identity(dom,columns) == reference["manifest"], "old-only projection")
    data = batch(source, columns)
    check(set(data.teacher)=={0,1} and len(data.y)==reference["prior_rows"], "old data")
    model, info = fit(data)
    arms, description = {}, {}
    for name in ARMS:
        memory = name=="memory"
        u = np.zeros((65,0)) if name=="linear" else model[1]
        x = representations(data, u, memory)
        m = Cell(x, data.y, data.actions, u, memory)
        if name=="linear":
            check(digest(m.beta)==reference["digest"]["prior"], "prior mismatch")
        description[name] = {"u": digest(u), "shape": list(m.beta.shape), "beta":digest(m.beta),
                             "ticks":digest(m.old), "old_rows":len(x)}
        arms[name] = m
    return columns, arms, {"columns":columns, "pairs":info["pairs"], "models":description}


def trial_groups(data, pred, subset):
    rows = []
    for g in np.unique(data.group):
        use = subset & (data.group==g)
        y = data.y[use]
        count = int(np.count_nonzero(y==0))
        row = [count,len(y)-count,[]]
        for col in pred.T:
            p = col[use]
            row[2].append([int(np.count_nonzero((p==y)&(p==0))),
                           int(np.count_nonzero((p==y)&(p!=0))),
                           int(np.count_nonzero((p==0)&(y!=0)))])
        rows.append(row)
    return rows


def detail(rows):
    gains = []
    for a,b,(old,new) in rows:
        gains.append(F(new[0]+new[1]-old[0]-old[1], a+b))
    avg = sum(gains)/len(gains)
    lower = (sum(gains)-max(gains))/(len(gains)-1)
    return {"gain":str(avg),"min_loo":str(lower),"worst":str(min(gains)),
            "wins":sum(v>0 for v in gains), "losses":sum(v<0 for v in gains),
            "passes":avg>0 and lower>0, "rows":rows}


def test_deletion(m, seq, keep, first):
    z = representations(seq, m.u, m.memory)
    def verify(mask):
        g,b = moments(z[mask], seq.y[mask], m.q)
        check(np.array_equal(m.g, m.base_g+g) and np.array_equal(m.b, m.base_b+b), "counts")
        exact = solve(m.base_g+g, m.base_b+b)
        check(np.array_equal(exact,m.beta), "readout")
    verify(keep)
    final = m.beta.copy()
    nbytes = sum(a.nbytes+b.nbytes for a,b in m.contributions.values())
    m.withdraw(first)
    verify(keep & (seq.group!=first))
    after = digest(m.beta)
    for k in list(m.contributions):
        m.withdraw(k)
    verify(np.zeros(len(keep),bool))
    check(np.array_equal(quantized(m.beta),m.old), "deletion")
    return final, {"task":first, "post":after, "restored":digest(m.beta), "local_matrices_bytes":nbytes}


def play(folder, dom, keyset, models, columns, peer):
    from compact import batch
    from prefix import load
    p = load(folder/"taudata",dom,("train",))
    p = p.subset(p.source == 2)
    seq = batch(p,columns)
    terminals = {}
    for g, n, ok in zip(p.group, p.trial, p.success, strict=True):
        check(terminals.setdefault((int(g),int(n)),bool(ok))==ok,"outcome")
    blocks = list(seq.blocks())
    check(len(blocks)==len(terminals)==4*len(set(seq.group)), "positions")
    restricted = keyset=="restricted"
    rows = {}
    learned = {}
    for name,m in models.items():
        pred = np.empty((len(seq.y), 2), dtype="<i8")
        original = m.beta.copy()
        keep = np.zeros(len(seq.y),dtype=bool)
        accepted = denied = ticks = changed = 0
        max_error = 0.
        for sl in blocks:
            group, attempt = int(seq.group[sl.start]), int(seq.trial[sl.start])
            key = (group,attempt)
            allow = not restricted or group%3!=0
            m.begin(key,allow)
            previous = digest(m.beta)
            for j in range(sl.start, sl.stop):
                pred[j] = m.predict(seq.x[j])
            check(digest(m.beta)==previous and (allow or not m.pending), "changed while active")
            success = terminals[key]
            permitted = success and allow
            labels = seq.y[sl] if permitted else None
            drift = m.settle(key,success,labels)
            if permitted:
                keep[sl] = True
                accepted += 1
                max_error = max(max_error,drift[0])
                ticks += drift[1]
                changed += int(drift[1]>0)
            else:
                denied += int(success and not allow)
                check(digest(m.beta)==previous and drift is None, "forbidden change")
            try:
                m.settle(key,success,labels)
            except ValueError:
                pass
            else:
                raise RuntimeError("accepted twice")
        check(len(m.seen) == len(blocks) and accepted>0, "loss of coverage")
        final, deletion = test_deletion(m,seq,keep,int(seq.group[np.flatnonzero(keep)[0]]))
        check(np.array_equal(m.beta,original),"not restored")
        learned[name]=(m, final)
        tr = {k:detail(trial_groups(seq,pred,mask)) for k,mask in
              (("all",np.ones(len(keep),bool)), ("first",seq.trial==0))}
        values = [{s.start:path(seq.y,y,s) for s in blocks} for y in pred.T]
        old, new = (pool(k.values()) for k in values)
        summary = {"trials":len(blocks), "observed":len(pred), "accepted":accepted, "denied":denied,
                   "added":int(keep.sum()), "beta":digest(final), "q24":digest(quantized(final)),
                   "predictions":digest(pred), "remove":deletion, "max_rls_error":max_error,
                   "rls_changed_steps":changed, "rls_changed_ticks":ticks, "macro":tr,
                   "old":old, "adaptive":new, "prefix":effect(blocks, seq.group, values[1], values[0]),
                   "passes":all(v["passes"] for v in tr.values())}
        if name=="linear":
            target = peer[keyset]
            check(target["q24"]==summary["q24"] and target["accepted_rows"]==summary["added"]
                  and target["denied_success"]==denied and target["accepted_trials"]==accepted
                  and all(target[k]==tr[k]["rows"] for k in tr), "independent linear playback")
        rows[name] = summary
    return rows, learned


def transfer(folder, dom, columns, learned):
    from prefix import load
    from compact import score, batch
    p = load(folder/"taudata",dom,("score",))
    seq = batch(p,columns)
    ok = {(t,g,n):bool(v) for t,g,n,v in zip(p.source,p.group,p.trial,p.success,strict=True)}
    examples = [s for s in seq.blocks() if ok[seq.teacher[s.start],seq.group[s.start],seq.trial[s.start]]]
    report = {}
    for name,(m, final) in learned.items():
        design = representations(seq,m.u,m.memory).astype(np.int64)
        pred = [(design @ q).argmax(axis=1) for q in (m.old,quantized(final))]
        scores = [score(seq,v) for v in pred]
        paths = [pool([path(seq.y,y,s) for s in examples]) for y in pred]
        report[name] = {"successful":paths,"old":scores[0],"new":scores[1], "vs":compare(seq,pred[1],pred[0]),
                        "no_regression":all(scores[0][k]<=scores[1][k] for k in ("old","new","o4"))}
    return report


def normal(value):
    return json.loads(json.dumps(value, allow_nan=False))


def run(mode, folder):
    ref = verified(folder)
    from prefix import DOMAINS
    check(mode in ("prior","play","transfer"),"stage")
    files = ("PLAN.md", "cell.py", "stream.py", "../greedy/sequence.py", "../interaction.py",
             "../replay.py", "../evaluate.py", "../memory/history.py", "../paths/replay_paths.py")
    prior_record = {"inputs":PIN, "code":{k:sha(HERE/k) for k in files}, "numpy":np.__version__}
    for dom in DOMAINS:
        _, _, prior_record[dom] = prior(folder, dom, ref[dom])
    if mode == "prior":
        write(folder/"stream_prior.json", prior_record)
        return
    check(normal(prior_record)==json.loads((HERE/"stream_prior.json").read_bytes()), "prior changed")
    reference = folder/"reference_attribution.json"
    check(sha(reference)==STUDY, "peer changed")
    observed = json.loads(reference.read_bytes())
    results = {"peer":STUDY, "prior":sha(HERE/"stream_prior.json")}
    candidates = {}
    for dom in DOMAINS:
        results[dom] = {}
        for variant in ("full","restricted"):
            cols, cells, _ = prior(folder, dom, ref[dom])
            stats, learned = play(folder, dom, variant, cells, cols, observed[dom])
            candidates[dom,variant] = (cols,learned)
            results[dom][variant] = stats
            print(dom, variant, [(k,round(float(F(v["macro"]["all"]["gain"]))*100,5),v["passes"])
                                 for k,v in stats.items()],flush=True)
    if mode=="play":
        write(folder/"stream_play.json", results)
        return
    check(normal(results)==json.loads((HERE/"stream_play.json").read_bytes()), "replay mismatch")
    final = {"source":sha(HERE/"stream_play.json")}
    for dom in DOMAINS:
        final[dom] = {k:transfer(folder,dom,*candidates[dom,k]) for k in ("full","restricted")}
    write(folder/"stream_transfer.json", final)


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]).resolve())
