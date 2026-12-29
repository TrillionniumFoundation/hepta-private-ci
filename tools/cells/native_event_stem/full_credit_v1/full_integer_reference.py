"""Arbitrary-integer reference for the declared complete Q40 reverse operation order."""
from pathlib import Path
import sys,math
from full_contract import *
from reference import integer_reference,qmatrix,qm,qd,trunc
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'eligibility_v1'))
from credit_reference import partials


def integer_full(parameters,rows,initial,targets,scope='all'):
    if scope not in ('all','heads'):raise ValueError('unknown reverse scope')
    trace,state=integer_reference(parameters,rows,initial)
    gradient=[0]*PARAMETERS;state_bar=[[0]*(2*D) for _ in range(L)]
    feature_bar=[[0]*INPUT for _ in rows];loss=0
    maxima={'adjoint':0,'gradient_accumulator':0,'primal':0,'partial':0,'head_error':0,'rms_numerator':0}

    def bounded(value,limit,kind):
        maxima[kind]=max(maxima[kind],abs(value))
        if abs(value)>limit:raise ValueError(f'reverse domain {kind}: {value} / {Q}')
        return value

    def affine(name,x,dy,dx=None):
        start,rs,cols=layout()[name];start-=PARAM_START
        if dx is None:dx=[0]*cols
        for row in range(rs):
            y=bounded(dy[row],ADJOINT_LIMIT,'adjoint')
            for col in range(cols):
                value=bounded(x[col],PRIMAL_VECTOR_LIMIT,'primal')
                at=start+row*cols+col
                gradient[at]=bounded(gradient[at]+qm(y,value),GRADIENT_LIMIT,'gradient_accumulator')
            at=start+rs*cols+row
            gradient[at]=bounded(gradient[at]+y,GRADIENT_LIMIT,'gradient_accumulator')
        for col in range(cols):
            total=sum(qm(parameters[start+row*cols+col],dy[row]) for row in range(rs))
            dx[col]=bounded(dx[col]+total,ADJOINT_LIMIT,'adjoint')
        return dx

    def rms(x,n,u,dest):
        numerator=D*EPS80;dot=0
        for xi,ni,ui in zip(x,n,u):
            bounded(xi,PRIMAL_VECTOR_LIMIT,'primal');bounded(ni,PRIMAL_VECTOR_LIMIT,'primal')
            bounded(ui,ADJOINT_LIMIT,'adjoint');numerator+=xi*xi;dot+=qm(ni,ui)
        root=math.isqrt(numerator//D);mean=trunc(dot,D)
        if root<=0:raise ValueError('nonpositive RMS')
        for i in range(D):
            value=u[i]-qm(n[i],mean)
            maxima['rms_numerator']=max(maxima['rms_numerator'],abs(value))
            if abs(value)>qm(ADJOINT_LIMIT,root):raise ValueError('predivision RMS bound')
            dest[i]=bounded(dest[i]+qd(value,root),ADJOINT_LIMIT,'adjoint')
        return dest

    for t in range(len(rows)-1,-1,-1):
        reset,features=rows[t];stations,hidden,heads=trace[t]
        errors=[bounded(x-y,HEAD_ERROR_LIMIT,'head_error') for x,y in zip(heads,targets[t])]
        loss+=sum(trunc(qm(e,e),2) for e in errors)
        dy=[0]*D
        for index,family in enumerate(FAMILIES):
            dy=affine('head.'+family,hidden,errors[4*index:4*(index+1)],dy)
        if scope=='heads':continue
        for layer in range(L-1,-1,-1):
            st=stations[layer*len(STATIONS):(layer+1)*len(STATIONS)]
            x=qmatrix(parameters,'input',features) if layer==0 else stations[(layer-1)*len(STATIONS)+19]
            out_bar=[qm(quantize(2**-.5),v) for v in dy]
            mix_bar=affine(f'layer{layer}.out',st[17],out_bar)
            drive_bar=[];time_bar=[];gate_bar=[]
            for i in range(D):
                if reset:b0=r0=Q//2
                elif t==0:b0,r0=initial[2*D*layer+i],initial[2*D*layer+D+i]
                else:
                    prev=trace[t-1][0][layer*len(STATIONS):(layer+1)*len(STATIONS)]
                    b0,r0=prev[13][i],prev[14][i]
                local=partials(*(st[k][i] for k in (1,2,4,5,6,7,8,9,11)),b0,r0)
                maxima['partial']=max(maxima['partial'],max(map(abs,local)))
                B=bounded(state_bar[layer][i]+6*qm(st[16][i],mix_bar[i]),ADJOINT_LIMIT,'adjoint')
                R=bounded(state_bar[layer][D+i],ADJOINT_LIMIT,'adjoint')
                d=qm(B,local[0])+qm(R,local[1]);u=qm(B,local[2])+qm(R,local[3])
                z=qm(qm(qm(mix_bar[i],st[15][i]),st[16][i]),Q-st[16][i])
                b=qm(st[8][i],B);r=qm(st[9][i],B)+qm(st[11][i],R)
                if reset:b=r=0
                drive_bar.append(bounded(d,ADJOINT_LIMIT,'adjoint'))
                time_bar.append(bounded(u,ADJOINT_LIMIT,'adjoint'))
                gate_bar.append(bounded(z,ADJOINT_LIMIT,'adjoint'))
                state_bar[layer][i]=bounded(b,ADJOINT_LIMIT,'adjoint')
                state_bar[layer][D+i]=bounded(r,ADJOINT_LIMIT,'adjoint')
            normalized_bar=[0]*D
            for kind,up in zip(('drive','time','gate'),(drive_bar,time_bar,gate_bar)):
                normalized_bar=affine(f'layer{layer}.{kind}',st[0],up,normalized_bar)
            dy=rms(x,st[0],normalized_bar,dy)
        feature_bar[t]=affine('input',features,dy)
    n=len(rows)
    return {'trace':trace,'state':state,'gradient':[trunc(v,n) for v in gradient],
            'initial_adjoint':[trunc(v,n) for block in state_bar for v in block],
            'input_adjoint':[[trunc(v,n) for v in row] for row in feature_bar],
            'loss':trunc(loss,n),'maxima_q40':maxima}
