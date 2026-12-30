"""Exact two-word Q24 projection of a fixed historical four-action head."""
import hashlib,itertools,json,math,struct,sys
from pathlib import Path
from zipfile import ZipFile
Q=1<<24
k=3355443
c=5033165
def check(v):
    if not v:raise ValueError('projection mismatch')
def read_zip(path):
    raw=Path(path).read_bytes()
    check(len(raw)==4379749 and hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()=='c377337cfc20b3b8485a1c2b2ff285abbce83afb')
    with ZipFile(path) as f:
        name='run/ALL_594_HIA_KERNEL_FIXTURES.json'
        check(f.getinfo(name).file_size==2303682)
        b=f.read(name)
    fixtures=json.loads(b)['fixtures']
    rows=[]
    events=[]
    for z in fixtures:
        row=z['renewal_q24'][0][3:]+[z['decay_q24'][2]]+z['full_feature_q24'][1:6]+z['full_feature_q24'][26:]+[0]*(2-z['stage'])
        if row not in rows:rows.append(row)
        events.append(rows.index(row))
    return dict(fixture=hashlib.sha256(b).hexdigest(),inputRows=rows,events=events,targetLogits=[v['full_heads_q24'][4]for v in fixtures])
def step(zv,row):
    z,v=zv
    d,e,rho,r,i,p,u,b,s,l=row
    check(all(type(t) is int and 0<=t<=Q for t in (*zv,*row)) and d+e<=Q and s in (0,Q) and l in (0,Q))
    zn=(z*d)//Q+e
    vn=(v*rho+(Q-rho)*r)//Q
    y=(-10066330*Q-Q//2*r+k*i+1677722*b+Q*zn-c*vn,
        4*Q*l,-Q*Q//2-k*i+2*Q*(u+s),-15938355*Q+Q*p)
    return (zn,vn),tuple(val//Q if val>=0 else -((-val)//Q) for val in y)
def winner(scores):
    return scores.index(max(scores))
def main():
    data=json.loads(Path(__file__).with_name('history_twoword.json').read_bytes())
    if len(sys.argv)==2:check(data==read_zip(sys.argv[1]))
    source=data['inputRows']
    check(len(source)==len({tuple(t) for t in source})==37 and len(data['events'])==len(data['targetLogits'])==594)
    streams={k:bytearray()for k in ('rows','states','scores','actions')}
    initial=(Q//2,0)
    states=[initial]*297
    for j,idx in enumerate(data['events']):
        row=source[idx]
        state,out=step(states[j%297],row)
        check(list(out)==data['targetLogits'][j])
        states[j%297]=state
        for key,z in (('rows',row),('states',state),('scores',out)):
            streams[key].extend(struct.pack('<'+str(len(z))+'i',*z))
        streams['actions'].append(winner(out))
    # Counterfactual closure over admitted coefficient and input tuples.
    # These are numerical recombinations, not additional examples.
    states={initial}
    sizes=[]
    for _ in range(4):
        states={step(st,t)[0]for st in states for t in source}
        sizes.append(len(states))
        if len(states)>20000:break
    # Distinguish histories at the final depth by the vector of next decisions/scores
    # under one-step extensions from the same frozen 37-row alphabet.
    signatures=set()
    decisions=set()
    for st in states:
        sig=tuple(step(st,t)[1][0]for t in source)
        signatures.add(sig)
        decisions.add(tuple(winner(step(st,t)[1]) for t in source))
    check(math.gcd(k,Q)==1 and Q>10066330+c and (Q+1)**2>2**48)
    print(json.dumps(dict(sha256={k:hashlib.sha256(v).hexdigest()for k,v in streams.items()},states=sizes,
                          distinct_future_scores=len(signatures),distinct_future_decisions=len(decisions),
                          minimum_bits_full_domain=((Q+1)**2-1).bit_length()),separators=(',',':')))
if __name__=='__main__':main()
