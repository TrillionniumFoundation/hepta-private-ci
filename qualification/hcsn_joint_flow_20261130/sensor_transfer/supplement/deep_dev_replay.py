"""Replay with training/dev isolation and explicit accounting for model selection.

No held feature or label is supplied to a proposal, stopping rule or checkpoint
choice. Score only the frozen, predeclared checkpoints after both fits have ended.
"""
import argparse
import json
from pathlib import Path
from time import perf_counter
import deep_write as dw
import numpy as np


def main(source,prices,out):
    start=perf_counter()
    q=dw.Quotes(prices)
    report={"price_table_setup_s":perf_counter()-start,"gradient_checks":dw.gradient_check(q),"runs":[]}
    for seed in range(1,6):
        start=perf_counter()
        (xp,yp),_,_,val,test=dw.calibrate(dw.speech(seed,source))
        Y=4*(np.eye(4)[yp]-.25)
        stage=perf_counter()-start
        fitted={}; row={"seed":seed,"load_partition_normalize_s":stage}
        for kind,limit in (("write",12),("bp",24)):
            t0=perf_counter()
            net=dw.Deep(xp.shape[-1],12,seed,q)
            initialize_s=perf_counter()-t0
            saved=[];dev_s=0.
            def dev_only(model,W,validation,test_sentinel):
                nonlocal dev_s
                assert test_sentinel is None
                t1=perf_counter()
                score=dw.accuracy(model.features(model.forward(validation[0]))@W,validation[2])
                saved.append((dw.copy.deepcopy(model.layers),W.copy()))
                dev_s+=perf_counter()-t1
                return {"val_clean":score}
            original=dw.measure
            dw.measure=dev_only
            try:
                result=dw.train(net,xp,Y,val,None,.03,kind,limit)
            finally:
                dw.measure=original
            cursor=max(range(len(result["curve"])),key=lambda i:result["curve"][i]["val_clean"])
            result.update(initialization_s=initialize_s,validation_and_snapshot_s=dev_s,
                          model_fit_selection_wall_s=perf_counter()-t0,dev_selected_index=cursor)
            fitted[kind]=(net,saved)
            row[kind]=result
        bound=row["write"]["curve"][-1]["seconds"]
        within=[i for i,item in enumerate(row["bp"]["curve"]) if item["seconds"]<=bound]
        # At the rare event not even the initial fit fits the clock, mark as missing.
        matched=within[-1] if within else None
        for kind in ("write","bp"):
            rr=row[kind];net,bank=fitted[kind]
            chosen={"fixed_features":0,"fixed_final":len(rr["curve"])-1,"development_selected":rr["dev_selected_index"]}
            if kind=="bp" and matched is not None:chosen["within_writer_budget"]=matched
            unique={}
            for i in set(chosen.values()):
                state,W=bank[i]
                dw.restore(net,state)
                preds=[net.features(net.forward(x))@W for x in test[:2]]
                unique[i]={"step":rr["curve"][i]["step"],"accuracy":[dw.accuracy(z,test[2]) for z in preds]}
            rr["sealed_test"]={k:unique[v] for k,v in chosen.items()}
        row["kernel"]=dw.kernel(xp,Y,val,test)
        report["runs"].append(row)
        out.write_text(json.dumps(report,indent=2)+"\n")
        print(seed,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("source","prices","out"):p.add_argument(n,type=Path)
    args=p.parse_args();main(args.source,args.prices,args.out)
