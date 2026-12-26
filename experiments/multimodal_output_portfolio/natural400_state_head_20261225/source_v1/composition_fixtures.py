"""Four predeclared full400 states and a complete linear sentinel head."""
import numpy as np
import natural400_heads as heads
import natural400_readout as readout

N=2
A=2.0**-46
ELL=17592*2.0**-44

def state_arrays(kind):
    b=np.full((N,8),-.25,dtype="<f8")
    active=np.zeros((N,8,40),dtype="<f8")
    age=np.zeros((N,8,8),dtype="<f8")
    escape=np.zeros((N,8),dtype="<f8")
    if kind=="interior":
        active[:,:,8]=1.
    elif kind=="upper":
        active.fill(-A);age.fill(-A);escape.fill(1+ELL+48*A)
    elif kind=="lower":
        active.fill(-A);age.fill(-A);escape.fill(-A)
        active[:,:,0]=1-ELL+48*A
    elif kind=="boundary":
        b[0,:]=readout.LOW-2e-14;b[1,:]=readout.HIGH+2e-14
        escape.fill(1.)
    else:raise ValueError("Only the four frozen boundary states")
    return {"boundary":b,"active":active,"age":age,"escape":escape}

def build():
    weights=tuple(np.zeros((d,16),dtype="<f8") for d in heads.DIMENSIONS)
    biases=tuple(np.zeros((d,),dtype="<f8") for d in heads.DIMENSIONS)
    for j in range(16):weights[0][j,j]=1.
    bars=tuple(np.zeros((N,64,257) if m==0 else (N,d),dtype="<f8")
               for m,d in enumerate(heads.DIMENSIONS))
    bars[0].reshape(N,-1)[:,8]=1.
    return {"weights":weights,"biases":biases,"output_bars":bars,
            "states":{kind:state_arrays(kind) for kind in
                      ("interior","upper","lower","boundary")},
            "negative_mass_word":A,"total_mass_offset_word":ELL,
            "fixture_is_synthetic":True}
