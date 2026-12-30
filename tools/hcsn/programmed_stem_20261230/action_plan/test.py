"""Causal indexing and negative controls on a small local sequence."""
from clock import track
from check import example
from planner import Planner
from decode import Box
from fetch import check

def run():
    a=example(b"fake click",b"next")
    b=example(b"alternative answer",b"other")
    x,y=track(a),track(b)
    check(x[0]==y[0] and bytes(next(x[1]))==bytes(next(y[1])),"prefix isolation")
    items=[Box((20,40,60,80),"button",("New",),(),False),Box((70,40,110,80),"button",("Other",),(),False)]
    f=(0,0,200,400)
    p=Planner("Create a new note")
    q=Planner("Create a new note")
    z=p.step(f,items)
    check(z==q.step(f,items) and z[:4]==(0,0,0,0),"first")
    check(p.step(f,items)[:4]==(-1,-1,0,0),"repeat")
    check(q.step(f,[])[:4]==(-1,-1,-1,-1),"alternative next")
    check(Planner("Create a new note").step(f,list(reversed(items)))[:4]==(1,1,1,1),"swap")
    check(Planner("Create a new note").step(f,[items[0],Box(items[1].rect,"button",("New",),(),False)])[:4]==(-1,-1,-1,-1),"ambiguity")
    print("synthetic verified")

if __name__=="__main__":
    run()
