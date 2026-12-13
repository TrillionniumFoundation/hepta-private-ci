import json,sys,csv,hashlib
from pathlib import Path
p=Path(__file__).resolve().parent
sys.path.insert(0,str(p.parent/'retention'))
import feed
def plan():
    import struct
    r=[(x,y,z)for x,y,z in struct.iter_unpack('>HBB',(p.parent/'retention/incumbent.bin').read_bytes())]
    names=[x['label']for x in csv.DictReader((p.parent/'retention/classes.csv').open())if x['label']!='oos'];names.sort()
    act=feed.actions([(k,names[a],names[b])for k,a,b in r])
    x=[list(map(int,v))for v in list(csv.reader((p/'support.csv').open()))[1:]]
    lift={i for i,u,v,f in x if u+v>=3}
    assert len(lift)==35 and all(act[i]==1 for i in lift)
    demote=set(sorted((i for i,x in enumerate(act)if x==2),key=lambda i:r[i][0])[:len(lift)])
    for i in demote:act[i]=1
    for i in lift:act[i]=2
    a={i for i,x in enumerate(act)if x==1};b=[i for i,x in enumerate(act)if x==2]
    assert len(a)==394 and len(b)==549
    return a,b
def grade():
    from verify import batches
    from collections import Counter
    a,b=plan()
    _,n,r,o,_,_=batches(p.parent/'retention');count=Counter(t for t,_,_ in o)
    for f in ('active1.txt','active2.txt'):
        if not (p/f).exists():continue
        rows=[x.split()for x in (p/f).read_text().splitlines()if x.strip()]
        keep={int(i):n.index(v)for i,v in rows}
        assert len(rows)==len(keep)and all(1<=i<=549 and v<150 for i,v in keep.items())
        errors=Counter(o[i][0]for i in a|{v for j,v in enumerate(b,1)if j not in keep})
        over={n[i]:errors[i]for i in range(150)if 10*errors[i]>count[i]}
        print(f,len(keep),1000-errors[150],sum(errors[i]for i in range(150)),over,'ok' if errors[150]>=752 and not over else 'no')
if __name__=='__main__':
    if len(sys.argv)>1:
        xs=feed.read(sys.argv[1],'test');a,b=plan()
        text=''.join(f'{j} {xs[i]}\n'for j,i in enumerate(b,1))
        Path(sys.argv[2]).write_text(text)
        print(hashlib.sha256(text.encode()).hexdigest())
    else:grade()
