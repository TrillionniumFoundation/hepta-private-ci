"""Memory bounded re-emission of existing F32 checkpoints on CPU."""
import math
from hashlib import sha256
import numpy as np

SIZES = {'0.1B':(1024,24),'0.5B':(2048,30),'1B':(2560,38)}
HEADS = ('PERC','MEM','PRED','CTRL','VERIFY','ACT','LEARN')
CONTRAST = .7285917876150405


def dig(a):
    return sha256(np.ascontiguousarray(a)).hexdigest()


def basis(d):
    pos = np.arange(d)[None]
    c = np.empty((d,d),np.float64)
    for i in range(0,d,64):
        rows = np.arange(i,i+64)[:,None]
        m = np.cos((math.pi/d)*(rows+.5)*pos)*math.sqrt(2./d)
        m[((2*rows+1)*pos)%(2*d)==d] = 0.
        m[:,0] = 1./math.sqrt(d)
        c[i:i+64] = m
    return c


def emit(size,c):
    d,n = SIZES[size]
    scale = math.sqrt(d)/8
    z = np.arange(d)
    sign = 1-2*(z%2)
    band = (z%16)//2
    lane = band%4
    dt = np.where(band<4,.91,.135)
    clock = (np.log((dt-.05)/(1.-dt))-4).astype('<f4')
    factor = scale/(math.sqrt(n)*(d//16)*CONTRAST)
    yield 'input_projection',(c[:,:32]*scale).astype('<f4'),np.zeros(d,'<f4')
    for layer in range(n):
        for site in ('drive','time','gate','out'):
            w = np.empty((d,d),'<f4')
            for i in range(0,d,64):
                r = z[i:i+64,None]
                k = z[None,:]
                if site=='drive':
                    base = (.25*c[(r+17*layer+1)%d,(k+31*layer+3)%d]).astype('<f4')
                    value = np.float32(.08)*base+.4*sign[r]*c[k,lane[r]]*4/math.sqrt(d)
                elif site=='time':
                    base = (.125*c[(r+29*layer+5)%d,(d-1-k+11*layer)%d]).astype('<f4')
                    value = np.float32(.16)*base+4*c[k,4+lane[r]]*4/math.sqrt(d)
                elif site=='gate':
                    base = (.125*c[(r+37*layer+7)%d,(k+23*layer+9)%d]).astype('<f4')
                    value = np.float32(.2)*base
                else:
                    base = (.001*c[k,r]).astype('<f4')
                    value = base+factor*c[r,32+band[k]]*sign[k]
                w[i:i+64] = value
            yield 'blocks.'+str(layer)+'.'+site,w,clock.copy() if site=='time' else np.zeros(d,'<f4')
    obs,cost,ok,quick,long = (c[:,k:k+4].T/scale for k in (0,8,12,32,36))
    pred = .5*(.5*quick+.5*long)
    value = pred-cost
    rows = [(obs,0.),(long,0.),(pred,.5),(value,.5),(ok,-.5),
            (value+4*ok,-3.5),(quick-long,0.)]
    for name,(w,b) in zip(HEADS,rows):
        yield 'heads.'+name,np.ascontiguousarray(w,dtype='<f4'),np.full(4,b,dtype='<f4')


def install(w,f):
    if f.shape!=(4,len(w)) or f.dtype!='<f4' or w.dtype!='<f4' or w.shape!=(len(w),len(w)):
        raise ValueError('edit shape')
    i = np.arange(len(w)//2)%4
    w[::2] += f[i]
    w[1::2] -= f[i]


def aggregate(items):
    return sha256(''.join(k+'='+items[k]+'\n' for k in sorted(items)).encode()).hexdigest()
