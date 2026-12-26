"""Two-question fixed-direction operating points, using exact count and randomized tests."""
from fractions import Fraction as Q
import json
from pathlib import Path

from . import proof as b
from ..student_teacher_liftnoise import verify as independent

a,check=b.a,b.check
HERE=Path(__file__).parent


def gain(sample,alt,randomized):
    n,k=sample["n"],sample["cut"]
    hits,edge,d=a.upper(alt,n,k)
    power=Q(hits,d)
    coin=Q(0)
    if randomized:
        used,next_level,scale=a.upper(b.SIZE_ZERO,n,k)
        coin=(a.ALPHA*scale-used)/next_level
        check(0<=coin<1)
        power+=coin*Q(edge,d)
    check(a.enclosing(power)==sample["power"] and a.enclosing(coin)==sample["adjacent"])
    # No reverse activation. On failure reject after the profile fee.
    value=power*Q(9,20)-(1-power)*Q(1,50)
    return value,value-Q(37,100)


def point(kind,randomized):
    alt=b.SIZE_ONE if kind=="worst" else Q(91,100)
    result=a.scan(b.SIZE_ZERO,alt,randomized)
    n=independent.verify(b.SIZE_ZERO,alt,result,randomized)
    value,delta=gain(result,alt,randomized)
    check(delta>0)
    # At fixed p=0.9, a first negative reply occurs with probability at most 0.19.
    calls=n*(1+(1-b.P1*b.R if kind=="worst" else 1-a.channel(b.R,b.P1)))
    limits={}
    for key,q in (("expected",calls),("maximum",2*n)):
        base=q*a.old.Channel().price
        new=base+n*a.old.PAY
        limits[key]=dict(replies=str(q),second=str(q-n),paid_rosters=str(base),new_rosters=str(new),
                         uses_paid=int(base//delta)+1,uses_new=int(new//delta)+1)
    return dict(**result,share=str(alt),net=a.enclosing(value),gain=a.enclosing(delta),
                limits=limits,report_bits=2*n,summary_bits=n,count_bits=n.bit_length())


def compare():
    data=json.loads((a_path()/"bounds.json").read_bytes())
    rows={}
    for k,row in data["summary"].items():
        if int(k)<3:
            continue
        for mode,key in (("worst","worst"),("symmetric","conditional")):
            item=row["scenarios"][key]
            cost=item["prices"]["conditional" if mode=="worst" else "symmetric"]
            rows[f"{k}/{mode}"]=dict(n=item["n"],replies=cost["questions"],cost=cost["with_profile"],
                                     max_replies=int(k)*item["n"])
    return rows


def a_path():
    return HERE.parent/"student_teacher_liftnoise"


def run():
    rows={f"{mode}/{int(random)}":point(mode,random) for mode in b.MODES for random in (False,True)}
    return dict(scale=a.DIST,rows=rows,majority=compare())


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
