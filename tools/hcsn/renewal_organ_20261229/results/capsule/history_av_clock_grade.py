"""Four locked participant-level contrasts. Reads only aggregate receipts."""
from pathlib import Path
from fractions import Fraction
import hashlib,json,math,sys

EVENT="5f6855c922bc5b4c824c66e9c4f36bb360231a28fbf6f24c0da8822d66fb815f"
SOURCE="b5619b8ed87548d328dff28f42c499bd3f6ad601bc30510b2c3f9358e1019b0b"
WEIGHTS="d871b21b7a3e5e3ca95028b7df8261d6527511ee5a753ba8495f689798f44ef0"
ARMS=("main","reset","ewma","prior","no_delay","uniform","warp_turn","warp_fine","warp_rank","reverse","phase")
PRIMARY=dict(chance="accuracy",reset="margin",ewma="margin",prior="margin")

def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok):
    if not ok:raise ValueError("clock group receipt")

def checked(root):
    pins={}
    seen=set()
    groups=[]
    received=1048576
    counts=[0,0,0]
    calls=ticks=heads=steps=0
    for i in range(4):
        p=root/("history_av_clock_%d.json"%i)
        need(not p.is_symlink() and p.is_file())
        raw=p.read_bytes()
        pins[p.name]=sha(raw)
        z=json.loads(raw)
        need(z["event"]==EVENT and z["source_sha256"]==SOURCE and z["weights"]==WEIGHTS)
        need(z["block"]==i and z["segments"]==20)
        h=z["hia"]
        need(h["compiler"]=="632c7a928a762b2de842fed56f4d658ad07ff675" and h["public"]==8)
        need(h["program_sha256"]=="55d4858a6e01796af4c1218f80c1feef3e2f8201c44a2e060e51c2c1538d5646")
        need(h["calls"]==18818)
        calls+=h["calls"]
        steps+=h["steps"]
        n=z["clock"]
        need(n["terminal"]=="0252809b5da76a8762c70ca9330b0450abaa76735fe14f5f13280ba7ba27ac16")
        need(n["object"]=="9f132dd209c4e6fba83e1c89e34a263e4a445f32c622ad4424630bb9b22db06c")
        need(n["steps"]==5040 and n["heads"]==15120 and n["checked_all_quantized"] is True)
        ticks+=n["steps"]
        heads+=n["heads"]
        r=z["source"]
        tag=r["ordered_member_digest"]
        need(tag not in seen and len(bytes.fromhex(tag))==32)
        seen.add(tag)
        need(r["tail_and_member_checks"] and not r["physical_archive_digests_verified"])
        need(0<z["member_request_bytes"]<=40*(512*1024+1024))
        received+=z["member_request_bytes"]
        need(r["received_bytes"]==received<=r["requested_bytes"]<48*1024**2)
        need(r["requests"]==2+40*(i+1)+r["transfer_errors"]<=220)
        s=z["summary"]
        need(s["people"]==5 and s["pairs"]==10 and set(s["rates"])==set(ARMS))
        need(set(s["tests"])==set(PRIMARY))
        a,b,c=s["main_wlt"]
        need(min(a,b,c)>=0 and a+b+c==10 and abs((a+.5*c)/10-s["rates"]["main"]["accuracy"])<1.e-12)
        counts=[u+v for u,v in zip(counts,(a,b,c))]
        for k in ARMS:
            v=s["rates"][k]
            need(0<=v["accuracy"]<=1 and -1<=v["margin"]<=1)
        for k in PRIMARY:
            for key in ("accuracy","margin"):
                g=s["tests"][k][key]
                need(sum(g[x] for x in ("up","down","flat"))==5 and min(g["up"],g["down"],g["flat"])>=0)
                ref=s["rates"][k][key] if k!="chance" else (.5 if key=="accuracy" else 0.)
                need(abs(g["average"]-s["rates"]["main"][key]+ref)<1e-12)
        groups.append(s)
    return groups,pins,dict(received=received,requested=r["requested_bytes"],requests=r["requests"],
            errors=r["transfer_errors"],native_steps=ticks,native_heads=heads,hia_calls=calls,
            hia_steps=steps,wins_losses_ties=counts)

def parts(x):
    return dict(first=math.fsum(x[:2])/2,second=math.fsum(x[2:])/2,all=math.fsum(x)/4)

def aggregate(root):
    rows,pins,run=checked(root)
    rates={k:{j:parts([s["rates"][k][j] for s in rows]) for j in ("accuracy","margin")} for k in ARMS}
    out={}
    for k,metric in PRIMARY.items():
        info={}
        for j in ("accuracy","margin"):
            items=[z["tests"][k][j] for z in rows]
            a,b,c=(sum(q[w] for q in items) for w in ("up","down","flat"))
            n=a+b
            delta=parts([q["average"] for q in items])
            p=Fraction(sum(math.comb(n,i) for i in range(a,n+1)),2**n)
            info[j]=dict(up=a,down=b,tie=c,p=str(p),p_decimal=float(p),minimum_possible_p=str(Fraction(1,2**n)),
                gain=delta,primary=metric==j)
            if metric==j:
                info["passed"]=p<=Fraction(1,80) and min(delta["first"],delta["second"])>1e-12
        out[k]=info
    return dict(pins=pins,run=run,primary=PRIMARY,rates=rates,comparisons=out,
                joint=all(r["passed"] for r in out.values()),
                strict_accuracy_gains=all(min(r["accuracy"]["gain"][j] for j in ("first","second"))>1e-12 for r in out.values()))

if __name__=="__main__":
    raw=(json.dumps(aggregate(Path(sys.argv[1])),indent=1,sort_keys=True,allow_nan=False)+"\n").encode()
    Path(sys.argv[2]).open("xb").write(raw)
    print(sha(raw))
