"""Portable, read-only v2 selection. Rebuild from an explicit patch on request."""
import argparse
from pathlib import Path
import json
import numpy as np
import intent_patch as patch

HERE = Path(__file__).resolve().parent
REPORTS = {
    "known":"f1fffa04ef16e89edc3cc24b34b6e786600ef4e886e56d7367eef3b5f8f68fc7",
    "next":"2839e11c275c6cefbd2e9519f681f219a3eed70484a54629f4922534ddcf7e6d"
}
check = patch.check


def qualifies(score):
    a,b=score["single"],score["pairs"]
    return (a["n"]==700 and b["n"]==350 and
            a["edited"]-a["original"]==a["wins"]-a["losses"] and
            a["edited"]-a["original"]>=14 and a["losses"]<=7 and
            b["edited"]>=b["original"] and score["actions"]==0)


def inspect():
    ok=True
    for name,expected in REPORTS.items():
        pred=HERE/"results"/("intent_"+name+".json")
        path=HERE/"results"/("intent_"+name+"_scores.json")
        check(patch.sha(path)==expected,"score archive changed")
        scores=json.loads(path.read_text())
        check(scores["sealed_sha256"]==patch.sha(pred),"prediction archive changed")
        seal=json.loads(pred.read_text())
        check(scores["split"]==name==seal["split"] and not seal["authority"] and
              seal["code"]==patch.sha(Path(patch.__file__)) and seal["pins"]==patch.cell.PINS
              and seal["patch"]["manifest"]==patch.sha(patch.SOURCE),"weight or source identity")
        ok=ok and qualifies(scores)
    return ok


def propose(root,requests,previous=False):
    controls=patch.cell.load(root)
    if previous or not inspect():
        ids=patch.forward(root,controls,requests,False)[1]
        revision="initial"
    else:
        # In the portable release prefer the measured coefficients after
        # array-for-array validation, independent of ZIP container metadata.
        frozen=root/"intent_edited.npz"
        with patch.candidate(root) as (candidate,info):
            service=candidate/"intent.npz"
            if frozen.exists():
                with np.load(service,allow_pickle=False) as expected, np.load(
                        frozen,allow_pickle=False) as stored:
                    check(sorted(expected.files)==sorted(stored.files) and all(
                        expected[k].dtype==stored[k].dtype and np.array_equal(expected[k],stored[k])
                        for k in expected.files),"edited field changed")
                service.write_bytes(frozen.read_bytes())
            ids=patch.forward(candidate,controls,requests,False)[1]
        revision="v2"
    return dict(revision=revision,proposals=[patch.names[i] for i in ids["labels"]],
                hia_calls=ids["calls"],reference_match=not ids["direct_disagreement"],
                authorized=False,device_actions=0)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,default=HERE)
    p.add_argument("--previous",action="store_true")
    p.add_argument("requests",nargs=2)
    args=p.parse_args()
    print(json.dumps(propose(args.root,args.requests,args.previous),indent=2))
