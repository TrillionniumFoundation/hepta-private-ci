"""Native checks on explicit paired hidden trajectories. No observations or labels."""
from pathlib import Path
import sys,json,ctypes as C,subprocess,tempfile
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from bank_core import build
from tap_replay import load,require,ORIGIN,sha
def frame(f,v,words,noise,prev):
    x=(C.c_int64*489)();y=(C.c_int64*386)()
    x[:4]=words;x[4]=v
    for i in range(40):
        off=5+12*i
        x[off:off+2]=[48,253]if prev is None else prev[4+2*i:6+2*i]
        x[off+2:off+12]=sum(noise[i//10],[])
    x[486:489]=[1,0,0]if prev is None else prev[306:309]
    require(f(x,3912,y,3088)==0,'status')
    return list(y)
def collision(f,w):
    n=len(w['shared']);d=w['d']
    pre=[1023]*n+[0]*(4-n);p=None
    for v in w['startVersions']:p=frame(f,v,pre,[[[-d,-d]]*5]*4,p)
    streams=[]
    for q in (0,1):
        words=pre if q else [0]*4
        noise=[s[('zero','one')[q]]for s in w['shared']]+[[[0,0]]*5]*(4-n)
        z=frame(f,0,words,noise,p)
        for i in range(n*10):
            s=w['shared'][i//10]
            require(p[4+2*i:6+2*i]==s['p'] and z[4+2*i:6+2*i]==s['end'],'end state')
        streams.append(z)
    a,b=streams
    require(a[4:84]==b[4:84],'endpoints')
    return dict(d=d,prior_state_equal=True,end_state_equal=True,
                selected_equal=a[312:316]==b[312:316],recovered=a[312:316]==[0]*4 and b[312:316]==pre)
def beyond(f):
    pre=None
    for j in range(3):pre=frame(f,1,[1023,0,0,0],[[[-25,-25]]*5]*4,pre)
    require(pre[4:6]==[0,120],'start')
    n=[[[0,0]]*5 for _ in range(4)]
    n[0][0]=[15,-25]
    a=frame(f,0,[0,0,0,0],n,pre)
    n[0][0]=[-25,25]
    b=frame(f,0,[1023,0,0,0],n,pre)
    require(a==b,'complete output ambiguity')
    return dict(d=25,equal_output_words=len(a),distinct_inputs=True)
def main(deps,origin,bank):
    require(sha(Path(origin).read_bytes())==ORIGIN,'base')
    front=HERE/'frontier.json';proof=json.loads(front.read_bytes())
    receipt=json.loads((HERE/'tap_receipt.json').read_bytes())
    out=[]
    with tempfile.TemporaryDirectory(dir=HERE) as dd:
        root=Path(dd);path=root/'old.so'
        def checked(source,so,record):
            actual=build(deps,Path(source).read_text(),so)
            require(all(actual[k]==record[k]for k in ('source','compiler','core','object')),'machine')
            return load(so,actual['elf'])
        old=checked(origin,path,receipt['reference'])
        for w,r in zip(proof['witnesses'],[5,7,10,24],strict=True):
            src=root/f't{r}.hepta'
            subprocess.run(['node',HERE/'frontier_generate.cjs',bank,front,origin,str(r),src],
                           check=True,stdout=subprocess.DEVNULL)
            new=checked(src,root/f't{r}.so',receipt['heads'][str(r)]['build'])
            a,b=collision(old,w),collision(new,w)
            require(a['selected_equal'] and b['recovered'],'disambiguation')
            out.append(dict(radius=r,old=a,new=b))
        out.append(beyond(new))
    print(json.dumps(out,sort_keys=True,separators=(',',':')))
if __name__=='__main__':main(*sys.argv[1:])
