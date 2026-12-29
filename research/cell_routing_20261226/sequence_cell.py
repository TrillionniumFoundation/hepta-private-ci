"""Wire format and callable for the pinned HIA two-token character cell."""
from pathlib import Path
import random
from struct import Struct

from native_entry import WordMachine
import hia_lower

ROOT = Path(__file__).resolve().parent
PLAN = "ed6d9520d111e4ac2f6a5f413ed9e23642fb57be"
SOURCE = "e0d94026f42a5ceabafaaea22776d1806b13d908c36ff4ef34a68969ecd1ebbd"
LOWER = "8ba665512d4919cff96bee0649f74e3a6409b0a9d78cd14fe1cc1241fa19a754"
HEADER = "7481e509ee36f135579cefa6be1ef89b0bda39fc036f48b8dbb6dbe001b04c42"
SOFT = "64d353e5380fb0132a994fb4142286cea373660d718bb3a857cd528211217631"
V,W,BOS = 30,8,29
EMBED = (V+4)*W
FRAME = Struct("<QQdQQQ")
MODEL = Struct("<542d")
ROW = Struct("<4Q")
DRAW = Struct("<dQQQ")
EVENT = Struct("<Qdd")
SCORE,JOINT,HEAD,GENERATE = range(4)
CAPACITY = 4096


def need(v,msg):
    if not v:
        raise ValueError(msg)


def initial(seed):
    rng = random.Random(seed)
    e = [rng.uniform(-.25,.25) for _ in range(EMBED)]
    for _ in range(V):
        e.extend(rng.uniform(-.125,.125) for _ in range(W))
        e.append(.5)
    return MODEL.pack(*e)


def build(dest):
    p = ROOT/"sequence.hepta"
    need(hia_lower.digest(ROOT/"hia_lower.py")==LOWER and
         hia_lower.digest(ROOT/"hia_f64.h")==HEADER,"lowering identity")
    receipt = hia_lower.build(p,SOURCE,dest)
    return Cell(dest/"a.so",receipt["objects"]["first"]),receipt


def packet(model,mode,rows,lr=0.,context=(0,BOS,BOS)):
    need(len(model)==MODEL.size and 1<=len(rows)<=CAPACITY,"framing")
    body = (b"".join(DRAW.pack(v,0,0,0) for v in rows) if mode==GENERATE else
            b"".join(ROW.pack(*r) for r in rows))
    return FRAME.pack(mode,len(rows),lr,*context)+model+body


def capacity(n):
    output = MODEL.size+EVENT.size*n
    return output,output+432


def continuation(context,events):
    lang,b,a = context
    for y,_,_ in events:
        b,a = (BOS if y==BOS else a),y
    return lang,b,a


class Cell(WordMachine):
    def __init__(self,path,digest):
        self.image = digest
        super().__init__(path)

    def batch(self,model,mode,rows,lr=0.,context=(0,BOS,BOS)):
        n = len(rows)
        code,out = self.invoke(packet(model,mode,rows,lr,context),*capacity(n))
        need(code==0,"runtime error "+str(code))
        return out[:MODEL.size],list(EVENT.iter_unpack(out[MODEL.size:]))

    def process(self,model,mode,rows,lr=0.,context=(0,BOS,BOS),limit=CAPACITY):
        need(1<=limit<=CAPACITY and len(rows)>0,"batch")
        events = []
        for i in range(0,len(rows),limit):
            model,batch = self.batch(model,mode,rows[i:i+limit],lr,context)
            if mode==GENERATE:
                context = continuation(context,batch)
            events.extend(batch)
        return model,events


def encode(seq,language):
    older = recent = BOS
    for symbol in (*seq,BOS):
        yield language,older,recent,symbol
        older,recent = recent,symbol
