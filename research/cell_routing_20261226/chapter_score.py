"""Evaluation only. Reset at chunks, carry inside chapters or reset at utterances."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import tarfile

import numpy as np

from chapter_replication import (ARMS,PLAN,SEEDS,SET,check,digest,save,setup,
                                 brief,windows,window_id,HERE)
from chapter_counts import Bank,ORDERS

MASS = "7df623fd2d300a4d235d6ee5bd396c9a28258d3a0ccb29abdb054506eba153f8"
LOCALES = ("en-US","fr-FR","de-DE","it-IT")
PANELS = ("reset","carry",*LOCALES)


def panels(chapters,archive):
    check(digest(archive)==MASS,"MASSIVE")
    carry = [chapters[i].tobytes() for i in (11,12)]
    reset = [s[j:j+65] for s in carry for j in range(0,len(s)-1,64)]
    groups = {"reset":reset,"carry":carry}
    keys = None
    with tarfile.open(archive,"r:gz") as f:
        for code in LOCALES:
            rows = {}
            for line in f.extractfile("1.0/data/"+code+".jsonl"):
                x = json.loads(line)
                if x["partition"]!="dev":
                    continue
                j = int(x["id"])
                check(j not in rows and x["locale"]==code,"paired IDs")
                rows[j] = x["utt"].encode("utf8")
            check(len(rows)>0 and (keys is None or keys==rows.keys()),"language")
            keys = rows.keys()
            groups[code] = [rows[j] for j in sorted(rows)]
    check(tuple(groups)==PANELS,"panels")
    return groups


def describe(sequences):
    h = sha256()
    for x in sequences:
        h.update(len(x).to_bytes(4,"little")+x)
    return dict(rows=len(sequences),targets=sum(max(len(x)-1,0) for x in sequences),
                short=sum(len(x)<2 for x in sequences),stream=h.hexdigest())


def target_nll(p):
    check(p.ndim==1 and np.all(p>0.) and np.all(p<=1.) and np.isfinite(p).all(),"probability")
    return -float(np.log(p).mean())


def vector_id(p):
    return sha256(p.astype("<f8").tobytes()).hexdigest()


def score_bank(bank,docs,baseline):
    result = {}
    store = {}
    for name,seq in docs.items():
        q = np.asarray([v for row in seq for v in bank.scores(row)])
        count = describe(seq)["targets"]
        check(q.shape==(count,3),"count size")
        if name=="reset":
            # The two panels have identical targets, ordered by chapter.
            check(count==23638,"chapter length")
        x = np.frombuffer(b"".join(row[:-1] for row in seq),dtype=np.uint8)
        y = np.frombuffer(b"".join(row[1:] for row in seq),dtype=np.uint8)
        r = baseline[x,y]
        check(len(r)==count,"bigram size")
        store[name] = q[:,-1]
        result[name] = dict(bigram=target_nll(r),
                    scores=[target_nll(col) for col in q.T],
                    predictions=[vector_id(col) for col in q.T])
    return result,store


def predict(model,seq,continuous):
    import torch
    pred = []
    # Right padding never supplies a token to the left of a scored target.
    batch = 1 if continuous else 32
    with torch.inference_mode():
        model.eval()
        for j in range(0,len(seq),batch):
            part = seq[j:j+batch]
            lengths = [max(0,len(x)-1) for x in part]
            length = max(lengths)
            if not length:
                continue
            buf = np.zeros((len(part),length+1),dtype=np.int64)
            for i,row in enumerate(part):
                buf[i,:len(row)] = np.frombuffer(row,dtype=np.uint8)
            tokens = torch.from_numpy(buf)
            state = None
            chunks = []
            for k in range(0,length,64):
                end = min(length,k+64)
                outputs = model(tokens[:,k:end],state=state)
                state = outputs["state"]
                index = tokens[:,k+1:end+1,None]
                scores = outputs["logits"].double().softmax(dim=-1).gather(-1,index).squeeze(-1)
                chunks.append(scores.numpy())
            joined = np.concatenate(chunks,axis=1)
            for i,n in enumerate(lengths):
                if n:
                    pred.append(joined[i,:n])
    out = np.concatenate(pred)
    check(len(out)==describe(seq)["targets"],"prediction length")
    return out


def load_arm(classes,folder,r):
    from text_models import GRULanguageModel
    from memory_profiles import load_profile_checkpoint
    import torch
    stem = r["name"]+"_mean_"+str(r["seed"])
    path = folder/(stem+".pt")
    raw = json.loads((folder/(stem+"_receipt.json")).read_bytes())
    check(brief(raw)=={k:r[k] for k in brief(raw)},"metrics")
    check(digest(path)==r["weights"] and path.stat().st_size==r["bytes"],"checkpoint")
    if r["name"]=="gru":
        model = GRULanguageModel(32,2)
        model.load_state_dict(torch.load(path,map_location="cpu",weights_only=True),strict=True)
    else:
        meta = json.loads((folder/(stem+"_config.json")).read_bytes())
        check(meta["configuration_sha256"]==r["config"],"config")
        model = load_profile_checkpoint(classes,meta,path,r["weights"])
    check(sum(v.numel() for v in model.parameters())==r["params"],"size")
    return model


def run(repo,book,archive,folder,out):
    chapters,_,classes = setup(repo,book)
    from corpus import fit_bigram
    from train_text import evaluate
    import torch
    trial = folder/"chapter_train.json"
    train = json.loads(trial.read_bytes())
    check(train["plan"]==PLAN and train["settings"]==SET and
          train["script"]==digest(HERE/"chapter_replication.py"),"training source")
    check(len(train["rows"])==16 and train["torch"]==torch.__version__,"versions")
    docs = panels(chapters,archive)
    panel = {k:describe(v) for k,v in docs.items()}
    baseline = fit_bigram(chapters)
    result = []
    for seed in SEEDS:
        cases = {r["name"]:r for r in train["rows"] if r["seed"]==seed}
        stream = window_id(chapters,seed)
        check(set(cases)==set(ARMS) and all(x["windows"]==stream for x in cases.values()),"seed")
        bank = Bank()
        elapsed = bank.train(windows(chapters,seed))
        inventory = bank.inventory()
        check(inventory["total"]==204800,"bank")
        scores,last = score_bank(bank,docs,baseline)
        del bank
        row = dict(seed=seed,stream=stream,bank=inventory,bank_ns=elapsed,static=scores,arms={})
        for profile in ARMS:
            r = cases[profile]
            model = load_arm(classes,folder,r)
            exact = evaluate(model,chapters,(11,12),8,64,2.)
            check(exact["nll_nats_per_byte"]==r["nll"] and
                  exact["chunk_entropic_risk_nats"]==r["risk"],"repeat")
            records = {}
            for key,seq in docs.items():
                v = predict(model,seq,key=="carry")
                nll = target_nll(v)
                if key=="reset":
                    check(abs(nll-r["nll"])<2e-5,"reset alignment")
                mixed = (v+last[key])*.5
                records[key] = dict(nll=nll,mixed=target_nll(mixed),targets=len(v),
                                    base_id=vector_id(v),mixed_id=vector_id(mixed))
            row["arms"][profile] = dict(reload=exact["nll_nats_per_byte"],results=records)
            print(seed,profile,[round(r["nll"],6) for r in records.values()],flush=True)
        result.append(row)
    save(out,dict(plan=PLAN,train=digest(trial),archive=MASS,panels=panel,orders=ORDERS,
                  rows=result,scripts={k:digest(HERE/k) for k in ("chapter_counts.py","chapter_score.py")},
                  production=False,settlement=False))


if __name__=="__main__":
    run(*(Path(v).resolve() for v in sys.argv[1:]))
