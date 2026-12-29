"""Replay paired offline receipts without loading any other data source or writing files."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import runpy
import struct

BASE=Path(__file__).resolve().parent
DEPS={
 "work439/agent439.py":"2a166517e4ecf390e7896cde83fc2a628972a7342db97489e2c862f6543cc97f",
 "work439/client439.py":"cf8c437777ed09938e8a9f8d4c8c3407ec3153d86b7ee67c9552b8c281903011",
 "work439/local439.json":"ccd969edec462abbd03d98147ff7d32bc52c7145590ec0def117c0fb74ddba06",
 "work434/discovery434.py":"11f45133d15d5055c707352f24a8051da0a3e9aa7a9050cc575f0d64e420efdc",
 "work419/inputs419.json":"1e07b9307ebda22bef4f94b068976a6f74f79f3dbd9dca47cccf2e19bba6425a",
 "work419/stripe412.py":"95fed0f50719885964493bbb2c373f80a9ab7f525cf0e425fdc97b5b762867d9",
 "work419/reader408.py":"26b0528b560bd1003ce43ac921d56942700528bafe9ce16ba0f1fbb5f753cb2d"}
CAPTURE="845b21fc6375289d1c6d7debee298333a81071b20100bbeb93f82863f20314b8"
SCHEDULE={1:[10,20,30],2:[10,20,30],3:[10],4:[10,30],5:[15],6:[10,30],7:[10,15]}
ROOT=bytes.fromhex("bddb70ffdff44a9ffc5355f1b41b71552a98a7f7e1520072c1b4dc8fdd32b785")
ROLES={10:"A",20:"B",30:"C",15:"B"}


def check(ok,step):
    if not ok:
        raise ValueError(step)


def h(b):
    return hashlib.sha256(b).hexdigest()


def canon(d):
    return (json.dumps(d,sort_keys=True,separators=(",",":"))+"\n").encode("ascii")


def raw(s):
    b=base64.b64decode(s,validate=True)
    check(base64.b64encode(b).decode()==s,"base64 canonical")
    return b


class Archive:
    """The existing relay CLI expects path-like read_bytes access to replies."""
    def __init__(self,d,name="capture440.json"):
        self.name=name
        self.data=d

    def __truediv__(self,name):
        return Archive(self.data[name],name)

    def read_bytes(self):
        return self.data


def pairs(check_originals):
    payload=(BASE/"capture440.json").read_bytes()
    check(h(payload)==CAPTURE,"capture pin")
    d=json.loads(payload)
    check(d["schema"]=="hsd2.batch.paired-ascii.v1","format")
    check([(row["wave"],row["peer"]) for row in d["pairs"]]==
          [(n,i) for n,peers in SCHEDULE.items() for i in peers],"14 planned jobs")
    if check_originals:
        expected={"%d-%d.json"%(n,i) for n,j in SCHEDULE.items() for i in j}
        for folder in ("plans","receipts"):
            check({p.name for p in (BASE/folder).glob("*.json")}==expected,"original names")
    jobs={}
    files={}
    alternate_order=0
    for row in d["pairs"]:
        n,i=row["wave"],row["peer"]
        filename="%d-%d.json"%(n,i)
        decoded={}
        for k in ("plans","receipts"):
            item=row[k]
            b=item["text"].encode("ascii")
            check((len(b),h(b))==(item["bytes"],item["sha256"]),"retained raw bytes")
            if check_originals:
                check(b==(BASE/k/filename).read_bytes(),"raw source")
            data=json.loads(b)
            check((data["wave"],data["peer"])==(n,i),"paired route")
            decoded[k]=data
            if k=="plans" and n==1:
                check(b==b'{"peer":%d,"wave":1,"calls":[]}\n'%i and b!=canon(data),"first key order")
                alternate_order+=1
            else:
                check(b==canon(data),"JSON line")
            if k=="receipts":
                files[filename]=b
        job,out=decoded["plans"],decoded["receipts"]
        check(out["request"]==h(canon(job)) and out["role"]==ROLES[i],"actual normalized request")
        jobs[n,i]=job,out
    check(alternate_order==3,"all first-wave keys")
    return jobs,files,d["operator_notes"]


def normalized(jobs,old):
    check(len(old["receipts"])==14,"reference population")
    prev={}
    different_python=different_prior=0
    versions={}
    for rec in old["receipts"]:
        key=rec["wave"],rec["peer"]
        j,actual=jobs[key]
        i=rec["peer"]
        check(i not in versions or versions[i]==actual["python"],"same interpreter per role")
        versions[i]=actual["python"]
        check(h(canon(j))==rec["job"] and len(canon(j))==rec["stdin_canonical_B"],"same earlier job")
        different_python+=int(actual["python"]!=rec["python"])
        different_prior+=int(actual["prior"]!=prev.get(i))
        expect=dict(actual,python=rec["python"],prior=prev.get(i))
        check(h(canon(expect))==rec["receipt"],"normalized stdout")
        prev[i]=h(canon(dict(input=j,output=expect)))
        check(prev[i]==rec["local_record"],"normalized endpoint history")
    return dict(versions=versions,changed_python_fields=different_python,
                changed_previous_pins=different_prior,normalized_receipts_matched=14,
                normalized_endpoint_records_matched=14,raw_key_order_differences=3)


def matrix(jobs,pins):
    rid=bytes.fromhex(h(b"HSD2/release/1"+ROOT+(4).to_bytes(4,"big")+
                        bytes.fromhex(pins["frame_sha256"][-1])))
    def offer(i,duration):
        return struct.pack(">HcI32sI",i,ROLES[i].encode(),63,
                           bytes.fromhex(jobs[(5 if i==15 else 1),i][1]["package"]),duration)
    for n,peers in [(1,(10,20,30)),(4,(10,30)),(5,(15,))]:
        for i in peers:
            check(raw(jobs[n,i][1]["offer"])==offer(i,6 if n==1 else 12),"actual offer")
    for n,providers,life,remaining in ((2,(10,20,30),6,6),(6,(10,15,30),12,10)):
        announce=[b"HLA1"+rid+offer(i,life) for i in providers]
        expected=[b"HLK1"+life.to_bytes(4,"big")]*3
        expected.append(b"HLR1\x00\x03"+b"".join(offer(i,remaining) for i in providers))
        for i in SCHEDULE[n]:
            job,out=jobs[n,i]
            check(list(map(raw,job["calls"]))==announce+[b"HLQ1"+rid],"registrations")
            check(list(map(raw,out["replies"]))==expected,"leases and expiry")
    return rid.hex()


def independent(jobs,src):
    def exchange(n,i):
        job,out=jobs[n,i]
        check(len(job["calls"])==len(out["replies"])==1,"one read")
        return raw(job["calls"][0]),raw(out["replies"][0])
    q,ans=exchange(3,10)
    check(q==b"HDQ1"+ROOT and ans[:36]==b"HDR1"+ROOT,"actual index")
    index=ans[36:]
    check(h(index)==ROOT.hex() and index==raw(src["index"]),"original directory")
    magic,length,n,flags,archive=struct.unpack(">4sHBB32s",index[:40])
    check((magic,length,n,flags)==(b"HSD2",2899,6,60),"layout")
    table=index[40:52]
    cuts=(0,)+struct.unpack(">6H",table)
    check(cuts==(0,462,924,1383,1772,2090,2899),"frame boundaries")
    widths=[(y-x+1)//2 for x,y in zip(cuts,cuts[1:])]
    # Require the actual forwarded fields, not just a matching reconstructed object.
    proof=jobs[5,15][0]["repair"]
    check(tuple(map(raw,proof["index"]))==(q,ans),"unchanged index relay")
    check([tuple(map(raw,p)) for p in proof["pairs"]]==[exchange(4,i) for i in (10,30)],"surviving pair relay")
    check(raw(proof["missing"])==raw(jobs[1,20][1]["offer"]),"former B row")
    check(exchange(4,10)==exchange(7,10),"A replies unchanged")
    def read(n,i):
        r=ROLES[i].encode()
        req,res=exchange(n,i)
        suffix=ROOT+r+(63).to_bytes(4,"big")
        check(req==b"HSQ2"+suffix and res[:41]==b"HSR2"+suffix,"role request")
        body=res[41:]
        check(len(body)==sum(widths),"share payload")
        return body
    first,parity,second=read(4,10),read(4,30),read(7,15)
    recovered=bytes(a^c for a,c in zip(first,parity))
    check(recovered==second,"recovered payload equals new B byte by byte")
    lanes={"A":first,"B":second,"C":parity}
    packages={}
    pos=0
    logical=bytearray()
    for j,width in enumerate(widths):
        for k,role in enumerate("ABC"):
            data=lanes[role][pos:pos+width]
            offset=52+32*(j*3+k)
            check(bytes.fromhex(h(data))==index[offset:offset+32],"individual share")
        body=first[pos:pos+width]+second[pos:pos+width]
        used=cuts[j+1]-cuts[j]
        check(body[used:]==bytes(used%2),"zero alignment")
        logical.extend(body[:used])
        pos+=width
    check(len(logical)==length and h(logical)==archive.hex(),"independent archive")
    for r,v in lanes.items():
        packages[r]=b"HSP2"+ROOT+r.encode()+bytes((n,flags))+table+v
        check(len(packages[r])==1502,"package size")
    for _,resp in jobs.values():
        check(h(packages[resp["role"]])==resp["package"],"identity on every turn")
    earlier=0
    for group in src["steps"]:
        for role,(a,b) in group.items():
            query,reply=raw(a),raw(b)
            mask=int.from_bytes(query[-4:],"big")
            check(0<mask<64 and query[:-4]==b"HSQ2"+ROOT+role.encode(),"earlier selector")
            response=b"HSR2"+query[4:]
            start=0
            for side,width in enumerate(widths):
                if mask&(1<<side):
                    response+=lanes[role][start:start+width]
                start+=width
            check(response==reply,"earlier reply identity")
            earlier+=1
    check(earlier==9,"earlier count")
    return dict(share_checks=3*n,package_bytes=1502,packages={k:h(v) for k,v in packages.items()},
                historical_pairs=earlier,logical_bytes=length,archive=h(logical),
                direct_xor_matches_B_bytes=len(second),padded_bytes=2*sum(widths)-length)


def meters(jobs,live):
    per=[]
    device={}
    for n,peers in SCHEDULE.items():
        ins=outs=bits=0
        for peer in peers:
            job,reply=jobs[n,peer]
            plan=len(canon(job))
            ack=len(canon(reply))
            ins+=plan
            outs+=ack
            x=sum(len(raw(v)) for v in job["calls"]+reply["replies"])
            if "offer" in reply:
                x+=len(raw(reply["offer"]))
            if "repair" in job:
                p=job["repair"]
                x+=len(raw(p["missing"]))+sum(len(raw(v)) for pair in [p["index"]]+p["pairs"] for v in pair)
            bits+=x
            row=device.setdefault(peer,[0,0,0,0])
            for i,qty in enumerate((1,plan,ack,x)):
                row[i]+=qty
        check(bits==live["meters"][str(n)]["binary_B"],"per-turn bytes")
        per.append([n,len(peers),ins,outs,bits])
    check([sum(v[i] for v in per) for i in range(2,5)]==[live["canonical_stdin_B"],
          live["canonical_stdout_B"],live["totals"]["binary_B"]],"total length")
    return dict(columns=["jobs","plan_B","reply_B","binary_B"],by_wave_with_leading_id=per,
                by_endpoint=device,paired_B=live["canonical_stdin_B"]+live["canonical_stdout_B"])


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--originals",action="store_true")
    opts=p.parse_args()
    root=BASE.parent
    for rel,pin in DEPS.items():
        check(h((root/rel).read_bytes())==pin,rel)
    jobs,files,notes=pairs(opts.originals)
    old=json.loads((root/"work439/local439.json").read_bytes())["verification"]
    src=json.loads((root/"work419/inputs419.json").read_bytes())
    pins=json.loads(raw(src["pins"]))
    cli=runpy.run_path(str(root/"work439/client439.py"))
    live=cli["Session"](Archive(files),root/"work419",root/"work434/discovery434.py")
    current=json.loads(json.dumps(live.verify()))
    check(live.jobs==jobs,"all recovered plans and receipts")
    diffs=normalized(jobs,old)
    for k in ("release_key","directory","packages","registrations","meters","totals","handoffs"):
        check(current[k]==old[k],"rehearsal: "+k)
    key=matrix(jobs,pins)
    check(key==current["release_key"],"content key")
    result=independent(jobs,src)
    check(result["packages"]==current["packages"],"role bytes")
    check(all(v["archive"]==result["archive"] for v in current["handoffs"].values()),"client frames")
    check(all(n<=2 for n,i in jobs if i==20),"no late requests to retired B")
    observed=[len(row["replies"]) for _,row in jobs.values()]
    check(sum(observed)==25,"RPCs")
    out=dict(capture=CAPTURE,paired_files=2*len(jobs),operator_notes_not_attested=notes,
             lease_records=current["registrations"],release=key,results=result,
             receiver_routes=[v["route"] for v in current["handoffs"].values()],
             four_frame_compares=2,plans_regenerated=len(jobs),
             prior_records_linked=sum(bool(out["prior"]) for job,out in jobs.values()),
             endpoint_replay_count=sum(out["replayed"] for job,out in jobs.values()),
             bytes=meters(jobs,current),logical=current["totals"],vs_local=diffs,
             plans_B=current["canonical_stdin_B"],receipts_B=current["canonical_stdout_B"],
             local_rehearsal_receipts_B=old["canonical_stdout_B"],
             max_input_B=current["largest_stdin_B"],max_output_B=current["largest_stdout_B"])
    print(json.dumps(out,indent=2,sort_keys=True))


if __name__=="__main__":
    main()
