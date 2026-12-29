"""Independent check of the frozen synthetic fixture and six observer records."""
import argparse
from base64 import b64decode
import hashlib
import json
from pathlib import Path
import struct
import zlib

ROOT=Path(__file__).resolve().parent
CODE="4494fb069c953ff30f5f464e074f374c25019baf3a28be5a004d9b93ca97c124"
VECTOR="211a0bf9c7904d84161c53b1a30e4d7b5e0cc76f7044aa4b0cb6b0a9322d3e33"
NAMES=("libraries.bin","runtime.bin","base.bin","tokenizer.bin")
LOGICAL=NAMES[:-1]+("tokenizer.json",)


def ck(ok,why):
    if not ok:
        raise ValueError(why)


def digest(b):
    return hashlib.sha256(b).digest()


def h(b):
    return digest(b).hex()


def fixture():
    """Controller check only. The endpoint never executes this file."""
    descriptor=(ROOT/"vector449.json").read_bytes()
    ck(h(descriptor)==VECTOR and h((ROOT/"replica449.py").read_bytes())==CODE,"frozen inputs")
    v=json.loads(descriptor)
    wire=zlib.decompress(b64decode(v["wire_zlib_b64"],validate=True))
    ck(len(wire)==2413 and h(wire)==v["wire_sha256"] and wire[:4]==b"TCV1","wire")
    ck(hashlib.sha512(b"TRNM/Cell/CompleteVersion/v1\0"+wire).hexdigest()==v["commitment_sha512"],"commitment")
    # Walk only the length frames. Check each TCM1 tail directly from the payload.
    def frame(i):
        end=i+4+int.from_bytes(wire[i:i+4],"big")
        return wire[i+4:end],end
    m,i=frame(4)
    env,i=frame(i)
    ck(wire[i:i+2]==b"\0\4" and m[:4]==b"TMR1" and env[:4]==b"TCD1","version inventory")
    i+=2
    records={}
    for _ in range(4):
        b,i=frame(i)
        ck(b[:4]==b"TCM1","member")
        records[b[-148:-116]]=b
    ck(i==len(wire) and len(records)==4,"unique members")
    closure=digest(b"trnm.cell-dependency-closure.v1\0"+env)
    ck(closure.hex()==v["environment_closure"] and
       h(b"trnm.cell-model-release-root.v1\0"+m)==v["model_root"],"roots")
    router=digest(b"trnm.cell-model-router-roster.v1\0\0\0")+b"\0"
    ck(m[-33:]==router,"no routes")
    envroot=h(b"trnm.cell-model-release-root.v1\0TMR1"+struct.pack(">I",len(env))+env+router)
    summary=dict(commitment_sha512=v["commitment_sha512"],wire_sha256=h(wire),model_root=v["model_root"],
                 environment_closure=closure.hex(),derived_empty_roster_environment_root=envroot)
    files=[]
    allbytes={}
    for j,(name,tag) in enumerate(zip(NAMES,(11,12,21,22))):
        data=bytes((tag+(i%251))&255 for i in range(32769))
        allbytes[name]=data
        b=records[digest(data)]
        start=5+b[4]+5*32
        ck(b[start-32:start]==(bytes([5])*32 if j<2 else closure),"context")
        ck(b[start:start+48]==struct.pack(">Q32sII",len(data),digest(data),16384,3),"dimensions")
        chunks=[]
        for ix,(size,ref) in enumerate(struct.iter_unpack(">I32s",b[start+48:])):
            value=data[ix*16384:ix*16384+16384]
            ck(size==len(value) and digest(value)==ref,"chunk")
            chunks.append(ref.hex())
        ck(len(chunks)==3,"chunk count")
        member=digest(b"trnm.cell-manifest.v1\0"+b)
        component=env if j<2 else m
        ck(component.count(member)==2 and component.count(digest(data))==1 and
           component.count(LOGICAL[j].encode())==1,"closure and release")
        files.append(dict(name=LOGICAL[j],manifest=member.hex(),payload=h(data),bytes=len(data),chunks=chunks))
    report=dict(version=summary,files=files,ordered_payload_sha256=h(b"".join(allbytes.values())),
                payload_B=sum(map(len,allbytes.values())),chunk_checks=sum(len(x["chunks"]) for x in files))
    return descriptor,wire,allbytes,report


def identity(wire,report,slot):
    return b"R449"+slot.to_bytes(2,"big")+digest(wire)+bytes.fromhex(report["version"]["commitment_sha512"])


def verify(entries,wire,report):
    result=[]
    for slot in (1,2,3):
        pointer=identity(wire,report,slot)
        for mode in ("install","read"):
            row=entries[slot,mode]
            ck(row["agent_sha256"]==CODE and row["source_vector_pin"]==VECTOR,"agent and vector")
            ck(row["schema"]=="local-tcv1-physical-v1" and row["production_observation"] is False and
               (row["slot"],row["mode"])==(slot,mode),"event")
            ck(row["replica"]==report and row["payload_B_per_scan"]==131076 and
               row["chunks_per_scan"]==12 and row["version_B"]==len(wire),"actual payloads")
            ck(row["pointer_sha256"]==h(pointer) and row["pointer_B"]==len(pointer)==102,"activation")
            ck(row["source_scans"]==int(mode=="install") and row["replica_scans"]==1,"scans")
            ck(len(row["directory_sync"])==(4 if mode=="install" else 0)
               and all(type(a) is bool for a in row["directory_sync"]),"directory sync")
        result.append(dict(slot=slot,pointer_sha256=h(pointer),synced=sum(entries[slot,"install"]["directory_sync"]),
                           python=[entries[slot,m]["python"] for m in ("install","read")]))
    ck(len(entries)==6 and len({x["pointer_sha256"] for x in result})==3,"three slot identities")
    return dict(slots=result,version=report["version"],ordered_payload_sha256=report["ordered_payload_sha256"],
                verified_receipts=len(entries),physical_payload_B=3*report["payload_B"],
                active_logical_B=3*(report["payload_B"]+len(wire)+102),
                cold_read_chunks=36,install_source_chunks=36,install_stage_chunks=36,
                all_pass_payload_B=9*report["payload_B"],production_observation=False)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("receipts",type=Path)
    args=p.parse_args()
    _,wire,_,report=fixture()
    entries={}
    for n in (1,2,3):
        for op in ("install","read"):
            b=(args.receipts/("%s-%d.json"%(op,n))).read_bytes()
            ck(len(b)<5000 and len(b.splitlines())==1,"one line")
            entries[n,op]=json.loads(b)
    print(json.dumps(verify(entries,wire,report),indent=2,sort_keys=True))


if __name__=="__main__":
    main()
