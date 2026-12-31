"""Closed-form MEM edit for a separate, persistent pair-comparison service."""
import hashlib,json,sys,math
from pathlib import Path
from fractions import Fraction as F
HERE=Path(__file__).resolve().parent
FIRST='91a341b8a1c6adf15e5af41aee5e854193aee3f86a2cf475ccdd1587bbf794c7'
RATES=(2048,4096,8192)

def need(x,why):
    if not x:
        raise ValueError(why)
def margin(k):
    need(type(k) is int and k in RATES,'unsupported timescale')
    return F(1,2**24)*(k//2048)**2
def certify(k):
    # Rational checks following the base proof for h, A, B and the two drive signs.
    tau=margin(k)
    def exp_lower(x,n=12):
        x=F(x)
        return sum(x**i/math.factorial(i) if i else F(1) for i in range(n+1))
    need(exp_lower(F(1398,100000),3)*F(9862,10000)>1,'A0')
    need(1-F(1,k)>F(9995,10000),'c')
    need(F(2*k,2*k+1)>F(999,1000),'gain')
    # exp(2) upper bound via series and geometric majorant from term 13.
    top=exp_lower(2)+F(2**13,math.factorial(13))/(1-F(2,14))
    need(top*F(135,1000)<1,'endpoint')
    S=F(1984,1000)
    need(F(135,1000)*sum(F(985,1000)**j for j in range(17))>S,'S end')
    need(F(9995+9850,10000)>S,'S start')
    ratio=F(3,16)*F(2,10)*F(201,10000)/F(133,10000)
    need(ratio<F(57,1000) and F(52,1000)-F(384,1000)*ratio>F(30,1000),'cross')
    signed=F(999,1000)*F(8,100)*F(74,100000)*F(30,1000)*S
    e=F(1,2**49)
    err=4*k*(94+k+1)*e+F(1,2**35)
    need(err<tau and signed>tau+err,'storage')
    return dict(k=k,limit=2*k,threshold=float(tau),signed_lower=float(signed),error_upper=float(err))
def weights(k):
    certify(k)
    raw=(HERE/'evidence_bind_weights.json').read_bytes()
    need(hashlib.sha256(raw).hexdigest()==FIRST,'origin')
    row=json.loads(raw)
    row['contract']='pair-MEM-horizon-'+str(2*k)+'-and-original-PRED'
    row['rates']=[1/k]
    read=row['readout']
    need(not any(sum(read[4:8],[])),'MEM in use')
    for j,v in enumerate([1,-1,-1,1]):
        read[4][4+j]=v*(k//2)
        read[5][4+j]=-v*(k//2)
    read[6][10]=float(margin(k))
    return row
def encode(k):
    return (json.dumps(weights(k),sort_keys=True,separators=(',',':'))+'\n').encode()
def choose(current,closed):
    # The input is the measured lag of a finished, syntactically valid session, without labels.
    need(current in (None,)+RATES and type(closed) is int and closed>0,'record')
    if closed>2*max(RATES):
        raise ValueError('outside certificate')
    return min(k for k in RATES if k>=(current or 0) and closed<=2*k)
def attach(base,k):
    spec=weights(k)
    new=type(base)(base.config,base.core,spec['readout'],spec['rates'],spec['memory_weights'],
        backend=base.backend,parent=base.identity,contract=spec['contract'],exact_receipt=False)
    need(new.core_id!=base.core_id,'new session required')
    try:
        new.validate_state(base.initial())
    except ValueError:
        pass
    else:
        raise ValueError('state reuse')
    need(new.readout[8:].tobytes()==base.readout[8:].tobytes(),'PRED')
    need(all(new.core[t].tobytes()==base.core[t].tobytes() for t in base.core),'core')
    return type(base).loads(new.dumps())

def chain(base):
    models=[base]
    snapshot=[base.dumps()]
    entries=[]
    old=None
    for tick in [128,4096,4097,8193,16384]:
        k=choose(old,tick)
        if k==old:
            continue
        new=attach(models[-1],k)
        snapshot.append(new.dumps())
        entries.append(dict(k=k,event=tick,parent=models[-1].identity,child=new.identity,
             payload=hashlib.sha256(encode(k)).hexdigest()))
        models.append(new)
        old=k
    need(len(entries)==3,'generations')
    for j in reversed(range(3)):
        prev=type(base).loads(snapshot[j])
        need(prev.identity==models[j+1].parent==models[j].identity,'inverse')
    try:
        choose(old,16385)
    except ValueError as e:
        need(str(e)=='outside certificate','reason')
    else:
        raise ValueError('unbounded')
    return models,entries
if __name__=='__main__':
    if len(sys.argv)==1:
        print(json.dumps([certify(k) for k in RATES],sort_keys=True))
    else:
        sys.stdout.buffer.write(encode(int(sys.argv[1])))
