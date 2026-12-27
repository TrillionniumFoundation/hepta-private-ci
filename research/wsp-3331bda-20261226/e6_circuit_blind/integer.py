"""Real-network score separation using dyadic outward bounds and shifted bins."""
from fractions import Fraction as F
from itertools import product
from functools import lru_cache
from pathlib import Path
import subprocess,tempfile
import decode
from decode import np

S=49
U=1<<S
COST=100000
HERE=Path(__file__).resolve().parent


@lru_cache(maxsize=1)
def anchors():
    out=[]
    P=1<<122
    for n in range((4<<12)+1):
        a=b=n<<(122-12-35)
        a-=(a**3+3*P*P-1)//(3*P*P)
        for _ in range(35):
            a=(2*a*P*P)//(P*P+a*a)
            b=-((-2*b*P*P)//(P*P+b*b))
        mid=round(F((a+b)*U,2*P))
        assert (mid-1)*P<=a*U<=b*U<=(mid+1)*P
        out.append(mid)
    return ' '.join(map(str,out))+'\n'


def build(folder):
    exe=Path(folder)/'all'
    subprocess.run(['g++','-O3','-std=c++17','-Wall','-Wextra','-Werror',
                   '-fsanitize=undefined','-fno-sanitize-recover=all',
                   str(HERE/'exact.cpp'),'-o',str(exe)],check=True)
    return exe


def cover(values,bits):
    # If the exact values can share a quantization bin, then at least one of
    # these eight half-cell shifts also places their centers in a common cell.
    w=2*COST+(1<<(S-bits))+1
    for shift in product((0,w),repeat=3):
        keys=(values+shift)//(2*w)
        v=np.ascontiguousarray(keys).view('V24').reshape(-1)
        if len(np.unique(v))<len(v):return False
    return True


def certify(exe,tensors,bus,controls):
    data=[]
    blocks=[bus,*decode.unpack(tensors)]
    for z,b in zip(blocks,(1,1,1,.5,1),strict=True):
        assert np.max(abs(z))<=b
        for v in z.flat:data.append(round(U*F(v)))
    text=anchors()+' '.join(map(str,[*data,len(decode.CROSS),*decode.CROSS.flat]))+'\n'
    raw=subprocess.run([str(exe)],input=text.encode(),stdout=subprocess.PIPE,check=True).stdout
    values=np.frombuffer(raw,dtype='=i8').reshape(len(decode.CROSS),3,8)
    energy=[]
    # Avoid 128-bit multiplication in Python vectors by exact object integers.
    squares=np.asarray((values.astype(object)**2)>>S,dtype=np.int64)
    for j,(p,state)in enumerate(controls):
        active=decode.legal(p,state)
        z=2*squares[:,j,4+decode.ROUTES[:,3]]
        for a in active:z+=squares[:,j,decode.ROUTES[:,a]]
        energy.append(z.reshape(-1))
    packed=np.column_stack(energy)
    orientation=int(np.min(abs(values[:,-1,4:])))
    assert orientation>3000 and max(packed.flat)<2**58
    width=next((b for b in range(18,37)if cover(packed,b)),None)
    if width is not None:assert cover(packed,width)
    return dict(min_proved_in_18_to_36=width,proved_24=cover(packed,24),
                min_terminal_abs_lower=(orientation-3000)/U,rows=len(packed),
                min_orientation_units=orientation),packed,values[:,-1,4+decode.ROUTES[:,3]].reshape(-1)


if __name__=='__main__':
    from harness import probes,load,anonymize,record,actor
    controls=probes()[0]
    cfg,_=load('e6')
    t,g,c,d=anonymize(cfg,0)
    b,y,bit=record(actor(cfg),controls,d['bus'])
    with tempfile.TemporaryDirectory(dir=HERE) as folder:
        report,packed,signed=certify(build(folder),t,b,controls)
        print(report)
