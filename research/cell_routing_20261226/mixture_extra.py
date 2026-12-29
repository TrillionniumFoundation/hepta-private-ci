"""Additional predictions. The fitting code receives only the book validation
chunks and four development groups from the earlier experiment.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
import tarfile
from time import perf_counter_ns

import numpy as np

from chapter_replication import setup,windows,ARMS,SEEDS,check,digest,save
from chapter_score import describe,predict,vector_id,load_arm,MASS,LOCALES
from chapter_counts import Bank
from prefix_experiment import PANEL,TRAIN,EXPERTS

PLAN = "2ae0aea58ba7005b986fd739344ef1036f84e1ec"
STREAMS = "ccf1198d3abd3eabea792fa83ad2e261c6d894d230b26e6d627c12fbf633a163"
LANGS = ("es-ES","pt-PT","nl-NL","pl-PL")
UNSEEN = tuple("test_"+x for x in LANGS)
FIT = ("validation",*LOCALES)


def selection(archive,panel):
    check(digest(archive)==MASS and digest(panel)==PANEL,"input")
    public = json.loads(panel.read_bytes())
    exclude = {int(j) for v in public["ids"].values() for j,_ in v}
    dev = {k:set() for k in LANGS}
    test = {k:{} for k in LANGS}
    requested = {"1.0/data/"+k+".jsonl":k for k in LANGS}
    with tarfile.open(archive,"r|gz") as f:
        for entry in f:
            if entry.name not in requested:
                continue
            k = requested.pop(entry.name)
            for line in f.extractfile(entry):
                x = json.loads(line)
                check(x["locale"]==k,"locale")
                if x["partition"]=="dev":
                    dev[k].add(x["utt"].encode("utf8"))
                if x["partition"]=="test":
                    j = int(x["id"])
                    check(j not in test[k],"duplicate")
                    test[k][j] = x["utt"].encode("utf8")
    check(not requested and all(dev.values()),"language")
    ids = sorted(test[LANGS[0]])
    check(len(ids)==2974 and all(sorted(test[k])==ids for k in LANGS),"alignment")
    rem = [j for j in ids if j not in exclude]
    unique = [j for j in rem if all(test[k][j] not in dev[k] for k in LANGS)]
    take = [j for j in unique if all(len(test[k][j])>=2 for k in LANGS)]
    check(len(take)>1,"panel")
    proof = dict(total=len(ids),remove_ids=len(ids)-len(rem),
                 remove_texts=len(rem)-len(unique),remove_short=len(unique)-len(take),
                 n=len(take),ids=sha256(np.asarray(take,dtype="<u8").tobytes()).hexdigest())
    return {"test_"+k:[test[k][j] for j in take] for k in LANGS},proof


def run(repo,book,archive,panel,folder,cache,out):
    start = perf_counter_ns()
    chapters,_,classes = setup(repo,book)
    trial = folder/"chapter_train.json"
    check(digest(trial)==TRAIN and digest(cache/"streams.json")==STREAMS,"replication")
    train = json.loads(trial.read_bytes())
    docs,proof = selection(archive,panel)
    print(proof,flush=True)
    validation = [chapters[j].tobytes() for j in (9,10)]
    docs = {"validation":[s[t:t+65] for s in validation for t in range(0,len(s)-1,64)],**docs}
    out.mkdir(mode=0o700)
    rows = []
    for seed in SEEDS:
        bank = Bank()
        bank.train(windows(chapters,seed))
        matrix = {k:np.array([v for x in seq for v in bank.scores(x)],dtype="<f8")
                  for k,seq in docs.items()}
        del bank
        cases = {x["name"]:x for x in train["rows"] if x["seed"]==seed}
        for arm in ARMS:
            model = load_arm(classes,folder,cases[arm])
            for k,seq in docs.items():
                p = predict(model,seq,False)
                matrix[k] = np.column_stack((matrix[k],p))
            print(seed,arm,flush=True)
        for k,p in matrix.items():
            name = str(seed)+"_"+k+".npz"
            lens = np.array([len(x)-1 for x in docs[k]],dtype="<u8")
            check(p.shape==(int(lens.sum()),len(EXPERTS)) and np.all((p>0)&(p<=1)),"probs")
            np.savez(out/name,p=p,lens=lens)
            rows.append(dict(seed=seed,key=k,file=name,sha=digest(out/name),values=vector_id(p),
                             targets=len(p)))
    save(out/"mixture_inputs.json",dict(plan=PLAN,base=STREAMS,train=TRAIN,panel=PANEL,
          archive=MASS,experts=EXPERTS,script=digest(Path(__file__)),rows=rows,paired=proof,
          groups={k:describe(v) for k,v in docs.items()},elapsed_ns=perf_counter_ns()-start))


if __name__=="__main__":
    run(*(Path(p).resolve() for p in sys.argv[1:]))
