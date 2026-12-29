"""Shared verifier and algebra. No mutable state is shared across the four children."""
from pathlib import Path
import ctypes as ct
import hashlib,json,struct,sys,tempfile
import numpy as np
ROOT=Path(__file__).resolve().parent
HOL=ROOT.with_name('causal_motion_holdout_20261229')
SUB=ROOT.with_name('causal_subpixel_20261229')
MOTION=ROOT.with_name('causal_motion_eval_20261229')
sys.path[:0]=[str(HOL),str(SUB)]
from retrieve import require,sha,canonical
import retrieve as fetch
import subpixel as sub
from subpixel import old,flow
from protected import edit
from assign import key,get_stem
from native import Native
Q=2**24
NAMES='bear bmx-bumps breakdance-flare bus car-turn elephant flamingo hike kite-walk lucia mallard-fly motorbike paragliding rhino rollerblade scooter-gray soccerball surf swing tennis train'.split()
SIZES=['0.1B','0.5B']
BANK=np.array([np.array(k)*a for k in [(0,0,1),(0,.25,.75),(1/6,1/3,.5),(1/3,1/3,1/3)]
                   for a in (.5,.75,1.,1.25)],float)


def bound(folder,filename,digest):
    raw=(folder/filename).read_bytes()
    require(sha(raw)==digest,'version mismatch')
    for line in raw.decode().splitlines():
        h,name=line.split('  ')
        require(sha((folder/name).read_bytes())==h,name)


def verify():
    bound(HOL,'PRE.sha256','410f59a9cedf50880316e1a689aea56ec29a11a505ac8460c69a654ab66038dd')
    bound(SUB,'SHA256SUMS','a6461798441b8d5776720f61b64d4f88a583969202595a665bcee7bdc313924e')
    bound(MOTION,'SHA256SUMS','21728ddf9d9c6b4d71b452f3fb39471f35145b909349903b59e027c60fa0d774')
    require(np.__version__=='2.3.5' and np.array_equal(BANK[10],[1/6,1/3,.5]),'profile')
    return old.load_motion()


def selection(index,v1):
    fetch.selection(index,v1)
    prev=json.loads(v1.read_bytes())
    permit=set(prev['publisher_splits']['train.txt']['captures'])
    require(sorted(permit-set(prev['excluded_third_party_captures'])-set(prev['captures']))==NAMES,'fixed population')
    require(not set(NAMES)&set(fetch.NAMES),'sampler overlap')
    rows={r['name']:r for r in json.loads(index.read_bytes())}
    out=[rows['DAVIS/JPEGImages/480p/%s/%05d.jpg'%(s,i)] for s in NAMES for i in range(24)]
    require(len(out)==504 and sum(v['compressed_bytes'] for v in out)==67018925,'directory scope')
    return out


def observations(x):
    ev,g=sub.events(x)
    raw=np.stack([g.mean(1),abs(ev).mean((1,2))],1)
    require(np.isfinite(raw).all() and raw.min()>=0 and raw.max()<=1,'features')
    return ev,np.floor(raw*Q+.5).astype('i8')


class Selector:
    def __init__(self,folder):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        path=Path(folder)/'choice.so'
        src=(ROOT/'choice.hepta').read_bytes()
        result=build_core(assemble_program(src),path,backend='native',kind='shared',
                          foreign_buffer_exports=(('choose',32),))
        require(result['ok'] and sha(path.read_bytes())==result['artifact_sha256'],'HIA')
        self.meta={'source':sha(src),'artifact':result['artifact_sha256'],'calls':0}
        self.lib=ct.CDLL(str(path.resolve()))
        self.call=self.lib.choose
        self.call.argtypes=ct.c_void_p,ct.c_uint64,ct.c_void_p,ct.c_uint64
        self.call.restype=ct.c_uint64

    def choose(self,tree,z):
        j,t,a,b=tree
        require(j in (0,1),'program')
        got=[]
        out=ct.c_uint64()
        for v in z[:,j].tolist():
            buff=struct.pack('<4Q',v,t,a,b)
            require(self.call(buff,32,ct.byref(out),8)==0,'selector')
            require(out.value==(a if v<t else b),'selector mismatch')
            got.append(out.value)
        self.meta['calls']+=len(got)
        return np.array(got,dtype=int)


def optimize(loss,z,adaptive):
    require(loss.shape==(102,16) and z.shape==(102,2) and np.isfinite(loss).all(),'development only')
    one=loss.mean(0)
    best=int(one.argmin())
    fixed=[0,0,best,best]
    score=float(one[best])
    alt=None
    trials=0
    if adaptive:
        for j in (0,1):
            for cut in sorted({int(np.sort(z[:,j])[len(z)*u//8]) for u in range(1,8)}):
                low=z[:,j]<cut
                if min(low.sum(),(~low).sum())<12:continue
                a=int(loss[low].mean(0).argmin())
                b=int(loss[~low].mean(0).argmin())
                candidate=float(np.where(low,loss[:,a],loss[:,b]).mean())
                branch=[j,cut,a,b]
                if alt is None or (candidate,branch)<alt:alt=(candidate,branch)
                trials+=1
    tree=alt[1] if alt and score-alt[0]>1e-6 else fixed
    return tree,dict(base=fixed,base_loss=score,split=alt,feasible_cuts=trials,tree=tree)


def physical_candidates(st,body):
    x=np.zeros((32,3,32),'f')
    x[:,0]=np.eye(32)*.5
    H=key(st,x,body).reshape(-1,st.d+1)
    out={}
    receipts={}
    parent=(old.MOTION/('motion_'+st.preset+'.f32')).read_bytes()
    for i,v in enumerate(BANK):
        y=(np.eye(32)[:,None,:]*v[::-1][None,:,None]*.5).reshape(96,32)
        W,d=edit(np.zeros((32,st.d+1),'f'),H,y,np.empty((0,st.d+1),'f'),max_norm=256.)
        payload=W.astype('<f4').tobytes()
        if i==10:require(payload==parent,'do not replace the original motion parent')
        out[i]=W
        receipts[str(i)]={'sha256':sha(payload),'stats':d}
    return out,receipts


def design(ev,x,keys,heads,y):
    losses=[]
    for j,taps in enumerate(BANK):
        v=keys@heads[j].T if heads is not None else np.einsum('ntd,t->nd',ev,taps)
        p=flow.decode(x[:,-1],v.astype(float))
        losses.append(((p-y)**2).mean((1,2,3,4)))
    return np.stack(losses,axis=1)


def readout(h,heads,ids):
    require(len(h)==len(ids),'rows')
    return np.stack([heads[int(i)]@k for i,k in zip(ids,h,strict=True)]).astype(float)


def direct(ev,ids):
    return np.einsum('ntd,nt->nd',ev,BANK[ids])


def count(st,steps,heads):
    return steps*(32*st.d+4*st.layers*st.d**2)+heads*(st.d+1)*32


if __name__=='__main__':
    verify()
    if len(sys.argv)==4 and sys.argv[3]=='--test':
        with tempfile.TemporaryDirectory() as td:
            c=Selector(td)
            require(c.choose([0,Q,1,15],np.array([[0,0],[Q,0]])).tolist()==[1,15],'selector')
        print('metadata',sha(canonical(selection(Path(sys.argv[1]),Path(sys.argv[2])))))
    elif len(sys.argv)==5 and sys.argv[3]=='--private':
        print(fetch.collect(selection(Path(sys.argv[1]),Path(sys.argv[2])),Path(sys.argv[4])))
    else:raise ValueError('requested stage')
