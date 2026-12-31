"""Projection from a disk F32 block. The decoder receives no target bit array."""
import numpy as np
from run import K, pairs, logistic, step


def from_weight(q,coeff,out):
    K.check(out.shape==(2560,2560) and out.dtype==np.dtype('<f4') and np.isfinite(out).all(),'F32')
    amp,beta,gamma,_,tb,gb = coeff
    op = K.Portable()
    lift = q[:,:32].astype('<f4')
    read = q[:,32:].T.astype('<f4')*4096
    x = pairs(34*2560+np.arange(2560),2560)
    src = x[:2560:128]
    u = src@lift.T
    v = x[2560:2688]@lift.T
    bias = v@read.T
    drive = op(src.astype('f8')*amp,q[:,:32].T).astype('<f4')
    times = op(src.astype('f8')*(.25*amp),q[:,:32].T).astype('<f4')
    gate = op(K.gate(34,2560,beta,gamma),q[:,:32].T).astype('<f4')
    u = u/np.sqrt((u*u).mean(1,keepdims=True)+1e-6)
    v = v/np.sqrt((v*v).mean(1,keepdims=True)+1e-6)
    a = b = np.full((20,20),.5,dtype='<f4')
    def clock(x):
        return .05+.95*logistic(x@times.T+np.float32(tb))
    b,a = step(u@drive.T,clock(u),b,a)
    b,a = step((v@drive.T)[None],clock(v)[None],b[:,None],a[:,None])
    mask = logistic(v@gate.T+np.float32(gb))
    projection = (read.astype('f8')@out.astype('f8')).reshape(28,20,128)/np.sqrt(38)
    z = np.einsum('iqs,qj,csj->iqc',(6*(b-.375)).astype('f8'),mask.astype('f8'),
                  projection,optimize=True)
    return np.asarray(z+bias[None],dtype='<f4').reshape(2560,28)
