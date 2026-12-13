from pathlib import Path
import sys,tempfile,hashlib
p=Path(__file__).resolve().parent
sys.path.insert(0,str(p.parent/'hia'))
import kernel
v=(0,100)
kernel.kernels.clear()
def equation(c,s,a,l,p,q):
    return a('add',60000,a('sub',a('mul',68,a('mul',a('sub',100,p),q)),a('mul',600,p)))
kernel.port('rescue',dict(prior=v,recall=v),False,equation,lambda p,q:60000+68*(100-p)*q-600*p)
def find(path):
    with tempfile.TemporaryDirectory()as t:
        op=kernel.build(Path(t),p)['rescue']
        for a in range(101):
            for b in range(101):assert op(a,b)==60000+68*(100-a)*b-600*a
        table=[list(map(int,x.split()))for x in path.read_text().splitlines()]
        assert [i for i,a,b in table]==list(range(1,97))and all(0<=a<=100 and 0<=b<=100 for i,a,b in table)
        out=[]
        for start in range(0,96,12):
            take=sorted(table[start:start+12],key=lambda r:-op(*r[1:]))[:4]
            out.extend(sorted(i for i,a,b in take))
        return out
if __name__=='__main__':
    root=Path(sys.argv[1])
    x=' '.join(map(str,find(root/'preview.scores')))+'\n'
    if (root/'hia.ids').exists():assert x==(root/'hia.ids').read_text()
    else:(root/'hia.ids').write_text(x)
    print(hashlib.sha256(x.encode()).hexdigest())
