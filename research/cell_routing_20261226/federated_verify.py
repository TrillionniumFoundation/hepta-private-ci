"""Check returned words and certificates without trusting a peer's aggregate arithmetic."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from federated_peer import D,Q,M,L,FINAL,BITS,MU,SHIFT,NSTAT
from prefix import HERE,require

CODE = ("federated_pack.py","federated_ref.py","federated_stats.cc","federated_peer.py",
        "federated_verify.py","federated_eval.py","FED_METHOD_PLAN.md","choice_compare.py",
        "method_data.py","choice_model.py","method_model.py")


def digest(a):
    return sha256(a).hexdigest()


def check_case(data,k,d,expected,why,z,q):
    require(len(q)==len(z)==d and all(type(t) is int and abs(t)<1<<100 for t in z+q),
            "witness dimensions")
    upper = np.zeros((D,D),dtype=object)
    upper[np.triu_indices(D)] = data[:-D].astype(object)
    matrix = upper+np.triu(upper,1).T
    matrix = matrix[:d,:d]*M+np.eye(d,dtype=object)*MU
    residual = data[-D:][:d].astype(object)*(Q<<BITS)-matrix@np.array(z,dtype=object)
    norm = int(np.sum(np.abs(residual)))
    margin = min(SHIFT//2-abs(v*SHIFT-u) for u,v in zip(z,q,strict=True))
    require(norm==int(why["residual"]) and margin==why["margin"] and
            margin*MU>norm and 0<=why["corrections"]<=4,"rounding interval")
    require(np.array_equal(q,expected) and
            digest(expected.astype("<i8").tobytes())==why["digest"],"exact reference "+k)
    return norm,margin


def verify(folder):
    fed = folder/"fed28"
    meta,ref = [json.loads((folder/name).read_text()) for name in ("pfed.json","fedref.json")]
    logs = json.loads((fed/"logs.json").read_text())
    code = {name:digest((HERE/name).read_bytes()) for name in CODE}
    with np.load(fed/"ref"/"words.npz",allow_pickle=False) as npz:
        exact = {k:npz[k] for k in npz.files}
    require(len(meta["part"])==len(logs)==4 and set(exact)==set(ref["models"]),"panels")
    successes = 0
    sizes = bytes_in = bytes_out = witness = 0
    margins,norms,corrections = [],[],Counter()
    by_model = {}
    for i,item in enumerate(logs):
        require(item["rank"]==i and item["stats"]["source"]=={
            name:code[name] for name in ("federated_stats.cc","federated_peer.py")},"binary source")
        for record in item["logs"]:
            require(record["rank"]==i and record["stderr"]==0,"job")
            bytes_in += record["input"]
            bytes_out += record["stdout"]
    for index,trial in enumerate("ab"):
        parts = []
        for i,item in enumerate(logs):
            p = (fed/f"stats{i}{trial}").read_bytes()
            run = item["stats"]["runs"][index]
            require(p==(fed/"ref"/f"stats{i}").read_bytes() and len(p)==8*NSTAT and
                    run["stats"]==digest(p)==ref["parts"][i] and run["rank"]==i and
                    run["features"]==meta["part"][i]["features"],"peer statistics")
            sizes += len(p)
            parts.append(np.frombuffer(p,"<i8"))
        for i,item in enumerate(logs):
            raw = (fed/f"proof{i}{trial}").read_bytes()
            witness += len(raw)
            note = item["merge"]["models"][index]
            require(note[:3]==[trial,digest(raw),len(raw)],"witness identity")
            proof = json.loads(raw)
            docs = proof["report"]["models"]
            require(proof["rank"]==i and proof["run"]==trial and
                    set(docs)==set(exact)==set(proof["proof"])==set(proof["words"]) and
                    note[3]==proof["report"]["ns"] and note[4]==[docs[k]["corrections"] for k in sorted(docs)],
                    "witness report")
            for k,reference in exact.items():
                label,d = k.split("_")
                take = [a for j,a in enumerate(parts) if label!=f"drop{j}"]
                data = sum(take)
                require(digest(data.astype("<i8").tobytes())==ref["retained"][label]["digest"],"retained")
                n,g = check_case(data,k,int(d),reference,docs[k],proof["proof"][k],proof["words"][k])
                require(docs[k]["digest"]==ref["models"][k]["digest"],"word identity")
                corrections[docs[k]["corrections"]] += 1
                margins.append(g)
                norms.append(n)
                h = by_model.setdefault(k,dict(verified=0,corrections=[]))
                h["verified"] += 1
                h["corrections"].append(docs[k]["corrections"])
                successes += 1
    require(successes==80 and sizes==8*37240,"coverage")
    wire = dict(raw_tables=4*meta["table"]["size"],raw_shards=sum(r["size"] for r in meta["part"]),
                xz_tables=4*meta["table"]["xz"],xz_shards=sum(r["xz"] for r in meta["part"]),
                single_run=dict(inbound=sizes//2,forward=3*sizes//2,operator_total=4*sizes//2),
                two_runs=dict(witness=witness,accepted_script_bytes=bytes_in,stdout=bytes_out))
    return dict(verified=successes,corrections=dict(corrections),min_margin=min(margins),
                max_residual=str(max(norms)),models=by_model,wire=wire,code=code)


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1])),indent=2,sort_keys=True))
