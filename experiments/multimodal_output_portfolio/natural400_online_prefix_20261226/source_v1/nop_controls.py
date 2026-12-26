"""Minimal fixed CDF and real-entry before-physics controls."""
import math
import numpy as np
from nop_sampling import choose
from nop_online import infer

GROUP_NAMES=("cdf_boundaries","unnormalized_weights","zero_buckets",
             "invalid_uniforms","invalid_weights","entry_before_physics")

def run(inputs,meter):
    groups=[]
    def normal(group,rows):
        meter.phase="pure";meter.case=group;result=[]
        for ordinal,(weights,u,expected) in enumerate(rows):
            actual=meter.call("cdf_control",choose,weights,u)
            row={"ordinal":ordinal,"actual":actual,"expected":expected,
                 "passed":actual["selected"]==expected}
            meter.keep(group+"_case_"+str(ordinal),row);result.append(row)
            if not row["passed"]:raise AssertionError("Fixed CDF bucket differs")
        groups.append({"name":group,"cases":len(rows),"rejections":0,"passed":True})
    normal(GROUP_NAMES[0],(((.25,.5,.25),0.,0),((.25,.5,.25),.25,1),
                          ((.25,.5,.25),.75,2),((.25,.5,.25),math.nextafter(1.,0.),2)))
    normal(GROUP_NAMES[1],(((2.,4.,2.),.125,0),((2.,4.,2.),.5,1),((2.,4.,2.),.875,2)))
    normal(GROUP_NAMES[2],(((0.,1.),0.,1),((1.,0.),math.nextafter(1.,0.),0)))
    cases=(
        (GROUP_NAMES[3],tuple(((.5,.5),u) for u in (-1.,1.,float("nan"),True))),
        (GROUP_NAMES[4],(([.5,.5],.2),((.5,),.2),((0.,0.),.2),
                         ((-.1,1.1),.2),((float("nan"),1.),.2),((True,1.),.2),
                         ((1e308,1e308),.2))))
    for group,rows in cases:
        meter.phase="pure";meter.case=group
        for ordinal,(weights,u) in enumerate(rows):
            caught=None
            try:actual=meter.call("cdf_control",choose,weights,u)
            except (ValueError,TypeError,OverflowError) as error:
                caught={"type":type(error).__name__,"message":str(error)}
            row={"ordinal":ordinal,"weights":weights,"uniform":u,"error":caught,"passed":caught is not None}
            meter.keep(group+"_case_"+str(ordinal),row)
            if caught is None:raise AssertionError("Invalid CDF input was admitted")
        groups.append({"name":group,"cases":len(rows),"rejections":len(rows),"passed":True})
    meter.phase="prephysics";meter.case=GROUP_NAMES[5]
    requests=(
        ("dynamic_empty",inputs.embedding,(),False),
        ("static_nonempty",inputs.embedding,(.5,),True),
        ("wrong_batch",np.repeat(inputs.embedding,2,axis=0),(.5,),False),
        ("uniform_one",inputs.embedding,(1.,),False))
    for name,embedding,uniforms,static in requests:
        meter.case=name
        meter.keep("entry_rejection_request",{"owner":inputs.owner,"kernel":inputs.kernel,
            "embedding":embedding,"packet":inputs.packet,"uniforms":uniforms,"static":static})
        caught=None
        try:
            actual=meter.call("online_inference",lambda:infer(inputs.owner,embedding,
                inputs.packet,inputs.kernel,uniforms,static=static,meter=meter))
        except (ValueError,TypeError) as error:
            caught={"type":type(error).__name__,"message":str(error)}
        row={"case":name,"error":caught,"passed":caught is not None}
        meter.keep("entry_rejection_result",row)
        if caught is None:raise AssertionError("Invalid actual entry was admitted")
    forbidden={key:value for key,value in meter.record()["calls"].items()
               if key.startswith("prephysics:") and key.split(":",1)[1]
               not in ("online_inference","online_admit")}
    meter.keep("before_physics_count_assert",{"forbidden_actual_roles":forbidden})
    if forbidden:raise AssertionError("Entry refusal invoked physics")
    groups.append({"name":GROUP_NAMES[5],"cases":4,"rejections":4,"passed":True})
    if tuple(row["name"] for row in groups)!=GROUP_NAMES:raise AssertionError("Fixed six controls")
    return tuple(groups)
