"""Rebuild the prepared question, the bytes actually read, and the resulting loss."""
from collections import Counter
from pathlib import Path
import struct
import sys

from room_data import check,digest,encode
from site_data import read
from read_data import panel,decode,side_record,CSV
from forecast_audit import LIB,MEM,PRED,memory,calculate,U
from forecast_cold import h

PAIR=h(b"hepta.agentd.sparse-mem.binary.v1\0"+h(b"action.read")+h(b"action.read.alternate"))
ROOT_PIN="a262acf21b8d507a089b265a49873be8850d9143ecd821ef811e1a0387804f46"


def scores(s,f,l):
    return [(s+2)//4,(f+2)//4,(l+2)//4,(s+f+4)//8,(s+l+4)//8,
            (f+l+4)//8,(s+f+l+6)//12,(min(s,f,l)+2)//4,(max(s,f,l)+2)//4]


def sealed(data):
    return data+h(data)


class Witness:
    def __init__(self,scope,objective):
        self.slots=[None,None]
        self.log=sealed(b"HPTNWA01"+scope+objective+struct.pack(">Q",1))
        self.prev=bytes(40)
        self.seq=0
        self.advance(b"HEPF0001"+PAIR+PAIR+bytes(74))

    def advance(self,snapshot):
        self.seq+=1
        b=b"HFPW0001"+struct.pack(">QH",self.seq,len(snapshot))+snapshot
        check(len(b)<=544 and self.seq<=21,"capacity")
        frame=b.ljust(544,b"\0")
        self.slots[(self.seq-1)%2]=frame
        entry=struct.pack(">Q",self.seq)+h(frame)
        self.log+=sealed(self.prev+entry)
        self.prev=entry
        return digest(frame)

    def finish(self,folder,r):
        check((folder/"witness").read_bytes()==self.log and
              (folder/"slots").read_bytes()==b"".join(self.slots) and r["tip"]==self.prev[8:].hex(),
              "independent storage")


def block(folder,items,n,manifest,*,version,phases=None):
    files=sorted(p for p in folder.rglob("*") if p.is_file())
    def pins():
        return {p.relative_to(folder).as_posix():digest(p.read_bytes()) for p in files}
    before=pins()
    for k,pin in [("memory.so",LIB),("forecast_native.py",PRED),("mem_pair_native.py",MEM)]:
        check(before[k]==pin,"bridge")
    for i,(q,f,w,y) in enumerate(items):
        for suffix,b in [("input",struct.pack(">QBi",q,f,w)),("1",side_record(q,y,1)),("0",side_record(q,y,0))]:
            name=f"{i}.{suffix}"
            check(before[name]==manifest[f"b{n:02}/{name}"]==digest(b),"partition and input")
    count=Counter()
    program=[]
    calls=0
    r=read(folder/"READS.json") if phases is None else phases
    check(0<len(r["rows"])<=10 and r.get("intent_format","HRA1")==version,"block format")
    scope=h(f"hourly-read-{n}-{items[0][0]}".encode())
    check(scope.hex()==r["scope"],"scope")
    witness=Witness(scope,bytes.fromhex(r["objective"]))
    head=PAIR
    prior=b"\0"
    lineage=None
    loss=[0]*9
    out=[]
    def native(old,experts,y):
        nonlocal calls
        frame=read(folder/f"{calls:02}-begin.json")
        actual=read(folder/f"{calls:02}-return.json")
        check(frame==[calls,old,experts,y],"prediction request")
        check(actual==calculate(old,experts,y,count),"prediction trace")
        calls+=1
        return actual["value"]

    for i,row in enumerate(r["rows"]):
        q,f,w,y=items[i]
        check(q==row["q"] and row["anchor"]==5+2*i,"query key and readset anchor")
        if not i:
            program.append((7,1,w))
        program.extend([(9,4,0),(9,1,w),(7,3,0),(9,3,0)])
        experts=scores(items[0][1]*U,items[0][2],w)
        frozen=native([0]*9,experts,-1)
        live=native(loss,experts,-1)
        check(row["predictions"]==[frozen<<10,live<<10],"prepared confidence")
        for p,a in zip((frozen,live),row["prepared"],strict=True):
            check(a in (0,1) and (p==U//2 or a==int(p>U//2)),"selection")
        check(row["prior"]==head.hex() and int(row["control_receipt"],16)>0,"predecessor")
        pending=(folder/f"{i}.pending").read_bytes()
        start=b"HEPF0001"+PAIR+head+struct.pack(">9Q",*loss)+prior+b"\1"
        check(pending.startswith(start) and len(pending)==len(start)+272,"pending")
        p=pending[len(start):]
        model,origin,state,features,request,receipt=[p[k:k+32] for k in range(0,192,32)]
        if lineage is None:
            lineage=origin
        check(lineage==origin and receipt.hex()==row["receipt"] and any(receipt),"lineage")
        check(p[192:]==struct.pack(">10Q",row["anchor"],*experts),"exact source")
        prediction=h(b"hepta.agentd.sparse-mem.forecast.v1\0"+model+state+features+request+
                     p[192:]+struct.pack(">Q",live))
        check(prediction.hex()==row["prediction"] and witness.advance(pending)==row["waiting"],"intent binding")
        ctrl,a=row["prepared"]
        chain=version.encode("ascii")+struct.pack(">QB",q,a)
        if version=="HRA2":
            check(witness.seq==2*i+2,"original witness sequence")
            chain+=scope+bytes.fromhex(r["objective"])+struct.pack(">QQ",1,witness.seq)
        chain+=bytes.fromhex(row["waiting"])+prediction+receipt
        check(len(chain)==(189 if version=="HRA2" else 109),"intent length")
        check((folder/f"{i}.intent").read_bytes()==chain,"initial choice")
        outcome=None if y is None else int(y>=75)
        reads=1+int(a!=outcome)
        check(row["reads"]==reads,"charge")
        for j,side in enumerate([a,1-a][:reads]):
            response=(folder/f"{i}.return{j}").read_bytes()
            check(response==side_record(q,y,side),"read-back")
            chain+=response
        check(len(list(folder.glob(f"{i}.return*")))==reads,"no unaccounted reply")
        out.append([f,w,outcome,frozen,live,ctrl,a,reads])
        if outcome is None:
            check("after" not in row and not (folder/f"{i}.after").exists() and
                  len(r["rows"])==i+1,"no update for unanswered query")
            break
        check(i<9 or len(r["rows"])==10,"last")
        evidence=h(chain)
        check(row["evidence"]==evidence.hex(),"actual receipt")
        loss=native(loss,experts,outcome)
        head=h(b"hepta.agentd.sparse-mem.feedback.v1\0"+prediction+evidence+struct.pack(">10Q",outcome*U,*loss))
        prior=b"\1"+lineage+struct.pack(">Q",row["anchor"])+prediction+evidence+bytes([outcome])
        after=b"HEPF0001"+PAIR+head+struct.pack(">9Q",*loss)+prior+b"\0"
        check((folder/f"{i}.after").read_bytes()==after and row["after"]==head.hex(),"committed result")
        current=witness.advance(after)
        if phases is not None:
            check(row["ack"]==current,"each cold settlement witness")
    check(len(out)==10 or out[-1][2] is None,"no silent early stop")
    witness.finish(folder,r)
    check(len(list(folder.glob("*-begin.json")))==len(list(folder.glob("*-return.json")))==calls==r["calls"],
          "native invocations")
    if phases is None:
        check(len(memory(folder,program))==r["memory"],"memory accounting")
    else:
        state={}
        offset=0
        for j in range(len(out)):
            end=offset+4+int(j==0)
            calls_mem=memory(folder/f"{j}.mem",program[offset:end],state=state)
            check(len(calls_mem)==end-offset,"cold memory")
            offset=end
        check(offset==len(program)==r["memory"],"cross-process memory accounting")
    check(before==pins() and files==sorted(p for p in folder.rglob("*") if p.is_file()),"immutable collection")
    return dict(rows=out,scalar=dict(count),memory=r["memory"],mem_ns=r["mem_ns"],calls=calls,
                files=len(files),bytes=sum(p.stat().st_size for p in files),manifest=digest(encode(before)))


def audit(source,inputs,roots,*,version='HRA2'):
    check(version in ('HRA1','HRA2'),'explicit version')
    tr,blocks=panel(decode(source))
    manifest=read(inputs/"MANIFEST.json")
    check(digest(encode(manifest))==ROOT_PIN and len(manifest)==720 and
          read(inputs/"TRAINING.json")["training"]==tr,"training and views")
    records,batches=[],[]
    for root in roots:
        meta=read(root/"BATCH.json")
        check(meta["status"]==0 and meta["start"]==len(records)<meta["end"]<=24 and meta["mode"]=="public",
              "all batches")
        batches.append(meta)
        for n in range(meta["start"],meta["end"]):
            records.append(block(root/f"b{n:02}",blocks[n],n,manifest,version=version))
    check(len(records)==24,"panel")
    result=dict(csv=CSV,inputs=ROOT_PIN,training=tr,records=records,batches=batches)
    if version=="HRA2":
        result["intent_format"]=version
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(audit(Path(sys.argv[1]),Path(sys.argv[2]),list(map(Path,sys.argv[3:])))))
