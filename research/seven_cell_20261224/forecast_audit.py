"""Independent checks of the retained qualification transport, without dispatch."""
from collections import Counter
import json
from pathlib import Path
import struct
import sys

from room_data import check,digest,encode
from site_data import HERE,read
from decay_native import ref,U,M

LIB = "22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8"
MEM = "7f7e756e5c84702ea96a10aef6588ed1b8e3712b1f37b873c7a2cc3df5cebf38"
PRED = "b246c18ef90b7af5ad3433dc8d9e66adb99b8d5b7a3738118188959849bd9f0f"


def memory(root,program=None,*,state=None):
    if program is None:
        program=[(g,op,21*(1<<19) if op==1 else 0)
                 for g,op in [(7,1),(9,4),(9,1),(7,3),(9,3),(7,3),(9,3)]]
    n=len(program)
    entries = [json.loads(v) for v in (root/"NATIVE.jsonl").read_bytes().splitlines()]
    log = [json.loads(v) for v in (root/"TRANSPORT.jsonl").read_bytes().splitlines()]
    check(len(entries)==n and len(log)==3*n+1 and log[-1]==dict(phase="port_closed",attempts=n,
          confirmed_f0_calls=n,known_not_started=0,unknown_f0_attempts=0),"memory accounting")
    seen = {} if state is None else state
    calls = []
    for i,(record,(slot,op,operand)) in enumerate(zip(entries,program,
                                              strict=True)):
        begin,reply,end = log[3*i:3*i+3]
        check([r["phase"] for r in (begin,reply,end)]==["begin","reply","f0_confirmed"]
              and all(r["attempt"]==i+1 for r in (begin,reply,end)) and reply["exit_success"]
              and reply["exit_code"]==0 and not reply["io_errors"] and not reply["stdout_exceeded_bound"]
              and json.loads(bytes(reply["stdout"]))==record,"transport")
        check(all(record[k]==begin[k] for k in ("source","command","library_sha256","bridge_sha256"))
              and record["library_sha256"]==LIB and record["bridge_sha256"]==MEM
              and record["buffers_preserved"] and record["status"]==end["status"]==88 and
              record["native_ns"]==end["native_ns"],"MEM identities")
        source,command,out = [bytes(record[k]) for k in ("source","command","output")]
        values = list(struct.unpack("<8Qi",source))
        epoch,revision = values[3:5]
        check(values[2]==slot and seen.get(slot,source)==source,"MEM predecessor")
        target = epoch+int(op==4)
        expected = (1,op,slot,epoch,revision,revision+1,target,0,operand)
        check(struct.unpack("<8Qi",command)==expected,"macro program")
        prefix,returned = bytes(16),bytes(4)
        if op==3:
            prefix = struct.pack("<QQ",values[6],epoch)
            returned = struct.pack("<i",values[8])
        else:
            values[6],values[8] = int(op==1),expected[-1]
        values[3:6] = (target,revision+1,revision+1)
        new = struct.pack("<8Qi",*values)
        check(prefix+new+returned==out,"MEM return")
        seen[slot] = new
        calls.append(digest(source+command+out))
    return calls


def calculate(history,scores,y,counts):
    trace = []
    def f0(k,*args):
        val = ref(k,*args)
        trace.append([k,*args,val])
        counts[k] += 1
        return val
    if y<0:
        num = den = 0
        for p,state in zip(scores,history,strict=True):
            w = M
            for k in range(8,0,-1):
                w = f0("term",state-min(history),w,k)
            for _ in range(7):
                w = f0("term",w,w,0)
            num = f0("sum",num,w,p)
            den = f0("sum",den,w,1)
        expect = f0("vote",num,den)
    else:
        expect = [f0("update",a,p,y) for a,p in zip(history,scores,strict=True)]
    return dict(value=expect,trace=trace)


def numeric(root,records):
    s,f,l = U//4,21*U//32,21*U//32
    scores = [s,f,l,(s+f)//2,(s+l)//2,f,(s+f+l+1)//3,s,f]
    history = [0]*9
    found = []
    counts = Counter()
    digests = []
    for i,y in enumerate((-1,-1,0,-1,1)):
        request = read(root/f"{i:02}-begin.json")
        result = read(root/f"{i:02}-return.json")
        check(request==[i,history,scores,y],"PRED invocation order and state")
        expected=calculate(history,scores,y,counts)
        if y<0:
            found.append(expected["value"]<<10)
        else:
            history=expected["value"]
        check(result==expected,"HIA readout")
        digests.append(digest(encode([request,result])))
    check(records["confidence_q32"]==found,"actual scores")
    return dict(count=dict(counts),calls=digests,final_loss=history)


def verify(data):
    r = data["prepared"]
    a,b,c = r["models"]
    x,y,z = r["confidence_q32"]
    check(a==b!=c and x==y>1<<31>z and r["anchors"][0]<r["anchors"][1],"adaptation")
    check(r["same_committed_readset"] and r["memory_calls"]==7 and
          r["selected"]==["action.read","action.read","action.read.alternate"],"actual choice")
    check(len(set(r["predictions"]))==3 and len(set(r["heads"]))==2 and
          all(len(v)==64 and int(v,16)>0 for v in r["evaluation_receipts"]),"evidence")
    check(len(data["mem"])==7 and len(data["prediction"]["calls"])==5 and
          data["prediction"]["count"]==dict(update=18,term=405,sum=54,vote=3),"counts")
    return dict(accepted=True,conditional_test_only=True,report=digest(encode(data)))


def audit(root):
    check(digest((root/"forecast_native.py").read_bytes())==PRED,"PRED bridge")
    prepared = read(root/"PREPARED.json")
    names = sorted(p for p in root.rglob("*") if p.is_file())
    def pins():
        return {p.relative_to(root).as_posix():digest(p.read_bytes()) for p in names}
    initial = pins()
    answer = dict(prepared=prepared,mem=memory(root),prediction=numeric(root,prepared),
                  files=initial,bytes=sum(f.stat().st_size for f in names))
    check(initial==pins(),"custody")
    verify(answer)
    return answer


if __name__=="__main__":
    result = audit(Path(sys.argv[1])) if len(sys.argv)==2 else verify(read(HERE/"forecast_audit.json"))
    sys.stdout.buffer.write(encode(result))
