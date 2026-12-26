"""Synthetic interface checks. Private temporary identities and no model publication."""

import json
import os
from pathlib import Path
import subprocess
import tempfile

import holdout as h
import study as s


def tag(name):
    return h.digest(("fixture-only/"+name).encode("ascii"))


def exercise(key,ok,trust):
    p=s.folder(key)
    p.mkdir(parents=True,mode=0o700)
    components={name:tag(name) for name in (
        "base","encoder","heads","composition","calibration","tokenizer",
        "normalizer","numeric_profile","output_schema","state_schema","state_semantics",
    )}
    token=tag("profile")
    binding={"trust":trust}
    original=tag("origin")
    updated=tag("trained")
    def append(stage,**fields):
        return s.emit(key,stage,fields,token,binding)
    opening=dict(
        kind="fixture",model=original,components=components,completed=tag("completed"),
        profile=token,trust=trust,commit=tag("commit"),tree=tag("tree"),
        grammar=tag("grammar"),rule=tag("rule"),
    )
    append("request",**opening)
    experience,_=append("experience",completed=tag("completed"))
    append("dataset",experience=experience,snapshot=tag("data"),frontier=tag("snapshot"),rows=10,bytes=150)
    candidate={**components,"heads":tag("different head"),"composition":updated}
    training,mark=append("training",components=candidate,source=original,model=updated,
                         snapshot=tag("data"),rule=tag("rule"),profile=token,steps=2,milliseconds=5,bytes=200)
    if mark["chosen"] is not None or mark["disposition"]!="InProgress":
        raise ArithmeticError("premature decision")
    ev,n=append("evaluation",training=training,profile=token,results=tag("outcome"),
                tests={"S_B":.01,"W_B":.02,"W_S":0.},accepted=ok,candidate=mark["candidate"])
    proposal=None
    if ok:
        if n["awaiting"]!="proposal" or n["chosen"] is not None:
            raise ArithmeticError("adoption before proposal")
        proposal,n=append("proposal",candidate=mark["candidate"],composition=updated,evaluation=ev)
    elif n["disposition"]!="NoUpdate" or n["awaiting"]!="selection":
        raise ArithmeticError("bypassed selection")
    selected=updated if ok else original
    selected_bundle=mark["candidate"] if ok else mark["parent"]
    if selected_bundle!=n["chosen"]:
        raise ArithmeticError("wrong branch")
    evidence,cut=append("selection",adopt=ok,proposal=proposal,evaluation=ev,model=selected,
                        bundle=selected_bundle,initializer=tag("initializer"),checkpoint=tag("checkpoint"))
    if cut["awaiting"]!="next" or cut["disposition"]=="UsedByNextTask":
        raise ArithmeticError("selection counted as use")
    append("next",selection=evidence,model=selected,plan=cut["plan"],bundle=selected_bundle,
           checkpoint=tag("checkpoint"),committed=tag("other-task"),publication=tag("readback"),
           run="task-C",partition=cut["partition"],generation=1+int(ok),delivered=1,files=4)
    end=s.confirm(key,"next",token,binding,audit=True)
    if end["disposition"]!="UsedByNextTask" or end["awaiting"] is not None:
        raise ValueError("terminal")
    saved=p/"evaluation.json"
    buf=saved.read_bytes()
    saved.write_bytes(buf+b" ")
    try:
        s.confirm(key,"next",token,binding)
    except RuntimeError:
        pass
    else:
        raise AssertionError("changed evidence accepted")
    saved.write_bytes(buf)
    if s.confirm(key,"next",token,binding,audit=True)!=end:
        raise ValueError("recovery")
    return {k:end[k] for k in ("stages","disposition","negative","replays")}


def main():
    os.umask(0o077)
    original=s.OUT
    with tempfile.TemporaryDirectory(prefix="grid-witness-fixture-",dir=Path.cwd()) as tmp:
        try:
            s.OUT=Path(tmp)
            p=subprocess.run([str(s.WITNESS),"init"],cwd=tmp,capture_output=True,text=True,check=True)
            trust=p.stdout.strip()
            if s.sha(s.OUT/"authority/verifiers.json")!=trust:
                raise ValueError("qualification identity")
            result=dict(positive=exercise("17HS_S",True,trust),retained=exercise("17HS_W",False,trust),
                        synthetic=True,publication=False,changed_file_rejections=2,
                        binary=s.sha(s.WITNESS),source=s.sha(__file__))
            print(json.dumps(result,sort_keys=True))
        finally:
            s.OUT=original


if __name__=="__main__":
    main()
