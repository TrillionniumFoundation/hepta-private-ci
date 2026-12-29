"""Frozen HIA control and one-bit, end-of-task integer updates."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

from channel import Channel
from judge import must

ARMS = ("main","probe","cautious","pooled","smooth","compact","linear")
FEES = (1,2,3,6)
Q = 1<<24
FOLDERS = ("research/hcsn_individual_20261229","research/hcsn_explore_20261229",
           "research/hcsn_rolehia_20261229")
PINS = {
    FOLDERS[0]+"/bank.py":"68f43a87c6d3c80bdf57ca9d0aa28e89873e420be611cb5b0bbc0c52816c0838",
    FOLDERS[0]+"/increment.hepta":"3a6154c3040e3279c67e316abb3a32d4aa83a28b9a64d1f6c0eef5f5aa83248d",
    FOLDERS[1]+"/quota.py":"c239a642865cdbde4685d11fa78b9352a7795d9aa888b0884c99cc27a5fc4f7a",
    FOLDERS[1]+"/quota.hepta":"6b73010a9d1c327eac9106131a52f805ac6bcee814a94a889d956a5582158998",
    FOLDERS[2]+"/native.py":"25f5e7cdf6f51635ccfb0a3c4d7a2f2af6549fa0739273117405947d915fac07",
    FOLDERS[2]+"/conditional_retry.hepta":"19472be9eda00190f6f5d185da041e5134bfdf3784ee96e66d6a08c3d2ed93ca",
    FOLDERS[2]+"/ordered_counts.hepta":"0f25366e3bb474df2e206700b9bec8cbed1e6867b1a0b8b4327340fbb40f0587",
    FOLDERS[2]+"/role_vectors.hepta":"4419d04633a49d5e451e145c8e4b051af04dc29ecb11dfaf34e25ac51e49f162",
    "tools/hcsn/stem_host_20261228/model.py":"3b5205989bd7760f4e9fa42318f84f93c6cd2ec62dd6b0fff14dc9a13d4cd443",
    "tools/hcsn/standalone_20261228/hcsn.py":"796132ef38a80d634d50743b3d11c065025ecd4fb1a9247b48b599885147098c",
}


def wire(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def digest(obj):
    return sha256(wire(obj)).hexdigest()


class Control:
    def __init__(self,repo,tmp):
        must(__debug__,"do not disable checks")
        for name,pin in PINS.items():
            must(sha256((repo/name).read_bytes()).hexdigest()==pin,"source "+name)
        sys.path[1:1] = [str(repo/x) for x in FOLDERS]+[str(repo)]
        import bank,quota,native
        for name,mod in zip(FOLDERS,(bank,quota,native),strict=True):
            must(Path(mod.__file__).resolve()==repo/name/(mod.__name__+".py"),"module")
        self.inc=bank.Increment(tmp,native.WEIGHTS)
        self.b=bank
        self.empty=bank.EMPTY
        self.probe=quota.Quota(tmp)
        self.control=native.Offline(tmp)
        self.info = dict(sources=PINS,increments=self.inc.info,maximum=self.probe.info,
                         offline=self.control.info)
        self.upper = [struct.unpack_from("<q",native.WEIGHTS,k*64)[0] for k in FEES]

    def action(self,stage,offer,counts):
        d,s,_,_=counts
        spent = sum(FEES[:stage])
        legal = int(spent+FEES[stage]+1<=13)
        def hot(v):
            return tuple(v if j==stage else 0 for j in range(4))
        req = hot(Q)+tuple(Q*int(i<stage) for i in range(4))
        req += hot(s*Q//d if d else 0)+hot((13-spent)*Q//16)+hot(Q if legal else -Q)
        req += hot(Q if offer else -Q)+(0,)*4+tuple(v*Q//16 for v in FEES)+hot(1)
        actual = self.control.roles([req])[0][16]
        must(actual==(stage+1 if offer and legal else 0),"unexpected HIA role selection")
        return actual


class Trial:
    def __init__(self,c,arm,phase,start,root):
        self.arm,self.phase = arm,phase
        self.first = "ABCD".index(arm[-1]) if arm.startswith("solo") else -1
        self.kind = arm if arm in ("linear","compact") else "physical"
        self.learn = phase=="adapt" and arm in ARMS and arm!="probe"
        self.state = self.initial = start
        self.chain = sha256(wire([arm,phase,root])+start).digest()
        self.used=0
        self.denied=Counter()
        self.stats=Counter()
        self.rows=[]
        self.c=c

    def seal(self,*parts):
        self.chain=sha256(self.chain+wire(parts)).digest()

    def decide(self,stage,key,allow_probe,cap,forced):
        code,row = self.c.inc.query(self.state,key)
        d,s,f,u = counts = row[:4]
        spent = sum(FEES[:stage])
        if d:
            cmp = self.c.control.ordered([counts+(spent,FEES[stage],13,1,1,1,1,1,1)])[0]
            must(cmp[0]==code and cmp[2:]==row[4:],"HIA crosscheck")
        h = self.c.upper[stage]
        must((code==1)==bool(d and Q*s>h*d),"Q24 decision")
        if self.arm=="smooth":
            must(not u,"smooth receipts")
            ordinary = bool(d and Q*(2*s+1)>2*h*(d+1))
        else:
            ordinary = code==1
        if ordinary:
            route="ordinary"
        else:
            self.denied[key]+=1
            grant,total,paid = self.c.probe.apply(self.denied[key],FEES[stage],spent,
                                                    cap,self.used,forced,allow_probe)
            route = "probe" if grant else "held"
            self.used=total
            must(paid==spent+grant*FEES[stage],"quota")
        self.stats[route]+=1
        self.seal("query",stage,key,row,route,self.used)
        return route,counts

    def run(self,path,w):
        c = self.c
        w.reset()
        with Channel(path,self.phase,self.arm,self.first) as ch:
            allow_probe = int(self.phase=="adapt" and self.arm in ARMS)
            cap = ch.n if allow_probe else 0
            for i in range(ch.n):
                x=ch.read()
                low=int(int(x.sum())<256)
                actions=[]
                writes=[]
                forced=0
                steps = range(4) if self.first<0 else (self.first,)
                for stage in steps:
                    counts=(0,)*4
                    route="direct"
                    gated = bool(stage and self.arm in ARMS)
                    if gated:
                        key=4*(stage-1)+(0 if self.arm=="pooled" else 2*low+uncertain)
                        route,counts=self.decide(stage,key,allow_probe,cap,forced)
                        forced+=int(route=="probe")
                    # Direct single-method accuracy is separate from the retry experiment.
                    if self.first<0 and not c.action(stage,route!="held",counts):
                        must(gated,"early exit")
                        if self.arm=="cautious":
                            writes.append((key,c.b.MISSING))
                        break
                    pred,uncertain = w.request(x,stage,[a[1] for a in actions],self.kind)
                    self.seal("submit",i,stage,pred,uncertain)
                    y=ch.submit(stage,pred)
                    self.seal("verdict",i,y)
                    actions.append((stage,pred,y))
                    if gated:
                        self.stats[route+"_hit"]+=y
                        writes.append((key,c.b.SUCCESS if y else c.b.FAIL))
                    if y:
                        break
                ch.end()
                must(0<=forced<=1 and self.used<=cap and
                     1<=sum(FEES[k] for k,p,y in actions)<=12,"charges")
                if self.learn and writes:
                    old = self.state
                    self.state = c.inc.commit(old,writes)
                    for key,op in writes:
                        prev = c.b.choice(c.b.column(old,key))
                        now = c.b.choice(c.b.column(self.state,key))
                        self.stats["opened"]+=int(prev!=1 and now==1)
                        self.stats["closed"]+=int(prev==1 and now!=1)
                    self.stats["columns_written"]+=len(writes)
                self.seal("end",i,sha256(self.state).hexdigest())
                self.rows.append(tuple(actions))
        self.keys=ch.keys
        self.group=ch.group
        self.feedback=ch.chain.hex()
        self.reads=w.stats
        self.cpu=w.cpu
        must(self.learn or self.state==self.initial,"frozen state")
        return self

    def describe(self):
        return dict(submit_sha=self.feedback,state_chain=self.chain.hex(),
                    start_sha=sha256(self.initial).hexdigest(),end_sha=sha256(self.state).hexdigest(),
                    reached=dict(self.stats),probe_spend=self.used,worker=self.reads)

