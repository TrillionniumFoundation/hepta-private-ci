"""Numeric HCF1 packer and independent HPTC/index oracle. No model or labels."""
from hashlib import sha256
from struct import Struct,pack,unpack
HEAD=Struct('>4sIQ32s32s')
ROW=Struct('>QBBH7i')
CLASSES=['reject','alarm_set','alarm_query','alarm_remove',
         'calendar_set','calendar_query','calendar_remove','weather_query']
LIMIT=112+40*100000
Q=1<<24


def validate(condition):
    if not condition:
        raise ValueError('invalid closed-consumer input or witness')


def digest(*parts):
    return sha256(b''.join(parts)).digest()


def identities(n,generation,parent,child):
    validate(type(n) is int and 0<n<=100000 and type(generation) is int and 0<generation<2**64)
    validate(all(type(x) is bytes and len(x)==32 and any(x) for x in (parent,child)))
    validate(parent!=child)


def features(k,scores):
    validate(type(k) is int and 0<=k<=7 and len(scores)==7)
    validate(all(type(v) is int and -8*Q<=v<=8*Q for v in scores))


def packet(generation,parent,child,rows):
    """rows is an ordered sequence of (proposed_route, seven Python integers)."""
    identities(len(rows),generation,parent,child)
    buf=bytearray(HEAD.pack(b'HCF1',len(rows),generation,parent,child))
    for i,(route,scores) in enumerate(rows,1):
        features(route,scores)
        buf.extend(ROW.pack(i,route,0,0,*scores))
    buf.extend(digest(buf))
    return bytes(buf)


def canonical(name,version,fields):
    def text(s):
        v=s.encode('ascii')
        return pack('>H',len(v))+v
    out=[b'HPTC\x00\x01',text('hepta.platform.types.canonical-digest.v1'),text('hepta.types:'+name),
         pack('>II',version,len(fields))]
    for key,v in sorted(fields.items()):
        out.append(text(key))
        if type(v) is int:
            out.append(pack('>BQ',2,v))
        elif type(v) is str:
            out.append(b'\x08'+text(v))
        else:
            validate(type(v) is bytes and len(v)==32)
            out.append(b'\x07'+v)
    return digest(*out)


def definitions(scope,generation,parent,child):
    out=[]
    for name,role in zip(('router','alarm','calendar','weather','audit'),(7,8,8,8,5)):
        cell='hepta.stream:'+name
        common={'role':role,'state-schema':digest(b'index-v1'),'owner-module':'hepta.stream.organ',
                'objective':digest(cell.encode()),'fallback-role':2**64-1}
        cap=canonical('cell-capability-profile-v1',1,{
            **common,'observation-schema':digest(b'HCF1'),'output-schema':digest(b'HCI1'),
            'input-port':digest(b'q24-15'),'output-port':digest(b'q24-8'),
            'termination-port':digest(b'HCP1'),'persistence':1,'update-mode':0,
            'resource-budget':digest(b'100000/5/15/8'),'evaluation-profile':scope})
        evidence=canonical('cell-definition-v2',2,{
            **common,'cell':cell,'generation':generation,'scope':scope,'lineage':parent,
            'capability':cap,'parameter-bundle':child,'port-abi':digest(b'HCF1'),
            'evidence-owner':'hepta.stream.replay'})
        out.append({'cell':cell,'generation':generation,'role':role,'scope':scope,'capability':cap,
                    'uncertainty-ppm':1000000,'ood-ppm':1000000,
                    'resource-receipt':digest(b'features=15+8,cells=5'),'evidence':evidence})
    return out


def vector(domain,values):
    return digest(domain,pack('>Q'+'q'*len(values),len(values),*values))


def expected(data,split,lut):
    validate(type(data) is bytes and 112<len(data)<=LIMIT and len(lut)==64)
    header=data[:80]
    magic,n,generation,parent,child=HEAD.unpack(header)
    identities(n,generation,parent,child)
    validate(magic==b'HCF1' and 0<=split<=n and len(data)==112+40*n)
    validate(digest(data[:-32])==data[-32:])
    scope=digest(b'stream:scope',header,digest(b'stream:encoder',child,lut))
    members=definitions(scope,generation,parent,child)
    counts,proposed,last=[0]*8,[0]*8,[0]*8
    roots=[digest(b'stream:bucket',scope,bytes([i])) for i in range(8)]
    def state(k):
        return b'HCI1'+scope+pack('>I8I8Q',k,*counts,*last)+b''.join(roots)+pack('>8I',*proposed)
    previous=scope
    index=state(0)
    provisional=b'HCP1'+digest(header)+index+previous if split==0 else None
    for k in range(1,n+1):
        raw=data[40+40*k:80+40*k]
        seq,requested,grant,flags,*scores=ROW.unpack(raw)
        validate(seq==k and grant==flags==0)
        features(requested,scores)
        # Direct comparison, independent of the Rust winner algorithm and HIA table lookup.
        permitted=requested>0 and scores[requested-1]>0 and all(
            scores[requested-1]>v for i,v in enumerate(scores,1) if i!=requested)
        result=requested if permitted else 0
        before=digest(index)
        counts[result]+=1
        proposed[requested]+=1
        last[result]=k
        roots[result]=digest(b'stream:row',roots[result],raw)
        index=state(k)
        after=digest(index)
        x=scores+[Q*int(i==requested) for i in range(8)]
        y=[Q*int(i==result) for i in range(8)]
        frontier=digest(b'stream:frontier',previous,raw,
            vector(b'hepta.neuron.shared-encoder.input.q24.v1',x),
            vector(b'hepta.neuron.shared-encoder.feature.q24.v1',y),
            vector(b'hepta.neuron.input-features.q24.v1',y))
        statuses=[0,1,1,1,0 if result else (3 if requested else 1)]
        if result:
            statuses[(result-1)//3+1]=0
        receipts=[]
        for j,(base,status) in enumerate(zip(members,statuses)):
            output=digest(b'stream:result',bytes([j,result,status]),after)
            receipts.append(canonical('cell-step-receipt-v1',1, {
                **base,'input-frontier':frontier,'state-predecessor':before,
                'state-successor':after,'output':output,'status':status}))
        previous=digest(b'stream:step',frontier,*receipts)
        if k==split:
            provisional=b'HCP1'+digest(data[:80+40*k])+index+previous
    return index+previous,provisional


def decode(b):
    validate(len(b)==456 and b[:4]==b'HCI1')
    counts=list(unpack('>8I',b[40:72]))
    proposed=list(unpack('>8I',b[392:424]))
    return dict(scope_sha256=b[4:36].hex(),requests=int.from_bytes(b[36:40],'big'),
                observed=counts,proposed=proposed,forced_rejections=counts[0]-proposed[0],
                last=list(unpack('>8Q',b[72:136])),
                bucket_sha256=[b[136+32*i:168+32*i].hex() for i in range(8)],
                final_chain=b[424:].hex())
