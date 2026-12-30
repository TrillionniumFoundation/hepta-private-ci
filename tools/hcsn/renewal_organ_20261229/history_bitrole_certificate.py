"""Check one-bit decision weights and print numerical stream digests. No model execution."""
from pathlib import Path
import json,struct,hashlib,itertools
W=((2,-2,-2,-1,-1,0),(1,0,0,0,0,2),(0,0,0,2,2,-2),(0,)*6)
Q=1<<24
def check(x):
    if not x: raise ValueError('growth check failed')
def step(bits):
    a,b,c,d,e=bits
    scores=tuple(sum(x*y for x,y in zip(row,(1,*bits))) for row in W)
    target=1 if e else 2 if c or d else 1 if a or b else 0
    check(sum(x==max(scores) for x in scores)==1 and scores.index(max(scores))==target)
    return target,scores
def certificate():
    # Integer affine rows with unique winners on the entire binary cube.
    for bits in itertools.product((0,1),repeat=5):
        step(bits)
    check(sum(x!=0 for row in W for x in row)==10)
    check(max(abs(x) for row in W for x in row)==2)
    # WAIT - OBSERVE on the slice with at least one risk bit set.
    # 'start' is the score gap at zero observation flags, no late flag.
    # |entry| <= 2 gives |start| <= 12, |slope| <= 4.
    gaps=[]
    for start,a,b,t in itertools.product(range(1,13),range(-4,5),range(-4,5),range(-4,5)):
        if start+a<=-1 and start+b<=-1 and start+a+b+t>=1:
            gaps.append((start,a,b,t))
    check(gaps==[(1,-2,-2,4)])
    # Consequently both risk slopes of this gap vanish and the bias gap is 1.
    # At zero flags ACT bias exceeds WAIT. Each risk column changes the winner.
    # Any single observation must move OBSERVE strictly above ACT.
    for a,w,o in itertools.product(range(-2,3),repeat=3):
        if w-o==1 and a>w:
            check(sum(x!=0 for x in (a,w,o))>=2)
            for x,y,z in itertools.product(range(-2,3),repeat=3):
                if y-z==-2 and o+z>a+x:
                    check(sum(t!=0 for t in (x,y,z))>=2)
    check(all(u==2 and v==-2 for u,v in itertools.product(range(-2,3),repeat=2) if u-v==4))
def main():
    certificate()
    doc=json.loads(Path(__file__).with_name('history_bitrole.json').read_bytes())
    rows=doc['rows']
    check(len(rows)==594 and doc['static_ceiling']==567)
    prior=[0]*297
    streams={k:bytearray() for k in ['flags','input','weights','scores','actions']}
    streams['weights'].extend(struct.pack('<24i',*(v*Q for r in W for v in r)))
    no_memory=0
    for i,(risk,unc,age,late,label) in enumerate(rows):
        j=i%297
        check(all(v in (0,1) for v in (risk,unc,age,late)))
        flags=(risk,unc,age,late)
        bits=(risk,prior[j],unc,age,late)
        choice,scores=step(bits)
        check(label==choice)
        no_memory+=step((risk,0,unc,age,late))[0]==label
        prior[j]=risk
        streams['flags'].extend(bytes(flags))
        streams['input'].extend(struct.pack('<6i',*(x*Q for x in (1,*bits))))
        streams['scores'].extend(struct.pack('<4i',*(x*Q for x in scores)))
        streams['actions'].append(choice)
    check(no_memory==567)
    print(json.dumps({k:hashlib.sha256(v).hexdigest() for k,v in streams.items()},sort_keys=True))
if __name__=='__main__':
    main()
