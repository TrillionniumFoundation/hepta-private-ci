"""Reconstruct Rust CellHeadV1 wire digests. Python differential check, not a Rust execution."""
from pathlib import Path
from collections import Counter
import struct,hashlib,json

D=Path(__file__).resolve().parent
R17=D.parents[1]/'decentralized-cell-learning-r17-20261214'/'native'
Q=1<<24

def unsigned(i):
    return struct.pack('>Q',i)
def signed(i):
    return struct.pack('>q',i)
def vec(v):
    return unsigned(len(v))+b''.join(map(signed,v))
def digest(b):
    return hashlib.sha256(b).digest()
def both(x):
    return tuple(digest(b'hepta.neuron.shared-encoder.'+k+b'.q24.v1'+vec(x)) for k in (b'input',b'feature'))
def trunc(x):
    return (-1 if x<0 else 1)*(abs(x)//Q)
def evaluate(cell,generation,encoder,x,weights,bias,threshold=0):
    n=len(weights)-2
    assert 1<=n<=16 and len(bias)==n+2 and 0<=threshold<=8*Q
    assert 0<generation<2**64 and len(encoder)==32 and any(encoder)
    assert len(x) in range(1,4097) and all(len(w)==len(x) for w in weights)
    w=[z for row in weights for z in row]
    assert all(abs(t)<=8*Q for t in [*x,*w,*bias])
    raw=cell.encode()
    prefix=unsigned(len(raw))+raw+unsigned(generation)+encoder
    h=digest(b'hepta.neuron.cell-head.v1'+prefix+unsigned(len(x))+unsigned(n)+signed(threshold)+vec(w)+vec(bias))
    meta=dict(cell_id=cell,head_digest=h.hex())
    scores=[trunc(b*Q+sum(u*v for u,v in zip(row,x))) for row,b in zip(weights,bias)]
    if any(abs(t)>8*Q for t in scores) or scores[-1]<0:
        return dict(meta,error='OutputRangeViolation')
    val,unc=scores[-2:]
    abstain=unc>threshold
    inp,feat=both(x)
    action=digest(b'hepta.neuron.cell-head.action.v1'+prefix+h+inp+feat+vec(scores[:n])+
                  signed(val)+signed(unc)+bytes([abstain]))
    return dict(meta,value_q24=val,uncertainty_q24=unc,logits_q24=scores[:n],
                abstain=abstain,action_digest=action.hex())

def check():
    count=Counter()
    for path in sorted((R17/'results').glob('*.jsonl')):
        p=json.loads((R17/'profiles'/(path.stem+'.json')).read_bytes())
        out=[json.loads(v) for v in path.read_text().splitlines()]
        assert len(out)==len(p['cases'])
        for case,r in zip(p['cases'],out):
            x=case['features_q24']
            assert case['request_id']==r['request_id']
            assert tuple(d.hex() for d in both(x))==(r['input_digest'],r['feature_digest'])
            count['cases']+=1
            for j,block in enumerate(r['blocks']):
                start=16*j
                w=p['weights_q24'][start:start+16]+[[0]*len(x)]*2
                b=p['bias_q24'][start:start+16]+[0,0]
                calc=evaluate(f'r17-native-block-{j}',p['generation'],bytes.fromhex(p['encoder_digest']),x,w,b)
                assert calc==block
                count['head_digests']+=1
                count['rejections' if 'error' in calc else 'action_digests']+=1
    assert count['cases']==269 and count['head_digests']==538
    return count

def vectors():
    p=json.loads((D/'evidence/merged.json').read_bytes())
    # This is a local identity encoder for public boolean features.
    schema={'features':p['features'],'type':'binary_q24','version':1}
    enc=digest(json.dumps(schema,sort_keys=True,separators=(',',':')).encode())
    samples=[]
    for i in [0,1<<19,(1<<19)|(1<<3)|(1<<14),(1<<19)|(1<<8)|(1<<16),(1<<21)-1]:
        x=[Q*((i>>j)&1) for j in range(21)]
        y=evaluate('r20-telecom-merged',1,enc,x,p['weights_q24'],p['bias_q24'])
        samples.append(dict(input_mask=i,block=y))
    return dict(encoder_digest=enc.hex(),generation=1,current_examples=samples,
                r17_rust_comparisons=check(),fresh_rust_executed=False)
if __name__=='__main__':
    print(json.dumps(vectors(),sort_keys=True,indent=2))
