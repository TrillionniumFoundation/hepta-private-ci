"""Local order, causality, memory, rejection and arithmetic tests."""
import json
from partition import HERE,check
from reader import Input,Object
from clock import Clock,Q
from run import verify_lock, Online,ceilings
from collections import Counter


def fails(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("accepted wrong order")


def probe():
    class Restricted(dict):
        allowed=False
        def __getitem__(self,k):
            if k=="content" and super().__getitem__("role")=="assistant" and not self.allowed:
                raise RuntimeError("read current answer")
            return super().__getitem__(k)
    row=[Restricted(role="assistant",content='!{"name":"click","parameters":{"x":25,"y":25}}'),
         Restricted(role="previous_actions",content="")]
    old=Input("Open Calendar",(0,0,100,100),(Object((20,20,30,30),True,"button",("Other",)),))
    new=Input("Open Calendar",(0,0,100,100),(Object((50,50,60,60),True,"button",("Calendar",)),))
    m=Online(Clock())
    first=m.commit(0,old)
    fails(lambda:m.commit(1,new))
    fails(m.restart)
    row[0].allowed=True
    m.release(row,Counter())
    check(m.model.state[("other",)]==Q//2,"first exposure")
    fails(lambda:m.release(row,Counter()))
    fails(lambda:m.commit(0,old))
    second=m.commit(1,new)
    check(second[0]["clock"]==0,"post-transition")
    m.release(row,Counter())
    check(m.model.state[("other",)]==Q//4,"memory")
    g=m.commit(3,new)
    check(not m.model.state and g[0]["clock"]<0,"gap reset")
    c=ceilings({"A":[{-1},{0},{0}], "B":[set(),{2}]})
    check(c["max_correct"]==3 and c["extra_conflicts"]==1 and c["uncovered"]==1,"oracle")


def check_report():
    probe()
    r=json.loads((HERE/"RESULTS.json").read_bytes())
    check(r["lock"]==verify_lock(),"freeze")
    n={"all":8417,"first":6155,"observed":2262,"gap":1630,"adjacent":632,"complete_nonempty":119}
    for g,count in n.items():
        data=r["groups"][g]
        check(data["counts"]["n"]==count,"rows")
        arms=data["arms"]
        for k,v in arms.items():
            check(v["hit"]+v["wrong"]+v["miss"]==data["counts"]["positive"],"click support")
            check(v["stayed"]+v["false_click"]+data["counts"]["positive"]==count,"others")
            check(sum(data["pairs"][k].values())==count,"transition")
            for cost in (1,4,10):
                check(v["utility"][str(cost)]==v["hit"]-cost*(v["wrong"]+v["false_click"]),"utility")
        check(arms["clock"]==arms["direct_same"],"integer match")
    b=r["bounds"]
    for scope,v in b.items():
        check(v["uncovered"]+v["extra_conflicts"]+v["max_correct"]==v["rows"]==8417,scope)
    order=["static","adjacency","state","prefix"]
    for x,y in zip(order,order[1:]):
        check(b[x]["max_correct"]<=b[y]["max_correct"],"observation refinement")
    print("checked")


if __name__=="__main__":
    check_report()
