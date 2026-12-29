"""Recreate target probabilities privately, verifying each old expert first."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import tarfile
from time import perf_counter_ns

import numpy as np

from chapter_replication import (ARMS,SEEDS,HERE,setup,windows,check,digest,save)
from chapter_score import (MASS,LOCALES,panels,describe,predict,load_arm,vector_id,
                           target_nll)
from chapter_counts import Bank

PLAN = "f805136b10bd4acc4b7cd25800df7671e9dd9f02"
PANEL = "9a57c12addfde172fa08c6af60cd93bd0ec8c3b81e1de939b0c8cf0e535d8705"
TRAIN = "b95a8b48402ea05116ed9465c37aa70e6770792c3432dddc8a02ec1e1f76f700"
SCORE = "285d091606f46dbc62d3c1be349b2061a8ec577e5f4974ddbb6785af861f201f"
TEST = tuple("test_"+c for c in LOCALES)
EXPERTS = ("k1","k4","k8",*ARMS)


def supplement(archive,panel,docs):
    check(digest(archive)==MASS and digest(panel)==PANEL,"archive")
    public = json.loads(panel.read_bytes())
    exclude = {int(j) for split in public["ids"].values() for j,_ in split}
    pairs = {}
    with tarfile.open(archive,"r:gz") as f:
        for code in LOCALES:
            lang = {}
            for line in f.extractfile("1.0/data/"+code+".jsonl"):
                x = json.loads(line)
                if x["partition"]!="test":
                    continue
                j = int(x["id"])
                check(j not in lang and x["locale"]==code,"locale")
                lang[j] = x["utt"].encode("utf8")
            check(len(lang)>1 and (not pairs or lang.keys()==pairs[LOCALES[0]].keys()),"test IDs")
            pairs[code] = lang
    dev = {k:set(docs[k]) for k in LOCALES}
    indices = sorted(pairs[LOCALES[0]])
    unselected = [j for j in indices if j not in exclude]
    novel = [j for j in unselected if all(pairs[k][j] not in dev[k] for k in LOCALES)]
    take = [j for j in novel if all(len(pairs[k][j])>=2 for k in LOCALES)]
    check(len(take)>1,"empty")
    for code in LOCALES:
        docs["test_"+code] = [pairs[code][j] for j in take]
    return dict(total=len(indices),remove_ids=len(indices)-len(unselected),
                remove_texts=len(unselected)-len(novel),remove_short=len(novel)-len(take),
                retained=len(take),ids=sha256(np.array(take,dtype="<u8").tobytes()).hexdigest())


def worker(repo,book,archive,folder,previous,panel,out):
    chapters,_,classes = setup(repo,book)
    from corpus import fit_bigram
    trial = folder/"chapter_train.json"
    check(digest(trial)==TRAIN and digest(previous)==SCORE,"unrecognized training or scoring")
    train = json.loads(trial.read_bytes())
    old = json.loads(previous.read_bytes())
    for name,h in {**old["scripts"],"chapter_replication.py":train["script"]}.items():
        check(digest(HERE/name)==h,"source")
    docs = panels(chapters,archive)
    check({k:describe(v) for k,v in docs.items()}==old["panels"],"dev alignment")
    pair = supplement(archive,panel,docs)
    print(pair,flush=True)
    baseline = fit_bigram(chapters)
    corpus = {}
    for k,seq in docs.items():
        x = np.frombuffer(b"".join(w[:-1] for w in seq),dtype=np.uint8)
        y = np.frombuffer(b"".join(w[1:] for w in seq),dtype=np.uint8)
        check(all(len(w)>1 for w in seq),"too short")
        corpus[k] = dict(**describe(seq),bigram=target_nll(baseline[x,y]))
    out.mkdir()
    rows = []
    for seed,ref in zip(SEEDS,old["rows"],strict=True):
        check(ref["seed"]==seed,"order")
        bank = Bank()
        bank.train(windows(chapters,seed))
        check(bank.inventory()==ref["bank"],"bank")
        start = perf_counter_ns()
        values = {k:np.array([v for w in seq for v in bank.scores(w)],dtype="<f8")
                  for k,seq in docs.items()}
        times = {"counts":perf_counter_ns()-start}
        del bank
        cases = {r["name"]:r for r in train["rows"] if r["seed"]==seed}
        for name in ARMS:
            model = load_arm(classes,folder,cases[name])
            start = perf_counter_ns()
            for k,seq in docs.items():
                v = predict(model,seq,k=="carry")
                values[k] = np.column_stack((values[k],v))
            times[name] = perf_counter_ns()-start
            print(seed,name,times[name],flush=True)
        for k,mat in values.items():
            check(mat.shape==(corpus[k]["targets"],7),"shape")
            if k in old["panels"]:
                q = ref["static"][k]
                check(q["bigram"]==corpus[k]["bigram"],"bigram")
                check([vector_id(v) for v in mat.T[:3]]==q["predictions"],"counts")
                for i,name in enumerate(ARMS,3):
                    prev = ref["arms"][name]["results"][k]
                    check(vector_id(mat[:,i])==prev["base_id"],"expert")
                    check(vector_id((mat[:,i]+mat[:,2])*.5)==prev["mixed_id"],"mixture")
            fname = str(seed)+"_"+k+".npz"
            np.savez(out/fname,p=mat,lens=np.array([len(w)-1 for w in docs[k]],dtype="<u8"))
            rows.append(dict(seed=seed,key=k,file=fname,sha=digest(out/fname),
                        values=vector_id(mat),targets=len(mat)))
        save(out/(str(seed)+"_ns.json"),times)
    save(out/"streams.json",dict(plan=PLAN,train=TRAIN,scores=SCORE,panel=PANEL,archive=MASS,
         experts=EXPERTS,groups=corpus,paired=pair,rows=rows,
         script=digest(HERE/"prefix_experiment.py"),predict_ns=[json.loads(
             (out/(str(seed)+"_ns.json")).read_bytes()) for seed in SEEDS]))


if __name__=="__main__":
    worker(*(Path(v).resolve() for v in sys.argv[1:]))
