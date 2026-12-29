"""Independent encoder for this fixed subject, Q24 width-eight state and V1 single journal."""
from hashlib import sha256
import struct

Q=1<<24
Z=bytes(32)


def require(ok, why):
    if not ok:
        raise ValueError(why)


def raw_digest(*xs):
    return sha256(b''.join(xs)).digest()


def word(*x):
    return struct.pack('>%dq'%len(x), *x)


def vector(x):
    return word(len(x),*x)


def label(x):
    return struct.pack('>I', len(x))+x


SUBJECT=label(b'subject.1')
SCOPE=raw_digest(b'hepta.neuron.subject-scope.v1',SUBJECT)
OBJECTIVE=raw_digest(b'next.workflow.success.v1')
NDU=raw_digest(b'offline.no-ndu-authority')


def div(x, y):
    return (abs(x)//y)*(1 if x>=0 else -1)


def nearest(x, y=Q):
    a,b=divmod(abs(x),y)
    return (a+(2*b>y or (2*b==y and a%2==1)))*(1 if x>=0 else -1)


def channels(heads,d):
    numbers=struct.unpack('<%df'%(28*(d+1)),heads)
    result=[]
    for j in range(7):
        start=j*4*(d+1)
        for i in range(4):
            pos=start+i*d
            values=numbers[pos:pos+d]+(numbers[start+4*d+i],)
            require(all(abs(x)<=8 for x in values),'head bound')
            result.append(tuple(round(v*Q) for v in values))
    return result


def project(table,h):
    require(len(h)+1==len(table[0]) and all(type(v) is int and abs(v)<=8*Q for v in h),'hidden')
    return [div(sum(a*b for a,b in zip(z[:-1],h))+z[-1]*Q,Q) for z in table]


def forecast(scores):
    return [2*v-Q for v in scores[8:12]]+scores[4:8]


def configuration(head,g=1):
    return raw_digest(b'hepta.neuron.sparse-config.q24.v1',head,raw_digest(b'normalization'),
                      word(g,8,1,Q//2,Q,0,Q//8,Q//8,Q//2,-Q,Q))


def header(config):
    body=b'HPTNSJ01'+config+SCOPE+OBJECTIVE
    return body+raw_digest(body)


def request(seq,previous,x,g=1):
    return raw_digest(b'hepta.neuron.tick-input.v1',label(f'tick.{seq}'.encode()),SUBJECT,
                   word(seq,1000*seq),previous,raw_digest(b'hepta.neuron.input-features.q24.v1',vector(x)),
                   OBJECTIVE,NDU,b'\x01',word(g),b'\x00',word(*x))


def transition(head,seq,x,scores,prior=None,g=1,lag=None):
    require(len(x)==32 and len(scores)==28,'shape')
    require(seq==(1 if prior is None else prior['seq']+1),'sequence')
    checkpoint=Z if prior is None else prior['after']
    before=[0]*8 if prior is None else prior['forecast']
    if lag is not None:
        require(prior is None and len(lag)==8,'initial lag')
        before=lag
    drive=scores[:8]
    require(max(abs(k) for k in drive+before)<=8*Q,'sparse range')
    config=configuration(head,g)
    body=raw_digest(b'hepta.neuron.body-binding.v1',head,word(g,g))
    token=request(seq,checkpoint,x,g)
    packed=SCOPE+OBJECTIVE+NDU+body+token+word(*drive,*before)
    inp=raw_digest(packed)
    h,threshold,credit=([0]*8,)*3 if prior is None else prior['state']
    projected=0
    def clip(v,b):
        nonlocal projected
        projected += int(abs(v)>b)
        return max(-b,min(b,v))
    temporal=[clip(nearest(a,2)+b,8*Q) for a,b in zip(h,drive)]
    potential=[a-b for a,b in zip(temporal,threshold)]
    active=[0]*8
    winner=potential.index(max(potential))
    active[winner]=clip(max(0,potential[winner]),8*Q)
    activity=[Q if v else 0 for v in active]
    new_threshold=[clip(v+nearest(r-Q//8,8),Q) for v,r in zip(threshold,activity)]
    credit=[nearest(c,2)+nearest(d*a) for c,d,a in zip(credit,drive,active)]
    total=sum(map(abs,credit))
    if total>4*Q:
        credit=[div(v*4*Q,total) for v in credit]
        projected+=1
    stamp=word(seq,1000*seq)
    after=raw_digest(b'hepta.neuron.sparse-checkpoint.q24.v1',config,SCOPE,OBJECTIVE,checkpoint,
                     inp,stamp,*(vector(v) for v in [temporal,active,activity,new_threshold,credit]))
    error=max(abs(a-b) for a,b in zip(drive,before))
    signal=raw_digest(b'hepta.neuron.journal-receipt.v1',config,inp,word(*active),
                      struct.pack('>IqIBB',125000*int(any(active)),error,projected,1,0))
    body=stamp+packed+checkpoint+after+signal
    frame=body+raw_digest(body)
    require(len(frame)==432, 'wire')
    prefix=raw_digest(Z if prior is None else prior['prefix'],struct.pack('<32q',*x))
    return dict(frame=frame,after=after,seq=seq,state=(temporal,new_threshold,credit),
                prefix=prefix,token=token,forecast=forecast(scores),error=error,
                activation=raw_digest(b'hepta.neuron.activation.q24.v1',vector(active)))


def identity(weights,head,code):
    return raw_digest(b'hcsn-snapshot-v1',weights,configuration(head),code,SCOPE,OBJECTIVE,
                      struct.pack('<Q',1))


def witness(identity,step,values):
    require(len(values)==512 and all(0<=v<=1 for v in struct.unpack('<128f',values)),
            'two-layer state')
    require(all(abs(v)<=8*Q for v in step['forecast']),'next forecast')
    raw=b'HCSNFR01'+identity+struct.pack('<Q',step['seq'])+step['after']+step['prefix']
    raw+=struct.pack('<8q',*step['forecast'])+values
    return raw+raw_digest(raw)
