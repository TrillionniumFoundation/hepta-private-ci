"""Frozen signed Q61 experiment. The already verified scalar writer only needs an unsigned offset."""
from pathlib import Path
import json,sys
from ..analytic_q42_20261229.plan import PUB as WRITER,OP,Q as BIAS,N,sha,need
from ..main_delta15_20261229.check import HEAD,quantize,P,AN,Q,read,identity

PUBLIC=Path(__file__).resolve().parents[3]/"research/hcsn_signed_q48_20261229"
MIX=Path(__file__).with_name("mix.hepta")
D=1<<64
S=1<<61
BANK="51dbefeffef009b093179292f4b20966025ca8ff23e9ccc821912552d5514e1b"
ROW="9ed993e01027ca387e78879a8f4254f1aad82f1fb05fa0cafad2f50dfc9837c3"


def prepare(root):
    p=root/P/"RESULTS.local.v1.json"
    need(identity(root/AN)==BANK and identity(p)==ROW,"input identity")
    f=read(root/AN)["weights"]
    a=quantize(f["baseline"])
    b=quantize(f["final_positive"])
    need(len(b)==len(a)==N and min(a+b)>0 and sum(a)==sum(b)==Q and b==read(p)["integer_weights"],"rows")
    delta=[y-x for x,y in zip(a,b)]
    need(max(map(abs,delta))<=BIAS,"writer range")
    rows=[a]
    for k in range(1,8):
        target=[((8-k)*x+k*y) for x,y in zip(a,b)]
        split=[x//8 for x in target]
        for j in sorted(range(N),key=lambda j:(-(target[j]%8),j))[:Q-sum(split)]:
            split[j]+=1
        need(min(split)>0 and sum(split)==Q,"intermediate")
        rows.append(split)
    rows.append(b)
    lock=dict(upstream=HEAD,bank=BANK,row=ROW,writer=identity(OP),reader=identity(MIX),
              algorithm=identity(Path(__file__)),rates=f["rates"],rows=rows,edited=sum(x!=0 for x in delta),
              max_shift=max(map(abs,delta)),bias=BIAS,seed=2026122948,uniform_rows=8192,steps=4096,
              deltas=[2.0**k for k in (-44,-36,-28,-20,-12,-8,-4,0,4,8,12,20,28,36,44)],
              eigen_cut=1e-13,mc_pairs=32768)
    w=read(WRITER/"WORKLOAD.json")
    cases=[dict(function="edit_mass",arguments=[x,BIAS+d],expected=dict(status="returned",values=[y]))
           for x,d,y in zip(a,delta,b)]
    w["cases"]=cases+w["cases"][N:]
    return {"LOCK":lock,"WORKLOAD":w}


if __name__=="__main__":
    PUBLIC.mkdir(exist_ok=True,parents=True)
    for k,v in prepare(Path(sys.argv[1])).items():
        f=PUBLIC/(k+".json")
        raw=json.dumps(v,indent=2,allow_nan=False)+"\n"
        if f.exists():
            need(f.read_bytes()==raw.encode(),k)
        else:
            f.write_text(raw)
        print(k,len(raw),identity(f))
