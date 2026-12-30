"""Run only the pinned HIA V9 graph on synthetic integer probes."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

MANIFEST='36bd0fbede185258591a3f4e38038729dd88c084b7f0074f9b0cdfcba8a7ba48'
PROGRAM='ca93b05d2193dafde7d430cfd00957d050909a1e37988daa0b1d0b44bee2331b'
S=(10,11,3,8,5,9,1,4,6,8,1,4,2,5,1,2)


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def get(root,path):
    raw=(root/'hia-vm-sources.sha256').read_bytes()
    check(sha256(raw).hexdigest()==MANIFEST,'manifest')
    pins=dict(line.split('  ')[::-1] for line in raw.decode().splitlines())
    check(len(pins)==26,'source count')
    for name,pin in pins.items():
        check(sha256((root/name).read_bytes()).hexdigest()==pin,'source '+name)
    for k in list(os.environ):
        if k.startswith('HEPTA_HIA_'):
            del os.environ[k]
    sys.path.insert(0,str(root))
    from hepta import hia_program as vm
    data=path.read_bytes()
    check(sha256(data).hexdigest()==PROGRAM,'document')
    p=vm.verify_program(data)
    check(p.canonical_bytes==data and p.sha256==PROGRAM,'canonical bytes')
    return p,vm,pins


def digits(n):
    return [(n//13**j)%13 for j in range(5)]


def pack(d):
    return [v for i,s in enumerate(S) for v in [s,12-s,*digits(d[2*i]),*digits(d[2*i+1])]]


def proposal(c,closed,future,d):
    after=d.copy()
    out=[c]
    for h in (0,1):
        i=h*8+c
        a,b=S[i]+d[2*i],12-S[i]+d[2*i+1]
        out+=[a,b,a+b,(a<<32)//(a+b)]
        if closed:
            after[2*i+int(future<(3 if h else 1))]+=1
    for k in (2*c,2*c+16):
        out+=digits(after[k])+digits(after[k+1])
    return after,out


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('root',type=Path)
    ap.add_argument('program',type=Path)
    args=ap.parse_args()
    root=args.root.resolve()
    p,vm,pins=get(root,args.program)
    hist=Counter()
    seen=[]
    def run(tag,values,expected=None,reason=None,limit=1379):
        try:
            r=vm.execute_program(p,'step',values,max_steps=limit)
        except Exception as e:
            check(reason is not None and getattr(e,'code',None)==reason,tag+' '+repr(e))
            report=getattr(e,'report',None)
            state=report['status'] if report else 'rejected'
            check((reason,state) in {('bounds','trapped'),('steps','budget_exceeded'),
                                      ('E_HIA_INPUT','rejected')},'refusal')
            hist[state]+=1
            seen.append([tag,values,state,reason,report['steps'] if report else None])
            return
        check(reason is None and r['status']=='returned' and r['steps']==1379 and
              r['word_bits']==64 and r['program_sha256']==PROGRAM and
              r['claims']['finite_core_execution'] and r['values']==expected,tag)
        hist[r['status']]+=1
        seen.append([tag,values,r['status'],r['values'],r['steps']])

    zero=[0]*32
    for c in range(8):
        bits=[c>>2,(c>>1)&1,c&1]
        d=zero.copy()
        for trial,(closed,future) in enumerate([(0,0),(1,0),(1,1),(1,2),(1,3),(1,2147483647),(0,0)]):
            after,expected=proposal(c,closed,future,d)
            run('ctx%d.%d'%(c,trial),bits+[closed,future]+pack(d),expected)
            d=after
    for n in [12,168,2196,28560,65535,65536]:
        for future in [0,3]:
            d=zero.copy()
            i=int(future==0)
            d[i]=d[16+i]=n
            argv=[0,0,0,1,future]+pack(d)
            after,expected=proposal(0,1,future,d)
            run('boundary%d.%d'%(n,future),argv,expected,reason='bounds' if n==65536 else None)
    x=[0]*5+pack(zero)
    for i,v in [(0,-1),(1,2),(3,2),(4,1),(5,0),(6,11),(7,13),(7,1),(196,-1)]:
        a=x.copy()
        a[i]=v
        run('bounds%d.%s'%(i,v),a,reason='bounds')
    over=x.copy()
    over[7:12]=digits(65537)
    over[103:108]=digits(65537)
    run('unrepresentable delta',over,reason='bounds')
    rev=x.copy()
    rev[12]=rev[103]=1
    run('nested labels',rev,reason='bounds')
    run('boolean',[True]+x[1:],reason='E_HIA_INPUT')
    run('arity',x[:-1],reason='E_HIA_INPUT')
    run('fuel',x,reason='steps',limit=1378)
    loaded=[]
    for name,mod in list(sys.modules.items()):
        if name=='hepta' or name.startswith('hepta.'):
            path=Path(mod.__file__).resolve().relative_to(root).as_posix()
            check(path in pins,'unknown source')
            loaded.append(path)
    encoded=json.dumps(seen,separators=(',',':')).encode('ascii')
    print(json.dumps(dict(manifest=MANIFEST,program=PROGRAM,sha256=sha256(encoded).hexdigest(),
        loaded=sorted(loaded),count=len(seen),histogram=hist,steps_per_success=1379,
        inputs=197,outputs=29,real_data=False,full_network=False),sort_keys=True))


if __name__=='__main__':
    main()
