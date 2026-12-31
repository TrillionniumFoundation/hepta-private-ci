"""Audit the four sealed blocks of the fixed-window repeated-recording experiment."""
import argparse, hashlib, json, math
from fractions import Fraction
from pathlib import Path

SOURCE = "bf27374f71132cc406ae70f4138a5403f2df3d70a351383086cd48fd23165054"
RUNNER = "0352fd2e28c3ff1e21d3350c08e9d0b2e2a0528168d98ee747d9543144009c2d"
HIA = dict(calls=7008,compiler="632c7a928a762b2de842fed56f4d658ad07ff675",public=8,
           program_sha256="55d4858a6e01796af4c1218f80c1feef3e2f8201c44a2e060e51c2c1538d5646",
           weights_sha256="fde8d44d9ff51b19f28997f2b34dc03d8893495d44b858dc350f7a90172865f1",
           steps=69566)
LOCK = "217f4799f2a0e86cb811084461118869ba1ec172"
MAIN = ("chance","phase","static","unprojected")
ALL = ("fine","phase","static","unprojected","duration","active_width","coarse","prefix_12",
       "prefix_18","warp","warp_static","warp_unprojected","tie")

def sha(b):
    return hashlib.sha256(b).hexdigest()

def require(v):
    if not v:
        raise ValueError("inconsistent sealed panel")

def count20(value):
    n = round(value*20)
    require(0<=n<=100 and abs(n-value*20)<1e-10)
    return n

def checked(root):
    rows = []
    hashes = {}
    seen = set()
    total = 1048576
    for j in range(4):
        path = root/("history_av_repeated_%d.json"%j)
        require(path.is_file() and not path.is_symlink())
        b = path.read_bytes()
        hashes[path.name]=sha(b)
        z = json.loads(b)
        require(z["program_sha256"]==RUNNER and z["source_sha256"]==SOURCE and z["hia"]==HIA)
        require(z["block"]==j and z["segments"]==20)
        r = z["source"]
        h = r["ordered_member_digest"]
        require(h not in seen and len(bytes.fromhex(h))==32 and h==h.lower())
        seen.add(h)
        require(r["tail_and_member_checks"] is True and r["physical_archive_digests_verified"] is False)
        require(0<z["member_request_bytes"]<=40*(512*1024+1024))
        total += z["member_request_bytes"]
        require(r["received_bytes"]==total and total<=r["requested_bytes"]<48*1024**2)
        require(r["requests"]==2+40*(j+1)+r["transfer_errors"]<=220)
        s = z["summary"]
        require(s["n"]==5 and s["pairs"]==10 and set(s["tests"])==set(MAIN) and set(s["sums"])==set(ALL))
        c = {k:count20(v) for k,v in s["sums"].items()}
        require(c["duration"]==50 and all(c[k]%5==0 for k in ALL if k!="phase"))
        require(c["tie"]%10==0 and (c["fine"]-c["tie"]//2)%10==0)
        require(c["tie"]//2<=c["fine"]<=100-c["tie"]//2)
        c["chance"]=50
        for k,(up,down,tie) in s["tests"].items():
            require(all(type(x)==int and x>=0 for x in (up,down,tie)) and up+down+tie==5)
            unit = 1 if k=="phase" else 5
            require(up*unit-20*down<=c["fine"]-c[k]<=20*up-unit*down)
        rows.append((c,s["tests"]))
    info = dict(requests=r["requests"],bytes=total,requested_bytes=r["requested_bytes"],
                errors=r["transfer_errors"],calls=4*HIA["calls"],steps=4*HIA["steps"])
    return rows,hashes,info

def grade(root):
    rows,hashes,info = checked(root)
    rates = {}
    for k in ALL:
        v = [s[k] for s,_ in rows]
        rates[k] = dict(first=sum(v[:2])/200,second=sum(v[2:])/200,all=sum(v)/400)
    comparisons = {}
    for key in MAIN:
        a,b,t = (sum(u[key][i] for _,u in rows) for i in range(3))
        n = a+b
        p = Fraction(sum(math.comb(n,i) for i in range(a,n+1)),2**n)
        z = [u["fine"]-u[key] for u,_ in rows]
        early,late = sum(z[:2]),sum(z[2:])
        comparisons[key] = dict(positive=a,negative=b,ties=t,exact_p=str(p),p=float(p),
                                first=early/200,second=late/200,delta=sum(z)/400,
                                passed=early>0 and late>0 and p<=Fraction(1,80))
    supported = {k:r["passed"] for k,r in comparisons.items()}
    flat = sum(u["tie"] for u,_ in rows)//10
    good = (sum(u["fine"] for u,_ in rows)-flat*5)//10
    return dict(lock=LOCK,blocks=hashes,counts=dict(persons=20,pairs=40,clips=80,wins=good,
                losses=40-good-flat,ties=flat),run=info,rates=rates,comparisons=comparisons,
                ordered_match=supported["chance"] and supported["phase"],
                incremental=supported["static"] and supported["unprojected"],passed=all(supported.values()))

def main():
    p = argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    result=grade(args.root)
    raw=(json.dumps(result,sort_keys=True,indent=1,allow_nan=False)+"\n").encode()
    args.output.open("xb").write(raw)
    print(args.output.name,sha(raw),len(raw))

if __name__=="__main__":
    main()
