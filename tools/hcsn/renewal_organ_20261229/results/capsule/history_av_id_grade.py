"""Offline validation of block totals and ordered tests for the unmarked timing experiment."""
import json,sys,math,hashlib
from fractions import Fraction as F
from pathlib import Path
P=Path(__file__).resolve().parent
MODEL="6dfc5974b3cae4cf3f3a1a10dd6a61e5fa458054048074253029514e667a86d1"
SOURCE="fc06429bf889647d6a05aeed685cec184535e631fc0468005a60275cf8ef21ba"
META="3c5db124d09231f04efef519602a02a91dec860e44ad037b49b6d75d84ff7980"
RUNNER="5d65908e0052c0994bdfc991e3833ce155c5e2693eb39b90ac9c022450864a0c"
CONTROL="81f448d6f366cdc9583aaa0ec7c7ee29426885a1afa2c68bee5bc6370581af47"
ARMS=("main","cold","reset","ewma","level","linear","previous","loose","support","query","single","peak","uniform")
CAL=("main","reset","ewma","level","linear")
TESTS=("mae","chance",*ARMS[1:])
STAGES=(("cold",),("chance",),("mae",),("previous","support","query"),("reset","ewma","level","linear"))
KINDS=dict(shift=16,clean=2,drift=16,odd=8)
def sha(b):return hashlib.sha256(b).hexdigest()
def need(q):
    if not q:raise ValueError("ID aggregate")
def pin(p,h):
    need(p.is_file()and not p.is_symlink())
    b=p.read_bytes()
    need(sha(b)==h)
    return b
def nums(x):
    need(all(type(v)is int and v>=0 for v in x))
def acc(z):return z[2]-z[0]
def moves(z):
    return [sum(z[i][j]for i in range(3)for j in range(i)),sum(z[j][i]for i in range(3)for j in range(i))]
def valid(x,p,kind):
    n=KINDS[kind]*p
    need(x["n"]==n and set(x["arms"])==set(ARMS)and set(x["tests"])==set(TESTS))
    need(set(x["audits"])==set(CAL))
    rates=x["arms"]
    for r in rates.values():
        nums(r)
        need(len(r)==4 and sum(r[:3])==n and r[3]<=2048*n)
    need(rates["cold"][3]==dict(shift=640,clean=0,drift=0,odd=512)[kind]*n)
    for key,(d,up,down,flat,z)in x["tests"].items():
        a=rates["main"]
        b=[0,n,0,0]if key=="chance"else rates["cold"if key=="mae"else key]
        need(type(d)is int and len(z)==3 and all(len(row)==3 for row in z))
        for row in z:nums(row)
        nums([up,down,flat])
        need(up+down+flat==p and list(map(sum,z))==a[:3]and list(map(sum,zip(*z)))==b[:3])
        if key=="mae":
            need(d==b[3]-a[3]and z==x["tests"]["cold"][-1])
            lim=2048*KINDS[kind]
        else:
            wins,loss=moves(z)
            need(d==acc(a)-acc(b)and up<=wins and down<=loss)
            lim=2*KINDS[kind]
        need(up-lim*down<=d<=lim*up-down)
    need(not any(moves(x["tests"]["uniform"][-1])))
    for key,q in x["audits"].items():
        nums(q["status"])
        need(len(q["status"])==5 and sum(q["status"])==n)
        accepted=q["status"][0]
        for k in ("cold","oracle"):
            nums(q[k])
            need(len(q[k])==3 and sum(q[k])==n)
        c,d,w,l=q["covered"],q["disagrees"],q["better"],q["worse"]
        nums([c,d,w,l,q["single"],q["covered_changes"],q["people_harmed"]])
        need(c+d<=accepted and q["single"]<=accepted and w+l<=accepted)
        need(q["covered_changes"]<=min(c,w+l) and w+l-q["covered_changes"]<=accepted-c)
        need(q["people_harmed"]<=min(p,l)and l<=KINDS[kind]*q["people_harmed"])
        need(w-2*l<=acc(rates[key])-acc(q["cold"])<=2*w-l)
        if key=="main":need(q["cold"]==rates["cold"][:3]and moves(x["tests"]["cold"][-1])==[w,l])
        if kind in ("clean","drift"):
            need(c==0 and d==w+l and 512*accepted<=rates[key][3]<=1024*accepted)
        else:need(abs(rates[key][3]-rates["cold"][3])<=accepted*1024)
def validate(g,p):
    need(g["people"]==p)
    for k in KINDS:
        valid(g[k],p,k)
        factor=KINDS[k]//2
        for b in CAL:
            a=g[k]["audits"][b]
            need(a["oracle"]==[factor*v for v in g["clean"]["audits"][b]["cold"]])
            if k=="drift":need(a["cold"]==a["oracle"])
    for k in ARMS:need(all(a<=b for a,b in zip(g["odd"]["arms"][k],g["shift"]["arms"][k])))
    for k in TESTS:
        for r,s in zip(g["odd"]["tests"][k][-1],g["shift"]["tests"][k][-1]):
            need(all(a<=b for a,b in zip(r,s)))
    for k in CAL:
        for a in ("status","oracle","cold"):
            need(all(x<=y for x,y in zip(g["odd"]["audits"][k][a],g["shift"]["audits"][k][a])))
def collect(root):
    for name,h in (("id.py",MODEL),("id_source.py",SOURCE),("id_hia.json",META),("id_run.py",RUNNER)):
        pin(P/("history_av_"+name),h)
    ctl=json.loads(pin(P/"history_av_id_control.json",CONTROL))
    for g in ctl["groups"].values():validate(g,64)
    records=[]
    hashes={}
    received=1048576
    errors=0
    unique=set()
    total=0
    for i in range(4):
        p=root/("history_av_id_%d.json"%i)
        need(p.is_file()and not p.is_symlink())
        raw=p.read_bytes()
        hashes[p.name]=sha(raw)
        z=json.loads(raw)
        need(z["block"]==i and z["model"]==MODEL and z["source"]==SOURCE and z["runner"]==RUNNER and z["meta"]==META)
        t=z["transport"]
        tag=t["ordered_member_digest"]
        need(len(bytes.fromhex(tag))==32 and tag not in unique)
        unique.add(tag)
        need(t["tail_and_member_checks"]and not t["physical_archive_digests_verified"])
        need(0<z["member_bytes"]<=40*(512*1024+1024))
        received+=z["member_bytes"]
        need(received==t["received_bytes"]<=t["requested_bytes"]<48*1024**2)
        need(errors<=t["transfer_errors"]and t["requests"]==2+40*(i+1)+t["transfer_errors"]<=220)
        errors=t["transfer_errors"]
        c=z["clock"]
        need(c["rows"]==10*(i+1)and c["checks_each"]==44352*c["rows"])
        for key in ("clock32","clock49","unit","driver"):need(c[key]==ctl["clock"][key])
        g=z["summary"]
        validate(g,5)
        u=z["link"]
        for key in ("initial","hia"):need(u[key]==ctl["link"][key])
        need(u["steps"]==170 and u["score_calls"]==1530 and u["gate_calls"]==170)
        need(u["values"]==8840 and u["blend_calls"]==26520 and len(bytes.fromhex(u["digest"]))==32)
        count=sum(g[k]["audits"]["main"]["status"][0]for k in ("shift","clean","drift"))
        need(u["accepted"]==count==u["restored"])
        total+=count
        records.append(g)
    log=dict(errors=errors,received=received,requests=t["requests"],requested=t["requested_bytes"],
             steps_each=c["checks_each"],edits=total,restored=total,
             **{k:4*u[k]for k in ("steps","values","score_calls","gate_calls","blend_calls")})
    return records,hashes,log
def pool(values):return [sum(v)for v in zip(*values)]
def grid(values):return [pool(v)for v in zip(*values)]
def report(groups,kind):
    blocks=[b[kind]for b in groups]
    n=sum(b["n"]for b in blocks)
    rates={}
    for k in ARMS:
        l,t,w,e=pool([b["arms"][k]for b in blocks])
        rates[k]=dict(ltw=[l,t,w],accuracy=(w+t/2)/n,error=e/(256*n))
    tests={}
    for k in TESTS:
        items=[b["tests"][k]for b in blocks]
        d,u,v,h=pool([r[:4]for r in items])
        p=F(sum(math.comb(u+v,i)for i in range(u,u+v+1)),1<<(u+v))
        norm=256 if k=="mae"else 2
        halves=[2*(x[0]+y[0])/(norm*n)for x,y in zip(items[::2],items[1::2])]
        m=grid([r[4]for r in items])
        gain,loss=moves(m)
        tests[k]=dict(mean=d/(norm*n),halves=halves,up=u,down=v,flat=h,p=str(p),p_float=float(p),
                      matrix=m,better=gain,worse=loss,predicate=p<=F(1,20) and min(halves)>0)
    audits={}
    for k in CAL:
        q=[b["audits"][k]for b in blocks]
        audits[k]={name:(pool(b[name]for b in q)if isinstance(t,list)else sum(b[name]for b in q))
                   for name,t in q[0].items()}
    return dict(n=n,rates=rates,tests=tests,audits=audits)
def grade(groups):
    out={k:report(groups,k)for k in KINDS}
    stages=[]
    gate=True
    for keys in STAGES:
        met=all(out["shift"]["tests"][k]["predicate"]for k in keys)
        stages.append(dict(tests=keys,entered=gate,passed=gate and met))
        gate=gate and met
    retention={}
    for k in ("clean","drift"):
        b=out[k]["audits"]["main"]
        retention[k]=dict(zero_regressions=b["worse"]==0,identical=b["worse"]+b["better"]==0,
                          untouched=b["status"][0]==0)
    out.update(stages=stages,retention=retention,
               gain_and_clean=stages[0]["passed"]and retention["clean"]["zero_regressions"],
               gain_clean_drift=stages[0]["passed"]and all(v["zero_regressions"]for v in retention.values()))
    return out
def main(root,dest):
    groups,hashes,c=collect(root)
    report=grade(groups)
    report.update(blocks=hashes,compute=c,source=sha(Path(__file__).read_bytes()),clips=80,people=20)
    b=(json.dumps(report,sort_keys=True,indent=1,allow_nan=False)+"\n").encode()
    dest.open("xb").write(b)
    print(dest.name,len(b),sha(b),flush=True)
if __name__=="__main__":main(*map(Path,sys.argv[1:]))
