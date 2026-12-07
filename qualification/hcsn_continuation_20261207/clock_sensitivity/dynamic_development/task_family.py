"""Encoder-independent continuous targets driven by repeated observed events."""
import numpy as np

DT=.025
TRAIN_TIMES=(.8,1.4,2.)
CHECK_TIMES=(1.,1.7,2.4)
FAMILIES=('linear_filter','nonlinear_coupled_flow')


def events(seed,count):
    rng=np.random.default_rng(seed)
    x=np.zeros((count,96,5),dtype=float)
    initial=rng.uniform(-1,1,(count,2))
    x[:,:4,0],x[:,:4,1]=initial[:,0,None],1.
    x[:,:4,2],x[:,:4,3]=initial[:,1,None],1.
    channel=rng.integers(0,2,(count,6))
    starts=np.asarray((14,28,42,56,70,84))[None]+rng.integers(-2,3,(count,6))
    values=rng.uniform(-1,1,(count,6))
    for row in range(count):
        for j in range(6):
            k,start=int(channel[row,j])*2,int(starts[row,j])
            x[row,start:start+3,k]=values[row,j]
            x[row,start:start+3,k+1]=1.
    # Queries are read operations; none is fed back into either dynamic encoder.
    assert np.all(x[:,:,4]==0.)
    return x


def rhs(state,u,v):
    a,b=state[:,0],state[:,1]
    return np.column_stack((-.7*a+1.5*np.tanh(1.2*u+.4*v+.5*b),
                            -1.3*b+1.2*np.tanh(1.1*v-.3*u-.4*a)))


def targets(x,times,substeps=10):
    if substeps not in (10,20):
        raise ValueError('fixed reference and verification resolutions only')
    indices={round(t/DT):i for i,t in enumerate(times)}
    linear,nonlinear=np.zeros((len(x),2)),np.zeros((len(x),2))
    result={family:np.empty((len(times),len(x),2)) for family in FAMILIES}
    rates=np.asarray((.7,1.3))
    decay=np.exp(-DT*rates)
    for step in range(max(indices)):
        # Event validity is an observed marker, shared by every predictor.
        u=x[:,step,0]*x[:,step,1]
        v=x[:,step,2]*x[:,step,3]
        linear=linear*decay+np.column_stack((u,v))*(-np.expm1(-DT*rates))/rates
        h=DT/substeps
        for _ in range(substeps):
            k1=rhs(nonlinear,u,v)
            k2=rhs(nonlinear+.5*h*k1,u,v)
            k3=rhs(nonlinear+.5*h*k2,u,v)
            k4=rhs(nonlinear+h*k3,u,v)
            nonlinear+=h*(k1+2*k2+2*k3+k4)/6
        if step+1 in indices:
            index=indices[step+1]
            result[FAMILIES[0]][index]=linear
            result[FAMILIES[1]][index]=nonlinear
    return result


def snapshot(x,dt):
    """Independent last-event oracle and observed ages; payloads are constant per event."""
    values,ages=[],[]
    for payload,marker in ((0,1),(2,3)):
        seen=x[:,:,marker]>.5
        if not seen.any(axis=1).all():raise ValueError('the declared initial writes are required')
        last=x.shape[1]-1-np.argmax(seen[:,::-1],axis=1)
        values.append(x[np.arange(len(x)),last,payload])
        ages.append((x.shape[1]-1-last)*dt)
    return np.column_stack((*values,*ages))


def hold_age_features(shared):
    a,b,ta,tb=shared.T
    factors=(a,b,a*b,a*a-b*b)
    ages=(ta,tb,(ta+tb)/2,(ta+tb)/2)
    columns=[]
    for value,age in zip(factors,ages):
        columns.extend(value*p for p in (age,age**2,age**3,np.exp(-age/.1),np.exp(-age/.5),np.exp(-age/2)))
    return np.column_stack(columns)
