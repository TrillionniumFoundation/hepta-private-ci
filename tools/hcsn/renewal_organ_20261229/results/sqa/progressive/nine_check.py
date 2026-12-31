"""Independent prefix arithmetic reference and distinguishing experiments."""
import sys,itertools,json,tempfile
from pathlib import Path
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from prefix9 import Prefix9,need
import progress_check as pc

def unpack(row,m):
    r=1+row
    if m<1<<r:return r,m
    k=m.bit_length()-1
    return k,m^(1<<k)
def ref(row,m,s,dst):
    r=row+1
    k,hi=unpack(row,m)
    if s is not None:
        hi+=s<<k
        if k==8:hi>>=1
        else:k+=1
    v=hi>>(k-r)
    if not dst:return v,v,r,-1
    return (1<<k)+hi,v,k,hi if k==8 else -1
def examine(native):
    count=Counter();witness={}
    for role in (0,1):
        r=1+role;traces=set();reach=set()
        for m in range(512):
            k,hi=unpack(role,m)
            # From known cold, write the k bits in chronological order,
            # asking for demotion exactly when the r-th bit was written.
            z=256
            for t in range(k):
                z=native.update(role,z,(hi>>t)&1,target=int(t!=r-1))[0]
            if m>=(1<<r) and k==r:z=native.migrate(role,z,1)[0]
            need(z==m,'reach');reach.add(z)
            sig=[]
            for j in range(9-r):
                if j==0:z,v,d,h=native.migrate(role,z,1)
                else:z,v,d,h=native.update(role,z,0)
                # Exclude depth and output mode when proving the lower bound.
                sig.append((v,h))
            traces.add(tuple(sig))
            for target in (0,1):
                need(native.migrate(role,m,target)==ref(role,m,None,target),'migrate')
                count['migrations']+=1
                for b in (0,1):
                    expected=ref(role,m,b,target)
                    for err in itertools.product((-1,0,1),repeat=4):
                        need(native.update(role,m,b,err,target)==expected,'native step')
                        count['transitions']+=1
        need(len(reach)==512 and len(traces)==512-(1<<r),'prefix distinguishing')
        witness[['column','row'][role]]=dict(reachable=len(reach),distinguished=len(traces),
                 bits=(len(traces)-1).bit_length(),zero_writes=8-r)
    for i,(a,b)in enumerate([(0,1),(0,511),(0,1)]+[(-1,1)]*4+[(0,1),(0,1)]):
        for bad in [a-1,b+1,-(1<<63),(1<<63)-1]:
            data=[1,256,0,0,0,0,0,1,1];data[i]=bad
            need(native.raw(*data)==(0,0,0,0,1),'bad input')
            count['invalid']+=1
    # A corrupted but valid prefix code is not detectable at this width.
    need(native.migrate(1,256,1)[-1]==0 and native.migrate(1,257,1)[-1]==1,'storage alias')
    return dict(counts=count,trace=witness,valid_code_fault=[256,257])
def run(deps,src,regen,path=None):
    with tempfile.TemporaryDirectory(dir=HERE)as tmp:
        td=Path(tmp)
        pc.prepare(td,src,regen)
        native=Prefix9(deps,td,td)
        result=dict(build=native.build,exhaustive=examine(native),dependencies=pc.PINS)
        if path is not None:result.update(train=pc.actual(td,native,path,dense=True),input_sha256=pc.INPUT)
        return result
if __name__=='__main__':
    need(len(sys.argv)in(4,5),'DEPS SRC REGEN [TRAIN]')
    print(json.dumps(run(*map(lambda x:Path(x).resolve(),sys.argv[1:])),sort_keys=True,separators=(',',':')))
