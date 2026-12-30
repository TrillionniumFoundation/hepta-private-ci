"""Compare two independently checked native HIA programs to the signed Q24 rule."""
import ctypes,hashlib,json,platform,random,sys,os,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_trace as trace
import temporal_decode as td
import hia_q38 as h
from av_cells import check
PINS={"temporal02.so":"d95e32773f24776e57e619497fcf4c37a70d84d2bcb695a02694caeba31a36b9","temporal03.so":"f2f498278667b36603a4892e2b412b96cf721f3e47b40afe227be2c186e9be79"}
Q=1<<24
T=1500000
D=1<<22
LIMIT=6000002*D

class Pair:
    def __init__(self):
        check((sys.platform,platform.machine())==('linux','x86_64'),'Linux x86-64 required')
        self.home=tempfile.TemporaryDirectory()
        self.functions=[]
        self.calls=0
        self.digest=hashlib.sha256()
        for n,d in PINS.items():
            data=(ROOT/n).read_bytes()
            check(hashlib.sha256(data).hexdigest()==d,'wrong native module')
            p=Path(self.home.name)/n
            p.write_bytes(data)
            f=ctypes.CDLL(str(p)).temporal_lane
            f.argtypes=(ctypes.c_uint64,ctypes.c_uint64)
            f.restype=ctypes.c_uint64
            self.functions.append(f)
    def lane(self,x,y):
        check(type(x) is type(y) is int and 0<=x<=Q and 0<=y<=Q,'bounds')
        left,right=[f(x,y) for f in self.functions]
        check(left==right==T*Q+(T+1)*y-T*x,'HIA mismatch')
        self.calls+=1
        self.digest.update(x.to_bytes(4,'big')+y.to_bytes(4,'big')+left.to_bytes(8,'big'))
        return right
    def decide(self,x,y,elapsed,**options):
        check(len(x)==len(y)==8 and options==dict(complete=True) and elapsed>=1,'single event only')
        # Threshold on the unrounded numerator is identical to floor division then threshold.
        chosen=[i for i,(a,b) in enumerate(zip(x,y,strict=True)) if self.lane(a,b)>=LIMIT]
        return chosen[0] if len(chosen)==1 else None

class Twin(td.Head):
    def __init__(self,pair):
        super().__init__()
        self.engine=h.CarryNative()
        self.pair=pair
    def decide(self,x,y,dt,**kw):
        decision=self.pair.decide(x,y,dt,complete=True)
        ref=super().decide(x,y,dt,**kw)
        check(ref['instant']==decision,'integer/readout paths')
        if kw.get('complete'):
            ref['decision']=decision
        return ref

def run(kit,projector,cell):
    pair=Pair()
    rng=random.Random(735091)
    for x in (0,1,2,3,Q//2-1,Q//2,Q//2+1,Q-1,Q):
        for y in (0,1,2,3,Q//2-1,Q//2,Q//2+1,Q-1,Q):
            pair.lane(x,y)
    for _ in range(65536):
        pair.lane(rng.randrange(Q+1),rng.randrange(Q+1))
    numeric=pair.calls
    groups=trace.recover_groups(kit,projector)
    head=Twin(pair)
    records=json.loads((ROOT/'results/av_trace.json').read_bytes())
    check(hashlib.sha256((ROOT/'av_trace.rs').read_bytes()).hexdigest()==records['source'],'trace')
    for trial in records['trials']:
        actual=trace.test(groups,cell,trial['interval_us'],head)
        check(actual==trial,'task result')
    check(head.engine.calls==records['h_calls'] and pair.calls-numeric==8*head.engine.calls,'calls')
    return dict(binaries=PINS,calls_each=pair.calls,numeric=numeric,task_lanes=pair.calls-numeric,
                digest=pair.digest.hexdigest(),service_actions=0)

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        os.environ['XDG_RUNTIME_DIR']=tmp
        print(json.dumps(run(*(Path(p).resolve() for p in sys.argv[1:])),indent=2,sort_keys=True))
