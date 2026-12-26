"""Width-matched cache summaries. The actor only appends already-visible rows."""
import numpy as np
from meter_source import check
from weekly_enrich import more

MODES = ("old","flat","slow","median","wrong_day","phase","phase_wrong","scale","mixed")


def component(v):
    return np.broadcast_to(v,(7,4)).reshape(28)


def features(current,history,p,weekday):
    old = history[-1] if history else None
    fixed = more(current,old,p,weekday)
    outputs = {"old":fixed,"flat":more(current,None,p,weekday)}
    z = np.asarray(current,dtype=np.float64).reshape(7,4)/p
    before = np.asarray(history,dtype=np.float64).reshape(-1,7,4)/p if history else z[None]
    last = before[-1]
    delta = np.abs(z-last)
    mean = before.mean(axis=0)
    middle = np.median(before,axis=0)
    amp = np.abs(before-middle).mean(axis=0)
    steps = len(history)
    col = np.r_[16:21,31:35]
    def update(key,values):
        check(len(values)==len(col),"width")
        result = fixed.copy()
        result[:,col] = np.column_stack([component(v) for v in values])
        outputs[key] = result
    for label,traces in (("slow",mean),("median",middle),("wrong_day",np.roll(middle,2,axis=0))):
        gap = np.abs(z-traces)
        variation = np.roll(amp,2,axis=0) if label=="wrong_day" else amp
        update(label,[traces,gap,gap.mean(),z-traces,steps,variation,gap.mean(axis=0),
                      gap.mean(axis=1)[:,None],(1+z)/(1+traces)])
    days = (weekday+np.arange(7))%7
    recent = np.concatenate((before,z[None])) if history else z[None]
    for name,origin in (("phase",recent),("phase_wrong",np.roll(recent,1,axis=2))):
        q = np.empty((5,7,4))
        for mask in (days<5,days>=5):
            group = origin[:,mask].reshape(-1,4)
            q[:,mask,:] = np.percentile(group,[10,25,50,75,90],axis=0)[:,None,:]
        lo,a,c,b,hi = q
        distance = np.abs(z-c)
        update(name,[c,distance,b-a,z-c,steps,lo,hi,
                     distance/(1+b-a),(1+z)/(1+c)])
    level = np.maximum(1/float(p),np.median(z))
    scale = np.maximum(1/float(p),np.median(before))
    update("scale",[z/level,level,scale,np.median(z,axis=0),steps,
                    np.max(z),np.min(z),np.std(z),np.mean(z)])
    update("mixed",[last,delta,middle,np.abs(z-middle),steps,amp,z-last,
                    np.abs(z-mean)/(1+amp),np.abs(z-middle)/(1+middle)])
    check(tuple(outputs)==MODES and all(v.shape==(28,35) for v in outputs.values()),"layout")
    return outputs
