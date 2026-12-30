"""Small goal grammar and hand-written action weights. Does not take target values."""
import json,re,sys
from dataclasses import dataclass
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from hia_theta import _native_lerp
RULES=json.loads((HERE/"READER.json").read_bytes())
OPS=tuple(RULES["weights"])


class Decline(ValueError):
    pass


def need(ok):
    if not ok:
        raise Decline("unsupported")


class Controller:
    def __init__(self,arm):
        need(arm in ("direct","hia","no_lcd","flat","zero"))
        self.arm=arm
        self.native=None if arm=="direct" else _native_lerp()
        self.calls=0

    def choose(self,s):
        matches=[int(any(re.search((r"\b"+t+r"\b") if t.isascii() else t,s) for t in terms))
                 for terms in RULES["weights"].values()]
        if self.arm=="direct":
            need(sum(matches)==1)
            return OPS[matches.index(1)]
        scores=[]
        for i in range(len(OPS)):
            z=0
            for j,v in enumerate(matches):
                w=RULES["evidence"] if i==j else RULES["conflict"]
                if self.arm=="zero":
                    w=0
                y=self.native(0,abs(w)<<12,v<<12)*(1 if w>0 else -1)
                self.calls+=1
                need(y==w*v)
                z+=y
            scores.append(z)
        high,other=sorted(scores,reverse=True)[:2]
        need(high>=RULES["threshold"] and high-other>=RULES["margin"])
        return OPS[scores.index(high)]

    def condition(self,observed,cut):
        need(-4096<=observed<=4095 and 0<=cut<=999)
        if self.arm=="no_lcd":
            observed=0
        if self.arm=="direct":
            return observed>=cut
        y=self.native(0,(observed+4096)<<10,1<<23)
        self.calls+=1
        need(y==(observed+4096)<<9)
        return y>=(cut+4096)<<9

    def parse(self,text):
        need(type(text) is str and len(text)<=180)
        s=text.strip().casefold()
        need(not re.search(r"[^a-z0-9\s,\u4e00-\u9fff，。;；]|never|not|不要|别|instead",s))
        blocks=re.split(r"\bif\b|如果",s)
        need(1<=len(blocks)<=2)
        chain=re.split(r"\bthen\b|然后|再",blocks[0])
        need(1<=len(chain)<=2)
        a,b=numbers(chain[0],2)
        op=self.choose(chain[0])
        if op=="-" and "from" in chain[0].split() and self.arm!="flat":
            a,b=b,a
        if op=="/":
            need(b>0 and a%b==0)
        keys=str(a)+op+str(b)
        if len(chain)>1:
            extra=self.suffix(chain[1])
            keys=(keys if self.arm=="flat" else "("+keys+")")+extra
        cond=None
        if len(blocks)==2:
            prefix=re.split(r"\botherwise\b|否则",blocks[1])
            need(len(prefix)==2)
            parts=re.split(r"[,，]|则",prefix[0],maxsplit=1)
            need(len(parts)==2 and ("at least" in parts[0] or "至少" in parts[0]))
            cut=numbers(parts[0],1)[0]
            cond=(cut,self.suffix(parts[1]),self.suffix(prefix[1]))
        return keys+"=",cond

    def suffix(self,s):
        op=self.choose(s)
        need(op in ("+","-","*"))
        return op+str(numbers(s,1)[0])


def numbers(s,n):
    a=re.findall(r"[0-9]+",s)
    need(len(a)==n and all(len(b)<=3 and int(b)<=RULES["limit"] for b in a))
    return tuple(map(int,a))
