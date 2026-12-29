"""Independent arbitrary-integer evaluator for the full temporal credit profile."""
from fractions import Fraction
import math
from contract import *
from reference import qm,qd,trunc,expneg,phi,sigmoid,integer_reference


def phi_prime(x):
    value=quantize(Fraction(16,math.factorial(17)))
    for j in range(14,-1,-1):
        value=quantize(Fraction(j+1,math.factorial(j+2)))+qm(-x,value)
    return -value


def partials(drive,time,dt,call,put,hit,db,g,da,b0,a0):
    c=quantize(Fraction(33,40))-drive;y=max(c,0)
    z=expneg(y);z2=qm(z,z);z3=qm(z2,z);z4=qm(z2,z2)
    ca=qm(quantize(Fraction(469,2474)),3*(z-z3))
    cu=qm(quantize(Fraction(2944,11133)),4*(z-z4))
    cw=qm(quantize(Fraction(640,3711)),qm(Q-4*y,z4)-z)
    cd=-(ca+cu+cw) if c>=0 else 0
    pd=qm(9*y,expneg(3*y)) if c>=0 else 0
    hd=qm(3*Q//4+y,z2) if c>=0 else qm(3*Q//4,expneg(-2*c))
    sig=sigmoid(time);dtp=qm(quantize(Fraction(19,20)),qm(sig,Q-sig))
    lam=Q//2+hit;eq=qd(Q//2,lam)
    steady=trunc(3*call+9*put+4*qm(eq,hit),16)
    gap=qm(lam-3*Q//4,dt);ph=phi(gap);phip=phi_prime(gap)
    integral=qm(qm(dt,db),ph);out=[]
    for kind in range(2):
        dh,dc,dp,ddt=(hd,cd,pd,0) if kind==0 else (0,0,0,dtp)
        deq=-qm(qd(eq,lam),dh)
        ds=trunc(3*dc+9*dp+4*(qm(deq,hit)+qm(eq,dh)),16)
        ddb=-qm(qm(3*Q//4,db),ddt)
        dda=-qm(da,qm(dt,dh)+qm(lam,ddt))
        dgap=qm(dt,dh)+qm(lam-3*Q//4,ddt)
        di=qm(qm(db,ddt)+qm(dt,ddb),ph)+qm(qm(qm(dt,db),phip),dgap)
        dg=qm(3*Q//16,qm(dh,integral)+qm(hit,di))
        drb=-qm(ddb,steady)+qm(Q-db,ds)-qm(dg,eq)-qm(g,deq)
        dra=-qm(dda,eq)+qm(Q-da,deq)
        out.extend([qm(ddb,b0)+qm(dg,a0)+drb,qm(dda,a0)+dra])
    if max(map(abs,out))>PARTIAL_BOUND:raise ValueError('local partial outside credit domain')
    return out


def integer_credit(parameters,rows,state,targets,initial_eligibility):
    trace,final_state=integer_reference(parameters,rows,state)
    eligibility=list(initial_eligibility);gradient=[0]*TRAINABLE;loss=0
    headstart=layout()['head.PERC'][0]-PARAM_START
    outstart=layout()[f'layer{L-1}.out'][0]-PARAM_START
    max_partial=max_adjoint=max_eligibility=0
    for t,((reset,_),event,target) in enumerate(zip(rows,trace,targets)):
        stations=event[0][(L-1)*len(STATIONS):]
        errors=[x-y for x,y in zip(event[2],target)]
        if max(map(abs,errors))>64*Q:raise ValueError('head error outside credit domain')
        loss+=sum(trunc(qm(e,e),2) for e in errors)
        u=[sum(qm(parameters[headstart+(h//4)*(4*D+4)+(h%4)*D+d],errors[h]) for h in range(HEADS)) for d in range(D)]
        adjoint=[]
        for row in range(D):
            value=sum(qm(parameters[outstart+d*D+row],u[d]) for d in range(D))
            value=6*qm(stations[16][row],qm(quantize(2**-.5),value))
            if abs(value)>ADJOINT_BOUND:raise ValueError('readout adjoint outside credit domain')
            adjoint.append(value);max_adjoint=max(max_adjoint,abs(value))
        if reset:eligibility=[0]*ELIGIBILITY
        local=[]
        for row in range(D):
            if reset:b0=a0=Q//2
            elif t==0:b0,a0=state[2*D*(L-1)+row],state[2*D*(L-1)+D+row]
            else:
                previous=trace[t-1][0][(L-1)*len(STATIONS):]
                b0,a0=previous[13][row],previous[14][row]
            p=partials(*(stations[i][row] for i in (1,2,4,5,6,7,8,9,11)),b0,a0)
            local.append(p);max_partial=max(max_partial,max(map(abs,p)))
        features=stations[0]+[Q]
        for i in range(TRAINABLE):
            family,within=divmod(i,PER_FAMILY);row,col=divmod(within,FEATURES)
            at=family*2*PER_FAMILY+within;other=at+PER_FAMILY
            eb,ea=eligibility[at],eligibility[other]
            newb=qm(stations[8][row],eb)+qm(stations[9][row],ea)+qm(local[row][2*family],features[col])
            newa=qm(stations[11][row],ea)+qm(local[row][2*family+1],features[col])
            if max(abs(newb),abs(newa))>ELIG_BOUND:raise ValueError('eligibility outside credit domain')
            eligibility[at],eligibility[other]=newb,newa
            gradient[i]+=qm(adjoint[row],newb)
            max_eligibility=max(max_eligibility,abs(newb),abs(newa))
    gradient=[trunc(v,len(rows)) for v in gradient];loss=trunc(loss,len(rows))
    return {'trace':trace,'state':final_state,'gradient':gradient,'eligibility':eligibility,'loss':loss,
            'max_partial':max_partial/Q,'max_adjoint':max_adjoint/Q,'max_eligibility':max_eligibility/Q}
