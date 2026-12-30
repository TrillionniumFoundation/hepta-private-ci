"""Hand-authored stroke fields for 8 by 8 digits. No training, exemplars or fonts.

Run OPENBLAS_NUM_THREADS=1 python3 ink_alt.py /path/to/new/ink_alt.json
Run without an argument for a weights-only source check.
"""
import hashlib
import itertools
import json
import os
from pathlib import Path
import sys

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
import numpy as np

# Pen paths. One character pair denotes x=0..8, y=0..14 in half-pixel
# coordinates. A through E denote 10 through 14. Spaces separate points.
GLYPHS = (
    # zero
    ("40 21 13 07 19 1B 2D 4E 6D 7B 89 86 73 61 40",
     "41 22 03 06 09 1B 3D 5E 7C 8A 87 84 72 50 30",
     "50 30 13 06 0A 1C 3E 5E 7C 8A 83 71 50 22",
     "50 31 13 05 09 1C 3D 6D 8A 84 61 31",
     "62 40 21 13 07 0B 2D 4E 6D 79 84 72 41",
     "41 32 14 07 1B 2D 4E 7C 8A 87 74 41 20 12",
     "31 14 08 1B 3E 5D 79 85 73 51 30 22",
     "62 41 23 16 09 0C 2E 5D 7A 86 83 61 40"),
    # one
    ("06 31 40 4E", "15 41 50 5D 2E 8E",
     "06 32 51 5E", "31 42 4E",
     "03 20 30 3B 2D 0E 8D", "08 43 61 6E",
     "05 21 40 4C 3D 1E 8E", "30 41 4C 5E"),
    # two
    ("03 11 30 60 72 75 57 2B 0D 1E 8D",
     "03 21 40 62 65 49 1C 0E 4D 8E",
     "04 11 40 61 73 65 37 1A 0C 0E 8E",
     "02 20 51 72 74 55 28 0C 2D 8E",
     "03 10 41 54 59 3C 1E 0D 1B 4B 8E",
     "01 21 52 64 56 38 1A 0D 1E 4E 8C",
     "04 12 30 61 73 76 6A 2D 0E 3C 8D",
     "02 21 50 81 74 58 2A 0C 1D 3D 8E"),
    # three
    ("02 20 61 82 74 56 26 57 79 8B 6D 3E 0C",
     "01 40 70 72 26 57 79 7B 6D 3E 1D 0B",
     "02 20 60 81 73 55 37 57 79 8B 6D 3E 0D",
     "03 11 40 71 73 55 35 66 78 8A 7C 4E 1D",
     "00 31 71 63 36 16 57 79 7C 5E 2E 0C",
     "01 31 60 82 73 46 27 68 8A 8C 7D 4E 1D 0B",
     "02 20 51 62 54 26 56 78 8B 6D 3E 0D",
     "01 60 80 37 68 8A 8C 6E 3E 0C"),
    # four
    ("60 08 09 89 60 6E", "40 14 08 19 88 56 5E",
     "30 16 09 2A 89 64 6E", "70 30 06 08 78 61 5E",
     "60 35 08 09 88 60 6E", "30 05 08 19 88 55 5E",
     "50 12 08 1A 8A 64 6E", "20 04 08 39 88 63 6E"),
    # five
    ("80 21 16 45 67 78 7B 5D 3E 0D",
     "81 40 10 16 35 56 78 7B 5D 1E 0D",
     "80 21 06 36 67 79 6B 4D 1E 0C",
     "80 41 21 17 46 77 89 7B 4E 1E 0D",
     "80 31 16 47 69 6C 3E 1E 0B",
     "80 30 11 05 26 66 88 8B 6E 2E 0D",
     "81 51 20 16 35 55 77 7A 6C 3E 0C",
     "80 21 07 26 56 78 7B 5D 2E 0E"),
    # six
    ("60 31 13 06 0A 1C 3E 5E 7D 8B 79 57 37 18",
     "50 32 15 09 1B 2D 5E 7D 8A 78 57 37 19",
     "60 41 14 06 09 1C 3E 7E 8C 7A 48 29 0A",
     "51 30 13 06 08 1C 3E 6D 8B 8A 68 48 28 0B",
     "40 21 13 07 19 2C 4E 7D 8B 79 58 38 19",
     "40 22 04 07 0A 2D 4E 7D 8B 6A 49 09",
     "71 50 31 13 07 0B 2D 4E 6D 7B 78 57 36 18",
     "40 12 05 09 1C 3D 6E 8C 7A 48 18"),
    # seven
    ("02 00 80 5A 3E", "02 11 71 82 4A 2E 17 77",
     "01 40 80 84 6A 4E 08 78", "04 11 40 81 53 3A 3E",
     "01 30 71 84 7A 6E 07 87", "01 50 81 64 39 2E",
     "01 71 74 59 3E 19 89", "03 10 60 81 75 49 2E 28 88"),
    # eight
    ("36 14 02 21 50 71 73 55 27 0A 0C 2E 6E 8B 79 57 36",
     "47 24 21 41 71 82 74 46 18 0B 2E 5E 7C 79 57 47",
     "46 14 11 40 61 72 64 47 19 0C 2E 5D 7B 7A 68 46",
     "38 16 03 11 30 60 82 74 57 29 1A 1C 4E 7D 8A 67 38",
     "46 24 11 40 71 83 75 37 19 0B 1D 4E 6D 7B 69 46",
     "47 13 31 60 72 75 47 19 0C 2E 6E 8B 78 47",
     "37 15 12 30 61 83 65 37 0A 1D 3E 6C 7A 58 37",
     "37 14 12 30 70 82 74 47 19 0C 3D 6E 8C 8B 68 37"),
    # nine
    ("76 45 26 04 02 21 50 72 85 7A 6E",
     "75 46 16 04 11 40 71 83 79 6C 4E 1D",
     "76 48 18 06 03 31 60 72 75 7C 6E",
     "86 57 27 05 02 20 50 82 85 7B 5D 3E",
     "65 37 16 04 12 40 62 74 78 6E",
     "87 57 25 13 21 51 73 85 89 6C 4E 1D",
     "76 47 26 04 13 41 60 82 74 79 6D 5E",
     "74 55 26 04 12 40 72 76 7B 8E"),
)
# Pen lifts are only needed when ordinates rise sharply on an isolated
# crossbar or stalk. Declared per glyph, never inferred from the image.
LIFTS = {
    1: ((),(4,),(),(),(5,),(),(5,),()),
    4: ((4,), (5,), (5,), (5,), (5,), (5,), (5,), (5,)),
    7: ((), (6,), (6,), (), (6,), (), (5,), (6,)),
}

def paths(i, j):
    points = [(int(p[0],16)/2,int(p[1],16)/2) for p in GLYPHS[i][j].split()]
    cuts = LIFTS.get(i, ((),)*8)[j]
    starts = (0,) + cuts
    stops = cuts + (len(points),)
    return [np.array(points[a:b],dtype=np.float64) for a,b in zip(starts,stops)]

def variants(i,j):
    pen = paths(i,j)
    grid = np.array(list(itertools.product(
        (0.78, 1., 1.19), (-0.72, 0.14, 1.0),
        (-0.27, 0.27), (-0.40, 0., 0.40), (0.56, 0.76))))
    scale,shear,tx,bend,thick = grid.T
    if i == 1:
        thick = thick + .13
    y,x = np.indices((8,8))
    x = x.reshape(1,-1)
    y = y.reshape(1,-1)
    d2 = np.full((len(grid),64),np.inf)
    for line in pen:
        u,v = line.T
        xx = (3.5+tx[:,None]+(u-2.)*scale[:,None]+shear[:,None]*(1.-v/3.5))
        yy = .22+v*(6.56/7)+bend[:,None]*(1.-((v-3.5)/3.5)**2)
        for n in range(len(u)-1):
            ax,ay = xx[:,n,None],yy[:,n,None]
            dx,dy = xx[:,n+1,None]-ax,yy[:,n+1,None]-ay
            t = np.clip(((x-ax)*dx+(y-ay)*dy)/(dx*dx+dy*dy),0,1)
            d2 = np.minimum(d2,(x-ax-dx*t)**2+(y-ay-dy*t)**2)
    return np.exp(-.5*d2/thick[:,None]**2).reshape(-1,8,8)

def unit(x):
    x = x.reshape(len(x),-1)
    return x / np.maximum(np.linalg.norm(x,axis=1,keepdims=True),1.e-12)

def features(x):
    p = np.pad(x,((0,0),(1,1),(1,1)))
    dx = p[:,1:-1,2:]-p[:,1:-1,:-2]
    dy = p[:,2:,1:-1]-p[:,:-2,1:-1]
    g = np.stack([dx,dy,-dx,-dy],axis=-1)
    return np.concatenate((np.sqrt(.60)*unit(x-x.mean(axis=(1,2),keepdims=True)),
                           np.sqrt(.40)*unit(np.maximum(g,0))),axis=1).astype('<f4')

def weights():
    bank = np.concatenate([variants(i,j) for i in range(10) for j in range(8)])
    w = features(bank)
    assert w.shape == (10*8*108,320) and np.isfinite(w).all()
    return w

def infer(x,w):
    vec = features(x)
    # First pool over geometric transforms per pen path, then the two best
    # paths of the class. This also works on a single image.
    raw = (vec@w.T).reshape(len(x),10,8,108)
    best = np.sort(raw.max(axis=3),axis=2)
    return .8*best[:,:,-1]+.2*best[:,:,-2]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def evaluate(out,w):
    import sklearn
    from sklearn import datasets
    src = Path(datasets.__file__).parent / 'data' / 'digits.csv.gz'
    # Read image columns alone. Persist the entire vector of blinded
    # predictions before opening the label column.
    x = np.loadtxt(src,delimiter=',',usecols=range(64),dtype='<u1').reshape(-1,8,8)
    assert x.shape == (1797,8,8)
    score = infer(x.astype(np.float64)/16,w)
    pred = score.argmax(axis=1)
    blind = dict(source_sha256=sha(Path(__file__).read_bytes()),
                 weights_shape=list(w.shape),weights_sha256=sha(w.tobytes()),
                 weights_dtype=w.dtype.str, sklearn=sklearn.__version__,
                 numpy=np.__version__,image_u8_sha256=sha(x.tobytes()),
                 predictions=pred.tolist(),scores=np.round(score.astype(float),6).tolist())
    data = json.dumps(blind,separators=(',',':')).encode()
    tmp = out.with_suffix('.blind')
    with tmp.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    sealed_sha = sha(tmp.read_bytes())
    y = np.loadtxt(src,delimiter=',',usecols=(64,),dtype='<u1')
    assert y.shape==(len(x),) and y.max()<10
    conf = np.zeros((10,10),np.int64)
    np.add.at(conf,(y,pred),1)
    summary = dict(n=len(y),correct=int(conf.trace()),accuracy=float(np.mean(pred==y)),
                   confusion_true_by_pred=conf.tolist(),
                   label_u8_sha256=sha(y.tobytes()),blind_sha256=sealed_sha)
    assert sha(tmp.read_bytes()) == sealed_sha
    with out.open('x') as f:
        json.dump(dict(blind=blind,summary=summary),f,separators=(',',':'))
    tmp.unlink()
    print(json.dumps(summary))

if __name__=='__main__':
    w = weights()
    print('weights',w.shape,sha(w.tobytes()),flush=True)
    if len(sys.argv)>1:
        evaluate(Path(sys.argv[1]),w)
