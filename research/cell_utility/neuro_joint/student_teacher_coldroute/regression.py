"""Check old-order routes and pressure winners against the previous independent price table."""
from pathlib import Path
from fractions import Fraction as F
from hashlib import sha256
import json
import sys
import zlib
import numpy as np
from base64 import b64decode

from .routes import HERE,OLD,PERMITS,CASES,SIZES,encode,load,valid
from .judge import FIELDS
from .report import report


def verify():
    source=(OLD/"actions.json").read_bytes()
    scored=json.loads((OLD/"scores.json").read_bytes())
    valid(sha256(source).hexdigest()==scored["source"])
    old=json.loads((HERE/"old_scores.json").read_bytes())
    table=json.loads((HERE/"choices.json").read_bytes())
    valid(list(FIELDS)==old["fields"] and table["archive"]==scored["source"])
    valid(encode(report("old"))==(HERE/"old_report.json").read_bytes())
    checks={}
    for name,(domain,exact,col,num,den,mode,threshold,first,last) in CASES.items():
        fees=load(domain,json.loads(source),scored)
        raw=zlib.decompress(b64decode(old["pages"][name][-1],validate=True))
        panel=np.frombuffer(raw,dtype="<i4").reshape(2,len(old["arms"]),len(FIELDS))
        counts=0
        margins=[]
        for d,items in enumerate(panel):
            wanted=table["routes"][name]
            baseline=0
            for arm,rec in zip(old["arms"],items.tolist()):
                code,net,bad,alerts,hits,scaled,*meter=rec
                if arm=="silent":
                    valid(rec==[-1]+[0]*(len(rec)-1))
                    continue
                values=fees[d]
                valid(values[code,:2].tolist()==[net,bad] and 5*hits-alerts==net)
                valid(values[code,2:].tolist()==meter[:6])
                valid(scaled==net*den-num*(values[code,col]+(meter[6] if col==7 else 0)))
                if arm.startswith("best_"):
                    count=1 if arm=="best_single" else 2
                    eligible=[i for i in range(len(SIZES)*12)
                              if (not exact or sum(SIZES[i//12])==12)
                              and sum(k>0 for k in SIZES[i//12])==count]
                    best=max(eligible,key=lambda i:values[i,0]*den-values[i,col]*num)
                    valid(code==best and meter[6]==0)
                    baseline=max(baseline,scaled)
                else:
                    options=wanted[arm]
                    valid(code==options[d] if len(options)==2 else code==options[0])
                    valid(meter[6]==(7 if len(options)==2 else 2))
                counts+=1
            candidate=int(items[0,5])
            margins.append(str(F(candidate-baseline,den)))
        checks[name]=[counts,margins]
    return checks


if __name__=="__main__":
    print(json.dumps(verify(),sort_keys=True))
