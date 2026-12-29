"""Independent checks of installed affine rows, active pulse responses and write columns."""
import math
import numpy as np
from tools.hcsn.standalone_20261228.hcsn import renewal
from tools.hcsn.intent77_20261228.field import rules,dig,require

D,L=1024,24


def peak(x):
    return float(np.max(np.abs(x)))


def verify_block(j,c,old,current,x,z,pre,mixed,target_h,inputs):
    """Derive the actual F64 action from old rows plus specified field constraints."""
    n=len(x)
    idx=np.arange(77) if j==17 else np.arange(0 if j==5 else 1,74,2)
    plus=np.array([16*(p//8)+p%8 for p in range(len(idx))])
    pair=np.stack([plus,plus+160],axis=1).ravel()
    affected=c[:,773:999]
    output=c[:,idx+(922 if j==17 else 848)]
    t=z[:,0,:].astype(np.float64)
    projected=t@affected
    complement=t-projected@affected.T
    if j==17:
        key=projected[:,75:149]
        d,clock=[key@a[:,:,:74].reshape(154,-1).T for a in rules()]
        clock-=key[:,:1]*old['time'][1][pair]
    else:
        key=projected[:,:75]/math.sqrt(D/75)
        d=(key[:,idx,None]*np.array([.4,-.4])).reshape(n,-1)
        clock=key[:,:1]*(math.log(.86/.09)-old['time'][1][pair].astype(float))
    expected={}
    errors={}
    spill={}
    for k,program in zip(('drive','time','gate'),(d,clock,np.zeros_like(d))):
        w,b=old[k]
        restored=(complement@w[pair].astype(float).T).reshape(n,-1,2)
        expected[k]=np.repeat(restored.mean(axis=2),2,axis=1)+program+b[pair]
        measured=pre[k][:,0,pair]
        errors[k]=peak(measured-expected[k])
        if j==17:
            spill[k]=peak(current[k][0][pair].astype(float)@c[:,773:848])
    b=renewal(expected['drive'][:,None,:],expected['time'][:,None,:])[0][:,0]
    m=b/(1.+np.exp(-expected['gate']))
    errors['mixed']=peak(m-mixed[:,0,pair])
    # Do not read field.GAIN. Recompute the normalization on a fresh two-row test.
    if j==17:
        multiplier=2.
    else:
        test=np.array([[[.4,-.4]]],dtype=float)
        response=renewal(test,np.full_like(test,math.log(.86/.09)))[0][0,0]
        multiplier=2./(response[0]-response[1])
    contribution=multiplier*(m[:,::2]-m[:,1::2])
    w,b=old['out']
    raw=x[:,0].astype(float)+(mixed[:,0].astype(float)@w.astype(float).T+b)/math.sqrt(L)
    actual=target_h[:,0].astype(float)-raw
    errors['hidden_write']=peak(actual-contribution@output.T)
    errors['projected_write']=peak(actual@output-contribution)
    observed=current['out'][0][:,pair].astype(float)-w[:,pair]
    desired=multiplier*math.sqrt(L)*np.repeat(output,2,axis=1)*np.tile([1.,-1.],len(idx))
    errors['out_columns']=peak(observed-desired)
    require(max(errors.values())<1e-4,'installed block differs from requested transfer')
    result=dict(block=j,selected_pairs=len(idx),max_error=errors,source_leak=spill,
                code_gain=multiplier,input=dig(x),output=dig(target_h),
                physical_contrast=dig(mixed[:,0,pair[::2]]-mixed[:,0,pair[1::2]]))
    if j!=17:
        result['max_bit_error']=peak(target_h[:,0]@output-inputs[:,idx])
    else:
        result['input_bit_error']=peak(x[:,0]@c[:,848:922]-inputs[:,:74])
    return result
