"""In-memory, current-utterance parameter proposals. Reference objects never enter the predictor."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import argument_score as scorer
import argument_head as head
import sgd_protocol as test
import dialogue_dev_score as dev
import hia_q38 as h

ROOT=Path(__file__).resolve().parent
PINS={"test":"62eaf94b1f58346038806dd2b77c1a5df7604c74a82bd778c243b20a56135d21",
      "dev":"d857258d321617cb437ab6701975bdeb452e95e3a8949e8e2c82075a77ba910d"}


def check(ok,label):
    if not ok:
        raise ValueError(label)


def predict(split,corpus,folder):
    api,width=(test,9) if split=="test" else (dev,10)
    raw=(folder/"predictions.json").read_bytes()
    check(sha256(raw).hexdigest()==PINS[split],"changed class predictions")
    decisions=json.loads(raw)
    engine=h.CarryNative()
    _,table=api.metadata()
    uid_hash=sha256()
    proposals=[]
    for entry in api.plan(table):
        key=entry[0][-8:-5]
        batch=decisions[key]
        labels=bytes.fromhex(batch["rows"])
        stream=list(api.input_stream((corpus/entry[0]).read_bytes(),entry,table))
        indices="".join(x for x,_,_ in stream).encode("ascii")
        check(len(stream)*width==len(labels) and sha256(indices).hexdigest()==batch['uids'],"alignment")
        uid_hash.update(indices)
        for i,(_,_,line) in enumerate(stream):
            # Column 2 was frozen before opening this split's annotations.
            v=head.propose(line,labels[i*width+2],engine)
            scorer.freeze(v)
            proposals.append(v)
    code=json.dumps(proposals,separators=(",",":"),sort_keys=True).encode("utf8")
    receipt=dict(uids=uid_hash.hexdigest(),backend=engine.backend,h_calls=engine.calls,
                 results=sha256(code).hexdigest(),inputs=len(proposals),class_source=PINS[split],
                 drafts=sum(x is not None for x in proposals),actions=0)
    return receipt,proposals


def main(first,second,test_predictions,dev_predictions,expected=None):
    available={"test":(first,test_predictions),"dev":(second,dev_predictions)}
    report=dict(pins={k:sha256((ROOT/k).read_bytes()).hexdigest() for k in
        ("argument_head.py","argument_score.py","argument_replay.py","sgd_protocol.py","dialogue_dev_score.py")})
    cases={}
    for split,(folder,source) in available.items():
        report[split],cases[split]=predict(split,folder,source)
    if expected is None:
        return report
    check(report==json.loads(expected.read_text()),"predictions differ from sealed outputs")
    results=dict(seal=sha256(expected.read_bytes()).hexdigest(),service_actions=0,production_admission=False)
    for split,(folder,_) in available.items():
        results[split]=scorer.score(split,folder,cases[split],expected_uids_sha256=report[split]['uids'])
        check(results[split]["all"]["emitted"]==report[split]["drafts"],"emission count")
    return results


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("test","dev","test_seal","dev_seal"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--score",type=Path)
    args=parser.parse_args()
    report=main(args.test,args.dev,args.test_seal,args.dev_seal,args.score)
    print(json.dumps(report,sort_keys=True,indent=2,allow_nan=False))
