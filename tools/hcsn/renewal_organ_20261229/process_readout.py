"""A separate output gate; hidden trajectories never consume the visible answer."""
from pathlib import Path
import sys,json,base64,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import mq_synapse as syn
from core_small import step
from process_tracker import *
FEATURES=('explicit','anaphor','definite','preceded','followed','recent','grounded','source',
          'origin','consumed','confirmed','constant')
# A hand-assigned score is in half units. Its odd bias excludes exact ties.
COEFS=(6,2,2,2,6,2,4,2,2,-8,10,-15)
def head(v,layers):
    require(len(v)==12)
    responses=syn.pulses().astype('f8')
    z=[0.]*41
    for j in range(2):
        for k in range(6):z[j*10+k]=v[j*6+k]*math.sqrt(layers)/(responses[j]-responses[4])
    z[-1]=-math.fsum(z[:-1])
    return np.asarray(z,dtype='<f4')
def bank_file():
    z={}
    for n in [24,30,38]:
        b=head(COEFS,n).tobytes()
        z[n]=dict(sha=digest(b),f32=base64.b64encode(b).decode())
    return encode(dict(names=FEATURES,coefficients=COEFS,readout=z))
def grid(path,n=24):
    import lexical_projection as lex
    require(path.read_bytes()==bank_file())
    q=json.loads(path.read_bytes())['readout'][str(n)]
    raw=base64.b64decode(q['f32'],validate=True)
    require(digest(raw)==q['sha'])
    w=np.frombuffer(raw,dtype='<f4')
    width={24:1024,30:2048,38:2560}[n]
    h=syn.rows(width,n)
    f=syn.seq(lex.masks())*np.float32(math.sqrt(width)/8)
    f/=np.sqrt((f*f).sum(-1,keepdims=True)/width+np.float32(1e-6))
    drive=f@h['drive.weight'][:,:32].T+h['drive.bias']
    require((f@h['gate.weight'][:,:32].T+h['gate.bias']>100).all())
    def response(erase):
        b=r=np.full((len(f),41),.5,dtype='f4')
        for j in range(5):
            if erase:b=r=np.full_like(b,.5)
            b,r=step(b,r,drive[:,j])
        return (6*(b-.375)@w)*np.float32(n**-.5)
    out=response(False)
    forget=np.rint(response(True))
    bits=(np.arange(4096)[:,None]>>np.arange(12))&1
    ideal=bits@np.asarray(COEFS)
    err=float(abs(out-ideal).max())
    v=np.rint(out).astype('<i2')
    require(err<.25 and np.array_equal(v,ideal) and not np.any(forget))
    require(np.min(abs(v[2048:]))>=1)
    return v,dict(max_error=err,sha=digest(v.tobytes()),n=n,positive=int((v[2048:]>0).sum()),
                  reset_positive=int((forget[2048:]>0).sum()),min_margin=int(np.min(abs(v[2048:]))))
def bits(seq,raw,retro):
    hits=[i for i,x in enumerate(seq,1)if x and not x[0]]
    for t,item in enumerate([None,*seq]):
        prior=[i for i in hits if i<t]
        future=[i for i in hits if i>t]if retro else []
        active=bool(item and not item[0])
        u=t if active else prior[-1]if prior else None
        resident=seq[u-1]if u else None
        nxt=seq[future[0]-1]if future else None
        typed=raw[t]not in ('-','?')
        vals=(active,bool(item and item[0]),typed,bool(prior),bool(future),bool(u and t-u<=2),
              bool(resident and resident[1]),bool(nxt and nxt[5]),bool(resident and resident[6]),
              bool(resident and (resident[3]or resident[4])),
              bool(typed and nxt and raw[t]in (nxt[1],nxt[5])),True)
        yield sum(int(bit)<<i for i,bit in enumerate(vals))

class Gate:
    def __init__(self,parent,parser,eng,values,retro=True):
        self.parser=parser
        self.raw=Tracker(parser,eng,variant(parent,63),retro)
        self.now=Tracker(parser,eng,variant(parent,24),False)
        self.values=values
        self.retro=retro
    def track(self,para,name):
        z=self.parser.extract(tuple(para),name)
        x=self.now.track(para,name)
        y=self.raw.track(para,name)
        return [b if self.values[f]>0 else a for f,a,b in zip(bits(z,y,self.retro),x,y,strict=True)]
    def predict(self,row):
        return [self.track(row['sentence_texts'],s)for s in row['participants']]
if __name__=='__main__':
    path=Path(sys.argv[1])
    with path.open('xb')as f:f.write(bank_file())
    print(json.dumps(dict(sha=digest(path.read_bytes()),checks=[grid(path,n)[1]for n in (24,30,38)]),sort_keys=True,indent=1))
