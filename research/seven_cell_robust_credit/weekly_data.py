"""Weekly contexts contain the last complete week's cache, never current outcomes."""
from datetime import timedelta
import numpy as np

from meter_rules import fit
from meter_source import check


def windows(rows,start):
    result = []
    for i in range(0,len(rows),28):
        group = rows[i:i+28]
        check(len(group)==28,"complete week")
        for j,(slot,x,y) in enumerate(group):
            t = start+timedelta(days=(i+j)//4)
            check(slot==4*int(t.weekday()>4)+j%4,"clock")
        result.append(([x for _,x,_ in group],[y for _,_,y in group]))
    return result


def features(x,lag,p,weekday):
    """Weekly exposures are known at the first decision of the week."""
    z = np.asarray(x,dtype=np.float64)/p
    order = np.argsort(np.argsort(z,kind="stable"),kind="stable")
    hour = np.arange(28)%4
    day = (weekday+np.arange(28)//4)%7
    calendar = np.ones(28)
    slots = z.reshape(7,4)
    daily = np.repeat(slots.mean(axis=1),4)
    centre = np.tile(np.median(slots,axis=0),7)
    spread = np.tile(slots.std(axis=0),7)
    previous = np.asarray(lag,dtype=np.float64)/p if lag is not None else z
    diff = np.abs(previous-z)
    static = [z,hour,day,day>=5,z==0]
    context = [order,daily,centre,spread,np.abs(z-centre),np.abs(z-daily),
               np.roll(z,1),np.roll(z,-1),z.mean()*calendar,z.std()*calendar,
               (z==0).sum()*calendar]
    memory = [previous,diff,diff.mean()*calendar,np.abs(previous-centre),
              calendar*int(lag is not None)]
    return np.column_stack(static+context+memory).astype(np.float32)


def examples(groups,models,first):
    xx = []
    yy = []
    for col,v in groups.items():
        p = models[col]["p"]
        previous = None
        for x,y in windows(v,first):
            xx.append(features(x,previous,p,first.weekday()))
            errors = np.abs(np.asarray(y)-np.asarray(x))
            label = errors/(28*p+sum(errors))
            centred = (label-label.mean()+1)/2
            yy.append(np.column_stack([label,centred,errors>p,errors/p]))
            previous = x
    return np.vstack(xx),np.vstack(yy)


def build(groups,first):
    a,b = groups
    models = {col:fit(rows) for col,rows in a.items()}
    train = [examples(a,models,first+timedelta(days=7)),examples(b,models,first+timedelta(days=42))]
    x,y = [np.vstack(parts) for parts in zip(*train,strict=True)]
    check(x.shape==(7252,21) and y.shape==(7252,4),"rows")
    return x,y,models
