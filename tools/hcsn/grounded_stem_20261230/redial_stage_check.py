"""Check 64 prefixes after clean deployment. Only the parent harness may load a receipt."""
from pathlib import Path
from hashlib import sha256
import json,sys,subprocess,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
from redial_stage import stage,HERE
def need(q):
    if not q:
        raise ValueError("regression")
def prompt(i):
    n=(1,2,5,8)[i//2%4]
    history=[]
    for _ in range(n-1):
        history.extend([['customer','I need a room.'],['agent','Please continue.']])
    text='My pleasure. ' if i&16 else ''
    if i&8:
        text+='Anything else'+('?' if i&1 else '.')
    else:
        text+='Your ticket is confirmed.' if i&1 else 'I see.'
    return history+[['customer','Thanks.' if i&32 else 'Room for two.'],['agent',text]]

def digest(x):
    return sha256(json.dumps(x,separators=(',',':')).encode()).hexdigest()
def run(vm,weights,root):
    info=stage(vm,root)
    entry=root/'tools/hcsn/grounded_stem_20261230/redial_serve.py'
    cmd=[sys.executable,'-IB',str(entry),str(weights.resolve())]
    env=dict(PATH=os.defpath,TMPDIR=str(root),HOME=str(root),OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
    payload=json.dumps([prompt(i) for i in range(64)]).encode()
    out=subprocess.run(cmd,input=payload,env=env,cwd=root,capture_output=True,timeout=180)
    if out.returncode:
        raise ValueError(out.stderr.decode()[-900:])
    data=json.loads(out.stdout)
    docs=data.pop('outputs')
    ref=json.loads((HERE/'redial_persistent.json').read_bytes())
    a=[r['fixed8_q32'] for r in docs]
    b=[r['candidate_q32'] for r in docs]
    need(len(docs)==64 and [r['address'] for r in docs]==list(range(64)))
    need(data['weights']==ref['bank']['trained'] and digest(a)==ref['linked']['base'])
    need(not any(r['promoted'] for r in docs))
    Q=1<<32
    def one(q,n,x):
        cap=min(q,Q-q)//8
        return q+min(cap,max(-cap,(Q*x-n*q)//(16+n)))
    for old,pred,d in zip(a,b,ref['bank']['digits'],strict=True):
        n,x,y=[sum(d[i+j]*16**j for j in range(4)) for i in (0,4,8)]
        need([one(old[0],n,x),one(old[1],n,y)]==pred)
    return dict(stage=info,original=digest(a),candidate=digest(b),outputs=digest(docs),
        changed=sum(x!=y for x,y in zip(a,b)),prefixes=len(docs),receipt=data)
if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
