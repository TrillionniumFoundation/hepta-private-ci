"""Independently reconstruct both Fashion requests, slots, receipts and witness bytes."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import sys

from iteration_review import STAGES,check,read,HERE


def h(b):
    return sha256(b).digest()


def text(s):
    raw=s.encode()
    return pack(">I",len(raw))+raw


def tiny(s):
    b=s.encode()
    return bytes([len(b)])+b


def u(n):
    return pack(">Q",n)


def protect(b):
    return b+h(b)


def run(home,code,libs):
    doc=read(HERE/"iteration_live.json")
    pinned=bytes.fromhex(doc["code"])
    objective=h((code/"FASHION_PROTOCOL.md").read_bytes())
    grammar=h((code/"OBSERVED_PROTOCOL.md").read_bytes())
    heads=h(b"four views x eight maxima x ten winning classes")
    composition=h(b"seven neighbors; integer gate at seven")
    calibration=h(b"Brier 98, price 7")
    components=b"".join([pinned,heads,composition,h((libs/"vote_encoder.so").read_bytes()),
               h(b"784 unsigned pixels; 28 by 28"),h(b"identity"),calibration,h(b"little endian i64 Q14"),
               h(b"gate 0 or 59"),h(b"stateless task with page counter"),h(b"reset paid reads at new task")])
    def bundle(name,g,adapter,source=b"",dataset=b"",rule=b""):
        prefix=b"hepta.cell.compatibility-bundle.v1\0"+text(name)+u(g)+components+b"\0\1"+adapter
        return h(prefix+(b"\1"+source+source+dataset+rule+objective if source else b"\0"))
    names=("task","dataset","fit","paired","proposal","selection","readback")
    actors={name:text("local:"+v) for name,v in zip(STAGES[0],names,strict=True)}
    ids=text("local:research")+text("local:fashion")+text("local:view-control")
    trace=iter(doc["phases"])
    result=[]
    for g,label in enumerate(("first","second"),1):
        record=doc["cycles"][g-1]
        path=home/"host"/label
        def raw(k):
            return (path/k).read_bytes()
        def pin(k):
            return h(raw(k))
        def read_le(k):
            return int.from_bytes(raw(k),"little")
        if g==1:
            selected=bundle("fashion:source",1,pin("init.bin"))
        else:
            check(pin("parent.bin")==prior_adapter,"parent")
        check(record["parent_bundle"]==selected.hex(),"lineage")
        op=text(f"fashion:iteration:{g}")
        envelope=text(f"fashion:window:{g}")
        episode=pin("experience.bin")
        rule=h(pinned+pack("<Q",g))
        limit=read_le("opened")+600
        limits=pack(">HQHBQIQQQQ",1,2560,1,1,limit,2048,81920,2048,120000,2560)
        initial=h(b"hepta.learning.iteration-checkpoint.v2\0"+op+ids+text(f"fashion:a:{g}")+
                  envelope+b"".join(actors.values())+episode+pin("parent.bin")+objective+selected+
                  h(b"3191915ac2d68340fedc8fceca6967b22a357547")+pinned+objective+grammar+
                  h(b"local research operators"+pinned)+limits)
        scope=h(b"hepta.learning.frozen-update-scope.v2\0"+initial+b"\1"+rule)
        witness=protect(b"HPTNWA01"+scope+objective+u(g))
        def transition(seq,head):
            return u(seq)+h(b"hepta.agentd.learning-intent.v1\0"+scope+u(seq)+head)
        last=transition(1,initial)
        witness+=protect(bytes(40)+last)
        dataset=pin("dataset.bin")
        adapter=pin("candidate.bin")
        name=f"fashion:proposal:{g}"
        candidate=bundle(name,g+1,adapter,selected,dataset,rule)
        check(candidate.hex()==record["candidate_bundle"],"fitted components")
        spent=u(2048)+u(read_le("fit.millis"))+u(2560)
        data=dataset+episode+h(b"fixed public sample ids")+pack(">IQ",2048,81920)
        evaluation=h(pin("cheap.bin")+pin("purchases.bin")+pin("verdict.bin"))
        run_id=f"fashion:next:{g}"
        partition=h(b"hepta.cell.state-partition.v1\0"+ids+text(run_id))
        checkpoint=pin("next.cursor")
        publication=h(pin("next.bin.readback")+checkpoint+partition+pin("next.bin"))
        check(publication==raw("task.publication"),"observed next use")
        decision=candidate if g==1 else selected
        prior_adapter=pin("selected.bin")
        check(prior_adapter==pin("next.bin.readback")== (adapter if g==1 else pin("parent.bin")),
              "reader used selected bytes")
        records=b""
        head=initial
        clock=0
        for i,stage in enumerate(STAGES[g-1]):
            if stage=="Experience":
                proof=episode
                obs=b"\0"+episode+episode
                payload=b"\0"+episode
            elif stage=="Dataset":
                proof=dataset
                obs=payload=b"\1"+data
            elif stage=="Training":
                proof=adapter
                obs=b"\2"+candidate+spent
                payload=b"\2"+tiny(name)+b"\0\1"+adapter+heads+composition+calibration+dataset+rule+spent
            elif stage=="Evaluation":
                proof=evaluation
                obs=b"\3"+candidate+objective+bytes([g-1])
                payload=b"\3"+candidate+bytes([g-1])
            elif stage=="Proposal":
                proof=h(candidate+evaluation)
                check(proof==raw("proposal.digest"),"proposal")
                obs=b"\4"+candidate+op+proof+b"\0"
                payload=b"\4"+candidate+proof+b"\0"
            elif stage=="Selection":
                selection=h(head+decision+prior_adapter)
                proof=selection
                check(selection==raw("selected.digest"),"selection")
                obs=payload=b"\5"+decision+selection
            elif stage=="NextUse":
                proof=publication
                end=checkpoint+selection+pin("next.bin")+publication
                obs=bytes([5+g])+decision+partition+end
                payload=bytes([5+g])+tiny(run_id)+decision+end
            else:
                raise ValueError(stage)
            stamp=read_le(f"s{i}.time")
            check(clock<=stamp<limit and stamp>0,"receipt time")
            clock=stamp
            original=b"hepta.learning.iteration-observation.v1\0"+op+head+actors[stage]+proof+u(stamp)+obs
            check(raw(f"s{i}.receipt")==original and h(original)==raw(f"s{i}.head"),"wire "+stage)
            reserved=transition(2+2*i,head)
            head=h(original)
            ack=transition(3+2*i,head)
            witness+=protect(last+reserved)+protect(reserved+ack)
            last=ack
            block=b"HALR0001"+head+u(stamp)+proof+payload
            check(len(block)<=512,"size")
            records+=block.ljust(512,b"\0")
            row=next(trace)
            check(row["witness"]==h(witness).hex() and h(records).hex()==row["payload"],"prefix")
        check(records==raw("receipts.bin") and witness==(home/"witness"/label).read_bytes(),"exact bytes")
        check(head.hex()==record["head"] and decision.hex()==record["active_bundle"],"task")
        result.append(dict(generation=g,initial=initial.hex(),scope=scope.hex(),head=head.hex(),
                           receipts=len(STAGES[g-1]),slots=len(records),host_bytes=len(witness),
                           payload=h(records).hex(),host=h(witness).hex()))
        selected=decision
    check(next(trace,None) is None,"all checked")
    return result


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
