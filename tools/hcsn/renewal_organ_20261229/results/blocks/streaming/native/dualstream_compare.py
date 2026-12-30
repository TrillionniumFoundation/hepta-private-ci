"""Build three independently pinned HIA v9 ports. Synthetic probes only."""
from pathlib import Path
from hashlib import sha256
import ctypes as C
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from dualstream import IN,OUT,build,Kernel,Stream,reference,INITIAL,wire,check
def run(deps,folder):
    folder=Path(folder);folder.mkdir(exist_ok=False)
    heads=['B','A','pair']
    paths=[folder/(h+'.so')for h in heads]
    pins=[build(deps,p,h)for p,h in zip(paths,heads)]
    kernels=[Kernel(p,s['elf'],h)for p,s,h in zip(paths,pins,heads)]
    seed=10133
    def take():
        nonlocal seed
        seed=(seed*1664525+1013904223)&0xffffffff
        return seed
    rows=[]
    for d in range(5):
        for push in ('uniform','fixed_sign'):
            state=INITIAL;miss=[0]*3;frames=[0]*3;flips=0;prev=None
            for n in range(512):
                words=tuple(take()>>22 for _ in range(4));v=take()>>31
                flips+=int(n>0 and prev!=v);prev=v;deltas=[]
                for i in range(40):
                    sign=1 if take()>>31 else -1
                    deltas.append(tuple(take()%(2*d+1)-d if push=='uniform' else d*sign for t in range(10)))
                exp,new=reference(words,v,state,deltas)
                for g,kernel in enumerate(kernels):
                    # The unguarded ABI is deliberately stressed outside the public recovery radius.
                    if d<=g+1:actual=kernel.frame(words,v,state,deltas)
                    else:
                        src=C.create_string_buffer(wire(words,v,state,deltas,4),IN.size)
                        dest=C.create_string_buffer(OUT.size)
                        check(kernel._fn(src,IN.size,dest,OUT.size)==0,'raw frame')
                        y=OUT.unpack(dest.raw);actual=(y[:4],tuple(zip(y[4::2],y[5::2])))
                    out,val=actual
                    check(new==val,'state drift')
                    e=0
                    for i,(_,a)in enumerate(val):
                        j,q=divmod(i,10)
                        obs=(out[j]>>q)&1
                        expected=((exp[j]>>q)&1)if g==0 else a<=(231,226,218,206)[j]if g==1 else 4*a-state[i][1]<=706
                        check(obs==expected,'decoder')
                        e+=obs^((words[j]>>q)&1)
                    if d<=g+1:check(e==0,'certified radius')
                    miss[g]+=e;frames[g]+=int(e!=0)
                state=new
            rows.append(dict(d=d,push=push,flips=flips,frames=512,bitErrors=miss,frameErrors=frames))
    saved=json.loads((HERE/'dualstream_check.json').read_text())
    check(saved['replay']==rows,'V8 differential')
    return dict(build=pins,replay=rows,equal_to_v8=True)
if __name__=='__main__':print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=1))
