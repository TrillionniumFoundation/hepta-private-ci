"""Independent semantic support in front of a private offline draft queue."""
import argparse
from pathlib import Path
import json
from hashlib import sha256

import numpy as np
import second_reader
import qt_intent
import stem_v2

ROOT=Path(__file__).resolve().parent
check=stem_v2.check
names=stem_v2.patch.names
GUARD="38076653e60a215a09ce5b4868be8f5434d724deb61452e7ea449214ac5f6edc"


def decide(text,ids):
    check(stem_v2.patch.sha(Path(second_reader.__file__))==GUARD,"changed support rules")
    check(names==second_reader.NAMES==qt_intent.NAMES,"semantic namespace")
    return [second_reader.support(t,k) for t,k in zip(text,ids,strict=True)]


def draft(workbench,lines,layout):
    check(len(lines)==2,"need two requests")
    record=stem_v2.propose(workbench,lines)
    ids=[names.index(k) for k in record["proposals"]]
    support=decide(lines,ids)
    both=all(support)
    receipt=qt_intent.run_pair(*ids,layout=layout) if both else None
    return dict(revision=record["revision"],proposals=record["proposals"],support=support,
                status="local_draft" if both else "review_required",receipt=receipt,
                authorized=False,external_effects=0)


def counts(mask,correct):
    on=int(mask.sum())
    ok=int((mask&correct).sum())
    return dict(n=len(mask),correct_before=int(correct.sum()),accepted=on,correct=ok,
                errors=on-ok,withheld_correct=int(correct.sum())-ok,
                caught=int((~mask&~correct).sum()),coverage=on/len(mask),
                risk=(on-ok)/on if on else None)


def review(folder):
    import transfer_seal as ts
    ref=ROOT/"results/seal_snips.json"
    check(ts.fc.sha(ref)=="91f7b4581aef198b585ad5459f2f10fbf4f69b0846c0d613175476feeb5b8227","prior")
    text=ts.source(folder/"seq.in",ts.SNIPS[0]).splitlines()
    heads=json.loads(ref.read_text())["heads"]
    masks={}
    desk={}
    for k in ("v2","v3"):
        guard=decide(text,heads[k])
        allowed=np.array(guard).reshape(-1,2).all(1)
        pairs=np.array(heads[k]).reshape(-1,2)
        # Identical first 128 ordered inputs. The guard cannot see labels.
        selected=pairs[:128][allowed[:128]].tolist()
        desk[k]={}
        for layout in ("desktop","narrow"):
            receipts=qt_intent.run_batch(selected,layout)
            check(all(r["verified"] and not r["external_effect"] and r["observed"]==p
                      for r,p in zip(receipts,selected,strict=True)),"draft order")
            desk[k][layout]=dict(local_drafts=len(receipts),withheld=128-len(receipts),
                trace=sha256(json.dumps(receipts,sort_keys=True).encode()).hexdigest())
        masks[k]=np.array(guard)
    # Target values used only after all interface interactions.
    y=np.array([names.index(v) for v in ts.source(folder/"label",ts.SNIPS[1]).splitlines()])
    rows={}
    for k,mask in masks.items():
        correct=np.equal(y,heads[k])
        pair_mask=mask.reshape(-1,2).all(1)
        pair_ok=correct.reshape(-1,2).all(1)
        rows[k]=dict(individual=counts(mask,correct),pairs=counts(pair_mask,pair_ok),
                     desk=counts(pair_mask[:128],pair_ok[:128]),classes={
                         label:counts(mask[y==i],correct[y==i]) for i,label in enumerate(names)})
    return dict(known_after_primary_evaluation=True,source=ts.fc.sha(Path(__file__)),
                guard=GUARD,seal=ts.fc.sha(ref),slices=rows,desk=desk,
                physical_devices=False,external_effects=0,authority=False)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="action",required=True)
    q=sub.add_parser("review")
    q.add_argument("corpus",type=Path)
    cmd=sub.add_parser("pair")
    cmd.add_argument("commands",nargs=2)
    cmd.add_argument("--workbench",type=Path,default=ROOT)
    cmd.add_argument("--layout",choices=("desktop","narrow"),default="desktop")
    args=p.parse_args()
    output=review(args.corpus) if args.action=="review" else draft(args.workbench,args.commands,args.layout)
    print(json.dumps(output,sort_keys=True,indent=2))
