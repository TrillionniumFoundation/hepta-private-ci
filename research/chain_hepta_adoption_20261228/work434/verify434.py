"""Deterministic in-memory experiment. No socket, host, credential or clock access."""
import argparse
import json
import runpy
from base64 import b64decode
from hashlib import sha256
from itertools import combinations
from pathlib import Path

P=Path(__file__).resolve().parent
service=runpy.run_path(str(P/"discovery434.py"))
check=service["check"]
SOURCES={
    "inputs419.json":"1e07b9307ebda22bef4f94b068976a6f74f79f3dbd9dca47cccf2e19bba6425a",
    "stripe412.py":"95fed0f50719885964493bbb2c373f80a9ab7f525cf0e425fdc97b5b762867d9",
    "reader408.py":"26b0528b560bd1003ce43ac921d56942700528bafe9ce16ba0f1fbb5f753cb2d"}
PACKS={"A":"115e3bdd25aab67a7169989e543253c1cafcbe4937da84d88ede5e716b6e5c07",
       "B":"465e3a2c4d105897934a87b8d08ca87e47e307dd4a02c8cbd5ac126d595da3e2",
       "C":"f8baa464448c2952e3012f6d4097fb692aa31be2332f5fe4deb1976774921275"}
PIN=bytes.fromhex("bddb70ffdff44a9ffc5355f1b41b71552a98a7f7e1520072c1b4dc8fdd32b785")
PEERS=(10,20,30)
SPARE=15
TTL=8


def sha(b):
    return sha256(b).hexdigest()


def source(base, original):
    for name,pin in SOURCES.items():
        check(sha((base/name).read_bytes())==pin,name)
    c=runpy.run_path(str(base/"stripe412.py"))
    reader=runpy.run_path(str(base/"reader408.py"))["Reader"]
    src=json.loads((base/"inputs419.json").read_bytes())
    idx=b64decode(src["index"])
    check(sha(idx)==PIN.hex() and src["source"]=="9ff071320a12ca47b6cee2219263c70027feb077eb837fa6b1b5e594b746b335","historical source")
    pins=b64decode(src["pins"])
    check(sha(pins)=="8a0683c0d8085f00dbd28e442680469096e7feb736ee403e29926f853ad6abbb","P408 pins")
    r=c["Receiver"](idx,PIN.hex())
    seen=[]
    for i,group in enumerate(src["steps"],1):
        for role,(q,reply) in group.items():
            query,data=b64decode(q),b64decode(reply)
            check(r.accept(data,query)["role"]==role,"historical identity")
            seen.append((i,role,query,data))
    check(len(seen)==9 and r.ledger["wire_B"]==3640,"archived frames")
    directory,parts=c["pack"](r.full(),"parallel")
    check(directory==idx and {k:sha(b) for k,b in parts.items()}==PACKS,"three original packages")
    for i,role,query,data in seen:
        check(c["serve"](parts[role],query)==data,"historical reply")
        if original:
            p=original/"responses"/(str(i)+role)
            check(p.with_suffix(".req").read_bytes()==query and p.with_suffix(".reply").read_bytes()==data,"original files")
            recv=json.loads(p.with_suffix(".json").read_bytes())
            check(recv["provider"]["package"]==PACKS[role] and recv["provider"]["query"]==sha(query),"original provider")
    return c,reader,idx,parts,json.loads(pins)


class Local:
    """Each RPC passes serialized request and response bytes. IDs only, no network."""
    def __init__(self):
        self.nodes={}
        self.stopped=set()
        self.t=0
        self.log=[]

    def at(self,t):
        check(t>=self.t,"monotone")
        self.t=t

    def stop(self,peer):
        self.stopped.add(peer)
        if hasattr(self.nodes[peer],"suspend"):
            self.nodes[peer].suspend()

    def start(self,peer):
        if hasattr(self.nodes[peer],"resume"):
            self.nodes[peer].resume()
        self.stopped.remove(peer)

    def link(self,sender):
        def rpc(recipient,query):
            check(sender not in self.stopped and type(query) is bytes, "sender")
            op=query[:4].decode()
            if recipient in self.stopped:
                self.log.append((self.t,sender,recipient,op,len(query),0,0))
                raise service["Offline"](recipient)
            reply=self.nodes[recipient].handle(self.t,bytes(query))
            if op=="HLA1":
                check(len(query)==79 and len(reply)==8,"publish bytes")
            elif op=="HLQ1":
                check(len(query)==36 and len(reply)==6+43*int.from_bytes(reply[4:6],"big"),"lookup bytes")
            elif op=="HDQ1":
                check(len(query)==36 and len(reply)==36+628,"index bytes")
            else:
                check(op=="HSQ2" and len(query)==41 and len(reply)>41,"content bytes")
            body=len(reply)-41 if op=="HSQ2" else 0
            self.log.append((self.t,sender,recipient,op,len(query),len(reply),body))
            return reply
        return rpc


def meter(log):
    delivered=[a for a in log if a[5]]
    dropped=[a for a in log if not a[5]]
    out=dict(messages=2*len(delivered),delivered_B=sum(a[4]+a[5] for a in delivered),
             unreachable_calls=len(dropped),undelivered_request_B=sum(a[4] for a in dropped),
             self_messages=2*sum(a[1]==a[2] for a in delivered),
             self_B=sum(a[4]+a[5] for a in delivered if a[1]==a[2]),
             share_B=sum(a[6] for a in delivered),index_B=628*sum(a[3]=="HDQ1" for a in delivered),
             announce_rpc=sum(a[3]=="HLA1" for a in delivered),
             lookup_rpc=sum(a[3]=="HLQ1" for a in delivered),
             index_rpc=sum(a[3]=="HDQ1" for a in delivered),data_rpc=sum(a[3]=="HSQ2" for a in delivered))
    out["cross_endpoint_B"]=out["delivered_B"]-out["self_B"]
    out["control_B"]=out["delivered_B"]-out["share_B"]-out["index_B"]
    check(out["messages"]==2*sum(out[k] for k in ("announce_rpc","lookup_rpc","index_rpc","data_rpc")),"RPC totals")
    return out


class Trial:
    def __init__(self,fixture,factory=None):
        self.factory=factory or (lambda c,peer:service["Endpoint"](c))
        c,self.reader,idx,parts,self.pins=fixture
        self.codec=c
        self.net=Local()
        self.frames=[bytes.fromhex(p) for p in self.pins["frame_sha256"]]
        self.keys={i:service["key"](PIN,i,self.frames[i-1]) for i in (2,4)}
        check(self.keys[2]!=self.keys[4],"separate releases")
        for peer,role in zip(PEERS,"ABC"):
            node=self.factory(c,peer)
            check(node.install(idx,parts[role])==role,"one local role")
            self.net.nodes[peer]=node
        self.steps={}
        self.start=0

    def mark(self,label):
        self.steps[label]=meter(self.net.log[self.start:])
        self.start=len(self.net.log)

    def directory(self,caller):
        return service["Directory"](self.net.link(caller),PEERS)

    def announce(self,seq,peers=PEERS):
        for peer in peers:
            node=self.net.nodes[peer]
            role=next(iter(node.packages))[1]
            self.directory(peer).publish(self.keys[seq],node.offer(peer,PIN,role,seq,TTL))

    def begin(self,seq,caller=90):
        f=service["Fetch"](self.codec,self.directory(caller),PIN,self.frames)
        f.discover(seq)
        p=self.pins
        rd=self.reader.from_receiver(f.receiver,p["size"],p["expected_sha256"],p["pin"],p["frame_sha256"])
        return f,rd

    def same(self,s,j):
        o=self.pins["frames"][j-1]
        check((s.sequence,s.micros)==(j,o["micros"]) and
              [sha(x) for x in (s.frame,s.hidden,s.visible)]==
              [o[k] for k in ("checkpoint","hidden","visible")],"complete snapshot")

    def complete(self,f,rd):
        prev=rd.current()
        check(f.fill() and rd.current() is prev,"only stage")
        before=len(self.net.log)
        check(f.fill() and len(self.net.log)==before,"no repeated transfer")
        n=f.selected
        for i in range(1,n+1):
            self.same(rd.load(i),i)
        check(rd.current() is prev,"stable reader")
        if n==4:
            check(rd.verify_all()==self.pins["expected_sha256"] and rd.complete,"whole archive")
        self.same(rd.switch(n),n)
        check(f.receiver.ledger["new_share_B"]==f.receiver.ledger["payload_B"],"no duplicates")
        return rd.current()


def windows(trial):
    t=trial
    n=t.net
    t.announce(2)
    t.mark("01_seed_old")
    n.at(1)
    f,reader=t.begin(2)
    old=t.complete(f,reader)
    check(f.receiver.ledger["payload_B"]==1774 and not reader.complete,"prefix only")
    t.mark("02_old_prefix")
    n.at(2)
    t.announce(4)
    t.mark("03_seed_new")
    f.discover(4)
    check(not f.fill(limit=1) and reader.current() is old,"partial new")
    t.same(reader.load(2),2)
    t.mark("04_first_new_batch")
    n.at(3)
    n.stop(20)
    new=t.complete(f,reader)
    t.same(old,2)
    check(20 in f.skipped and f.history==[(2,10,"A",15),(2,20,"B",15),(4,10,"A",48),(4,30,"C",48)],"selective refill")
    check(f.receiver.ledger["payload_B"]==2902,"unique bytes")
    t.same(reader.switch(2),2)
    t.same(reader.switch(4),4)
    t.same(new,4)
    t.mark("05_departure_and_refill")
    n.at(4)
    fresh,rd=t.begin(4,91)
    t.complete(fresh,rd)
    check({a[1] for a in fresh.history}=={10,30},"cold without departed peer")
    t.mark("06_cold_before_repair")
    n.at(6)
    n.nodes[SPARE]=t.factory(t.codec,SPARE)
    repair,rd=t.begin(4,SPARE)
    t.complete(repair,rd)
    offer=repair.repair_offline_role(n.nodes[SPARE],SPARE,TTL)
    check(offer.role=="B" and offer.package.hex()==PACKS["B"],"exact replacement")
    if hasattr(n.nodes[SPARE],"seed"):
        check(n.nodes[SPARE].seed[0][1]==n.nodes[20].seed[0][1],"same package on process handoff")
    else:
        check(n.nodes[SPARE].packages[PIN,"B"]==n.nodes[20].packages[PIN,"B"],"same package bytes")
    check(t.directory(SPARE).publish(t.keys[4],offer)==2,"two live registries")
    t.mark("07_rebuild_and_announce")
    n.at(7)
    t.announce(2,(10,30))
    t.announce(4,(10,30))
    t.mark("08_renew_both")
    n.at(10)
    versions={}
    for seq,expected in [(2,[10,30]),(4,[10,15,30])]:
        client,rd=t.begin(seq,92)
        t.complete(client,rd)
        actual=[row.peer for row in client.offers]
        check(actual==expected and {x[1] for x in client.history}==set(expected[:2]),"isolated leases")
        versions[seq]=dict(offers=actual,remaining=[row.lifetime for row in client.offers],used=client.history)
        t.mark("09_old_after_expiry" if seq==2 else "10_new_after_expiry")
    n.at(12)
    n.start(20)
    t.announce(2,(20,))
    t.mark("11_old_only_return")
    n.at(13)
    n.stop(10)
    last={}
    for seq,expected in [(2,[20,30]),(4,[15,30])]:
        x,rd=t.begin(seq,93)
        t.complete(x,rd)
        check(sorted(a[1] for a in x.history)==expected,"rejoined and repaired")
        last[seq]=x.history
        t.mark("12_old_later" if seq==2 else "13_new_later")
    total=meter(n.log)
    check(all(total[k]==sum(v[k] for v in t.steps.values()) for k in total),"complete billing")
    return dict(stages=t.steps,total=total,release_keys={i:k.hex() for i,k in t.keys.items()},
                transfer_order=f.history,after_expiry=versions,later=last,
                repaired_role=offer.role,repaired_package=offer.package.hex(),rpc_rows=n.log)


def cold_matrix(fixture):
    samples={}
    for down in (None,)+PEERS:
        trial=Trial(fixture)
        trial.announce(4)
        trial.net.at(1)
        if down is not None:
            trial.net.stop(down)
        k=len(trial.net.log)
        f,r=trial.begin(4)
        trial.complete(f,r)
        check(len(f.history)==2 and all(x[1]!=down for x in f.history),"two live roles")
        result=meter(trial.net.log[k:])
        check(result["share_B"]==2902 and result["delivered_B"]==4108,"cold delivery")
        samples[str(down)]=dict(route=f.history,bytes=result,rpc_rows=trial.net.log[k:])
    return samples


def staggered(fixture):
    """An expiring first registration and late holders need no duplicate deliveries."""
    t=Trial(fixture)
    t.announce(4,(10,))
    client,rd=t.begin(4,94)
    try:
        client.fill()
    except service["Pending"]:
        check(len(client.history)==1 and rd.current() is None,"wait with a verified role")
    else:
        raise ValueError("one role cannot complete")
    t.mark("01_hold")
    t.net.at(TTL)
    t.announce(4,(30,))
    offers=client.discover(4)
    check([o.peer for o in offers]==[30],"first lease expired")
    t.complete(client,rd)
    check(client.receiver.ledger["payload_B"]==2902 and
          client.history==[(4,10,"A",63),(4,30,"C",63)],"retain earlier verified bytes")
    t.mark("02_complete")
    return dict(steps=t.steps,route=client.history,total=meter(t.net.log),rpc_rows=t.net.log)


def placement():
    proofs=0
    for ranks in combinations(range(7),3):
        for publish in list(combinations(ranks,2))+[ranks]:
            for read in combinations(ranks,2):
                check(set(publish)&set(read),"live lease overlap")
                proofs+=1
    return proofs


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("source",type=Path,nargs="?",default=P.parent/"work419")
    parser.add_argument("--original",type=Path)
    args=parser.parse_args()
    fixture=source(args.source,args.original)
    print(json.dumps(dict(inputs=SOURCES,directory=PIN.hex(),packages=PACKS,prior_pairs_replayed=9,
         frame_pins=fixture[-1]["frame_sha256"],archival_fixture=fixture[-1]["expected_sha256"],
         registry_subsets=placement(),leases=windows(Trial(fixture)),cold=cold_matrix(fixture),
         staggered=staggered(fixture),
         rpc_columns=["tick","caller","recipient","request_tag","request_B","reply_B_or_zero","share_B"]),
         indent=2,sort_keys=True))


if __name__=="__main__":
    main()
