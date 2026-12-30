"""Audit Q24 plus one bit against independent control and state formulas."""
from pathlib import Path
from hashlib import sha256
import sys,json
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from chain_run import read_model,examples,Native,get,check,Q
from paired_build import ELF
from pair_reach import reach
from paired_emit import prove,paired,SLACK,FLAG

def exhaust(op,m,bounds,graph):
    table=np.array(m['transition'],dtype='<i8')
    cuts=np.array(m['prior_cuts'],dtype='<i8')
    w=np.array(bounds['q24_matrices'],dtype='<i8')
    history=sha256()
    count=0
    extras=set(map(tuple,graph["extras"]))
    def updates(r,s):
        nonlocal count
        packed=r+(s%2)*FLAG
        for o in range(2):
            row=np.column_stack((packed,np.full_like(r,o)))
            actual=op.run(row)
            A,B,C,D=w[2*(s>=41)+o].T
            f=((Q-r)*A+r*C+Q//2)//Q
            g=((Q-r)*B+r*D+Q//2)//Q
            q=(g*Q+(g+f)//2)//(g+f)
            dest=table[s,o]
            check(np.array_equal(actual[:,0],q+(dest%2)*FLAG))
            check(np.array_equal(actual[:,1],dest>=41))
            mismatch=dest!=np.searchsorted(cuts,q,side='right')
            for a,b in zip(q[mismatch],dest[mismatch]):check((int(a),int(b)) in extras)
            history.update(actual.tobytes())
            count+=len(r)
    for a in range(0,Q+1,16384):
        prior=np.arange(a,min(Q+1,a+16384),dtype='<i8')
        regimes=np.searchsorted(cuts,prior,side='right')
        v=op.run(np.column_stack([prior,np.full_like(prior,2)]))
        check(np.array_equal(v[:,0],prior+(regimes%2)*FLAG))
        check(np.array_equal(v[:,1],regimes>=41))
        history.update(v.tobytes())
        updates(prior,regimes)
    updates(*np.array(graph["extras"],dtype='<i8').T)
    check(count==2*graph["total"])
    # Compare the conservative initial decoder (analytical error alone) to reachability.
    candidates=[]
    rejected=0
    for i,t in enumerate(cuts):
        for r in range(t-SLACK,t+SLACK):
            alt=i+int(r<t)
            if (r,alt)not in extras:
                candidates.append((r,alt))
                check(op.call([[r+(alt%2)*FLAG,0]])[0]==1)
                rejected+=1
    check(rejected==2*SLACK*len(cuts)-len(extras))
    r,s=np.array(candidates,dtype='<i8').T
    misfit=0
    for o in range(2):
        A,B,C,D=w[2*(s>=41)+o].T
        f=((Q-r)*A+r*C+Q//2)//Q
        g=((Q-r)*B+r*D+Q//2)//Q
        q=(g*Q+(g+f)//2)//(g+f)
        dest=table[s,o]
        lo=np.searchsorted(cuts,q-SLACK,side='right')
        hi=np.searchsorted(cuts,q+SLACK,side='right')
        misfit+=int(np.count_nonzero((dest<lo)|(dest>hi)))
    check(misfit==1086)
    return dict(resets=Q+1,transitions=count,reachable=graph["total"],
                extra=len(extras),false_aliases_rejected=rejected,loose_decoder_outside=misfit,
                stream=history.hexdigest())

def main(path):
    model=read_model()
    code=(HERE/'bayes_paired.hepta').read_bytes()
    check(code==paired(model).encode())
    cert=prove(model)
    op=Native(path,ELF,'bayes_paired')
    invalid=[([],0),([0],0),([[0,0]],1),([[0,4]],0),([[Q+1,2]],0),([[Q+1,0]],0),([[FLAG+Q+1,1]],0),
             ([[FLAG,0]],0),([[0,3]],0),([[0,2],[2,3]],0),([[0,0],[1,1],[2,7]],0),
             ([[0,0]]*16385,0),([[(1<<64)-1,0]],0)]
    for x,e in invalid:check(op.call(x,e)[0]==1)
    tests=examples(op,model)
    doc,w=get()
    for t in doc['traces']:
        if t['type']!='H3_action_feedback':continue
        out=op.run([[t['init'],2]]+[[k%2,3] for k,_ in t['events']])
        check((out[1:,0]%FLAG).tolist()==[y for k,y in t['events']])
    for case in tests['adversarial']:
        raw=case['rows']
        case['posterior']=[r%FLAG for r,a in raw]
        case['parity']=[r//FLAG for r,a in raw]
        check(case['posterior'][1:]==[14458265,14060549])
    graph=reach(model)
    check(json.dumps(graph,indent=1,sort_keys=True)+"\n"==(HERE/"pair_reach.json").read_text())
    cases=exhaust(op,model,cert,graph)
    result=dict(elf_sha256=ELF,program_sha256=sha256(code).hexdigest(),certificate=cert,exhaust=cases,
                tests=tests,rejected=len(invalid),errors=0,calls=op.calls)
    print(json.dumps(result,indent=1,sort_keys=True))

if __name__=='__main__':main(Path(sys.argv[1])if len(sys.argv)>1 else HERE/'bayes_paired.b64')
