"""Positive and negative controls on the unmodified public Core v9 interpreter."""
import json
from pathlib import Path
import numpy as np
if __package__:
    from . import hia_readout as v, hia_readout_eval as ev
else:
    import hia_readout as v, hia_readout_eval as ev

need=v.need


def reject(label,f,expected):
    try:
        f()
    except Exception as exc:
        name=type(exc).__name__
        need(name==expected,"unexpected rejection "+label+" "+name)
        return dict(name=label,error=name)
    raise ValueError("control accepted "+label)


def tests(vm):
    source=ev.pins(vm)[0]
    matrix=np.zeros((982,60),dtype="<i8")
    expected=[]
    for i in range(60):
        for high,second,accept in ((5,3,True),(4,0,False),(5,4,False),(5,5,False)):
            k=len(expected)
            other=(i+1)%60
            matrix[k,i],matrix[k,other]=high,second
            expected.append((min(i,other) if high==second else i,high,second,i if accept else -1))
    matrix[240:248]=-12
    matrix[248:256,59]=12
    matrix[256,:2]=[7,6]
    matrix[257,:2]=[-3,0]
    matrix[258,0]=5
    matrix[259,59]=10
    table=v.rows(matrix)
    starts=0
    ticks=0
    for offset in range(0,240,16):
        result,receipt,_=v.invoke(table,[(i,) for i in range(offset,offset+16)])
        need(np.array_equal(result[:,:60],matrix[offset:offset+16]) and
             np.array_equal(result[:,60:],expected[offset:offset+16]),"threshold")
        starts+=1
        ticks+=receipt["steps"]
    controls=[((),(0,0,0,-1)),(tuple(range(240,248)),(0,-96,-96,-1)),
              (tuple(range(248,256)),(59,96,0,59)),
              ((256,257),(1,6,4,1)),((257,256),(1,6,4,1)),
              ((258,),(0,5,0,0)),((258,259),(59,10,5,59))]
    for key,goal in controls:
        out,reply,_=v.invoke(table,[key])
        need(tuple(out[0,60:])==goal,"signed or extreme")
        starts+=1
        ticks+=reply["steps"]
    # A maximum supported packet and depth. No call receives host-selected classes.
    large=[tuple(range(248,256))]*16
    out,reply,_=v.invoke(table,large)
    need((out[:,63]==59).all() and reply["steps"]==14498,"maximum shape")
    starts+=1
    ticks+=reply["steps"]
    bad=[]
    for label,key in (("duplicate",(0,0)),("boolean",(False,)),("negative",(-1,)),
                      ("past_end",(982,)),("nine_events",tuple(range(9)))):
        bad.append(reject(label,lambda:v.gather(table,[key]),"ValueError"))
    for label,events in (("empty_packet",[]),("oversize_packet",[(0,)]*17),
                         ("ragged",[(0,),(0,1)])):
        bad.append(reject(label,lambda:v.gather(table,events),"ValueError"))
    invalid=matrix.copy()
    invalid[123,45]=13
    for label,arr in (("wrong_width",matrix[:,:59]),("wrong_type",matrix.astype(float)),
                      ("bad_weight",invalid)):
        bad.append(reject(label,lambda:v.rows(arr),"ValueError"))
    p=v.build(1,1)
    good=v.execute_program(p,"batch",[0]*60,max_steps=488,max_call_depth=2)
    need(good["steps"]==488 and good["values"][-1]==-1,"exact budget")
    starts+=1
    ticks+=488
    for key,kw in [("step_budget",dict(max_steps=487)),("call_depth",dict(max_call_depth=1))]:
        bad.append(reject(key,lambda:v.execute_program(p,"batch",[0]*60,**kw),
                          "HIAProgramBudgetExceeded"))
    bad.append(reject("argument_count",lambda:v.execute_program(p,"batch",[0]*59),"HIAProgramRejected"))
    bad.append(reject("noninteger",lambda:v.execute_program(p,"batch",[True]+[0]*59),"HIAProgramRejected"))
    from hepta import hia_program as lang
    ceiling={name:getattr(lang,name) for name in ("MAX_BYTES","MAX_NODES","MAX_DEPTH",
                                                   "MAX_FUNCTIONS","MAX_BLOCKS")}
    return dict(core=source,program=v.identity(8,16),one=v.identity(1,1),
                static_limits=ceiling,successful_calls=starts,successful_ticks=ticks,
                threshold_cases=240,extra_cases=7+16+1,negative_controls=bad,
                code=ev.digest(Path(__file__)),device_actions=0)


if __name__=="__main__":
    import sys
    print(json.dumps(tests(Path(sys.argv[1])),indent=2,sort_keys=True))
