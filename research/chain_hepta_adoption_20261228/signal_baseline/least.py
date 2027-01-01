"""Independent least-squares and trigonometric check, using frozen local NumPy windows."""
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np


def need(ok, name):
    if not ok:
        raise ValueError(name)


def digest(a):
    return hashlib.sha256(a.tobytes(order='C')).hexdigest()


def descriptors(u):
    """Direct sine/cosine projections in bounded blocks, no FFT."""
    t = np.arange(125)[:, None] * np.arange(1, 63)[None, :] * (2 * np.pi / 125)
    c, s = np.cos(t), np.sin(t)
    out = []
    for j in range(0, len(u), 256):
        x = u[j:j+256].astype(np.float64)
        m = np.sum(x, 1) / 125
        r = np.swapaxes(x - m[:, None], 1, 2)
        p = (r @ c)**2 + (r @ s)**2
        d = np.diff(r, axis=2)
        cols = [m, np.sqrt((r*r).sum(2)/125), x.min(1), x.max(1),
                np.sqrt((d*d).sum(2)/124), (r[:, :, 1:] * r[:, :, :-1]).sum(2)/124]
        for low in (1, 2, 4, 8, 16, 32):
            cols.append(np.sqrt(2*p[:, :, low-1:min(2*low, 63)-1].sum(2))/125)
        for i in range(8):
            cols.append(np.sum(r[:, i:i+1] * r[:, i+1:], axis=2)/125)
        out.append(np.hstack(cols))
    return np.vstack(out)


def readout(z, mask, y):
    m = np.mean(z[mask], 0)
    w = np.std(z[mask], 0)
    w[w < 1e-6] = 1
    f = (z - m) / w
    n = int(mask.sum())
    width = z.shape[1]
    d = int(y.max()) + 1
    target = (y[mask, None] == np.arange(d)[None, :]).astype(float)
    a = np.vstack([f[mask], np.sqrt(n/100)*np.eye(width)])
    bias = target.mean(0)
    b = np.vstack([target-bias, np.zeros((width,d))])
    coef, _, rank, _ = np.linalg.lstsq(a, b, rcond=None)
    need(rank == width, 'least squares rank')
    pred = (f@coef + bias).argmax(axis=1)
    return pred, (m, w, coef, bias)


def one(src, folds):
    items = np.load(src/'windows.npz', allow_pickle=False)
    x,y,g,k = [items[v] for v in ('x', 'y', 'g', 'k')]
    need(x.shape == (len(y),125,9) and np.isfinite(x).all(), 'array')
    need(set(np.unique(g)) == set(range(1,2*folds+1)), 'subjects')
    result = {v:digest(items[v]) for v in ('x','y','g','k')}
    result.update(samples=len(g), numpy=np.__version__, measurements=[])
    for i in range(folds):
        test = np.isin(g, [1+i*2,2+i*2])
        v = 2*((i+1)%folds)
        valid = np.isin(g, [v+1,v+2])
        train = ~(test | valid)
        start = time.monotonic()
        sample = x[train].astype('float64').reshape(-1, 9)
        u = sample.mean(0)
        s = sample.std(0)
        z = (np.maximum(-5,np.minimum(5,(x-u)/s))/5).astype('<f4')
        a = descriptors(z)
        need(a.shape == (len(g),144) and np.isfinite(a).all(), 'design')
        row = dict(fold=i,n=[int(m.sum()) for m in [train,valid,test]],input=digest(z[test]))
        flags = []
        for width,label in [(18,'moment'),(144,'spectrum')]:
            p,par = readout(a[:,:width], train, y)
            matched = p==y
            flags.append(matched[test])
            by_person = [[int(sid), int(matched[g==sid].sum()), int((g==sid).sum())] for sid in sorted(set(g[test]))]
            correct = np.bincount(y[test&matched], minlength=int(y.max())+1)
            counts = np.bincount(y[test], minlength=len(correct))
            row[label] = dict(hits=int(matched[test].sum()), validation_hits=int(matched[valid].sum()),
                              dim=width,head_bytes=sum(b.nbytes for b in par),out=digest(p[test].astype('<i8')),
                              by_subject=by_person,by_class=np.stack([correct,counts],axis=1).tolist())
        row.update(improved=int(np.sum(flags[1] & ~flags[0])),
                   declined=int(np.sum(flags[0] & ~flags[1])),
                   seconds=time.monotonic()-start)
        result['measurements'].append(row)
    return result


if __name__ == '__main__':
    for src, name, folds in zip(sys.argv[1:3], ['sports','motion'], [4,5], strict=True):
        d=one(Path(src),folds)
        with open(name+'_least.json','x') as f:
            json.dump(d, f, sort_keys=True, indent=1, allow_nan=False)
        print(name, [sum(a[k]['hits'] for a in d['measurements']) for k in ['moment','spectrum']])
