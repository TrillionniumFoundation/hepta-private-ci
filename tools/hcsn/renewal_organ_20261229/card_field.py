"""Scoped HIA lexical field, full-width 140-bit messages for local task drafts."""
import binascii
from hashlib import sha256
import json
import re
import hia_q38 as h

CHECK_MAX=14
INITIAL=(("添加歌曲","add song"),("预订餐厅","book restaurant"),("查询天气","get weather"),
         ("播放音乐","play music"),("图书评分","rate book"),("查找作品","find artwork"),
         ("电影场次","movie times"))
EXTRA=("找电影排期","听歌","给书打分","加进歌单","查当地天气","搜索画作","预定餐位",
       "look up weather","score this book","look for art","include track",
       "screening schedule","listen to","reserve table")
# This ordering carries no output classes.
KEYS=tuple(sorted([s for row in INITIAL for s in row]+list(EXTRA)))
Q,S=h.Q,h.S
ZERO=(0,)*20


def check(ok,key):
    if not ok:
        raise ValueError(key)


def compile_field(bindings):
    check(set(bindings)<=set(KEYS) and all(type(v)==int and 1<=v<=7 for v in bindings.values()),
          "candidate bindings")
    rows=[(2*i,2*i+1,bindings.get(KEYS[2*i],0)*S//16,bindings.get(KEYS[2*i+1],0)*S//16,0)
          for i in range(14)]
    layers=[tuple(rows+[(0,)*5]*6)]
    for n in (7,4,2,1):
        stage=[(2*i,2*i+1,S//2,S//2,0) for i in range(n)]
        layers.append(tuple(stage+[(0,)*5]*(20-n)))
    return tuple(layers)


def parent():
    return compile_field({s:i+1 for i,row in enumerate(INITIAL) for s in row})


def digest(field):
    return sha256(json.dumps(field,separators=(',',':')).encode()).hexdigest()


def classify(engine,field,phrase):
    check(phrase in KEYS,"unregistered phrase")
    x=tuple(Q*int(phrase==k) for k in KEYS)+(0,)*4
    for layer in field:
        y,r=engine.step(x,layer,ZERO)
        check(not any(r),"non-integral route")
        x=y+(0,)*12
    v,r=divmod(x[0],Q//256)
    check(not r and 0<=v<=7,"route alphabet")
    return v


def propose(engine,old,observations):
    # Trusted demonstration outcomes supplied by this offline harness only.
    evidence={}
    for phrase,tid,label in observations:
        check(phrase in EXTRA and type(tid)==int and tid>=0 and type(label)==int and 1<=label<=7,
              "receipt fields")
        evidence.setdefault(phrase,set()).add((tid,label))
    keep={k:classify(engine,old,k) for k in KEYS}
    new=dict(keep)
    for k,s in evidence.items():
        labels={v for _,v in s}
        if len(s)>=2 and len(labels)==1 and keep[k]==0:
            new[k]=next(iter(labels))
    field=compile_field({k:v for k,v in new.items() if v})
    for k,v in new.items():
        check(v==classify(engine,field,k) and (v==keep[k] or not keep[k]),"protection")
    return field


def parse(engine,field,text):
    check(type(text)==str and len(text)<=78 and text.isprintable(),"literal command")
    m=re.fullmatch(r'([一-鿿]+)「([一-鿿A-Za-z0-9 ]+)」|([a-z]+(?: [a-z]+)*) "([一-鿿A-Za-z0-9 ]+)"',text)
    check(m,"one explicit draft")
    cn=int(m[1] is not None)
    key,payload=(m[1],m[2]) if cn else (m[3],m[4])
    check(payload.strip()==payload and 0<len(payload.encode())<=CHECK_MAX,"payload bytes")
    label=classify(engine,field,key)
    check(label>0,"unbound prefix")
    return label,cn,payload.encode()


def frame(slot,entry):
    op,cn,pay=entry
    check(slot in (0,1) and 1<=op<=7 and cn in (0,1) and type(pay)==bytes and
          1<=len(pay)<=CHECK_MAX,"draft")
    tag=10+slot
    body=bytes([(op<<5)|(cn<<4)|len(pay)])+pay.ljust(CHECK_MAX,b'\0')
    data=bytes([tag])+body
    value=(int.from_bytes(data,'big')<<16)|binascii.crc_hqx(data,65535)
    return [(value>>(5*i))&31 for i in range(27,-1,-1)]


def unframe(slot,digits):
    check(len(digits)==28 and all(type(x)==int and 0<=x<32 for x in digits),"five bits")
    value=sum(u<<(5*(27-i)) for i,u in enumerate(digits))
    data=(value>>16).to_bytes(16,'big')
    check(slot in (0,1) and data[0]==10+slot and
          binascii.crc_hqx(data,65535)==(value&65535),"frame check")
    op,cn,n=data[1]>>5,(data[1]>>4)&1,data[1]&15
    pay=data[2:2+n]
    check(op and 1<=n<=CHECK_MAX and not any(data[2+n:]),"frame values")
    s=pay.decode()
    check(s.strip()==s and re.fullmatch(r'[一-鿿A-Za-z0-9 ]+',s),"literal")
    return op,cn,pay
