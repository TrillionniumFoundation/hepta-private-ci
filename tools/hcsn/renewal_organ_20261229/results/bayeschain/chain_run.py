"""Reconstruct the certificate and exercise the locked, freshly authored HIA export."""
import base64,ctypes as ct,hashlib,json,sys,tempfile
from fractions import Fraction as F
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from chain_table import get,compile_table,Q,check
from chain_build import ELF
from chain_emit import emit

def sha(data):return hashlib.sha256(data).hexdigest()

class Native:
    def __init__(self,path,expected,symbol):
        data=path.read_bytes()
        if path.suffix=='.b64':data=base64.b64decode(data,validate=True)
        check(sha(data)==expected)
        with tempfile.TemporaryDirectory()as temp:
            so=Path(temp)/(symbol+'.so')
            so.write_bytes(data)
            self.lib=ct.CDLL(str(so))
        self.fn=getattr(self.lib,symbol)
        self.fn.argtypes=[ct.c_void_p,ct.c_size_t]*2
        self.fn.restype=ct.c_uint64
        self.calls=0
    def call(self,rows,extra=0):
        inp=np.ascontiguousarray(rows,dtype='<u8')
        out=np.zeros_like(inp)
        self.calls+=1
        status=self.fn(inp.ctypes.data,inp.nbytes,out.ctypes.data,out.nbytes-extra)
        return int(status),out
    def run(self,rows):
        code,out=self.call(rows)
        check(code==0)
        return out

def reference(w):
    # Independent integer arithmetic: use joint, unnormalised masses throughout.
    # Every stored coefficient is binary64, so denominators are powers of two.
    d=max(x.denominator for row in w for x in row)
    check(all((x*d).denominator==1 for row in w for x in row))
    return [[int(x*d) for x in row] for row in w]

def truth(r,observations,T,matrices):
    a,b=Q-r,r
    def action(a,b):return int(T.denominator*b>T.numerator*(a+b))
    acts=[action(a,b)]
    for o in observations:
        A,B,C,D=matrices[2*acts[-1]+o]
        a,b=a*A+b*C,a*B+b*D
        acts.append(action(a,b))
    return acts

def read_model():
    model=compile_table()
    check(json.dumps(model,indent=1,sort_keys=True)+'\n'==(HERE/'chain_table.json').read_text())
    return model

def examples(op,m):
    doc,w=get()
    T=F(m['threshold'])
    R=reference(w)
    count=length=0
    for trace in doc['traces']:
        if trace['type']!='H3_action_feedback':continue
        obs=[k%2 for k,y in trace['events']]
        r=trace['init']
        rows=[[r,2]]+[[o,3] for o in obs]
        got=op.run(rows)[:,1].tolist()
        check(got==truth(r,obs,T,R))
        check(got[:-1]==[k//2 for k,y in trace['events']])
        count+=1
        length+=len(obs)
    check((count,length)==(8,1024))
    examples=[]
    for r,obs in [(7702711,[1,1]),(7702712,[1,1])]:
        out=op.run([[r,2]]+[[o,3]for o in obs])
        check(out[:,1].tolist()==truth(r,obs,T,R))
        examples.append(dict(initial=r,observations=obs,rows=out.tolist()))
    check([x['rows'][-1][1] for x in examples]==[0,1])
    word=m['distinguish']['longest']
    obs=list(map(int,word['observations']))
    longest=[]
    for i in word['pair']:
        r=m['prior_cuts'][i-1] if i else 0
        out=op.run([[r,2]]+[[o,3]for o in obs])
        check(out[:,1].tolist()==truth(r,obs,T,R))
        longest.append(out[:,1].tolist())
    check(longest[0][:-1]==longest[1][:-1] and longest[0][-1]!=longest[1][-1])
    # Test all 8-bit observation tapes from a representative of every initial class.
    ctrl=[]
    expected=[]
    for r in [0]+m['prior_cuts']:
        for word in range(256):
            obs=[(word>>k)&1 for k in range(8)]
            ctrl.append([r,2])
            ctrl.extend([o,3] for o in obs)
            expected.extend(truth(r,obs,T,R))
    for i in range(0,len(ctrl),16200):
        check(op.run(ctrl[i:i+16200])[:,1].tolist()==expected[i:i+16200])
    return dict(archive_traces=count,archive_steps=length,adversarial=examples,
        longest_pair_choices=longest,tapes=len(ctrl)//9,tape_checks=len(ctrl))

def exhaust(op,m):
    cuts=np.asarray(m['prior_cuts'],dtype='<u8')
    history=hashlib.sha256()
    for a in range(0,Q+1,16384):
        prior=np.arange(a,min(Q+1,a+16384),dtype='<u8')
        p=np.column_stack([prior,np.full_like(prior,2)])
        got=op.run(p)
        states=np.searchsorted(cuts,prior,side='right')
        check(np.array_equal(got[:,0],states))
        check(np.array_equal(got[:,1],prior>=cuts[40]))
        history.update(got.tobytes())
    rows=[[s,o]for s in range(43) for o in range(2)]
    targets=[m['transition'][s][o]for s,o in rows]
    expect=[[u,m['action'][u]]for u in targets]
    check(op.run(rows).tolist()==expect)
    pairs=[]
    for s,o in rows:
        pairs.extend([[([0]+m['prior_cuts'])[s],2],[o,3]])
    check(op.run(pairs)[1::2].tolist()==expect)
    return dict(initial=Q+1,transition=len(rows),feedback=len(rows),initial_sha256=history.hexdigest())

def main(path):
    m=read_model()
    code=(HERE/'bayes_dfa.hepta').read_bytes()
    check(code==emit(m).encode())
    op=Native(path,ELF,'bayes_dfa')
    invalid=[([],0),([0],0),([[0,0]],1),([[0,4]],0),([[Q+1,2]],0),([[43,0]],0),([[43,1]],0),
        ([[1,3]],0),([[0,2],[2,3]],0),([[0,0],[1,1],[2,7]],0),([[0,0]]*16385,0),([[(1<<64)-1,0]],0)]
    for v,extra in invalid:check(op.call(v,extra)[0]==1)
    cases=exhaust(op,m)
    tests=examples(op,m)
    out=dict(elf_sha256=ELF,program_sha256=sha(code),cases=cases,tests=tests,rejected=len(invalid),errors=0,calls=op.calls)
    print(json.dumps(out,indent=1,sort_keys=True))

if __name__=='__main__':main(Path(sys.argv[1])if len(sys.argv)>1 else HERE/'bayes_dfa.b64')
