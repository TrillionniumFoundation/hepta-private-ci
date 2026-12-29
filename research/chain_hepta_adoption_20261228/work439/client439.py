"""Plan a relay batch or verify every returned receipt. Standard library, no transport."""
import argparse
import json
from pathlib import Path
import runpy
import sys
from collections import Counter

P=Path(__file__).resolve().parent
a=runpy.run_path(str(P/"agent439.py"))
sha,check,wire,unpack,linear=(a[k] for k in ("sha","check","wire","unpack","linear"))
ROOT=a["ROOT"]
WAVES=a["WAVES"]
PIN={
    "A":"115e3bdd25aab67a7169989e543253c1cafcbe4937da84d88ede5e716b6e5c07",
    "B":"465e3a2c4d105897934a87b8d08ca87e47e307dd4a02c8cbd5ac126d595da3e2",
    "C":"f8baa464448c2952e3012f6d4097fb692aa31be2332f5fe4deb1976774921275"}
AGENT="2a166517e4ecf390e7896cde83fc2a628972a7342db97489e2c862f6543cc97f"
ARCHIVE="56462b74c26ca0c743c659c6f23aa8470e81aa5fdcce102b83d701d8e936e826"


def load_program(path,pin):
    check(sha(path.read_bytes())==pin,path.name)
    return runpy.run_path(str(path))


class Session:
    def __init__(self,receipts,source,registry):
        check(sha((P/"agent439.py").read_bytes())==AGENT,"agent")
        self.c=load_program(source/"stripe412.py",a["CODEC"])
        self.s=load_program(registry,a["REGISTRY"])
        self.key=self.s["key"](ROOT,4,a["LAST"])
        self.path=receipts
        self.source=source
        self.prev={}
        self.count=Counter()
        self.rows={}
        self.jobs={}
        self.meters={}
        self.processes=[]
        self.reopens=[]
        self.handoffs={}

    def choose(self,registration_wave):
        offers=self.rows[registration_wave]
        selected=[r for r in offers if r.peer!=20]
        chosen=[]
        for r in selected:
            if r.mask==63 and r.role not in [item.role for item in chosen]:
                chosen.append(r)
            if len(chosen)==2:
                return chosen
        raise ValueError("waiting for two available roles")

    def job(self,n):
        def make(peer,calls=(),**extra):
            return dict(peer=peer,wave=n,calls=list(map(wire,calls)),**extra)
        if n==1:
            return {i:make(i) for i in WAVES[n]}
        if n in (2,6):
            src=[(1,i) for i in (10,20,30)] if n==2 else [(4,10),(5,15),(4,30)]
            entries=[unpack(self.jobs[p][1]["offer"]) for p in src]
            calls=[self.s["KEY"].pack(b"HLA1",self.key)+row for row in entries]
            calls.append(self.s["KEY"].pack(b"HLQ1",self.key))
            return {i:make(i,calls) for i in WAVES[n]}
        if n==3:
            peer=self.choose(2)[0].peer
            return {peer:make(peer,[self.s["KEY"].pack(b"HDQ1",ROOT)])}
        if n in (4,7):
            r=self.c["Receiver"](self.index,ROOT.hex())
            roles=self.choose(2 if n==4 else 6)
            masks=Counter()
            for slot,available,needed in r.missing(0,r.size):
                here=[row for row in roles if row.mask&(1<<slot) and available&(1<<"ABC".index(row.role))]
                check(len(here)>=needed,"complete advertised coverage")
                for row in here[:needed]:
                    masks[row.peer]|=1<<slot
            return {row.peer:make(row.peer,[r.request(row.role,masks[row.peer])]) for row in roles}
        check(n==5,"wave")
        def pair(n,peer):
            src,out=self.jobs[n,peer]
            return [src["calls"][0],out["replies"][0]]
        old=next(row for row in self.rows[2] if row.peer==20)
        proof=dict(missing=wire(old.wire()),index=pair(3,self.choose(2)[0].peer),
                   pairs=[pair(4,r.peer) for r in self.choose(2)])
        return {15:make(15,repair=proof)}

    def receive(self,n,peer,job):
        f=self.path/("%d-%d.json"%(n,peer))
        out=json.loads(f.read_bytes())
        role=a["ROLES"][peer]
        expected=dict(peer=peer,wave=n,role=role,prior=self.prev.get(peer),replayed=self.count[peer],
                      agent=AGENT,codec=a["CODEC"],registry=a["REGISTRY"],request=sha(linear(job)),
                      package=PIN[role],index=ROOT.hex())
        check(all(out.get(k)==v for k,v in expected.items()),"receipt "+f.name)
        version=tuple(map(int,out["python"].split(".")))
        check(version[:2]>=(3,9) and len(version)==3,"python")
        check(len(out["replies"])==len(job["calls"]),"response count")
        if n in (1,4,5):
            offer=self.s["Entry"].parse(unpack(out["offer"]))
            check(offer==(peer,role,63,bytes.fromhex(PIN[role]),6 if n==1 else 12),"offer")
        if n==5:
            check(out["repair"]==dict(archive=ARCHIVE,source_share_B=2902,forwarded_B=3809),"replacement")
        if n in (2,6):
            replies=list(map(unpack,out["replies"]))
            check(all(self.s["ACK"].unpack(x)==(b"HLK1",6 if n==2 else 12) for x in replies[:3]),"acks")
            blob=replies[-1]
            check(len(blob)==135 and self.s["LIST"].unpack_from(blob)==(b"HLR1",3),"offers")
            got=[self.s["Entry"].parse(blob[i:i+43]) for i in (6,49,92)]
            offers=[self.s["Entry"].parse(unpack(v)[36:]) for v in job["calls"][:3]]
            want=[r._replace(lifetime=6 if n==2 else 10) for r in offers]
            check(got==sorted(want) and got==self.rows.get(n,got),"registry view")
            self.rows[n]=got
        if n==3:
            d=unpack(out["replies"][0])
            check(d[:36]==self.s["KEY"].pack(b"HDR1",ROOT) and len(d)==664,"directory reply")
            self.index=d[36:]
            self.c["Receiver"](self.index,ROOT.hex())
        record=linear(dict(input=job,output=out))
        self.prev[peer]=sha(record)
        self.count[peer]+=1
        self.jobs[n,peer]=job,out
        self.processes.append(dict(peer=peer,wave=n,python=out["python"],job=out["request"],
                                   receipt=sha(linear(out)),local_record=sha(record),replayed=out["replayed"],
                                   stdin_canonical_B=len(linear(job)),stdout_canonical_B=len(linear(out)),
                                   local_record_B=len(record)))
        cost=self.meters.setdefault(n,Counter())
        for q,r in zip(job["calls"],out["replies"]):
            cost.update(rpc=1,rpc_request_B=len(unpack(q)),rpc_reply_B=len(unpack(r)))
        if "offer" in out:
            cost.update(offers=1,offer_B=len(unpack(out["offer"])))
        if "repair" in job:
            p=job["repair"]
            bodies=[p["missing"]]+[v for pair in [p["index"]]+p["pairs"] for v in pair]
            cost.update(forwarded_fields=len(bodies),forwarded_B=sum(len(unpack(v)) for v in bodies))

    def delivery(self,n):
        # Only real returned messages feed each fresh receiver.
        r=self.c["Receiver"](self.index,ROOT.hex())
        for peer in WAVES[n]:
            job,out=self.jobs[n,peer]
            r.accept(unpack(out["replies"][0]),unpack(job["calls"][0]))
        archive=r.full()
        check(sha(archive)==ARCHIVE and r.ledger["payload_B"]==2902 and r.ledger["wire_B"]==3066,
              "complete receipt")
        if n==7:
            check(self.jobs[7,10][1]["replies"]==self.jobs[4,10][1]["replies"],"same A")
        self.handoffs[n]=dict(route=list(WAVES[n]),ledger=r.ledger,archive=sha(archive))
        return r

    def through(self,last):
        for wave in range(1,last+1):
            jobs=self.job(wave)
            check(tuple(jobs)==WAVES[wave],"schedule")
            for peer,job in jobs.items():
                self.receive(wave,peer,job)
            if wave in (4,7):
                self.delivery(wave)

    def verify(self):
        self.through(7)
        path=self.source/"inputs419.json"
        check(sha(path.read_bytes())=="1e07b9307ebda22bef4f94b068976a6f74f79f3dbd9dca47cccf2e19bba6425a","pins source")
        pins=json.loads(unpack(json.loads(path.read_bytes())["pins"]))
        check(pins["expected_sha256"]==ARCHIVE and pins["frame_sha256"][-1]==a["LAST"].hex(),"frame key")
        reader=load_program(self.source/"reader408.py",
            "26b0528b560bd1003ce43ac921d56942700528bafe9ce16ba0f1fbb5f753cb2d")["Reader"]
        for n in (4,7):
            r=self.delivery(n)
            rd=reader.from_receiver(r,pins["size"],ARCHIVE,pins["pin"],pins["frame_sha256"])
            check(rd.verify_all()==ARCHIVE,"full read")
            outputs=[]
            for i,f in enumerate(pins["frames"],1):
                x=rd.switch(i)
                check((x.sequence,x.micros)==(i,f["micros"]) and
                      (sha(x.frame),sha(x.hidden),sha(x.visible))==
                      (f["checkpoint"],f["hidden"],f["visible"]),"complete snapshot")
                outputs.append(sha(x.frame))
            self.handoffs[n]["checkpoints"]=outputs
        totals=Counter()
        for c in self.meters.values():
            c["all_fields"]=2*c["rpc"]+c["offers"]+c["forwarded_fields"]
            c["binary_B"]=sum(c[k] for k in ("rpc_request_B","rpc_reply_B","offer_B","forwarded_B"))
            totals.update(c)
        check(all(x["peer"]!=20 for x in self.processes if x["wave"]>2),"retired")
        return dict(release_key=self.key.hex(),directory=ROOT.hex(),packages=PIN,
                    registrations={i:[[r.peer,r.role,r.lifetime] for r in v] for i,v in self.rows.items()},
                    receipts=self.processes,meters=self.meters,totals=totals,handoffs=self.handoffs,
                    largest_stdout_B=max(row["stdout_canonical_B"] for row in self.processes),
                    largest_stdin_B=max(row["stdin_canonical_B"] for row in self.processes),
                    largest_local_B=max(row["local_record_B"] for row in self.processes),
                    canonical_stdout_B=sum(row["stdout_canonical_B"] for row in self.processes),
                    canonical_stdin_B=sum(row["stdin_canonical_B"] for row in self.processes))


def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("plan","verify"))
    p.add_argument("wave",nargs="?",type=int,choices=range(1,8))
    p.add_argument("receipts",type=Path)
    p.add_argument("--source",type=Path,default=P.parent/"work419")
    p.add_argument("--registry",type=Path,default=P.parent/"work434"/"discovery434.py")
    args=p.parse_args()
    session=Session(args.receipts,args.source,args.registry)
    if args.mode=="plan":
        check(args.wave is not None,"wave number")
        session.through(args.wave-1)
        print(linear(session.job(args.wave)).decode(),end="")
    else:
        check(args.wave is None,"no wave for verification")
        print(json.dumps(session.verify(),indent=2,sort_keys=True))


if __name__=="__main__":
    main()
