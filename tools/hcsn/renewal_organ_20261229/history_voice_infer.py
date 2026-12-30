"""Prespecified spoken-digit acoustic priors, integer phase coding and controls."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
import base64,hashlib,math,json,sys
from pathlib import Path
import numpy as np
Q=1<<24;P=1<<27;A=1<<30
WEIGHTS=((1073741824,-662337939,68093890,-2800249,61691,-846,8),
         (1192627307,-245224161,15126659,-444328,7613,-85,1))
HEADINGS=((1,0),(1,1),(0,1),(-1,1),(-1,0),(-1,-1),(0,-1),(1,-1))
BANK=np.asarray([[16*x,16*y,b]for b in (32,64,96)for x,y in HEADINGS],dtype=np.int64)
def require(cond):
    if not cond:raise ValueError('unverified input, range or shape')
def sha(b):return hashlib.sha256(b).hexdigest()
def write(path,b):
    with path.open('xb')as f:f.write(b)
def packed(d):return (json.dumps(d,separators=(',',':'))+'\n').encode()
def ratio(a,b,bits):
    value,t=np.divmod(a,b)
    for _ in range(bits):
        twice=t+t;k=(twice>=b)
        value=2*value+k
        t=twice-b*k
    return value+np.asarray(t+t>=b,np.int64)
def powers(coeff,d):
    v=coeff[-1]
    for b in coeff[-2::-1]:
        v=b+(v*d+Q//2)//Q
    return v
def tick(p,q,d):
    require(d.min()*5>=-Q and d.max()*5<=6*Q)
    c=powers(WEIGHTS[0],d);s=powers(WEIGHTS[1],d)
    u=c*p+((d*s+Q//2)//Q)*q;v=c*q-s*p
    z=np.maximum(abs(u),abs(v))
    require(z.min()>0)
    p=ratio(u,z,27);q=ratio(v,z,27)
    n=p*p+q*q
    return p,q,ratio(2*p*q,n,24),ratio(-2*p*p,n,24)
def bank(seq,feedback):
    p=np.zeros((len(seq),24),dtype=np.int64);q=p+P;old=p;stack=[]
    for x in seq.transpose(1,0,2):
        u=x@BANK[:,:2].T+Q*BANK[:,2]
        if feedback:u+=old-np.roll(old,1,axis=1)
        p,q,a,b=tick(p,q,(u+64)//128)
        stack.append(np.stack([a,b],axis=-1));old=a
    return np.stack(stack,axis=1)

# Log-band envelopes at 115,209,314,431,562,709,872,1054,1257,1483,1736,2018,2332,2684,3075,3512 Hz.
# Relative levels are acoustic priors. No example, support set or learned parameters enter here.
PHONES={
 'w':[5,8,9,7,6,7,6,4,2,2,1,1,2,2,1,1],
 'u':[4,7,9,8,6,5,7,6,4,3,2,2,3,4,2,1],
 'U':[4,6,9,8,5,4,4,5,7,6,5,4,4,4,2,1],
 'o':[4,6,7,9,8,7,7,6,4,2,2,3,4,4,2,1],
 'R':[4,6,7,8,7,5,4,6,7,8,7,5,3,2,2,1],
 'a':[4,5,6,7,8,9,9,8,8,6,4,4,5,5,4,2],
 'h':[4,6,6,7,9,9,7,6,7,7,5,4,5,5,3,2],
 'x':[4,6,7,9,8,6,5,5,6,7,6,4,5,5,3,2],
 'E':[4,5,6,7,9,8,6,4,4,5,7,8,6,5,5,3],
 'e':[4,6,7,9,8,5,4,3,4,4,6,8,7,5,6,4],
 'I':[4,6,8,9,7,5,4,3,4,4,6,7,7,6,5,3],
 'i':[4,7,9,7,5,4,2,2,2,2,3,5,7,7,6,5],
 'N':[5,8,8,5,4,3,3,3,3,2,3,4,4,4,3,2],
 'v':[4,6,5,4,3,2,1,1,1,2,2,3,3,3,4,4],
 'z':[4,5,4,3,2,2,1,1,1,2,2,3,4,5,6,7],
 's':[0,0,0,0,0,0,1,1,1,1,2,3,4,5,7,8],
 'f':[0,1,1,1,1,1,1,1,2,2,2,3,3,3,4,4],
 't':[0,0,1,2,2,2,2,2,2,2,3,4,5,5,6,6],
 'k':[0,0,0,1,1,1,1,1,1,2,3,4,4,3,2,2],
 '_':[0]*16
}
# A temporal progression through ten phone intervals per word.
WORDS=('zzIIRRRouu','wwhhhxxNNN','ttUUuuuuuu','ffRRiiiiii','ffooooRRRR',
       'ffaaaIIivv','sssII_ksss','ssEEvvxxNN','eeeeiii_tt','NNaaaIINNN')
WINDOWS=((0,0),(0,1),(1,0),(1,1),(0,2),(2,0),(1,2),(2,1),(2,2))
def templates():
    freq=np.array([115,209,314,431,562,709,872,1054,1257,1483,1736,2018,2332,2684,3075,3512])
    variants=[];time=(np.arange(360)+.5)/60
    for scale in (.91,1.03,1.17):
        p={k:np.interp(freq/scale,freq,v) for k,v in PHONES.items()}
        for left,right in WINDOWS:
            s=np.floor((time-left)/(6-left-right)*10).astype(int)
            wave=np.asarray([[p[w[u]if 0<=u<10 else '_']for u in s]for w in WORDS])
            variants.append(wave.reshape(10,6,60,16).mean(2))
    t=np.stack(variants,axis=1).reshape(-1,6,16)
    return t
def unit(x):
    u=x.reshape(len(x),-1)
    return u/np.maximum(1e-9,np.linalg.norm(u,axis=1,keepdims=True))
def centered(x):
    return x-x.mean((1,2),keepdims=True)
def spectra(x):
    color=x-x.mean(2,keepdims=True)
    change=color-color.mean(1,keepdims=True)
    loud=x.mean(2,keepdims=True)
    gate=loud/np.maximum(.1,loud.max(1,keepdims=True))
    return np.concatenate([w**.5*unit(z) for w,z in
        [(.50,color),(.30,change),(.08,centered(loud)),(.12,gate)]],axis=1)
def ema(x):
    state=np.zeros_like(x[:,0]);out=[]
    for v in x.transpose(1,0,2):
        state=.5*state+.5*v;out.append(state)
    return spectra(np.stack(out,axis=1))
def phonetic_drive(x):
    a=centered(x)
    b=a/np.maximum(.2,2*np.sqrt((a*a).mean((1,2),keepdims=True)))
    # Eight grouped bands in pairs, each with an independent copy of the 24-channel bank.
    bands=((0,4),(12,16),(4,8),(8,12),(1,3),(4,7),(7,10),(10,14))
    g=np.stack([b[:,:,lo:hi].mean(2)for lo,hi in bands],axis=-1)
    z=g.reshape(len(x),6,4,2).transpose(0,2,1,3)
    return np.floor(z.clip(-1,1)*Q+.5).astype(np.int64)
def phase(x,feedback):
    a=phonetic_drive(x);trace=bank(a.reshape(-1,6,2),feedback).reshape(len(x),4,6,24,2)
    initial=bank(np.zeros((1,6,2),dtype=np.int64),feedback)
    return unit((trace-initial).astype(float))
def features(x):
    return {'bag':unit(centered(x.mean(1,keepdims=True))), 'ordered':spectra(x),
            'reverse':spectra(x[:,::-1]),'ema':ema(x),
            'phase':phase(x,True),'silent':phase(x,False)}
def inference(raw):
    # The reverse counterfactual applies to the observed order only.
    t=templates();r=features(t);r['reverse']=r['ordered']
    keys=tuple(r)+('joint','joint_silent','joint_ema')
    parts={k:[]for k in keys}
    for start in range(0,len(raw),192):
        x=raw[start:start+192].astype(float);a=features(x)
        u={k:v@r[k].T for k,v in a.items()}
        for tag,h in [('joint','phase'),('joint_silent','silent'),('joint_ema','ema')]:
            u[tag]=.75*u['ordered']+.25*u[h]
        for k,v in u.items():
            m=v.reshape(len(x),10,-1).max(2)
            parts[k].append(np.argmax(m,axis=1))
    return {k:np.concatenate(v).astype('u1') for k,v in parts.items()}
if __name__=='__main__':
    source=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(exist_ok=False)
    x=np.fromfile(source,dtype='<f4').reshape(-1,6,16)
    require(1<=len(x)<=8192 and np.isfinite(x).all() and x.min()>=0 and x.max()<32)
    proof={'source':sha(source.read_bytes()),'inference':sha(Path(__file__).read_bytes()),'n':len(x),
        'templates':sha(templates().astype('<f8').tobytes()),'drive':sha(phonetic_drive(x).astype('<i4').tobytes()),'predictions':{}}
    for key,v in inference(x).items():
        write(out/(key+'.u8'),v.tobytes());proof['predictions'][key]=sha(v.tobytes())
    write(out/'sealed.json',packed(proof))
    print(json.dumps(proof))
