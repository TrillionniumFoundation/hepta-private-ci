"""Replay four bounded snapshots and both cold updates independently of Rust."""
from pathlib import Path
import struct
import sys

from room_data import check,digest,encode
from site_data import HERE,read
from decay_native import ref,U,M
from forecast_audit import audit,verify

KEYS=("waiting-a","after-a","waiting-c","after-c")


def h(b):
    return bytes.fromhex(digest(b))


def vote(loss,scores):
    num=den=0
    for old,p in zip(loss,scores,strict=True):
        w=M
        for k in range(8,0,-1):
            w=ref("term",old-min(loss),w,k)
        for _ in range(7):
            w=ref("term",w,w,0)
        num=ref("sum",num,w,p)
        den=ref("sum",den,w,1)
    return ref("vote",num,den)


def storage(body,pair,snapshots,replay):
    files=body["files"]
    header=(b"HPTNWA01"+h(b"forecast-owner-fixture")+
            bytes.fromhex(body["prepared"]["owner_objective"])+struct.pack(">Q",1))
    log=header+h(header)
    prev=bytes(40)
    slots=[None,None]
    start=b"HEPF0001"+pair+pair+bytes(74)
    for i,snapshot in enumerate([start]+snapshots,1):
        prefix=b"HFPW0001"+struct.pack(">QH",i,len(snapshot))+snapshot
        check(len(prefix)<=544,"slot size")
        frame=prefix.ljust(544,b"\0")
        slots[(i-1)%2]=frame
        current=struct.pack(">Q",i)+h(frame)
        log+=prev+current+h(prev+current)
        prev=current
    check(digest(b"".join(slots))==files["forecast.slots"] and
          digest(log)==files["forecast.witness"] and
          digest(slots[0])==replay["owner_tip"],"original slots, acknowledgements and cold tip")
    return dict(slot_bytes=sum(map(len,slots)),witness_bytes=len(log),sequence=5)


def review(doc):
    body=doc["producer"]
    verify(body)
    r=body["prepared"]
    replay=doc["replay"]
    pair=h(b"hepta.agentd.sparse-mem.binary.v1\0"+h(b"action.read")+h(b"action.read.alternate"))
    snapshots=[bytes.fromhex(k) for k in doc["checkpoints"]]
    check(list(map(len,snapshots))==[418,251,523,251] and
          [digest(k) for k in snapshots]==r["checkpoints"]==replay["checkpoints"] and
          replay["final_pin"]==r["checkpoints"][-1] and replay["updates"]==2 and
          replay["heads"]==r["heads"],"current owner evidence")
    for name,raw in zip(KEYS,snapshots,strict=True):
        check(body["files"][name+".bin"]==digest(raw),"retained identity")
    check(body["files"]["cold/REPLAY.json"]==digest(encode(replay).rstrip(b"\n")),"cold report")
    head=pair
    loss=[0]*9
    prior=b"\0"
    prev_lineage=None
    for j,label in enumerate((b"independent-test-negative",b"independent-test-positive")):
        a,b=snapshots[2*j:2*j+2]
        start=b"HEPF0001"+pair+head+struct.pack(">9Q",*loss)+prior+b"\1"
        check(a.startswith(start),"pending header")
        suffix=a[len(start):]
        model,lineage,state,features,request,receipt=[suffix[i:i+32] for i in range(0,192,32)]
        seq,*scores=struct.unpack(">10Q",suffix[192:])
        check(seq==r["anchors"][j] and receipt.hex()==r["evaluation_receipts"][2*j] and
              (prev_lineage is None or lineage==prev_lineage) and model.hex()==r["models"][2*j],
              "same actual questions")
        prev_lineage=lineage
        confidence=vote(loss,scores)
        check(confidence<<10==r["confidence_q32"][j*2],"confidence")
        prediction=h(b"hepta.agentd.sparse-mem.forecast.v1\0"+model+state+features+request+
                     struct.pack(">11Q",seq,*scores,confidence))
        check(prediction.hex()==r["predictions"][2*j],"pending forecast")
        frame=encode([j,loss,scores,j])
        new=[ref("update",x,p,j) for x,p in zip(loss,scores,strict=True)]
        trace=[["update",x,p,j,v] for x,p,v in zip(loss,scores,new,strict=True)]
        reply=encode(dict(trace=trace,value=new))
        check(body["files"][f"cold/{j:02}-begin.json"]==digest(frame) and
              body["files"][f"cold/{j:02}-return.json"]==digest(reply),"physical replay")
        loss=new
        head=h(b"hepta.agentd.sparse-mem.feedback.v1\0"+prediction+h(label)+
               struct.pack(">10Q",j*U,*loss))
        check(head.hex()==r["heads"][j],"settlement identity")
        prior=b"\1"+lineage+struct.pack(">Q",seq)+prediction+h(label)+bytes([j])
        expected=b"HEPF0001"+pair+head+struct.pack(">9Q",*loss)+prior+b"\0"
        check(expected==b,"complete resulting checkpoint")
    check(loss==body["prediction"]["final_loss"],"same endpoint")
    return dict(report=digest(encode(doc)),stages=4,payload=list(map(len,snapshots)),
                storage=storage(body,pair,snapshots,replay),
                reproduced_updates=2,extra_scalar_calls=18,ordinary_persistence=False)


def collect(root):
    report=dict(producer=audit(root),replay=read(root/"cold/REPLAY.json"),
                checkpoints=[(root/(k+".bin")).read_bytes().hex() for k in KEYS])
    review(report)
    return report


if __name__=="__main__":
    value=collect(Path(sys.argv[1])) if len(sys.argv)>1 else review(read(HERE/"forecast_cold.json"))
    sys.stdout.buffer.write(encode(value))
