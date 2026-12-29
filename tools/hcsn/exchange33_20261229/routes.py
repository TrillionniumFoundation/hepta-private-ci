"""Historical shadow only. Separate archived decisions, live frozen service and transfer proposals."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from math import fsum, sumprod
import os
from pathlib import Path
from struct import Struct, unpack_from
import sys

HERE = Path(__file__).resolve().parents[3]
PRIOR = Path(os.environ.get("EXCHANGE31_ROOT",HERE))
PAST = Path(os.environ.get("EXCHANGE32_ROOT",HERE))
SRC = PRIOR/"tools"/"hcsn"/"exchange31_20261229"
S31 = PRIOR/"research"/"hcsn_exchange31_20261229"
S32 = PAST/"research"/"hcsn_exchange32_20261229"
DOC = HERE/"research"/"hcsn_exchange33_20261229"
PINS = {"linear.py":"194d03beb2db470a880bcf2aa79a5bea02b152365b88ae501f3a9eda82d0efa1",
        "source.py":"559b906e4ddeaeab7b5a3276cdb80ee52c2b9b1a6f3ece303c66bb35ba1b40af",
        "family.py":"4978dfe68a9b4bd8093deff5d8d98a4978c54b8c1154a469d5d37653cc576fe4"}
for k,d in PINS.items():
    if (SRC/k).is_symlink() or sha256((SRC/k).read_bytes()).hexdigest()!=d:
        raise ValueError("historical module")
sys.path.insert(0,str(SRC))
from family import Context
from linear import CUTS,H,VARIANTS,clip,direction,mean,squash
from source import bound,dump,features,metadata,raw,records,row_score,sha

X = "last mean144 day week fourweek level own shared ar var leader fast".split()
GROUPS = ["M0","M1"]
TASKS = ["crm","ibm","ups"]
F32 = Struct("<f")
OLD = Struct("<1025f")
ROW = Struct("<75d")
ADAPTER = Struct("<56d")
DOC_HASH = "b859c0d9d3a8286ddda165b418fac632b0dca2ed5351ec2430ddd2d29d5d4109"
RESULT = "50423a3a5d3cd3953a12155d30d0aab8eed1ca3d68760be727ba35aa664d84a6"
DATA = "d9587c0ba737779eedab837519088e72a753bf3962aeaf46694bdc6d9513d6ad"


def require(ok,why):
    if not ok:
        raise ValueError(why)


def read(p,digest,limit=13000000):
    b = raw(p,limit)
    require(sha(b)==digest,"archive identity")
    return b


def seal(out,b):
    with out.open("xb") as f:
        require(f.write(b)==len(b),"write")
        f.flush()
        os.fsync(f.fileno())
    return read(out,sha(b))


def score(pred,truth):
    return mean([(p-y)**2 for p,y in zip(pred,truth,strict=True)])


def compare(base,proposed):
    require(base>0.,"undefined relative regression")
    return dict(baseline=base,candidate=proposed,
                regression_ppm=1e6*(proposed/base-1),
                descriptive_only=50*proposed<=51*base)


def cast(v):
    return F32.unpack(F32.pack(v))[0]


def apply(w,x):
    # One binary32 conversion after the binary64 dot. Used equally for the two proposals.
    require(len(w)==1025 and len(x)==1024,"old shape")
    return clip(cast(sumprod(w[:1024],x)+w[1024]))


class Routes:
    # Domain comes from the fixed source identity and operation, never from a value or label.
    def __init__(self,issued,meta):
        self.history = issued
        self.inputs = {v["sha256"]:k for k,v in meta.items()}
        require(len(self.inputs)==3 and issued not in self.inputs,"domain collision")

    def check(self,source,mode,h,width):
        require(h in H,"unregistered lead")
        if source==self.history:
            require((mode,width) in (("recovery",0),("old",1024)),"old binding")
            return mode
        require(source in self.inputs and mode=="transfer" and width==20,"input binding")
        return self.inputs[source]


def source_view(args,spec,routes):
    """Recovery reads the recorded result. Live proposals must receive an old feature vector."""
    meta = metadata(S31)
    ref = spec["old_issued"]
    receipt = json.loads(read(args.old/"ISSUED.json",ref))
    stream = records(args.energy,args.old,meta)
    points = [[] for _ in H]
    original = bytearray()
    models = []
    peak = 0.
    for j in range(628):
        step,obs = next(stream)
        require(step==j,"historical time")
        for h,r in zip(H,obs,strict=True):
            routes.check(ref,"recovery",h,0)
            require(cast(r[111])==r[111],"F32")
            original.extend(F32.pack(r[111]))
        held = []
        if j%32==31:
            path = args.old/"stream"/("anchor_"+str(j)+".bin")
            b = read(path,receipt["retention"]["anchors"][str(j)])
            require(len(b)==4*(12*2049+15),"anchor layout")
            for k,(h,r) in enumerate(zip(H,obs,strict=True)):
                x = unpack_from("<1024f",b,4*1024*(9+k))
                w = OLD.unpack_from(b,4*(12*1024+1025*(9+k)))
                q = F32.unpack_from(b,4*(12*2049+5*k+3))[0]
                require(clip(q)==r[111],"recorded decision")
                peak = max(peak,abs(apply(w,x)-r[111]))
                held.append((x,w))
            if j in CUTS:
                models.append([w for x,w in held])
        step,labels = next(stream)
        require(step==j,"settlement order")
        if held:
            for k,((x,w),r,y) in enumerate(zip(held,obs,labels,strict=True)):
                points[k].append((x,features(r),direction(r[81:93],r[24:40]),r[111],y))
    require(next(stream,None) is None and all(len(v)==19 for v in points)
            and len(models)==2 and peak<1e-5,"old task")
    archive = seal(args.out/"recorded",bytes(original))
    parent = seal(args.out/"predecessor",b"".join(OLD.pack(*v) for v in models[0]))
    immutable = [OLD.unpack_from(parent,k*OLD.size) for k in range(3)]
    require(immutable==models[0],"predecessor reload")
    old = []
    for k,h in enumerate(H):
        rows = points[k]
        def live(w):
            result = []
            for x,*_ in rows:
                routes.check(ref,"old",h,len(x))
                result.append(apply(w,x))
            return result
        labels = [s[-1] for s in rows]
        auth = [s[-2] for s in rows]
        stable = live(immutable[k])
        copied = live(models[0][k])
        swapped = live(models[1][k])
        require(stable==copied,"old proposal equality")
        loss0 = score(stable,labels)
        old.append(dict(minutes=10*h,anchors=len(rows),archive=score(auth,labels),
                        typed=compare(loss0,score(copied,labels)),
                        global_M1=compare(loss0,score(swapped,labels)),
                        typed_versus_archive=compare(score(auth,labels),loss0),
                        changed_if_global=sum(x!=y for x,y in zip(stable,swapped)),
                        live_differs_from_recovery=sum(x!=y for x,y in zip(stable,auth))))
    info = dict(archive_reads=len(original)//4,archived_bytes=len(archive),anchor_events=19,
                precursor_bytes=len(parent),archive_hash=sha(archive),precursor_hash=sha(parent),
                independent_dot_gap=peak,losses=old)
    return points,info


def controls(routes,ref,data):
    x,y = list(routes.inputs)[:2]
    checks = [(ref,"transfer",1,20),(x,"old",1,1024),(ref,"old",24,20),
              (ref,"recovery",1,1024),(x,"recovery",1,0),(y,"transfer",2,20),
              ("0"*64,"transfer",1,20),(x,"transfer",1,19),(ref,"unknown",1,0)]
    for args in checks:
        try:
            routes.check(*args)
        except ValueError:
            continue
        raise ValueError("bad descriptor accepted")
    bad = bytearray(data)
    bad[-1] ^= 1
    require(sha(data)!=sha(bad),"integrity")
    return dict(descriptor_rejections=len(checks),tamper_hash_changed=True)


def compact(args,task,info,cp):
    data = read(args.private/(task+".rows"),info["rowinfo"]["sha256"])
    require(len(data)==8424*ROW.size,"issued rows")
    contents = bytearray()
    for j,row in enumerate(ROW.iter_unpack(data)):
        base = cp["models"][(j//(3*len(VARIANTS)))%2][j%3]
        require(list(row[:36])==base,"model")
        contents.extend(ADAPTER.pack(*row[:56]))
    return seal(args.out/(task+".proposals"),bytes(contents))


def transfer(args,name,task,meta,cp,routes,points,old):
    data = compact(args,name,task,cp)
    feed = bound(args.future/(name+".csv"),meta)
    src = feed.splitlines()
    require(src[0]==b"timestamp,value","input")
    sealed = raw(args.private/(name+".sealed"),4000000)
    keys = [m+"."+a for m in GROUPS for a in VARIANTS]
    memory = {(m,k):Context() for m in GROUPS for k in range(3)}
    series = {n:[[] for _ in H] for n in keys}
    def empty():
        return dict(rows=0,shared_regressions=0,legacy_regressions=0,shared_total=0.,peak=0.)
    replay = {n:[empty() for _ in H] for n in keys}
    chain = sha256()
    offset = 0
    for j,packet in enumerate(sealed.splitlines(keepends=True)):
        step,t,prefix,previous,body = json.loads(packet)
        require(step==j and t==4032+25*j and previous==chain.hexdigest(),"time")
        chain.update(sha256(packet).digest())
        mu,s,p,_,_,issued,_,_ = body
        context = {}
        for m,model in zip(GROUPS,cp["models"],strict=True):
            for k,h in enumerate(H):
                x = [p[expert][k] for expert in X]
                credit = sumprod(model[k][:12],x)
                side = memory[m,k].observe(x,credit)
                context[m,k] = ([a-.5 for a in x]+side,direction(x,side),credit)
        new = {}
        for key in keys:
            m = key[:2]
            forecasts = []
            for k,h in enumerate(H):
                f,z,_ = context[m,k]
                require(routes.check(meta["sha256"],"transfer",h,len(f))==name,"external profile")
                row = ADAPTER.unpack_from(data,offset)
                offset += ADAPTER.size
                a = clip(row_score(row[:20],f)+sumprod(row[36:],z))
                require(a==issued[key][k],"old prediction changed")
                forecasts.append(a)

                # Counterfactual only. What if the single-channel weights or the old teacher were
                # used on the old profile? Neither comparator feeds back to the proposal stream.
                totals = replay[key][k]
                base = old["losses"][k]["typed"]["baseline"]
                loss = mean([(clip(row_score(row[:36],f0)+sumprod(row[36:],d))-y)**2
                             for x,f0,d,q,y in points[k]])
                totals["rows"] += 1
                totals["shared_regressions"] += int(50*loss>51*base)
                totals["legacy_regressions"] += int(50*old["losses"][k]["archive"]>51*base)
                totals["shared_total"] += loss
                totals["peak"] = max(totals["peak"],loss)
            new[key] = forecasts
        # These are already retired test streams. Reconstruct the original event order.
        for k,h in enumerate(H):
            pos = 2*(t+h-1)+1
            target = mean([float(line.split(b",")[1]) for line in src[pos:pos+2]])
            y = squash(target,mu,s)
            for m in GROUPS:
                memory[m,k].err = 0. if j%32==31 else y-context[m,k][2]
            for key in keys:
                series[key][k].append((new[key][k]-y)**2)
    require(offset==len(data) and chain.hexdigest()==task["receipt"]["chain"],"proposal coverage")
    for key in keys:
        for k,values in enumerate(series[key]):
            r = replay[key][k]
            require(len(values)==r["rows"]==156,"complete evaluation")
            r["shared_mean"] = r.pop("shared_total")/len(values)
            for phase,window in (("full",values),("first",values[:32]),("after",values[32:])):
                require(mean(window)==task["protected"][key][phase][k],"forecast loss")
    diag = {}
    for m in GROUPS:
        names = ["I0","I1","search1","fixed","reset","frozen","search0","cold","fixed1"]
        model = {}
        for a in names:
            k = m+"."+a
            model[a] = [mean(v) for v in series[k]]
        diag[m] = model
    return dict(proposals=len(data)//ADAPTER.size,bytes=len(data),archive=sha(data),
                shared=replay,losses=diag,verified_protected_scores=len(keys)*3*3,
                previous_tests={m:task["tests"][m]["predictive"] for m in GROUPS})


def run(args):
    os.umask(0o077)
    spec = json.loads(read(DOC/"SOURCES.json",DOC_HASH))["history"]
    registered = json.loads(read(S32/"INPUTS.json",DATA))["tasks"]
    trial = json.loads(read(S32/"RESULT.json",RESULT))
    cp = json.loads(read(args.private/"exchange.json",trial["checkpoint_sha256"]))
    require(spec["minutes"]==[10*h for h in H] and list(registered)==TASKS
            and spec["transfer_tasks"]==TASKS,"registered inputs")
    routes = Routes(spec["old_issued"],registered)
    args.out.mkdir(mode=0o700)
    points,old = source_view(args,spec,routes)
    outputs = {task:transfer(args,task,trial["tasks"][task],registered[task],cp,routes,points,old)
               for task in TASKS}
    v = read(args.out/"recorded",old["archive_hash"])
    u = read(args.out/"predecessor",old["precursor_hash"])
    require(len(u)==3*OLD.size and len(v)==628*3*4,"reopen")
    checks = controls(routes,spec["old_issued"],v)
    totals = defaultdict(int)
    for view in outputs.values():
        for members in view["shared"].values():
            for r in members:
                for k in ("rows","shared_regressions","legacy_regressions"):
                    totals[k] += r[k]
    return dict(post_hoc=True,authority=False,new_tasks=0,independent_evaluator=False,
                old=old,transfer=outputs,cost=dict(totals),checks=checks,
                deployment="insufficient_evidence",prior_exchange=trial["complete_exchange"])


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    for name in ("old","energy","private","future","out"):
        cli.add_argument("--"+name,type=Path,required=True)
    print(dump(run(cli.parse_args())).decode(),end="")
