"""A one-step byte transducer and a tiny hand-set English rule field."""
from pathlib import Path
import struct,sys
import numpy as np
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'joint_story'),str(D.parent/'joint_radix_cert')]
from radix import child,K,check,project,digest,Clock
from arithmetic import logistic,step
LAYOUT=struct.Struct('<4s5f4B8B216s136s')
LO,HI=32736,35840
PARENT='d85cec0d7f18d16e2d35512bae6fe90cd93768a73a7cd0f750a150c2a05502b6'
def encode():
    letters=(
        'ntrlsdm_'
        'eylraoui'
        'ohaetiku'
        '_eioasur'
        '_rndslta'
        '_ortfiae'
        '_ehriona'
        'eia_otuy'
        'nstoclrd'
        'uoaiey__'
        '_eisnaly'
        'leiyad_o'
        'eaoipbuy'
        '_dgetisa'
        'fnu_rtsl'
        'erloahiu'
        'uuuuuuuu'
        '_eoisayt'
        '_teihaso'
        '_heoiaur'
        'rtsnlged'
        'eiaou_y_'
        'haeio_ns'
        'tpec_aiu'
        '_oesitau'
        'eiaozyl_'
        'taishwob'
    ).replace('_',' ').encode('ascii')
    # Space is the 27th row. Repeated destinations add their masses.
    rules='the:65 ing:85 and:75 ion:68 tio:61 ent:38 ere:32 her:46 hat:50 thi:32 tha:47 for:42 she:64 his:32 wit:49 ith:67 was:60 not:40 you:92 oul:35 all:44 ver:33 con:50 eve:27 one:34 whi:41 whe:34 out:21 man:19 _th:82 _an:52 _of:62 _he:39 _to:42'.split()
    packed=b''.join(s.replace('_',' ').encode('ascii')+bytes([int(w)])
                    for s,w in (r.split(':') for r in rules))
    check(len(letters)==216 and len(packed)==136,'rules')
    return LAYOUT.pack(b'STY2',.625,.375,2.6487250328063965,-2.1831002235412598,117/256,
                       8,75,50,86,26,18,14,12,10,8,7,5,letters,packed)

def read(physical=None):
    (obj,hashes),prior,old,rec=child()
    check(K.sha(prior)==PARENT,'original')
    if physical is not None:check(physical.read_bytes()==prior.tobytes(),'original file')
    m,b,q,inv,c=obj
    page=b[34].ravel()
    original=page.copy()
    check(not page[LO:HI].any(),'reserved')
    page[LO:HI]=np.unpackbits(np.frombuffer(encode(),'u1'),bitorder='little')
    m.update(edition='sty2',parent_target=m['target'],target=K.sha(b),adapter='direct-bank-10-sty2')
    out,z=project(obj,None,34)
    signs=(z>0).astype('u1').ravel()
    check(np.array_equal(signs,page),'projected')
    raw=np.packbits(signs[LO:HI],bitorder='little').tobytes()
    check(raw==encode() and np.packbits(signs[-416:],bitorder='little').tobytes()==old,'control')
    back=signs.copy()
    back[LO:HI]=0
    check(np.array_equal(back,original),'old bits')
    hashes['blocks.34.out.weight']=K.sha(out)
    flip=out!=prior
    info=dict(matrix=K.sha(out),target=K.sha(b),parent=PARENT,old_page=rec['projected'],page=K.sha(signs),
              bits=int((original!=page).sum()),scalars=int(flip.sum()),columns=int(flip.any(axis=0).sum()),
              minimum=float(abs(z).min()),scores=K.sha(z),words=digest(raw),window=[LO,HI],
              norm=float(np.linalg.norm(out.astype('f8')-prior)))
    return (obj,hashes),out,Bound(raw,old),info

class Bound:
    def __init__(self,raw,old):
        magic,*p=LAYOUT.unpack(raw)
        check(magic==b'STY2' and p[5]==8,'code')
        h,g,a,d,self.r=np.array(p[:5],dtype='f4')
        sign=np.array([1,-1],dtype='f4')
        self.x=h+g*sign
        self.dt=.05+.95*logistic(a+d*sign)
        u=.825-self.x
        y=u.clip(min=0)
        s=np.exp(-y)
        lam=.5+np.where(u>=0,(.625+.5*y)*(s*s),1-.375*np.exp(2*np.minimum(u,0)))
        self.eq=.5/lam
        check(.05<min(self.dt)<max(self.dt)<1 and self.eq[0]<.5<self.eq[1],'range')
        self.original=Clock(old)
        self.discount=p[6]/100
        rate=p[7]/100
        punctuation=p[8]/100
        weights=np.array(p[9:17])/100.
        check(abs(weights.sum()-1.)<1e-12,'mass')
        mass=self.original.manual
        self.fold=np.frombuffer(bytes(range(256)).lower(),'u1')
        self.p=np.tile(mass,(256,1))
        for i,cur in enumerate(b'abcdefghijklmnopqrstuvwxyz '):
            self.p[cur]*=1-rate
            np.add.at(self.p[cur],list(p[17][i*8:i*8+8]),weights*rate)
        for cur,nxt in [(v,32) for v in b',.!?:;']+[(13,10),(226,128)]:
            self.p[cur]*=1-punctuation
            self.p[cur,nxt]+=punctuation
        self.trip={}
        for a,b,k,count in struct.iter_unpack('4B',p[18]):
            row=self.trip.setdefault((a,b),100.*self.p[b])
            row[k]+=count
        self.trip={key:v/v.sum() for key,v in self.trip.items()}

    def hand(self,keys,n):
        cur=self.fold[keys[0].astype('u1')]
        prev=self.fold[(keys[1]>>8).astype('u1')]
        bi=self.p[cur]
        tri=bi.copy()
        for (a,b),v in self.trip.items():tri[(n>=2)&(prev==a)&(cur==b)]=v
        return bi,tri

    def decode(self,x):
        rows,T=x.shape
        idx=np.unpackbits(x.astype('u1')[...,None],axis=2,bitorder='little')
        a=b=np.full((rows,8),.5,dtype='f4')
        states=np.empty((rows,T,8),'f4')
        for j in range(T):
            b,a=step(self.x[idx[:,j]],self.dt[idx[:,j]],b,a)
            states[:,j]=a
        check(np.isfinite(b).all() and a.dtype==b.dtype==np.float32,'state')
        z=(states-self.eq[0])/(self.eq[1]-self.eq[0])
        keys=np.zeros((8,rows,T),'<u8')
        v=np.zeros((rows,T),'<u8')
        for j in range(8):
            bit=z>.5
            v|=np.packbits(bit,axis=2,bitorder='little')[:,:,0].astype('<u8')<<(8*j)
            keys[j,:,j:]=v[:,j:]
            z=(z-(1-self.r)*bit.astype('f4'))/self.r
        check(z.dtype==np.float32,'decode')
        return keys.reshape(8,-1),digest(states.tobytes()+b.tobytes())
