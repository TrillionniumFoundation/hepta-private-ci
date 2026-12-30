"""Explicit synthetic event grammar, no learned features, memory tags or future labels in the stream."""
from hashlib import sha256
import json
BOS,ALARM,CALENDAR,REV,ECHO,YES,YES_AT,NO,FILL=range(9)
DOMAINS=("alarm","calendar")
GAPS=(0,1,2,3,4,5,6,7,8,12,16,32,64,128,256,512,1024,2048)
MASK=(1<<11)-1
C,Y,N,F=(ECHO,-1),(YES,-1),(NO,-1),(FILL,-1)


def need(test,msg):
    if not test:
        raise ValueError(msg)


def fp(obj):
    return sha256(json.dumps(obj,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def words(item):
    kind,m=item
    if kind in (ALARM,CALENDAR,REV,YES_AT):
        need(0<=m<1440,"minute")
        stamp=f"{(m//60)%12 or 12}:{m%60:02d} "+("am" if m<720 else "pm")
        return "USER",{ALARM:"Set an alarm for ",CALENDAR:"Add a calendar event at ",
                       REV:"No, at ",YES_AT:"Yes, at "}[kind]+stamp+"."
    need(m==-1,"payload")
    return ("SYSTEM","Is that correct?") if kind==ECHO else ("USER",{YES:"Yes.",NO:"No.",FILL:"I see."}[kind])


def code(domain,item):
    kind,m=item
    row=[0]*32
    row[kind]=row[9+domain]=1
    if m>=0:
        row[11:22]=[1 if m&(1<<j) else -1 for j in range(11)]
    return row


def templates(gap,index):
    # Labels are written per construction, independent of model implementations.
    domain=index%2
    m=(index*317+gap*23+127)%1440
    old=(m+1+(index%3)*171)%1440
    s=(ALARM+domain,m)
    a=(ALARM+domain,old)
    x=(CALENDAR-domain,old)
    r=(REV,m)
    idle=[F]*gap
    for name,pre,post,want in [
        ("bind",[s],[C,Y],m),
        ("revision",[a,C,r],[C,Y],m),
        ("restatement",[s,C,r],[C,Y],m),
        ("same_yes",[s],[C,(YES_AT,m)],m),
        ("reenter",[a,x,s],[C,Y],m),
        ("late_revision",[a],[r,C,Y],m),
        ("different_yes",[a],[C,(YES_AT,m)],-1),
        ("cut",[a],[x,C,Y],-1),
        ("cut_revision",[a,x],[r,C,Y],-1),
        ("orphan",[F],[r,C,Y],-1),
        ("no_echo",[s],[F,Y],-1),
        ("negative",[s],[C,N],-1)]:
        yield name,gap,domain,pre+idle+post,want


def suite():
    for gap in GAPS:
        for i in range(4):
            yield from templates(gap,i)
    # Exactly the last 18 events agree, including a non-time confirmation and answer.
    for m in range(-1,1440):
        first=F if m<0 else (ALARM,m)
        yield "identity",16,0,[first]+[F]*16+[C,Y],m
