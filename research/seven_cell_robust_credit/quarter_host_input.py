"""Export only the 16 precommitted trajectories to a private local scorer."""
from pathlib import Path
import json
import sys

from quarter_score import DETAIL,HERE,RECORD,check,digest,pin,prepare,put
from quarter_replay import RESULT
from sense_prepare import dump


def sample(visible,trained,unseen,truth,details,output):
    ref=HERE/"quarter_score.json"
    check(digest(ref)==RESULT,"evaluation")
    lock=json.loads(ref.read_bytes())
    models,_,data,scales,_,_,labels=prepare(visible,trained,unseen,truth)
    check(labels==lock["labels"],"results")
    actual=(details/"combined.bin").read_bytes()
    check(pin(actual)==lock["records"]["combined"],"paired")
    cases=[]
    records=list(RECORD.iter_unpack(models))
    for group in range(8):
        for decision in (0,1):
            i=next(i for i in range(group*3000,(group+1)*3000) if records[i][-1]==decision)
            cases.append(dict(id=i+1,record=records[i],values=data[i],scale=scales[i],
                              expected=DETAIL.unpack_from(actual,DETAIL.size*i)))
    ids=[item["id"] for item in cases]
    check(ids==[1,6,3001,3005,6001,6003,9001,9005,12002,12001,15002,15001,18001,18004,21001,21003],
          "trajectory selection")
    put(output,dump(cases))
    return dict(plan=digest(HERE/"QUARTER_HOST_PLAN.md"),source=digest(Path(__file__)),
                ids=ids,rows=len(cases),sample=digest(output),test=RESULT)


if __name__=="__main__":
    print(json.dumps(sample(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
