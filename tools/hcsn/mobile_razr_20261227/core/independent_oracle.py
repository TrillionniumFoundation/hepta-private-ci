"""Independent classical RK4 ODE oracle; imports no provider implementation."""
from fractions import Fraction as F
import math
import numpy as np

def channel_constants():
    d1=F(5,9);d2=(1+4*d1)/9;s=F(2,3)
    r=(3*d2-s*d1)/(3-s);j=2*(d2-r);k=1+2*(1-d2)
    w=3*j/5;u=(j+6*w)/5;b=(k/2+u-w)/3;a=k/4-b-u
    return float(a/b),float(u/b),float(w/b)

def scalar_channels(drive):
    A,U,W=channel_constants();x=.825-float(drive);y=max(0.,x)
    z=math.exp(-y);gap=-math.expm1(-y)
    call=gap**2*(A*(2+z)+U*(3+2*z+z*z))+W*(y*math.exp(-4*y)-gap)
    put=(1+3*y)*math.exp(-3*y)
    hit=(.625+.5*y)*math.exp(-2*y) if x>=0 else 1-.375*math.exp(2*x)
    return min(1.,max(0.,call)),min(1.,max(0.,put)),min(1.,max(0.,hit))

def sigmoid(x):
    return 1/(1+math.exp(-x)) if x>=0 else math.exp(x)/(1+math.exp(x))

def linear(weight,bias,x):
    out=[]
    for i,row in enumerate(weight):
        value=float(bias[i])
        for j,coefficient in enumerate(row):value+=float(coefficient)*float(x[j])
        out.append(value)
    return np.asarray(out,np.float64)

def integrate(drive,time,state,substeps=512):
    call,put,hit=np.array([scalar_channels(v) for v in drive],np.float64).T
    dt=np.array([.05+.95*sigmoid(float(v)) for v in time]);h=dt/substeps
    b,a=np.asarray(state[:32],np.float64).copy(),np.asarray(state[32:],np.float64).copy()
    def rhs(b,a):return .75*((3*call+9*put+4*a*hit)/16-b),.5-(.5+hit)*a
    for _ in range(substeps):
        b1,a1=rhs(b,a);b2,a2=rhs(b+h*b1/2,a+h*a1/2)
        b3,a3=rhs(b+h*b2/2,a+h*a2/2);b4,a4=rhs(b+h*b3,a+h*a3)
        b+=h*(b1+2*b2+2*b3+b4)/6;a+=h*(a1+2*a2+2*a3+a4)/6
    return np.concatenate((b,a))

def step(tensors,x,state,substeps=512):
    drive=linear(tensors['drive_weight'],tensors['drive_bias'],x)
    time=linear(tensors['time_weight'],tensors['time_bias'],x)
    gate=linear(tensors['gate_weight'],tensors['gate_bias'],x)
    stored=integrate(drive,time,state,substeps).astype(np.float32)
    latent=np.array([6*(float(stored[j])-.375)*sigmoid(float(gate[j])) for j in range(32)],np.float32)
    heads=linear(tensors['head_weight'],tensors['head_bias'],latent).astype(np.float32)
    return stored,heads,latent
