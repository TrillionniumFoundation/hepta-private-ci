"""Replay HTR1 and HGN1 to a new destination, with literal suffix and panel controls."""
from pathlib import Path
import json
import sys
import time
import numpy as np
from suffix_inputs import sha,check,body,SIZES,LANG
from tree_fit import Tree,levels
from tree_score import load_panel,PANEL
from tree_native import Native,encode,IMAGE as TRAIN
from tree_native_trial import PRIOR,store
from tree_decoder import Decoder,message,IMAGE,unpack
from tree_scalar import scalar

T = time.perf_counter_ns
FIXED = "93dba0e42b98f645b8db8117180e5d7d12b2e52ec514e3a6490b105bc16be993"


def prior(path,digest):
    raw = Path(path).read_bytes()
    check(sha(raw)==digest,"receipt")
    return json.loads(raw)


def mismatches(a,b):
    idx, = np.nonzero((a.reshape(len(a),-1)!=b.reshape(len(b),-1)).any(axis=1))
    return dict(rows=len(idx),first=int(idx[0]) if len(idx) else None)


def movement(traces):
    def counts(a):
        return np.bincount(a,minlength=3).tolist()
    before,after = [],[]
    transition = np.zeros((3,3),dtype=np.int64)
    first,second = [0,0],[0,0]
    for tag in traces:
        before.extend(tag[:8])
        after.extend(tag[8:])
        for i,(a,b) in enumerate(zip(tag,tag[1:]),1):
            r = first if i<8 else second
            r[0] += int(a!=b)
            r[1] += 1
            transition[a,b] += 1
    return dict(prefix_leaders=counts(before),generation_leaders=counts(after),
                prefix_switches=first,generated_switches=second,
                transition=transition.tolist())


def run(fit_image,gen_image,folder,receipts,panel,scores,target):
    root = Path(__file__).resolve().parent
    fit = prior(root/"tree_native_trial.json",FIXED)
    old = prior(root/"tree_runs.json",PRIOR)
    target = Path(target)
    target.mkdir()
    _,texts = load_panel(panel)
    prefixes = [x[:8] for x in texts]
    base = dict(schema="HGN1-prefix-experiment-v1",panel=PANEL,count=len(texts),image=IMAGE,
                training_image=TRAIN,fit_record=FIXED,comparison=PRIOR,
                prefix_digest=sha(b"".join(prefixes)),stages=[])
    store(target/"start.json",base)
    begin = T()
    train,decoder = Native(fit_image),Decoder(gen_image)
    base["loading_ns"] = T()-begin
    prev = T()
    for n,groups in levels(folder,receipts):
        start = T()
        trained,models = [],[]
        index, = [x for x in fit["stages"] if x["n"]==n]
        for lang,counts in zip(LANG,groups,strict=True):
            tt = T()
            tree = Tree(counts)
            t0 = T()
            w = train.solve(encode(tree,8))
            t1 = T()
            digest = sha(w.tobytes())
            calls = [v for v in index["calls"] if v["lang"]==lang]
            check(len(calls)==2 and all(digest==q["digest"]["B"] for q in calls),"training identity")
            residual = tree.verify(w,8.)
            trained.append(dict(lang=lang,nodes=tree.size,events=int(tree.n.sum()),
                                graph_ns=t0-tt,fit_ns=t1-t0,digest=digest,residual=residual,
                                min_probability=float(w.min())))
            models.append((tree,w))
        store(target/f"fits-{n}.json",trained)
        print(n,"training",sum(x["fit_ns"] for x in trained),flush=True)
        passes = []
        for rev in (False,True):
            batch = prefixes[::-1] if rev else prefixes
            a = T()
            raw = message(models,batch)
            b = T()
            out,path = decoder.generate(raw)
            c = T()
            passes.append(dict(reversed=rev,bytes=len(raw),input=sha(raw),
                         result=sha(out.tobytes()),leaders=sha(path.tobytes()),
                         packing_ns=b-a,call_ns=c-b,combined_ns=c-a))
            store(target/f"generation-{n}-{int(rev)}.json",passes[-1])
            if not rev:
                y,p = out,path
            del raw
        u = T()
        test,code = scalar(models,prefixes)
        v = T()
        comparisons = dict(reverse=mismatches(y,out[::-1]),reverse_leader=mismatches(p,path[::-1]),
                           scalar=mismatches(y,test),scalar_leader=mismatches(p,code))
        row, = [r for r in old["records"] if r["size"]==n and r["arm"]=="joint8"]
        buf = (Path(scores)/f"{n}-joint8.bin").read_bytes()
        check(sha(buf)==row["score_digest"],"comparison file")
        old_scores = np.frombuffer(buf,dtype="<f8").reshape(-1,5)
        match = y==np.frombuffer(b"".join(x[8:16] for x in texts),dtype="u1").reshape(-1,8)
        free = np.stack([match.mean(axis=1),match.all(axis=1)],axis=1)
        comparisons["row_scores"] = mismatches(free,old_scores[:,3:])
        tag = sha(y.T.tobytes())
        same = tag==row["free_digest"]==index["host_scoring"]["B"]["generated"]
        info = dict(size=n,trained=trained,read_and_count_ns=start-prev,passes=passes,
                    reference_ns=v-u,comparison=comparisons,legacy_equal=same,legacy_layout=tag,
                    early_eos=int((y[:,-1]==29).sum()),exact=int(free[:,1].sum()),
                    hits=int(match.sum()),activity=movement(unpack(p)))
        base["stages"].append(info)
        store(target/f"summary-{n}.json",info)
        print(n,"comparisons",comparisons,same,flush=True)
        check(same and all(x["rows"]==0 for x in comparisons.values()),"inference")
        del models,tree,w
        prev = T()
    check([r["size"] for r in base["stages"]]==list(SIZES),"coverage")
    base["elapsed_ns"] = T()-begin
    store(target/"tree_decoder_trial.json",base)


if __name__=="__main__":
    run(*sys.argv[1:])
