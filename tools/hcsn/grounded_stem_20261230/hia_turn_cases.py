"""Independent synthetic utterances, finite boundaries and exact binary-input witnesses. No data files."""
from itertools import product
from random import Random
from hashlib import sha256
import json

PULSES=("10000","100000","1101000000","1101111001000000","11100100100000000")
MODES=("theta","single","recent","never")
DOMAINS=("alarm","calendar")


def need(test,message):
    if not test:
        raise ValueError(message)


def fp(x):
    return sha256(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def boundaries():
    for i in range(16385+255):
        if i<16385:
            s=i
            x=s//2
            z=i%8193
            sticky=i%2
        else:
            j=i-16385
            s=1023+j%3
            x=s if j//18%2 else 0
            z=511+j//3%3
            sticky=j//9%2
        yield [x,s-x,z,sticky]+[(i>>k)&1 for k in range(8)]


def expected(bits):
    x,y,z,sticky=bits[:4]
    memory=[int(x+y>=1024),int(z>=512),sticky,int(x+y>=1024)]
    # Independent quotient and remainder implementation of nearest with ties up.
    def advance(v,rate,u):
        whole,rem=divmod(rate*v+(16-rate)*u,16)
        return whole+int(rem>=8)
    return [advance(v,r,q) for q in (0,8192) for v,r in zip((x,y,z),(8,14,11))]+memory+[int(all(bits[4:]))]


def shortest():
    # FIFO by length then lexical order, excluding only redundant leading zero pulses.
    from collections import deque
    todo=deque([("",(0,0,0),(0,0,0),1)])
    found={}
    inspected=0
    while todo and len(found)<5:
        p,rounded,ideal,denom=todo.popleft()
        for bit in ((0,1) if p else (1,)):
            path=p+str(bit)
            v=tuple((a*x+(16-a)*8192*bit+8)//16 for x,a in zip(rounded,(8,14,11)))
            w=tuple(a*x+(16-a)*8192*bit*denom for x,a in zip(ideal,(8,14,11)))
            d=16*denom
            theta=v[0]+v[1]>=1024
            single=v[2]>=512
            inspected+=1
            conditions=(single and not theta,not theta and not single,theta and not single,
                        single!=(w[2]>=512*d),theta!=(w[0]+w[1]>=1024*d))
            for k,ok in enumerate(conditions):
                if ok and k not in found:
                    found[k]=dict(pulses=path,rounded=list(v),ideal_numerator=list(w),denominator=d)
            if len(path)<17:
                todo.append((path,v,w,d))
    rows=[found[k] for k in range(5)]
    need(tuple(row["pulses"] for row in rows)==PULSES,"shortest path")
    return dict(rows=rows,enumerated=inspected)


def phrases(domain):
    if domain=="alarm":
        return ("Set an alarm for 7 pm.","What time are my alarms?","Add an event to my calendar at 10.",
                "Would you like me to set an alarm?","Please set an alarm for 9 am.")
    return ("Add a calendar event at 7 pm.","Show me my calendar.","Set an alarm for 10 am.",
            "Would you like me to add a calendar event?","Add a calendar event at 9 am.")


def episodes(domain):
    start,query,other,offer,again=phrases(domain)
    for pulse in PULSES:
        history=[("USER" if i%2==0 else "SYSTEM",start if b=="1" else "I see.")
                 for i,b in enumerate(pulse)]
        yield "pulse_"+pulse,history+[("SYSTEM","Is 7 pm correct?"),("USER","Yes.")]
    asks=("Is 7 pm correct?","Is 7 correct?","Should I make it 8 pm?",
          "Is 7 pm or 8 pm correct?","What time would you like?","It is done.",
          "Can you confirm?","Please confirm 07:00 am.","Is midnight correct?",offer,other)
    replies=("Yes.","No.","Yes, at 8 pm.","No, at 7 pm.","Yes, at 7.","Yes, maybe.",
             "Yes, 7 pm or 8 pm.","Yes, never mind.","I'm not sure.","Go ahead.")
    for i,(question,answer) in enumerate(product(asks,replies)):
        yield "pairs_"+str(i),[("USER",start),("SYSTEM",question),("USER",answer)]
    extra=[(start,"Is 7 pm correct?","Yes.","Please confirm 7 pm.","Yes."),
           (start,"Is 7 pm correct?","Yes.","It is done.",again,"Is 9 am correct?","Yes."),
           (start,"Is 7 pm correct?","No, at 8 pm.","Is 8 pm correct?","Yes."),
           (start,"Please confirm.","Yes, at 8 pm.","Is 8 pm correct?","Yes."),
           (start,"Is 7 pm correct?","Yes, find me a taxi."),
           (query,"Is 7 pm correct?","Yes."),(start,other,"Yes."),(start,"Book a flight.","Yes."),
           (offer,"Yes."),(offer,"No."),(other,"I see.","Yes."),
           ("I need a room.",),(query,),(start,),(start,"Please confirm midnight.","Yes, at 00:00."),
           (start,"Is 11:59 pm correct?","Yes, at 23:59."),
           (start,"Is quarter to midnight correct?","Yes."),
           (start,"Do you want to make it noon?","No, at 12 am."),
           (start,"Can you confirm 7 pm?","Yes, at 6 and at 7 pm.")]
    for i,lines in enumerate(extra):
        yield "script_"+str(i),[("USER" if (len(lines)-k)%2 else "SYSTEM",x) for k,x in enumerate(lines)]
    rng=Random(730196)
    pool=asks+replies+(start,again,query,other,"I see.","Thanks.","Yes.","No.","","At 7.",
                       "Is it 7:30?","It is done.","Are there other alarms?","I'd like a meeting with Alex.",
                       "Check the weather.","Find me a taxi.","Set it for half past ten tomorrow.")
    for i in range(48):
        rows=[(rng.choice(("USER","SYSTEM")),rng.choice(pool)) for _ in range(rng.randrange(3,27))]
        yield "random_"+str(i),rows+[("USER",rng.choice(replies))]


def suite():
    for domain in DOMAINS:
        for name,words in episodes(domain):
            for mode in MODES:
                yield domain,name,words,mode
