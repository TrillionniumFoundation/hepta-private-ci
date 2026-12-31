"""Offline checks on anonymous block totals only. Tied decisions receive half credit."""
from pathlib import Path
from fractions import Fraction as F
import sys,hashlib,json,math
MODEL="0ac2dd376cb9d4262bcbe9f8eb35587d482b6db01dd4c8ade8441a07df5b348e"
RUNNER="4ae50f91fe42876d4e0056702631fa480939ee89bdcc816a6e2de879143477fc"
SOURCE="bc062b5e469e53a70e4829d291d29c3532567bf28ee1728eef083b67f0653b38"
CONTROL="29ec8e1eb384973fbc2854da049b20f5bd33d739cc6aed2b503333690f632fa2"
ARMS=("main","cold","ungated","loose","wrong","reset","ewma","level","linear","carry","cold_reset")
TESTS=("clock_error","chance","cold","carry","reset","ewma","level","linear","loose","wrong","ungated")
ORDER=(("clock_error",),("chance",),("cold",),("carry",),("reset","ewma","level","linear"))
def digest(b):return hashlib.sha256(b).hexdigest()
def need(ok):
    if not ok:raise ValueError("timing receipts")
def nums(values):
    need(all(type(v)is int and v>=0 for v in values))
def valid(block,kind,n):
    need(set(block["arms"])==set(ARMS) and set(block["tests"])==set(TESTS))
    size=dict(shift=16,odd=8,clean=2)[kind]
    total=n*size
    need(block["n"]==total)
    arms=block["arms"]
    for row in arms.values():
        nums(row)
        need(len(row)==4 and sum(row[:3])==total and row[3]<=total*8*256)
    need(arms["cold"][3]==arms["cold_reset"][3]==total*dict(shift=640,clean=0,odd=512)[kind])
    need(arms["main"][3]==arms["carry"][3])
    def matrix(z):
        need(len(z)==3 and all(len(row)==3 for row in z))
        for row in z:nums(row)
        need(sum(map(sum,z))==total)
    for key,row in block["tests"].items():
        d,up,down,flat,z=row
        nums([up,down,flat])
        need(type(d)is int and up+down+flat==n)
        matrix(z)
        a=arms["carry" if key=="carry" else "main"]
        if key=="chance":b=[0,total,0,0]
        else:b=arms[{"clock_error":"cold","carry":"cold_reset"}.get(key,key)]
        need(list(map(sum,z))==a[:3]and list(map(sum,zip(*z)))==b[:3])
        if key=="clock_error":
            need(d==b[3]-a[3])
            lim=size*2048
        else:
            need(d==a[2]-a[0]-b[2]+b[0])
            need(up<=sum(z[i][j] for i in range(3)for j in range(i)))
            need(down<=sum(z[j][i] for i in range(3)for j in range(i)))
            lim=2*size
        need(up-lim*down<=d<=lim*up-down)
    need(block["tests"]["clock_error"][4]==block["tests"]["cold"][4])
    matrix(block["drift"])
def validate(x,n):
    need(x["people"]==n)
    for key in ("shift","clean","odd"):
        valid(x[key],key,n)
        a=x[key]["n"]//x["clean"]["n"]
        need(list(map(sum,zip(*x[key]["drift"])))==[a*z for z in x["clean"]["arms"]["cold"][:3]])
    need(x["clean"]["drift"]==x["clean"]["tests"]["cold"][4])
    for k in ARMS:
        need(all(y<=z for y,z in zip(x["odd"]["arms"][k],x["shift"]["arms"][k])))
    for k in TESTS:
        for u,v in zip(x["odd"]["tests"][k][4],x["shift"]["tests"][k][4]):
            need(all(y<=z for y,z in zip(u,v)))

def tally(a):
    return [sum(row)for row in zip(*a)]
def grid(items):return [tally(row)for row in zip(*items)]
def report(groups,key):
    parts=[q[key]for q in groups]
    n=sum(q["n"]for q in parts)
    rates={}
    for k in ARMS:
        loss,tie,win,err=tally([q["arms"][k]for q in parts])
        rates[k]=dict(ltw=[loss,tie,win],accuracy=(win+.5*tie)/n,error=err/(n*256),error_q8=err)
    tests={}
    for k in TESTS:
        rows=[q["tests"][k]for q in parts]
        d,up,down,flat=tally([r[:4]for r in rows])
        m=up+down
        p=F(sum(math.comb(m,i)for i in range(up,m+1)),2**m)
        unit=256 if k=="clock_error"else 2
        halves=[(r[0]+s[0])*2/(unit*n) for r,s in zip(rows[::2],rows[1::2])]
        z=grid([r[-1]for r in rows])
        harms=sum(z[j][i]for i in range(3)for j in range(i))
        gains=sum(z[i][j]for i in range(3)for j in range(i))
        tests[k]=dict(mean=d/(unit*n),up=up,down=down,flat=flat,halves=halves,p=str(p),p_float=float(p),
                      passes=bool(p<=F(1,20)and min(halves)>0),matrix=z,better=gains,worse=harms)
    drift=grid([q["drift"]for q in parts])
    return dict(n=n,rates=rates,tests=tests,drift=drift)
def collect(root):
    local=Path(__file__).resolve().parent
    for suffix,pin in (("",MODEL),("_source",SOURCE),("_run",RUNNER)):
        need(digest((local/("history_av_tap"+suffix+".py")).read_bytes())==pin)
    ctrl=(local/"history_av_tap_control.json").read_bytes()
    need(digest(ctrl)==CONTROL)
    ctrl=json.loads(ctrl)
    for g in ctrl["summaries"].values():validate(g,64)
    groups=[]
    hashes={}
    seen=set()
    count=1048576
    errors=0
    totals=[]
    for i in range(4):
        p=root/("history_av_tap_%d.json"%i)
        need(p.is_file() and not p.is_symlink())
        raw=p.read_bytes()
        hashes[p.name]=digest(raw)
        z=json.loads(raw)
        need(z["block"]==i and z["source"]==SOURCE and z["model"]==MODEL and z["runner"]==RUNNER)
        c=z["clock"]
        need(c["rows"]==10*(i+1) and c["checks_each"]==44352*c["rows"])
        for k in ("clock32","clock49","unit","driver"):need(c[k]==ctrl["clock"][k])
        e=z["editor"]
        need(e["attempts"]==90 and e["calls"]==9360 and e["edited"]==e["restored"])
        need(e["initial"]==ctrl["editor"]["initial"] and len(bytes.fromhex(e["digest"]))==32)
        a=[e[k]for k in ("no_change","reverted","edited")]
        nums(a)
        need(sum(a)==90)
        totals.append(a)
        x=z["transport"]
        tag=x["ordered_member_digest"]
        need(tag not in seen and len(bytes.fromhex(tag))==32)
        seen.add(tag)
        need(x["tail_and_member_checks"]and not x["physical_archive_digests_verified"])
        need(0<z["member_bytes"]<=40*(512*1024+1024))
        count+=z["member_bytes"]
        need(count==x["received_bytes"]<=x["requested_bytes"]<48*1024**2)
        need(errors<=x["transfer_errors"]and x["requests"]==2+40*(i+1)+x["transfer_errors"]<=220)
        errors=x["transfer_errors"]
        validate(z["summary"],5)
        groups.append(z["summary"])
    noop,rollback,commit=tally(totals)
    log=dict(requests=x["requests"],received=count,budget=x["requested_bytes"],errors=errors,
             steps_each=c["checks_each"],attempts=360,calls=4*e["calls"],noop=noop,rollback=rollback,commit=commit,restored=commit)
    return groups,hashes,log

def grade(root,dest):
    groups,hashes,log=collect(root)
    out={k:report(groups,k)for k in ("shift","clean","odd")}
    open_gate=True
    stages=[]
    for tests in ORDER:
        met=all(out["shift"]["tests"][k]["passes"]for k in tests)
        stages.append(dict(tests=tests,entered=open_gate,passed=open_gate and met))
        open_gate=open_gate and met
    out.update(people=20,clips=80,compute=log,blocks=hashes,stages=stages,
               clean_no_regression=out["clean"]["tests"]["cold"]["worse"]==0,
               source=digest(Path(__file__).read_bytes()))
    b=(json.dumps(out,indent=1,sort_keys=True,allow_nan=False)+"\n").encode()
    dest.open("xb").write(b)
    print(dest.name,len(b),digest(b))
if __name__=="__main__":
    grade(*map(Path,sys.argv[1:]))
