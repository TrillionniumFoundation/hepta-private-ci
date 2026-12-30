"""Adapter for an absent empty protobuf feature. Never skips an action-bearing episode."""
import argparse,json
from pathlib import Path
import decode
from decode import fields,one,many
from fetch import HERE,sha,check
from check import field
import evaluate
import diagnostic

original=decode.episode


def canonical(raw,answers=False):
    try:
        return original(raw,answers)
    except ValueError as exc:
        if str(exc)!="missing feature":
            raise
    # The only admissible case is a single initial tree with no step field.
    # Do not require any action metadata until the evaluation pass.
    feature=one(memoryview(raw),1)
    chosen={b"episode_id",b"goal",b"step_instructions",b"accessibility_trees"}
    if answers:
        chosen.add(b"actions")
    keys={bytes(one(e,1)) for e in many(feature,1)}&chosen
    check(keys=={b"episode_id",b"goal",b"accessibility_trees"},"unsupported omission")
    extra=b""
    for k in sorted(chosen-keys):
        extra+=field(1,field(1,k)+field(2,field(1,b"")))
    fitted=original(field(1,bytes(feature)+extra),answers)
    check(not fitted[b"step_instructions"] and len(fitted[b"accessibility_trees"])==1,"not empty")
    if answers:
        check(not fitted[b"actions"],"actions present")
    return fitted


def install():
    manifest=json.loads((HERE/"ADAPTER.json").read_bytes())
    check(evaluate.locked()==manifest["primary"],"main lock")
    for k,v in manifest["extra"].items():
        check(sha((HERE/k).read_bytes())==v,"adapter lock")
    evaluate.episode=canonical
    diagnostic.episode=canonical


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("mode",choices=("score","diagnose"))
    a=p.parse_args()
    install()
    result=(evaluate.run if a.mode=="score" else diagnostic.analyze)(a.root,"hold")
    print(json.dumps(result,indent=2))
