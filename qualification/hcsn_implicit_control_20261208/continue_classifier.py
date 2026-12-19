"""Complete only missing candidates from the timed-out sealed protocol.

Original classifier.py and train_classifier.py remain byte-identical. Finished
candidate checkpoints and fit records are reused after identity checks. The
unfinished candidate had no optimizer checkpoint and must replay its own seed.
No official test rows are read before all nine candidates are sealed.
"""
import json
from pathlib import Path
import time

import numpy as np
import train_classifier as task

HERE=Path(__file__).resolve().parent


def main():
    began=time.perf_counter()
    out=HERE/"results"
    protocol=json.loads((out/"PROTOCOL.json").read_text())
    previous=json.loads((HERE/"PREVIOUS_EXECUTION.json").read_text())
    if protocol["epochs"]!=task.EPOCHS or tuple(protocol["seeds"])!=task.SEEDS or tuple(protocol["arms"])!=task.ARMS:
        raise ValueError("The registered training protocol changed")
    for name,digest in protocol["source_sha256"].items():
        if task.digest(HERE/name)!=digest:
            raise ValueError("A sealed training input changed: "+name)
    for name,digest in previous["retained_files"].items():
        if task.digest(HERE/name)!=digest:
            raise ValueError("A retained candidate changed: "+name)
    train,validation,fit,val=task.arrays()
    with np.load(out/"split.npz",allow_pickle=False) as split:
        if not np.array_equal(fit,split["fit"]) or not np.array_equal(val,split["validation"]):
            raise ValueError("The registered train/validation split changed")
    reports,reused,completed=[],[],[]
    for index,seed in enumerate(task.SEEDS):
        for arm in task.ARMS[index:]+task.ARMS[:index]:
            stem=f"{arm}_{seed}"
            saved=out/f"{stem}_fit.json"
            if saved.exists():
                report=json.loads(saved.read_text())
                if (report["arm"]!=arm or report["seed"]!=seed
                        or report["history"][-1]["epoch"]!=task.EPOCHS
                        or task.digest(out/f"{stem}_selected.npz")!=report["selected_sha256"]):
                    raise ValueError("Invalid completed candidate: "+stem)
                reused.append(stem)
                print(json.dumps({"reused":stem,"selected_sha256":report["selected_sha256"]}),flush=True)
            else:
                report=task.train_one(arm,seed,train,validation,out)
                completed.append(stem)
            reports.append(report)
    selected={p.name:task.digest(p) for p in sorted(out.glob("*_selected.npz"))}
    expected={f"{arm}_{seed}_selected.npz" for seed in task.SEEDS for arm in task.ARMS}
    if set(selected)!=expected:
        raise ValueError("All and only the nine registered candidates must be selected")
    (out/"PRETEST_SEAL.json").write_text(json.dumps(selected,indent=2)+"\n")
    with np.load(HERE/"data/pendigits_u8.npz",allow_pickle=False) as source:
        test=task.convert(source["test"])
    if len(test[0])!=protocol["declared_test_count"]:
        raise ValueError("Official test split count changed")
    for report in reports:
        arm,seed=report["arm"],report["seed"]
        stem=f"{arm}_{seed}"
        if task.digest(out/f"{stem}_selected.npz")!=selected[f"{stem}_selected.npz"]:
            raise ValueError("Selected candidate changed after the pretest seal")
        with np.load(out/f"{stem}_selected.npz",allow_pickle=False) as archive:
            params={name:archive[name].copy() for name in archive.files}
        net=task.Mlp() if arm=="mlp" else task.model.Network(pricing=arm)
        start=time.perf_counter()
        metric=task.forward_chunks(net,params,*test)
        np.savez_compressed(out/f"{stem}_test.npz",logits=metric["logits"],labels=test[1].argmax(1))
        report.update(test_ce=metric["loss"],test_accuracy=metric["accuracy"],
                      test_seconds=time.perf_counter()-start,test_mass_error=metric["mass_error"])
        if arm!="mlp":
            cut={k:v.copy() for k,v in params.items()}
            cut["level"][task.model.CELLS:]=0.
            disconnected=task.forward_chunks(net,cut,test[0][::37])["logits"]
            report["cut_logit_spread"]=float(np.max(np.ptp(disconnected,axis=0)))
    continuation=dict(reused_candidates=reused,newly_completed_candidates=completed,
                      prior_source_sha256=previous["prior_source_sha256"],
                      prior_wall_seconds=previous["prior_wall_seconds"],
                      prior_completed_fit_seconds=previous["prior_completed_fit_seconds"],
                      prior_incomplete_and_overhead_seconds=previous["prior_wall_seconds"]-previous["prior_completed_fit_seconds"],
                      continuation_seconds=time.perf_counter()-began,
                      continuation_source_sha256=task.digest(HERE/"continue_classifier.py"))
    result=dict(success=True,protocol=protocol,rows=reports,continuation=continuation,
                elapsed_seconds=previous["prior_wall_seconds"]+continuation["continuation_seconds"],
                interpretation="Sealed strict full-law boundary classifier; failed first-run time budget retained, no training-speedup claim")
    (out/"RESULT.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"success":True,"elapsed_seconds":result["elapsed_seconds"],"completed":completed}),flush=True)


if __name__=="__main__":
    main()
