"""Calibration stage without access to queries, choices, reference or edited model."""
from pathlib import Path
import sys,hashlib,json
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
import pizza_sem_guard as g
ROOT=Path(__file__).resolve().parent
PLAN='586cc243d3c331a533008e4dafe97785edbd4171ca460881f7c5e82e6445b80f'
INPUT='71754f3a115000d4538c3f3d919190ef4d2b23edfc04dbcdec87572d378770a5'
def data(v):return (json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def write(p,v):
    b=data(v)
    with p.open('xb')as f:f.write(b)
    return sha(b)
def read(p,pin):
    raw=p.read_bytes()
    if sha(raw)!=pin:raise ValueError('checksum '+p.name)
    return json.loads(raw)
def perturb(x,seed):
    v=x.copy()
    for slot in range(4):
        keys=sorted(k for k in v if k//18==slot and v[k])
        v[keys[(seed+slot)%len(keys)]]-=1
        v[slot*18+(seed+7*slot)%18]+=1
    return v
def mutation(book,lines):
    anchor,focus=g.histogram(lines)
    count=0;high=0
    for i,(word,(plain,basic,role,n,radius))in enumerate(sorted(book.items())):
        if not role:continue
        high+=int(radius>=3)
        for shift in range(3):
            f=i+shift*11
            x=perturb(focus[word],f)
            a={k:perturb(h,f+2*k+1)for k,h in anchor.items()}
            other=g.decision(x,a)
            if role!=other[1]:raise ValueError('bound failed to preserve basic gate')
            count+=1
    return dict(attempts=count,basic_changed=0,radius_at_least_three=high)
def main(d):
    fixed=read(ROOT/'pizza_sem_plan.json',PLAN)
    if fixed['guard']!=g.proof()or fixed['engine']['pizza_sem_guard.py']!=sha((ROOT/'pizza_sem_guard.py').read_bytes()):
        raise ValueError('witness changed')
    meta=read(d/'pizza_sem_input.json',INPUT)
    alltext={k:read(d/'blind'/(k+'.json'),v)for k,v in meta['histories'].items()}
    def contaminated(k,p):
        other='B'if k=='A'else'A'
        n=min(len(x)for x in alltext.values());j=p*n//100
        return alltext[k][j:n]+alltext[other][:j]
    books={k:g.learn(v)for k,v in alltext.items()}
    status={k:mutation(books[k],v)for k,v in alltext.items()}
    books['MIX']=g.learn(alltext['A']+alltext['B'])
    for p in (10,25,50,75):
        for k in ('A','B'):
            books[str(p)+k]=g.learn(contaminated(k,p))
    output=d/'output';output.mkdir()
    info=dict(plan=PLAN,source=sha(Path(__file__).read_bytes()),inputs=INPUT,mutation=status,
              summary={k:dict(n=len(v),nearest=sum(bool(q[0])for q in v.values()),basic=sum(bool(q[1])for q in v.values()),robust=sum(bool(q[2])for q in v.values()))for k,v in books.items()},
              pinned=write(output/'books.json',books))
    print(write(d/'pizza_sem_books.json',info),info['mutation'])
if __name__=='__main__':main(Path(sys.argv[1]))
