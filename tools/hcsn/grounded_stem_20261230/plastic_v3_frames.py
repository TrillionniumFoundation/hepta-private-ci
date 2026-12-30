"""Offline HPTACJ03 + HPTNWA01 verification for the two recovered runs only."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from struct import pack,unpack,unpack_from
if __package__:
    from . import plastic_v3_verify as v
else:
    import plastic_v3_verify as v

need=v.need
HERE=Path(__file__).resolve().parent
MODES=("sequential","paired")
NAMES=("learning.journal","learning.witness")


def u64(x):
    return pack(">Q",x)


def ppm(x,y):
    return (1_000_000*x+y-1)//y


def raw_sha(x):
    return sha256(x).digest()


def inspect(report,journal,witness):
    v.verify(report)
    need(journal[:8]==b"HPTACJ03" and witness[:8]==b"HPTNWA01", "header")
    need(len(witness)==112*(96+1) and raw_sha(witness[:80])==witness[80:112],"witness header")
    previous=raw_sha(journal[:40])
    cursor=40
    counts=[]
    last_checkpoint=bytes(32)
    for i,row in enumerate(report["rows"]):
        a=row["artifact"]
        request=bytes.fromhex(a["request"])
        slot=a["frame"]["slot"]
        cost=row["cost"]
        first=cursor
        frames=[]
        for j,tag in enumerate((3,4,0)):
            k=3*i+j+1
            need(cursor+4<=len(journal),"frame missing")
            size=unpack_from(">I",journal,cursor)[0]
            end=cursor+4+size+32
            need(0<size<=131072 and end<=len(journal),"frame length")
            body=journal[cursor+4:end-32]
            need(body[0]==tag and body[1:9]==u64(0),"frame type")
            check=raw_sha(b"hepta.cell.journal.frame.v1"+previous+u64(k)+u64(size)+body)
            need(check==journal[end-32:end],"journal chain")
            w=witness[112*k:112*(k+1)]
            link=u64(k-1)+(previous if k>1 else bytes(32))+u64(k)+check
            need(w==link+raw_sha(link),"witness chain")
            frames.append(body)
            previous,cursor=check,end
        admission,queue,payload=frames
        need(request in admission and payload[177:209]==request,"input identity")
        operation=("observation-"+str(i)).encode()
        need(queue[9:]==u64(len(operation))+operation+queue[-40:]
             and queue[-8:]==u64(cost["queue"]),"queue")
        sequence,clock=unpack_from(">QQ",payload,209)
        deadline,decided,committed=unpack_from(">QQQ",payload,25)
        need(sequence==i+1 and deadline==clock+10_000_000
             and 0<clock<=decided<=committed<deadline,"deadline")
        pulse=u64(9)+b"".join(u64((1<<24)*int(j==slot)) for j in range(9))
        lead=2*pulse+u64(len(operation))+operation
        need(payload[225:225+len(lead)]==lead,"pulse or operation")
        start=225+len(lead)
        need(payload[start:start+32]==request and payload[start+128:start+160]==last_checkpoint,
             "receipt or checkpoint")
        last_checkpoint=payload[start+160:start+192]
        need(len(last_checkpoint)==32 and last_checkpoint!=bytes(32),"checkpoint")
        pick=f"slot-{slot}".encode()
        need(payload[start+224:start+232+len(pick)]==u64(len(pick))+pick,"selected candidate")
        numbers=unpack(">7Q",payload[-56:])
        need(numbers[:5]==tuple(cost[k] for k in ("latency","queue","rss","transient","state"))
             and numbers[5]>0 and numbers[6]==0,"resource mismatch")
        counts.append((cursor-first,336,cost["state"]))
    need(cursor==len(journal),"unconsumed bytes")
    need(all(sha256(x).hexdigest()==report["journals"][name]
             for name,x in zip(NAMES,(journal,witness),strict=True)),"native file digest")
    plain=[ppm(j,c) for j,_,c in counts]
    both=[ppm(j+w,c) for j,w,c in counts]
    return dict(journal_bytes=len(journal),witness_bytes=len(witness),headers=152,
                frames=96,commitments=32,matched_cost_fields=160,
                byte_counts=[list(x) for x in counts],
                journal_only_ppm=[min(plain),max(plain)],
                with_witness_ppm=[min(both),max(both)],
                with_witness_above_4x=sum(x>4_000_000 for x in both),
                native_runtime_qualification=False)



def derive(report,session):
    j,w=[(session/k).read_bytes() for k in NAMES]
    return dict(format="hepta.plastic.storage.v3",mode=report["mode"],
                report_sha256=v.digest(report),journals=report["journals"],
                reader=v.checksum(Path(__file__)),summary=inspect(report,j,w))


def verify(report,record):
    """Only the derived record is public. Full parsing requires local journal files."""
    v.verify(report)
    need(record["mode"]==report["mode"] and record["format"]=="hepta.plastic.storage.v3"
         and record["report_sha256"]==v.digest(report)
         and record["reader"]==v.checksum(Path(__file__))
         and record["journals"]==report["journals"],"record")
    s=record["summary"]
    rows=[[5710+3*(i>=10),336,r["cost"]["state"]] for i,r in enumerate(report["rows"])]
    ratios=[ppm(j+w,c) for j,w,c in rows]
    journal=[ppm(j,c) for j,w,c in rows]
    need(s["byte_counts"]==rows and s["headers"]==152 and s["frames"]==96
         and s["journal_bytes"]==40+sum(x[0] for x in rows)
         and s["witness_bytes"]==112+sum(x[1] for x in rows)
         and s["matched_cost_fields"]==160 and s["commitments"]==32
         and s["journal_only_ppm"]==[min(journal),max(journal)]
         and s["with_witness_ppm"]==[min(ratios),max(ratios)]
         and s["with_witness_above_4x"]==sum(t>4_000_000 for t in ratios)
         and s["native_runtime_qualification"] is False,"storage arithmetic")
    return {k:x for k,x in s.items() if k!="byte_counts"}


def load(mode):
    report=HERE/("plastic_v3_"+mode+".json")
    summary=HERE/("plastic_v3_storage_"+mode+".json")
    return json.loads(report.read_bytes()),json.loads(summary.read_bytes())


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--audit",nargs=3,metavar=("REPORT","SESSION","DEST"))
    args=parser.parse_args()
    if args.audit:
        src,session,dst=map(Path,args.audit)
        rep=json.loads(src.read_bytes())
        out=derive(rep,session)
        print(json.dumps(verify(rep,out),sort_keys=True))
        with dst.open("x") as fp:
            json.dump(out,fp,indent=2,sort_keys=True)
            fp.write("\n")
    else:
        for mode in MODES:
            print(mode,json.dumps(verify(*load(mode)),sort_keys=True))
