"""Transpose reverse of the actual finite graph; omitted chains reuse its forward."""
from config import NAMES
from contracts import admit_reverse
from ledger_store import retain_vector
def reverse(trace,owner,ledger,store,label,omission=None):
    admit_reverse(trace,owner,omission)
    ledger.add("adjoint_calls")
    store.event("adjoint_entered",label=label,forward=trace.label,
                omission=omission,counts=ledger.snapshot())
    m=trace.request.grid;p=trace.profile;pm,p0,pp=trace.probabilities
    bar=trace.weights[:]
    channels={"encoder":trace.result["x_derivative"],
              "drift":0.0,"sigma":0.0,"reward":0.0,"head":0.0}
    rows=[bar[:]]
    for n in range(trace.steps-1,-1,-1):
        old,new=trace.layers[n],trace.layers[n+1]
        previous=[0.0]*m;db,ds,dr=[],[],[]
        for j in range(m):
            ledger.add("adjoint_cells");jm,jp=(j-1)%m,(j+1)%m
            db.append(bar[j]*trace.factor*trace.h/(2*trace.dx)*(old[jp]-old[jm]))
            ds.append(bar[j]*trace.factor*trace.h*p["sigma"]/(trace.dx**2)*
                      (old[jm]-2*old[j]+old[jp]))
            dr.append(-p["alpha"]*trace.h*bar[j]*new[j])
            previous[j]=trace.factor*(p0*bar[j]+pm*bar[jp]+pp*bar[jm])
            ledger.done("adjoint_cells")
        if omission!="drift":channels["drift"]+=ledger.sum(db)
        if omission!="sigma":channels["sigma"]+=ledger.sum(ds)
        if omission!="reward":channels["reward"]+=ledger.sum(dr)
        bar=previous;rows.append(bar[:])
    if omission=="encoder":channels["encoder"]=0.0
    if omission!="head":
        channels["head"]=ledger.sum(a*b for a,b in zip(bar,trace.terminal_tangent[4]))
    jac=p["jacobian"]
    mg=[channels["encoder"]*jac["x0"][k]+channels["drift"]*jac["drift"][k]+
        channels["sigma"]*jac["sigma"][k]+channels["reward"]*jac["reward"][k]
        for k in range(6)]
    mg[4]+=channels["head"]
    if omission=="policy":mg[5]=0.0
    ug=[-x/(p["alpha"]*trace.result["moment"]) for x in mg]
    result={"omission":omission,"channels_moment":channels,"moment_gradient":mg,
            "utility_gradient":ug,"adjoint_layer_order":"final grid backward to terminal data"}
    ledger.done("adjoint_calls")
    retain_vector(store,label+"/adjoint.f64le",[v for row in rows for v in row])
    retain_vector(store,label+"/moment_gradient.f64le",mg)
    retain_vector(store,label+"/utility_gradient.f64le",ug)
    store.json(label+"/RETURN.json",{"result":result,"work":ledger.snapshot(),
               "forward_label":trace.label,"shape":[trace.steps+1,m]})
    store.event("adjoint_return_retained",label=label,omission=omission,
                counts=ledger.snapshot())
    return result
