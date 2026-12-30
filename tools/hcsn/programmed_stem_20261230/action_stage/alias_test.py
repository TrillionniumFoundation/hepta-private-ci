"""Synthetic falsification test for the meaning of the completion signal."""
from test_events import request,panel0
from neuron import Motor,episode,WAIT,DONE
from score import census,measures
from split import check


def test():
    job=request("Open the sample app and view settings")
    frames={0:panel0("home",20,0,0,1),1:panel0("sample",0,0,0,2),
            2:panel0("sample",10,1,0,3),3:panel0("sample",10,0,1,4)}
    # Two worlds share the same perceived heading, one with a stale or misleading heading.
    model=Motor()
    t=list(frames)
    trace=episode(model,job,frames)
    predicted=[trace[j]["hia"] for j in t]
    prefix=[("open_app",job.old.app),WAIT,("click",(5,8))]
    def evaluate(end):
        truth=prefix+[end]
        return measures(t,truth,predicted,census(t,truth))
    yes=evaluate(DONE)
    no=evaluate(("terminal","failed"))
    pending=evaluate(WAIT)
    check(yes["completed"]==1 and yes["task_net"]==1,"completed")
    for x in (no,pending):
        check(x["terminal_overclaim"]==1 and x["task_net"]==-4 and not x["completed"],"overclaim")
    check(trace[3]["no_finish"] is None,"control")
    print("same visible sequence, task scores",*(z["task_net"] for z in (yes,no,pending)))

if __name__=="__main__":test()
