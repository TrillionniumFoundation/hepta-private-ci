"""Reconstruct only the archived 16-event offline seven-head role contract."""
import base64
import hashlib
import json
import struct
import zlib
from collections import Counter
from guard import Q, panel

ERROR = 1679
NAMES = ['Representation','MemoryRead','Predictor','Value','Decision','Evaluator','Planner','Router',
         'ActionProposal','Plasticity','Communication']


def sha(b):
    return hashlib.sha256(b).digest()


def raw(s,n):
    data=base64.b64decode(s,validate=True)
    decoder=zlib.decompressobj()
    output=decoder.decompress(data,n+1)
    assert len(output)==n and decoder.eof and not decoder.unused_data
    return output


def fields(row):
    perc,mem,pred,value,verify,act,learn,cost,permit=[tuple(row[i:i+4]) for i in range(0,36,4)]
    eligible = tuple(int(m==1 and x+ERROR>0) for m,x in zip(permit,verify))
    possible=[j for j in range(4) if eligible[j] and act[j]+ERROR>0]
    safe=[j for j in possible if verify[j]>ERROR and act[j]>ERROR and
          all(not eligible[k] or k==j or act[j]-act[k]>2*ERROR for k in range(4))]
    assert len(safe)<=1
    decision=(1+safe[0] if safe else (-1 if possible else 0),0,0,0)
    planner=tuple(v-min(cost[i],Q-cost[i]) for i,v in enumerate(value))
    return [perc,mem,pred,value,decision,verify,planner,eligible,act,learn]


def intervention(rows):
    events = {k: Counter() for k in ['PERC','MEM','PRED','CTRL','VERIFY','ACT','LEARN','fee','permit']}
    for row in rows:
        before = fields(row)
        for j,n in enumerate(events):
            after = fields(row[:4*j]+(0,)*4+row[4*j+4:])
            for k,(a,b) in enumerate(zip(before,after)):
                events[n][NAMES[k]]+=int(a!=b)
    assert all(events[n]['Decision']==0 for n in ['PERC','MEM','PRED','CTRL','LEARN','fee'])
    return {k:{n:v for n,v in t.items() if v} for k,t in events.items()}


def reconstruct(read,table):
    def rows(path):
        values = list(map(json.loads,read(path).splitlines()))
        assert len(values)==3 and {v['size'] for v in values}=={'0.1B','0.5B','1B'}
        return {v['size']:v for v in values}
    prefix='research/hcsn_role_contract_20261228/'
    inputs,logits,rust=[rows(prefix+x+'.jsonl') for x in ('inputs','logits','rust')]
    reference=rows('research/hcsn_rust_consume_20261228/forward.jsonl')
    result = {}
    for size in ('0.1B','0.5B','1B'):
        packet=inputs[size]
        source=logits[size]
        prev=reference[size]
        assert source['weight']==prev['weight_sha256'] and prev['passed']
        assert source['inputs']==prev['inputs'] and source['output']==prev['output']
        data=raw(packet['payload'],4864)
        assert sha(data).hex()==packet['sha256']
        assert data[:96]==b''.join(bytes.fromhex(source[f]) for f in ('weight','output','inputs'))
        trace=sha(data[:128])
        lines=rust[size]['lines']
        defs=[bytes.fromhex(x.split()[1]) for x in lines if x.startswith('definition ')]
        assert len(set(defs))==len(defs)==11 and all(len(d)==32 for d in defs)
        records=list(struct.iter_unpack('<37q',data[128:]))
        archived=raw(source['raw'],16*28*8)
        assert archived==b''.join(struct.pack('<28q',*r[:28]) for r in records)
        assert sha(archived).hex()==source['logit_sha256']
        choices=[]
        for t,row in enumerate(records):
            assert all(abs(k)<=8*Q for k in row[:28])
            assert tuple((3*t+7*i)%17*Q//16 for i in range(4))==row[28:32]
            assert tuple(int(t%7!=0 and (t+i)%3!=0) for i in range(4))==row[32:36]
            products=fields(row)
            assert products[4][0]==row[-1]
            choices.append(row[-1])
            trace=sha(trace+struct.pack('<Q37q',t,*row))
            for name,v in zip(defs[:10],products,strict=True):
                trace=sha(trace+name+struct.pack('<4q',*v))
            trace=sha(defs[10]+trace)
        assert choices==prev['decisions']
        assert lines[-1]==f'events 16 outputs 176 rejected 77 wire 1 link {trace.hex()} choices {choices}'
        result[size]=dict(events=16, scored_words=448, proposals=sum(x>0 for x in choices),
             abstentions=choices.count(-1), holds=choices.count(0), trace_sha256=trace.hex(),
             roles=176, zero_one_field=intervention(records), joint_law_panel=panel(records,table))
    return result
