"""Finite gate proof by all binary inputs. Synthetic and accounting checks only."""
from itertools import product
from evaluate_start import *
from check import field,varint


def exhaust():
    op=Model().op
    count=0
    # The main policy subtracts registry terms exactly before applying the separate observed-name veto.
    # The fresh match bit is only derived from the current window and proposed name.
    for i,w in enumerate(P["weights"]):
        for x in (0,1):
            check(op(0,abs(w)<<12,x<<12)==x*abs(w),"HIA basis")
    for b in product((0,1),repeat=13):
        d=[x*w for x,w in zip(b[:12],P["weights"],strict=True)]
        weighted=sum(d)-sum(d[k] for k in (4,5,6,8))-64*b[12]
        answer=b[0] and b[3] and not (b[9] or b[10] or b[12])
        check(bool(b[0] and weighted>=P["threshold"])==bool(answer),"binary equivalence")
        count+=1
    return count


def value(k,n):
    return varint(k*8)+varint(n)


def test_tree(tag,title):
    b=value(3,200)+value(4,320)
    node=field(6,tag.encode())+value(23,1)
    win=field(1,b)+field(5,title.encode())+value(8,1)+field(11,field(1,node))
    return field(1,win)


def record(tree,after):
    contents={"goal":[b"Use the Orchid app"],"accessibility_trees":[tree,after],
              "actions":[after],"step_instructions":[after]}
    pieces=[]
    for k,v in contents.items():
        sub=field(1,b"".join(field(1,s) for s in v))
        pieces.append(field(1,field(1,k.encode())+field(2,sub)))
    return field(1,b"".join(pieces))


def examples():
    tree=test_tree("mock.launcher","Main")
    reader=Reader(Library())
    first=frame0(record(tree,b"alpha"))
    check(first==frame0(record(tree,b"changed")),"prefix")
    out=reader.predict(*first)[2]
    check(out[0]==("open_app","Orchid"),"app phrase")
    for other in ("mock.orchid","mock.other"):
        check(reader.predict(first[0],test_tree(other,"Window"))[2][0]==PASS,"not launcher")
    check(reader.predict(first[0],test_tree("mock.launcher","Orchid"))[2][0]==PASS,"current match")
    check(reader.predict("Do not open the Orchid app",tree)[2][0]==PASS,"negation")
    check(reader.predict("Use the Rose app and the Orchid app",tree)[2][0]==PASS,"ambiguous")
    check(reader.predict("Use it",tree)[2][0]==PASS,"no name")


def verify(r):
    check(r["stamp"]==lock(),"source")
    c=r["strict"]["counts"]
    e=r["exclusions"]
    check(r["all"]["counts"]["tasks"]+e["empty"]==e["episodes"],"whole")
    check(c["tasks"]<=e["episodes"]-e["removed"],"split")
    check(c["tasks"]==r["strict_home"]["counts"]["tasks"]+r["strict_other"]["counts"]["tasks"],"state")
    check(r["calls"]==e["episodes"]*len(P["weights"]),"HIA calls")
    for k in ("all","strict","strict_home","strict_other","new_application"):
        g=r[k]
        n=g["counts"].get("tasks",0)
        check(g["arms"]["integer"]==g["arms"]["primary"]==g["arms"]["no_templates"],"same result")
        for arm,x in g["arms"].items():
            if n==0:
                continue
            check(x["proposals"]+x["refusal"]==n,"denominator")
            check(x["wrong_type"]+x["wrong_argument"]==x["error"],"wrong")
            check(x["utility"]==x["hit"]-4*x["error"],"utility")
            check(x["strict_utility"]==5*x["exact"]-4*x["proposals"],"strict")
            check(x["exact"]<=x["hit"]<=x["proposals"],"hits")


if __name__=="__main__":
    examples()
    print("binary cases",exhaust())
    for name in ("DEVELOPMENT.json","VALIDATION.json"):
        verify(json.loads((HERE/name).read_bytes()))
    print("verified")
