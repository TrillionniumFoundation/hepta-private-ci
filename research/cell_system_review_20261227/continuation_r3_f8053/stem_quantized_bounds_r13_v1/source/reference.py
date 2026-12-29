"""Independent big-integer oracle and continuous Float64 model reference."""
import math
from fractions import Fraction
import numpy as np
from profile import *


def trunc(x,y):
    return (abs(x)//abs(y))*(-1 if (x<0)!=(y<0) else 1)


def qm(x,y): return trunc(x*y,Q)
def qd(x,y): return trunc(x*Q,y)
def clip(x): return max(0,min(Q,x))


def expneg(x):
    r=-trunc(x,64)
    z=quantize(Fraction(1,math.factorial(16)))
    for k in range(15,-1,-1):z=quantize(Fraction(1,math.factorial(k)))+qm(r,z)
    z=clip(z)
    for _ in range(6):z=qm(z,z)
    return clip(z)


def phi(x):
    z=quantize(Fraction(1,math.factorial(17)))
    for k in range(15,-1,-1):z=quantize(Fraction(1,math.factorial(k+1)))+qm(-x,z)
    return z


def sigmoid(x):
    pos=qd(Q,Q+expneg(abs(x)))
    return Q-pos if x<0 else pos


def scalar(drive,time,gate_pre,b,ready):
    c=quantize(Fraction(33,40))-drive;y=max(c,0);z=expneg(y);zz=qm(z,z);gap=Q-z
    ca=qm(quantize(Fraction(469,2474)),2*Q+z)
    cu=qm(quantize(Fraction(2944,11133)),3*Q+2*z+zz)
    call=clip(qm(qm(gap,gap),ca+cu)+qm(quantize(Fraction(640,3711)),qm(y,qm(zz,zz))-gap))
    put=clip(qm(Q+3*y,expneg(3*y)))
    hit=clip(qm(5*Q//8+qm(Q//2,y),zz) if c>=0 else Q-qm(3*Q//8,expneg(-2*c)))
    dt=quantize(Fraction(1,20))+qm(quantize(Fraction(19,20)),sigmoid(time))
    lam=Q//2+hit;eq=qd(Q//2,lam)
    steady=trunc(3*call+9*put+4*qm(eq,hit),16)
    db=expneg(qm(3*Q//4,dt));da=expneg(qm(lam,dt))
    integral=qm(qm(dt,db),phi(qm(lam-3*Q//4,dt)))
    g=qm(qm(3*Q//16,hit),integral)
    rb=qm(Q-db,steady)-qm(g,eq);ra=qm(Q-da,eq)
    b=clip(qm(db,b)+qm(g,ready)+rb);ready=clip(qm(da,ready)+ra)
    boundary=6*(b-3*Q//8);gate=sigmoid(gate_pre);mix=qm(boundary,gate)
    return (dt,call,put,hit,db,g,rb,da,ra,b,ready,boundary,gate,mix)


def source_parameters():
    from tools.hcsn.direct_stem_20261227.program import DirectProgram
    program=DirectProgram('smoke')
    source={spec.name:program.fill(spec,0,spec.numel) for spec in program.specs}
    floats=[]
    for name,(offset,rows,cols) in layout().items():
        bias=name.endswith('.bias');base=name[:-5] if bias else name
        source_name='input_projection' if base=='input' else ('heads.'+base[5:] if base.startswith('head.') else 'blocks.'+base[5:])
        source_name+='.'+('bias' if bias else 'weight')
        values=source[source_name].reshape(-1).tolist()
        if len(values)!=rows*cols:raise ValueError('source shape mismatch')
        if len(floats)!=offset-PARAM_START:raise ValueError('source order mismatch')
        floats.extend(values)
    if len(floats)!=PARAMETERS:raise ValueError('source count mismatch')
    return floats,[quantize(x) for x in floats]


def matrix(parameters,name):
    at,rows,cols=layout()[name]
    start=at-PARAM_START
    w=np.asarray(parameters[start:start+rows*cols],dtype=np.float64).reshape(rows,cols)
    b=np.asarray(parameters[start+rows*cols:start+rows*cols+rows],dtype=np.float64)
    return w,b


def qmatrix(parameters,name,x):
    at,rows,cols=layout()[name];at-=PARAM_START;out=[]
    for i in range(rows):
        out.append(parameters[at+rows*cols+i]+sum(qm(parameters[at+i*cols+j],x[j]) for j in range(cols)))
    return out


def integer_reference(parameters,rows,initial):
    state=list(initial);trace=[]
    for reset,features in rows:
        if reset:state=[Q//2]*STATE_WORDS
        x=qmatrix(parameters,'input',features);event=[]
        for layer in range(L):
            numerator=sum(v*v for v in x)+D*EPS80
            denom=math.isqrt(numerator//D)
            norm=[qd(v,denom) for v in x]
            drive,time,gate=[qmatrix(parameters,f'layer{layer}.{name}',norm) for name in ('drive','time','gate')]
            stations=[norm,drive,time,gate]+[[] for _ in range(14)]
            for i in range(D):
                vals=scalar(drive[i],time[i],gate[i],state[2*D*layer+i],state[2*D*layer+D+i])
                for j,value in enumerate(vals,4):stations[j].append(value)
            state[2*D*layer:2*D*(layer+1)]=stations[13]+stations[14]
            out=qmatrix(parameters,f'layer{layer}.out',stations[17])
            x=[v+qm(quantize(2**-.5),o) for v,o in zip(x,out)]
            stations += [out,x];event.extend(stations)
        heads=sum((qmatrix(parameters,'head.'+family,x) for family in FAMILIES),[])
        trace.append((event,x,heads))
    return trace,state


def float_reference(parameters,rows,initial):
    mats={name:matrix(parameters,name) for name in layout() if not name.endswith('.bias')}
    mm=lambda name,x:mats[name][0]@x+mats[name][1]
    sig=lambda x:1/(1+np.exp(-x))
    state=np.asarray(initial,dtype=np.float64).reshape(L,2,D)/Q;trace=[]
    for reset,features in rows:
        if reset:state=np.full((L,2,D),.5)
        x=mm('input',np.asarray(features,dtype=np.float64)/Q);event=[]
        for layer in range(L):
            rms=math.sqrt(np.mean(x*x)+1e-6)
            if rms<=0:raise ValueError('nonpositive reference RMS')
            norm=x/rms
            drive,time,gate_pre=[mm(f'layer{layer}.{k}',norm) for k in ('drive','time','gate')]
            c=.825-drive;y=np.maximum(c,0);z=np.exp(-y);gap=-np.expm1(-y)
            call=np.clip(gap**2*((469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z))+(640/3711)*(y*z**4-gap),0,1)
            put=np.clip((1+3*y)*np.exp(-3*y),0,1)
            hit=np.clip(np.where(c>=0,(.625+.5*y)*np.exp(-2*y),1-.375*np.exp(2*np.minimum(c,0))),0,1)
            dt=.05+.95*sig(time);lam=.5+hit;eq=.5/lam
            steady=(3*call+9*put+4*eq*hit)/16
            db=np.exp(-.75*dt);da=np.exp(-lam*dt);gap=(lam-.75)*dt
            ph=np.asarray([1 if g==0 else -math.expm1(-float(g))/g for g in gap])
            g=.1875*hit*dt*db*ph
            rb=-np.expm1(-.75*dt)*steady-g*eq;ra=-np.expm1(-lam*dt)*eq
            b=db*state[layer,0]+g*state[layer,1]+rb
            ready=da*state[layer,1]+ra;state[layer]=np.stack([b,ready])
            boundary=6*(b-.375);gate=sig(gate_pre);mix=boundary*gate
            out=mm(f'layer{layer}.out',mix);x=x+2**-.5*out
            event.extend([norm,drive,time,gate_pre,dt,call,put,hit,db,g,rb,da,ra,b,ready,boundary,gate,mix,out,x])
        heads=np.concatenate([mm('head.'+family,x) for family in FAMILIES]);trace.append((event,x,heads))
    return trace,state.reshape(-1)
