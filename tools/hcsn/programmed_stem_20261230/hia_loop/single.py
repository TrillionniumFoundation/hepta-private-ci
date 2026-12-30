"""One-HIA-primitive basis. This is a second, explicit lowering, not a native compiler."""
from hashlib import sha256
from pathlib import Path
import json
import sys
if __package__ in (None,''):
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from hia_loop.native_loop import Decoder,eq,strict,require,load,K

Q = 1<<24
S = 1<<48


def add(g,x,y):
    return g(S,g(g(S,x),y))


def widen(g,x,bits):
    for _ in range(bits):
        x = add(g,x,x)
    return x


def by_k(g,x):
    return add(g,x,widen(g,x,10))


def mask(g,expanded,x):
    return g(x,g(Q,expanded))


def replace(g,expanded,new,old):
    return add(g,g(old,expanded),mask(g,expanded,new))


def run(ops,n,hits):
    from loop_field.network import tape
    g = ops.gate
    positions = range(n+1)
    d,a,i = [1]+[0]*n,[0]*(n+1),[0]*(n+1)
    targets = [0]*(n+1)
    cursor = n
    trace = []
    for x,b,w,hit,tag,rev in tape(n,hits).tolist():
        phase = widen(g,rev,24)
        t = add(g,b,mask(g,phase,cursor))
        source = old = pointer = emitted = 0
        for j in positions:
            source_mask = widen(g,eq(g,j,x),24)
            z = widen(g,eq(g,j,t),24)
            targets[j] = z
            source = add(g,source,mask(g,source_mask,d[j]))
            old = add(g,old,mask(g,z,d[j]))
            pointer = add(g,pointer,mask(g,z,a[j]))
            emitted = add(g,emitted,mask(g,z,i[j]))
        plus = add(g,source,by_k(g,add(g,b,w)))
        minus = add(g,by_k(g,add(g,x,1)),add(g,widen(g,by_k(g,hit),3),hit))
        offer = g(plus,minus)
        update = widen(g,strict(g,offer,old),24)
        for j in positions:
            write = mask(g,update,targets[j])
            d[j] = replace(g,write,offer,d[j])
            a[j] = replace(g,write,x,a[j])
            i[j] = replace(g,write,tag,i[j])
        cursor = replace(g,phase,pointer,cursor)
        pulse = mask(g,phase,emitted)
        trace.append(d+a+i+[cursor,pulse])
    return trace


def check():
    kernel = Decoder()
    only = load()
    from loop_field import Interval as H
    cases = [
        (0,[]),(1,[H(0,1,10)]),(2,[H(0,2,10),H(0,1,11)]),
        (3,[H(1,3,13),H(0,3,16),H(0,1,16),H(0,2,10)]),
        (5,[]),(6,[H(0,6,10),H(1,3,16),H(3,5,14)]),
        (8,[H(i,j,10+(5*i+j)%7) for i in range(8) for j in range(i+1,9)]),
        (12,[H(0,12,10)]+[H(i,i+1,16) for i in reversed(range(12))]),
    ]
    steps = words = 0
    traces = sha256()
    for n,h in cases:
        probe = run(only,n,h)
        _,reference = kernel.run(n,h,collect=True)
        require(probe==reference.tolist(),'one-gate mismatch')
        traces.update(reference.astype('<i8',copy=False).tobytes())
        steps += len(probe)
        words += reference.size
    require(only.calls['mass']==0,'unexpected multiply')
    return dict(totals=dict(examples=len(cases),steps=steps,registers=words),
                one_gate_native=only.calls,two_gate_native=kernel.ops.calls,
                trace_sha256=traces.hexdigest())


if __name__=='__main__':
    print(json.dumps(check(),sort_keys=True,indent=1))
