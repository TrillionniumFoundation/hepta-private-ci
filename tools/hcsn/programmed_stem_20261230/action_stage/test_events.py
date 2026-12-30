"""Synthetic, public-data-free boundary checks."""
from view_events import *
from neuron import *
from score import measures,census


def panel0(app,nodes,item,heading,ident):
    options=(((0,0,20,20),"button",(("settings",),)),) if item else ()
    labels=frozenset(["settings"] if item or heading else [])
    return Panel(Screen(app=='home',key((app,)),frozenset(),(),False),options,labels,
                 labels if heading else frozenset(),False,not nodes,not nodes,nodes,str(ident))


def test():
    job=request("Open the sample app and view settings")
    frames={0:panel0("home",20,0,0,1),1:panel0("sample",0,0,0,2),
            2:panel0("sample",10,1,0,3),3:panel0("sample",10,0,1,4)}
    motor=Motor()
    out=episode(motor,job,frames)
    ordered=[a["hia"] for a in out.values()]
    expected=[("open_app",job.old.app),WAIT,("click",(0,0,20,20)),DONE]
    check(ordered==expected,"progress")
    check(not out[1]["no_wait"] and out[3]["no_finish"]!=DONE,"ablations")
    check(episode(motor,job,{0:frames[0],1:frames[3]})[0]==out[0],"future")
    check(episode(motor,job,{0:frames[0],2:frames[1]})[2]["hia"]!=WAIT,"gap")
    check(episode(motor,request("Do not open the sample app"),frames)[0]["hia"] is None,"risk")
    ys=[expected[0],WAIT,("click",(6,5)),DONE]
    ts=list(range(4))
    a=measures(ts,ys,ordered,census(ts,ys))
    check(a["at_least_three"]==a["two_nonwait"]==a["completed"]==1 and not a["three_nonwait"],"types")
    b=measures(ts,ys,[ordered[0],None,*ordered[2:]],census(ts,ys))
    check(b["first_pause"] and not b["at_least_two"] and b["teacher_hits"]==3,"off-policy")
    print("passed")

if __name__=="__main__":test()
