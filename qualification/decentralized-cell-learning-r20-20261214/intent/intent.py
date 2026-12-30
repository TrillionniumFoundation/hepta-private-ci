"""First user utterance -> 3-bit message -> frozen HIA device interpreter in a simulator."""
from pathlib import Path
import sys, argparse, hashlib, re, json, tempfile
from collections import Counter
from itertools import product
HERE=Path(__file__).resolve().parent
T=HERE.parent/'telecom'
sys.path.insert(0,str(T))
import run
import numpy as np
from world import Suite, M, fetch
from stage import device
from shift import SETS, inject
from lower import compiler

GOALS=list(product(('service','data','mms'),(False,True)))
K=512

def first(dialogue):
    if len(dialogue)<2 or dialogue[0]['role']!='assistant':
        return ''
    turn=dialogue[1]
    if turn['role']!='user' or turn.get('tool_calls') or not isinstance(turn.get('content'),str):
        return ''
    return ' '.join(turn['content'].lower().split())

def encode(text):
    row=np.zeros(K+1,dtype=np.int64)
    forms=['w'+w for w in re.findall('[a-z]+',text)]
    forms+=['g'+text[i:i+4] for i in range(len(text)-3)]
    for f in set(forms):
        b=hashlib.blake2s(f.encode(),digest_size=2).digest()
        row[int.from_bytes(b,'little')%K]=1
    row[-1]=1
    return row

def keyword(text):
    flag=bool(re.search(r'abroad|roaming|international|overseas|another country|out of the country',text))
    role='mms' if re.search(r'mms|picture|photo|multimedia|image',text) else (
           'data' if re.search(r'data|internet|slow|browser|browse|web',text) else 'service')
    return GOALS.index((role,flag))

def panel(s):
    rows=[]
    groups=s.groups['train']+s.groups['test']
    for j,p in enumerate(sorted(k for k in M if '/results/' in k)):
        for rec in json.loads(fetch(s.repo,p))['simulations']:
            k=rec['task_id']
            i=groups.index(k)
            rows.append((first(rec['messages']),i,j,GOALS.index(s.goal(k))))
    assert Counter((i,j) for _,i,j,_ in rows)==Counter({(i,j):4 for i in range(114) for j in range(4)})
    x,i,j,y=zip(*rows)
    return list(x),np.array(i),np.array(j),np.array(y)

def fit(x,y,source,train):
    # Separate the semantic label from the location flag. The two logits
    # for location are independent of the three-class goal decision.
    target=np.column_stack([np.eye(3,dtype=np.int64)[y//2],np.eye(2,dtype=np.int64)[y%2]])
    def moment(mask):
        return x[mask].T@x[mask],x[mask].T@target[mask]
    local=[moment(train&(source==j)) for j in range(4)]
    g,t=map(sum,zip(*local))
    assert all(np.array_equal(a,b) for a,b in zip((g,t),moment(train)))
    def solve(g,t):
        w=np.linalg.solve(g+32*np.eye(K+1),t)
        return np.rint(w*2**24).astype('<i4')
    full=solve(g,t)
    owners=[solve(a,b) for a,b in local]
    leave=[solve(g-a,t-b) for a,b in local]
    for j,w in enumerate(leave):
        assert np.array_equal(w,solve(*moment(train&(source!=j))))
    return full,owners,leave

def predict(x,w):
    z=x@w
    return z[:,:3].argmax(1)*2+z[:,3:].argmax(1)

def table(s,fn):
    result=[]
    for k in s.groups['test']:
        goal=s.goal(k)
        arms=[]
        for indexes in ((),SETS[goal[0]]):
            outputs=[]
            for msg in GOALS:
                w=inject(s,k,indexes)
                seq,n=device(w,msg,fn)
                success=int(s.score(w,k))
                other=len(set(seq)-set(run.reference(s,k)))
                outputs.append([success,success*int(other==0),len(seq),other,n])
            arms.append(outputs)
        result.append(arms)
    return np.array(result,dtype=np.int32)

def experiment(s,fn,sha):
    text,i,j,y=panel(s)
    x=np.stack([encode(v) for v in text])
    train=i<74
    w,each,less=fit(x,y,j,train)
    xt,idx,src,truth=x[~train],i[~train]-74,j[~train],y[~train]
    ref=predict(xt,w)
    arms={'truth':truth,'keywords':np.array([keyword(v) for v,m in zip(text,train) if not m]),
        'ridge':ref,'miswire':np.random.default_rng(7117).permutation(ref),
        'leave_source':np.array([predict(xt,b) for b in less])[src,np.arange(len(src))]}
    for k in range(6):arms['constant'+str(k)]=np.full_like(ref,k)
    for k,b in enumerate(each):arms['only'+str(k)]=predict(xt,b)
    outcomes=table(s,fn)
    names=['success','clean','writes','extra','reads']
    result=dict(machine=sha,no_message=sum(not v for v in text),train=int(sum(train)),
        test=len(xt),fit_sha256=hashlib.sha256(w.tobytes()).hexdigest(),
        label_order=GOALS,overlap={},arms={},n_tasks=len(outcomes))
    for key,f in [('text',lambda u:u),('encoding',lambda u:encode(u).tobytes())]:
        used={f(v) for v,inc in zip(text,train) if inc}
        result['overlap'][key]=sum(f(v) in used for v,inc in zip(text,train) if not inc)
    for k,msg in arms.items():
        a=outcomes[idx,:,msg,:]
        z=dict(intent=int(sum(msg//2==truth//2)),region=int(sum(msg%2==truth%2)),both=int(sum(msg==truth)))
        for col,label in enumerate(['original','joint']):
            summary=dict(zip(names,map(int,a[:,col].sum(0))))
            summary['clean_by_task']=[int(sum(a[idx==h,col,1])) for h in range(40)]
            z[label]=summary
        result['arms'][k]=z
    for col in ('original','joint'):
        assert result['arms']['truth'][col]['clean']==400
    return result,w,outcomes

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('tau')
    p.add_argument('hepta')
    p.add_argument('out',type=Path)
    a=p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        b=Path(tmp)
        fn,sha=compiler(a.hepta,b)(b/'merged.so',(T/'evidence/merged.hia').read_bytes())
        r,w,outcomes=experiment(Suite(a.tau),fn,sha)
    a.out.mkdir(exist_ok=False)
    for key,obj in (('results',r),('weights',w.tolist()),('table',outcomes.tolist())):
        (a.out/(key+'.json')).write_text(json.dumps(obj,sort_keys=True,indent=2 if key=='results' else None)+'\n')
    for k,b in r['arms'].items():
        print(k,*[b[v] for v in ('intent','region','both')],b['original']['clean'],b['joint']['clean'],b['joint']['extra'])
    print(r['overlap'])
