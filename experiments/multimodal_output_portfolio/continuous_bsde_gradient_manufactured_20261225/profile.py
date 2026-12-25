"""Primal coefficient and parameter Jacobian implementation."""
from config import BETA,ETA
def coefficients(request,ledger):
    ledger.add("coefficient_evaluations")
    t=[ledger.math("tanh",x) for x in request.theta]
    e=[ledger.math("exp",-2.0*abs(x)) for x in request.theta]
    d=[4.0*z/(1.0+z)**2 for z in e]
    policy=t[5]
    result={"x0":request.context+0.4*t[0],
      "drift":0.15*t[1]+0.12*policy,
      "sigma":0.55+0.08*t[2]+0.06*policy,
      "reward":0.05*t[3]-0.02*policy*policy,
      "a":0.15+0.04*t[4],"b":0.07-0.02*t[4],"c":0.03,
      "alpha":BETA if request.kind=="ndu" else ETA,
      "band":3 if request.kind=="ndu" else 6,
      "jacobian":{
       "x0":(0.4*d[0],0.,0.,0.,0.,0.),
       "drift":(0.,0.15*d[1],0.,0.,0.,0.12*d[5]),
       "sigma":(0.,0.,0.08*d[2],0.,0.,0.06*d[5]),
       "reward":(0.,0.,0.,0.05*d[3],0.,-0.04*policy*d[5]),
       "a":(0.,0.,0.,0.,0.04*d[4],0.),
       "b":(0.,0.,0.,0.,-0.02*d[4],0.)}}
    ledger.done("coefficient_evaluations")
    return result
def terminal(request,profile,x,ledger):
    ledger.add("terminal_points")
    c1=ledger.math("cos",x);s2=ledger.math("sin",2*x);c3=ledger.math("cos",3*x)
    phi=1+profile["a"]*c1+profile["b"]*s2+profile["c"]*c3
    dp=[profile["jacobian"]["a"][k]*c1+profile["jacobian"]["b"][k]*s2 for k in range(6)]
    value,tangent=(phi*phi,[2*phi*z for z in dp]) if request.kind=="external" else (phi,dp)
    ledger.done("terminal_points")
    return value,tangent
def readout(profile,m,dx,ledger):
    weights,derivatives=[],[]
    for j in range(m):
        ledger.add("readout_points")
        angle=profile["x0"]-j*dx
        cs=[ledger.math("cos",k*angle) for k in range(1,profile["band"]+1)]
        ss=[k*ledger.math("sin",k*angle) for k in range(1,profile["band"]+1)]
        weights.append((1.0+2.0*ledger.sum(cs))/m)
        derivatives.append(-2.0*ledger.sum(ss)/m)
        ledger.done("readout_points")
    return weights,derivatives
