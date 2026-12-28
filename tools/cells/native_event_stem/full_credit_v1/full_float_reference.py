"""Independent continuous reverse calculus for all parameters and boundary inputs."""
from pathlib import Path
import sys
import math
import numpy as np
from full_contract import *
from reference import float_reference, matrix
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'eligibility_v1'))
from credit_float_reference import continuous_partials


def continuous_full(parameters,rows,initial,targets,scope='all'):
    if scope not in ('all','heads'):raise ValueError('unknown reverse scope')
    trace,final_state=float_reference(parameters,rows,initial)
    matrices={name:matrix(parameters,name) for name in layout() if not name.endswith('.bias')}
    gradient=np.zeros(PARAMETERS,dtype=np.float64)
    state_bar=np.zeros((L,2,D),dtype=np.float64)
    input_bar=np.zeros((len(rows),INPUT),dtype=np.float64)
    initial_real=np.asarray(initial,dtype=np.float64).reshape(L,2,D)/Q
    residual=2**-.5
    loss=0.

    def affine(name,features,dy):
        offset,rows_,cols=layout()[name];at=offset-PARAM_START
        gradient[at:at+rows_*cols]+=np.outer(dy,features).reshape(-1)
        gradient[at+rows_*cols:at+rows_*cols+rows_]+=dy
        return matrices[name][0].T@dy

    for t in range(len(rows)-1,-1,-1):
        reset,features_raw=rows[t];stations,hidden,heads=trace[t]
        error=heads-np.asarray(targets[t],dtype=np.float64)/Q
        loss+=float(error@error)/2
        hidden_bar=np.zeros(D)
        for index,family in enumerate(FAMILIES):
            hidden_bar+=affine('head.'+family,hidden,error[4*index:4*(index+1)])
        if scope=='heads':continue
        features=np.asarray(features_raw,dtype=np.float64)/Q
        embedded=matrices['input'][0]@features+matrices['input'][1]
        for layer in range(L-1,-1,-1):
            st=stations[layer*len(STATIONS):(layer+1)*len(STATIONS)]
            x=embedded if layer==0 else stations[(layer-1)*len(STATIONS)+19]
            mix_bar=affine(f'layer{layer}.out',st[17],residual*hidden_bar)
            B=state_bar[layer,0]+6*st[16]*mix_bar
            R=state_bar[layer,1].copy()
            gate_bar=mix_bar*st[15]*st[16]*(1-st[16])
            if reset:previous=np.full((2,D),.5)
            elif t==0:previous=initial_real[layer]
            else:
                previous=np.stack([trace[t-1][0][layer*len(STATIONS)+13],
                                   trace[t-1][0][layer*len(STATIONS)+14]])
            local=continuous_partials(st[1],st[2],previous[0],previous[1])
            drive_bar=B*local[0,0]+R*local[0,1]
            time_bar=B*local[1,0]+R*local[1,1]
            normalized_bar=(affine(f'layer{layer}.drive',st[0],drive_bar)+
                            affine(f'layer{layer}.time',st[0],time_bar)+
                            affine(f'layer{layer}.gate',st[0],gate_bar))
            root=math.sqrt(float(np.mean(x*x))+1e-6)
            hidden_bar=hidden_bar+(normalized_bar-st[0]*np.mean(st[0]*normalized_bar))/root
            if reset:state_bar[layer]=0
            else:
                state_bar[layer,0]=st[8]*B
                state_bar[layer,1]=st[9]*B+st[11]*R
        input_bar[t]=affine('input',features,hidden_bar)
    return {'trace':trace,'state':final_state,'gradient':gradient/len(rows),
            'initial_adjoint':state_bar.reshape(-1)/len(rows),'input_adjoint':input_bar/len(rows),
            'loss':loss/len(rows)}


def continuous_objective(parameters,rows,initial,targets):
    trace,_=float_reference(parameters,rows,initial)
    total=0.
    for event,target in zip(trace,targets):
        error=event[2]-np.asarray(target,dtype=np.float64)/Q
        total+=float(error@error)/2
    return total/len(rows)
