"""One-step authored edit candidates. No observed training examples."""
from pathlib import Path
import sys,json
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from knowledge_stem import direct as D
from scipy.ndimage import shift

# Each child only changes one address block of a factorized three-head parent.
def optical_bank(x,g):
    base=D.optical(x)
    grids=[shift(x.astype(float),(0,j,i),order=1,mode='grid-constant',prefilter=False)
           for j in (-.5,0,.5) for i in (-.5,0,.5)]
    return np.concatenate([D.optical(m) for m in grids]),np.tile(g,len(grids))


def programs():
    root=D.programs()
    xy,y=D.pen_cell.prototypes(True)
    image,z=D.rasterize(xy,y)
    x,g=optical_bank(image,z)
    out={'pen':{'base':root['pen'],'extended':(D.pen(xy),y)},
         'optical':{'base':root['optical'],'extra':(D.optical(image),z),'shift':(x,g)},
         'voice':{'base':root['voice']}}
    return out


def warp_paths():
    # Anchored endpoints, nondecreasing index, step 0, 1 or 2, deviation at most 1.
    def rec(seq):
        i=len(seq)
        if i==8:
            if seq[-1]==7:
                yield seq
            return
        for j in range(max(seq[-1],i-1),min(8,seq[-1]+3,i+2)):
            yield from rec(seq+[j])
    return np.array(list(rec([0])),dtype=int)


def normalize(x):
    norm=np.linalg.norm(x,axis=1,keepdims=True)
    D.require(norm.min()>0)
    return (x/norm).astype('<f4')


def build(dst):
    dst=Path(dst)
    dst.mkdir(exist_ok=True,parents=True)
    result={}
    for mode,arms in programs().items():
        for name,(drives,labels) in arms.items():
            w=np.vstack([D.field(t,'full') for t in np.array_split(drives,(len(drives)+511)//512)])
            for sub in (('base','warp','shape','joint') if mode=='voice' else (name,)):
                # All field edits derive only from authored keys.
                offset=np.zeros(384,dtype='<f4')
                scale=np.ones(384,dtype='<f4')
                if sub in ('shape','joint'):
                    offset=w.mean(0)
                    scale=1/np.sqrt(np.var(w,axis=0)+np.float32(2**-12))
                h=normalize((w-offset)*scale) if sub in ('shape','joint') else w
                y=labels.astype('i1')
                if sub in ('warp','joint'):
                    path=warp_paths()
                    h=normalize(h.reshape(len(w),8,48)[:,path].reshape(-1,384))
                    y=np.repeat(y,len(path))
                key=mode+'_'+sub
                p=dst/(key+'.npz')
                items=(h,y,offset,scale)
                if not p.exists():
                    with p.open('xb') as f:
                        np.savez(f,*items)
                digest=D.stem.fingerprint(*items)
                result[key]=dict(shape=list(h.shape),digest=digest)
                load(dst,key,digest)
    return result


def load(dst,key,expected):
    D.require(key in ('pen_base','pen_extended','optical_base','optical_extra','optical_shift',
                      'voice_base','voice_warp','voice_shape','voice_joint'))
    with np.load(Path(dst)/(key+'.npz'),allow_pickle=False) as z:
        items=tuple(z['arr_'+str(i)] for i in range(4))
    D.require(D.stem.fingerprint(*items)==expected)
    return items


def predict(dst,key,query,manifest):
    w,y,offset,scale=load(dst,key,manifest[key]['digest'])
    x=normalize((query-offset)*scale) if key in ('voice_shape','voice_joint') else query
    def block(b):
        values=b@w.T
        return np.stack([values[:,y==j].max(1) for j in range(10)],1)
    return np.vstack([block(b) for b in np.array_split(x,(len(x)+127)//128)])


if __name__=='__main__':
    print(json.dumps(build(sys.argv[1]),sort_keys=True,indent=1))
