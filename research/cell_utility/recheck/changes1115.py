"""Reconcile both Git snapshots, original source tables, HIA counts, and public marginal record."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
OLD = ("claude", "gpt", "mini", "o4")
PEER = "dc6f34ed"


def need(ok, msg="changed study result"):
    if not ok:
        raise ValueError(msg)


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), "--no-lazy-fetch", *args])


def changes(repo, table, ours):
    summaries = {}
    documents = {}
    for k, (before, after) in table.items():
        need(after.startswith(k))
        raw = git(repo, "diff-tree", "--no-renames", "-r", before, after)
        info = Counter()
        digest = sha256()
        for rec in raw.splitlines():
            meta, path = rec.split(b"\t", 1)
            name = path.decode()
            info["paths"] += 1
            state = meta.split()[4].decode()
            need(state in ("M","D","A"))
            info[state] += 1
            if k == ours or state == "D":
                continue
            content = git(repo, "cat-file", "blob", meta.split()[3].decode())
            info["read"] += 1
            info["bytes"] += len(content)
            digest.update(rec+b"\0"+sha256(content).digest())
            if name.endswith(".json"):
                try:
                    documents[k, name] = json.loads(content)
                    info["json"] += 1
                except (ValueError, UnicodeError):
                    info["invalid_json"] += 1
        summaries[k] = {**info, "objects": digest.hexdigest(), "delta": sha256(raw).hexdigest()}
    return summaries, documents


def mean(v):
    return sum(v, F())/len(v)


def pct(v):
    return round(float(v*100), 6)


def columns(rows, n):
    quality = [[] for _ in range(n)]
    for a, b, hits in rows:
        need(len(hits) == n and a+b > 0)
        for j, (direct, tool, miss) in enumerate(hits):
            need(0 <= direct <= a and 0 <= miss <= b and 0 <= tool <= b-miss)
            quality[j].append(F(direct+tool, a+b))
    return quality


def transition(rows, stated):
    old, trained = columns(rows, 2)
    delta = [b-a for a,b in zip(old, trained, strict=True)]
    observe = dict(gain_pp=pct(mean(delta)), wins=sum(z>0 for z in delta),
                   losses=sum(z<0 for z in delta), min_task_pp=pct(min(delta)),
                   min_delete_one_pp=pct((sum(delta)-max(delta))/(len(delta)-1)))
    need(stated == observe, str((stated, observe)))
    return pct(mean(old)), pct(mean(trained))


def reconcile(a, public, seq):
    output = {}
    for mode, label in (("full","granted"), ("restricted","subset")):
        records, written = a[mode], public[label]
        old, current = transition(records["all"], written["all"])
        transition(records["first"], written["first"])
        total = sum(x+y for x,y,_ in records["all"])
        need((written["rows"], written["old_pct"], written["updated_pct"]) == (total, old, current))
        output[mode] = dict(trials=records["attempts"], accepted=records["accepted_trials"],
                            rows=records["accepted_rows"], gain=written["all"]["gain_pp"],
                            worst=written["all"]["min_task_pp"], first=written["first"]["gain_pp"])
    scores = [columns(a["coalitions"][name], 8) for name in OLD]
    value = [mean([mean(q[i]) for q in scores]) for i in range(8)]
    need(public["quality"]["values_pct"] == list(map(pct, value)))
    effects = {}
    for j, who in enumerate(OLD[:3]):
        bit = 1 << j
        diff = [(i, value[i|bit]-value[i]) for i in range(8) if not i&bit]
        claim = public["quality"]["sources"][who]
        need(claim["marginals_pp"] == {str(i):pct(z) for i,z in diff})
        contribution = sum(z/(6 if i.bit_count()==1 else 3) for i,z in diff)
        need(pct(contribution) == claim["shapley_pp"])
        effects[who] = contribution
    need(sum(effects.values()) == value[-1]-value[0])
    output["shapley_pp"] = {k:pct(z) for k,z in effects.items()}
    output["over_best_single_pp"] = pct(value[-1]-max(value[i] for i in (1,2,4)))
    need(output["over_best_single_pp"] == public["quality"]["full_over_best_single_pp"])
    output["sequence"] = {}
    for model, tbl in seq["sequence"].items():
        for mode in ("all","successful"):
            for key, v in tbl["pooled"][mode].items():
                if key != "mean_fraction":
                    need(v == sum(tbl[who][mode][key] for who in OLD))
        output["sequence"][model] = tbl["pooled"]["successful"]
    return output


def run(hepta, chain):
    refs = json.loads((HERE/"changes1115_refs.json").read_bytes())
    h, data = changes(hepta, refs["hepta"], "f8ba224d")
    c, bridge = changes(chain, refs["chain"], "5887050e")
    def get(k, suffix):
        row, = [v for (key, name),v in data.items() if key==k and name.endswith("/"+suffix)]
        return row

    record = bridge["984e9c48", "qualification/cell-routing-20261226/marginal.json"]
    need(record["eligible_for_payment"] is False and record["independent_challenge"] is False)
    r = {"hepta": h, "chain": c, "public_study": record["study"]}
    for name, summary in (("hepta",h), ("chain",c)):
        r[name+"_total"] = {q:sum(v.get(q,0) for v in summary.values()) for q in ("paths","read","json","bytes")}
    mode = get("45beec90", "mode_score.json")
    context = get("1a939d68", "context_score.json")
    sequence = get(PEER, "sequence.json")
    for key, directory, materials in (("45beec90","mode_score.json",mode["files"]),
                                       ("1a939d68","context_score.json",context["code"]),
                                       (PEER, "sequence.json", sequence["code"])):
        folder, = [f.rsplit("/",1)[0] for k,f in data if k==key and f.endswith("/"+directory)]
        for f, digest in materials.items():
            obj = refs["hepta"][key][1]+":"+folder+"/"+f
            need(sha256(git(hepta,"show",obj)).hexdigest()==digest, f)
    r["checks"] = {"mode": mode["qualified"], "mode_primary": mode["primary"],
                   "context": context["transfer"]["passed"],
                   "file_pins": len(mode["files"])+len(context["code"])+len(sequence["code"])}
    for dom in ("airline", "retail"):
        a = get(PEER,"attribution.json")[dom]
        r[dom] = reconcile(a, record[dom], sequence[dom])
        hia = []
        for rep in ("first","second"):
            run = get(PEER,"count_"+rep+".json")[dom]
            direct = get(PEER,"peer_"+rep+".json")[dom]["reference"]["direct"]
            need(run["compact_head_sha256"] == direct["weights"] and a["full"]["q24"] == direct["q24"])
            hia.append(run["median_ns"])
        r[dom]["hia"] = hia
        r[dom]["direct"] = direct
    return r


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), indent=2, sort_keys=True))
