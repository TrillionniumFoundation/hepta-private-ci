"""One separate transactional specialist. Only two strings enter each prediction.
The anchor is a schema convention. All outputs are evaluation data, never calls.
"""
import json
from hashlib import sha256
from pathlib import Path
import argument_dialogue as base
import argument_experiment as exp
import argument_score as score
import argument_field as f
import confirm_read as reader
import hia_q38 as h

ROOT=Path(__file__).resolve().parent
check=base.check
def predict(split,folder,seal):
    engine=h.CarryNative()
    uids=sha256()
    rows=[]
    for uid,_,text,prev,_ in base.history(split,folder,seal):
        uids.update(uid.encode())
        out=reader.propose(prev,text,engine)
        if out is not None:
            check(all(v in prev or v in text for v in out['parameters'].values()),"ungrounded")
        rows.append(out)
    arms,calls=exp.grid(split,rows)
    return dict(uids=uids.hexdigest(),views=exp.overview(arms),engine=engine.backend,
                direct=engine.calls,projection=calls),arms

def main(args):
    specs={"test":(args.test,args.test_seal),"dev":(args.dev,args.dev_seal)}
    pins=("argument_dialogue.py","argument_field.py","argument_replay.py","argument_experiment.py",
          "argument_score.py","confirm_read.py","confirm_replay.py","results/argument_dialogue_seal.json")
    parent=json.loads((ROOT/pins[-1]).read_bytes())
    report=dict(pins={n:sha256((ROOT/n).read_bytes()).hexdigest() for n in pins})
    arms={}
    for split,(folder,seal) in specs.items():
        report[split],arms[split]=predict(split,folder,seal)
        check(report[split]['uids']==parent[split]['uids'],"population")
    if args.score is None:
        return report
    check(report==json.loads(args.score.read_bytes()),"two-turn seal")
    result=dict(actions=0,production_admission=False,sealed=sha256(args.score.read_bytes()).hexdigest())
    for split,(folder,seal) in specs.items():
        frozen,prior=base.predict(split,folder,seal)
        check(frozen==parent[split],"changed comparison")
        old=prior["both_joint"]
        both=arms[split]["joint"]
        # Never displace an older proposal, including a partial/wrong proposal.
        added=[x if x is not None else y for x,y in zip(old,both,strict=True)]
        conflicts=sum(x is not None and y is not None and x!=y for x,y in zip(old,both,strict=True))
        matrix=dict(raw=old,confirmed=both,combined=added,literal=arms[split]["raw"])
        data=exp.evaluate(split,folder,matrix,report[split]["uids"])
        check(data["combined"]["comparison_to_raw"]["lost"]==0,"write overlap")
        result[split]=dict(conflicts=conflicts,arms=data)
    return result

if __name__=="__main__":
    print(json.dumps(main(exp.parser().parse_args()),sort_keys=True,indent=2))
