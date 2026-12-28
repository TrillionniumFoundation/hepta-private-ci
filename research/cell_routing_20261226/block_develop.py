"""Tune only on synthetic 0..23. Compare each native update with the scalar model."""
from collections import defaultdict
from hashlib import sha256
from math import fsum
from pathlib import Path
from struct import pack
import sys

from block_calibration import project,half
from block_trial import EPOCHS,table_task
from context_checks import Full
from context_edit import Edit,Editor,reference as edit_reference
from context_reference import Context,gradient,scores
from massive_panel import body,digest,require

PINS={
    4:"c59cce016efe80d2dfab8686c85b0d2f9a234fc75d26bcd9559362c1add3e404",
    8:"d6f6e1843ec6ed7709f7a94949e53a7fcb23a7837c1e6e577382375c70ae7caf",
    16:"34bb67dde7193d4a47a9f50221e301899129b0ee6544c07491750859fa7da005",
    32:Full.image,
}


def machine(den,path):
    if den==0:
        return Editor(path)
    class Native(Full):
        image=PINS[den]
    return Native(path)


def scalar(frame,den):
    if den==0:
        return edit_reference(frame)
    v,d=frame.v,frame.d
    w=frame.weights
    require(frame.steps==0 and den in PINS,"training")
    for a,b,y in frame.lessons:
        g=gradient(w,v,d,a,b,y)
        w=tuple(u-h/den for u,h in zip(w,g,strict=True))
        if max(map(abs,w))>4:
            return 3,None
    return 0,pack(f"<{len(w)}d",*w)


def fit(values):
    # The optimum for u+alpha*(p-u) depends on two scalar sums.
    rows=[(project(x),y) for x,y in values]
    m=len(rows[0][0])
    u=1./m
    a=fsum((z-u)**2 for p,y in rows for z in p)
    b=fsum(p[y]-u for p,y in rows)
    alpha=min(1.,max(0.,b/a)) if a>0 else 0.
    z=fsum(half([u+alpha*(q-u) for q in p],y) for p,y in rows)
    require(abs(z-(len(rows)*(1-u)+a*alpha**2-2*b*alpha)/2)<1.e-10,"quadratic")
    return dict(n=len(rows),alpha=alpha,shrunk=z/len(rows),
                projected=fsum(half(p,y) for p,y in rows)/len(rows),
                raw=fsum(half(x,y) for x,y in values)/len(rows),
                hits=sum(max(range(m),key=p.__getitem__)==y for p,y in rows))


def grid(label,kernels):
    menu=[]
    for den in (0,*PINS):
        method="bp" if den else "edit"
        epochs=EPOCHS[method]
        make=Context if den else Edit
        values=defaultdict(list)
        states=defaultdict(list)
        failed=[]
        updates=0
        for i in range(24):
            task=table_task(i,label)
            w=task.w
            for epoch in range(1,max(epochs)+1):
                f=make(task.v,task.d,w,task.lessons)
                status,data=kernels[den](f)
                require((status,data)==scalar(f,den),"native update")
                updates+=1
                if status:
                    require(status==3,"status")
                    failed.append([i,epoch])
                    break
                w,_=f.parse(data)
                if epoch in epochs:
                    states[epoch].append(sha256(data).hexdigest())
                    for a,b,y in task.tests[label][0]:
                        values[epoch].append((scores(w,task.v,task.d,a,b),y))
        menu.append(dict(method=method,den=den,failed=failed,updates=updates,
                         points=[dict(epochs=e,complete=len(states[e])==24,
                                      states=digest(states[e]),
                                      fit=fit(values[e]) if values[e] else None) for e in epochs]))
    return menu


def choose(menu,name,metric):
    options=[]
    for row in menu:
        if row["method"]==name:
            for point in row["points"]:
                if point["complete"]:
                    z=point["fit"]
                    options.append((z[metric],point["epochs"],row["den"],z["alpha"]))
    loss,n,den,alpha=min(options)
    return dict(den=den,epochs=n,loss=loss,alpha=alpha if metric=="shrunk" else 1.)


if __name__=="__main__":
    kernels={d:machine(d,p) for d,p in zip((0,*PINS),sys.argv[1:],strict=True)}
    out={label:grid(label,kernels) for label in ("cp","random")}
    out["selection"]={metric:{name:choose(out["cp"],name,metric)
                               for name in EPOCHS} for metric in ("projected","shrunk")}
    sys.stdout.buffer.write(body(out)+b"\n")
