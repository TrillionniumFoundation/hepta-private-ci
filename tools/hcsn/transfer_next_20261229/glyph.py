"""Two hand-drawn polylines per digit; no data access, labels or learned assets."""
import numpy as np

# Each pair of digits represents the x,y coordinate of an integer vertex.
# A slash lifts the pen. Consecutive vertices in a stroke share an edge.
PATHS = (
    ("20 40 51 56 47 27 16 11 20", "30 40 51 55 37 27 16 13 30"),
    ("12 30 37 / 17 57", "21 40 47"),
    ("12 11 20 40 51 52 16 17 57", "11 30 40 52 26 17 67"),
    ("11 20 40 51 52 43 33 / 43 54 56 47 27 16", "10 50 33 43 54 56 37 17"),
    ("40 14 64 / 50 57", "30 14 15 65 / 42 47"),
    ("50 20 13 33 44 55 46 37 17", "60 20 23 43 54 56 47 27 16"),
    ("50 30 21 13 16 27 47 56 54 43 23 14",
     "50 31 23 16 27 47 56 55 44 24 15"),
    ("10 60 42 27", "10 60 34 27 / 23 53"),
    ("20 40 51 52 24 15 16 27 47 56 55 44 12 11 20",
     "20 40 51 52 43 23 14 16 27 47 56 54 43 23 12 11 20"),
    ("54 23 12 11 20 40 51 55 47 27", "44 24 13 11 20 40 51 55 37"),
)


def unit(raw):
    shape = raw.shape
    rows = np.asarray(raw,dtype=np.float64).reshape((-1,64))
    lengths = np.sqrt(np.sum(rows**2, axis=1,keepdims=True))
    return (rows / np.where(lengths==0.,1.,lengths)).reshape(shape)


def render(code,skew):
    y,x = np.mgrid[:8,:8]
    d2 = np.full((8,8),np.inf)
    for stroke in code.split(" / "):
        prev = None
        for vertex in stroke.split():
            u,v = map(int,vertex)
            here = u+skew*(v-3.5),v
            if prev is not None:
                dx,dy = here[0]-prev[0],here[1]-prev[1]
                px,py = x-prev[0],y-prev[1]
                s = np.clip((dx*px+dy*py)/(dx*dx+dy*dy),0,1)
                d2 = np.minimum(d2,(px-s*dx)**2+(py-s*dy)**2)
            prev = here
    return np.exp(-d2/(2*.70**2))


def templates():
    return unit(np.array([render(stroke,slope) for options in PATHS for stroke in options
                          for slope in (0.,-.20,.20)]))


def views(x,stage):
    if stage==1:
        return x.reshape(1,64),np.array([0])
    if stage==2:
        return x.reshape(1,64),np.array([1])
    if stage!=3:
        raise ValueError("expected fallback")
    p = np.pad(x,1)
    return (np.repeat(np.stack([p[j:j+8,k:k+8] for j,k in
        ((1,1),(2,1),(0,1),(1,2),(1,0))]),2,axis=0).reshape(10,64),np.tile([0,1],5))


def answer(scores,blocked):
    if scores.shape!=(10,) or not np.isfinite(scores).all():
        raise ValueError("score")
    order = np.rint(scores*2**20).astype(np.int64)
    candidates = [int(x) for x in np.argsort(-order,kind="stable") if x not in blocked]
    a,b = candidates[:2]
    return a,int(16*(order[a]-order[b])<=order[a]-order[candidates[-1]])

