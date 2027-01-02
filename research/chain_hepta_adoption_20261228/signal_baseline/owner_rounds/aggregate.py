"""Sufficient statistics on local public task partitions. Transfers are in-memory."""
import hashlib
import json
import time
import struct
import numpy as np


def need(ok, k):
    if not ok:
        raise ValueError(k)


def digest(v):
    return hashlib.sha256(v.tobytes()).hexdigest()


def packed(n, *fields):
    return struct.pack('<Q', n) + b''.join(v.astype('<f8').tobytes() for v in fields)


def fields(buf):
    return struct.unpack_from('<Q', buf)[0], np.frombuffer(buf, dtype='<f8', offset=8)


def points(x):
    a = x.astype(np.float64).reshape(-1, 9)
    mu = a.mean(0)
    return packed(len(a), mu, ((a-mu)**2).sum(0))


def decode_points(b):
    n,w = fields(b)
    need(n > 0 and len(w)==18, 'points')
    return n,w[:9],w[9:]


def combine_points(a,b):
    n,u,w = a
    m,v,z = b
    delta = v-u
    return n+m, u+delta*(m/(n+m)), w+z+(n*m/(n+m))*delta**2


def transform(z, summary):
    n,u,w = summary
    return (np.clip((z-u)/np.sqrt(w/n), -5, 5)/5).astype('<f4')


def contribution(f,y,c):
    target = np.eye(c)[y]
    mu = f.mean(0)
    residual = f-mu
    gram = residual.T @ residual
    # Keep the finite precision expression for the centered cross term.
    cross = residual.T @ (target-target.mean(0))
    return packed(len(y), mu, target.sum(0), gram[np.triu_indices(144)], cross)


def decode(b,c):
    n,w = fields(b)
    d = 144
    length = d*(d+1)//2
    need(len(w)==d+c+length+d*c and n>0, 'shape')
    mu,count = w[:d],w[d:d+c]
    need(count.sum()==n,'support')
    upper = np.zeros((d,d))
    upper[np.triu_indices(d)] = w[d+c:d+c+length]
    scatter = upper+np.triu(upper,1).T
    cross = w[d+c+length:].reshape(d,c)
    return n, mu, count, scatter, cross


def combine(a,b):
    n,u,ca,aa,ab = a
    m,v,cb,ba,bb = b
    dx = v-u
    dy = cb/m-ca/n
    size = n+m
    return (size, u+dx*(m/size), ca+cb, aa+ba+(n*m/size)*np.outer(dx,dx),
            ab+bb+(n*m/size)*np.outer(dx,dy))


def reduce_rows(items, fn, order):
    rows = items[::-1] if order=='reverse' else items[:]
    if order=='tree':
        while len(rows)>1:
            rows = [fn(*rows[i:i+2]) if i+1<len(rows) else rows[i] for i in range(0,len(rows),2)]
        return rows[0]
    acc = rows[0]
    for other in rows[1:]:
        acc = fn(acc,other)
    return acc
def features(x):
    """Only within-window transformations, with fixed component order."""
    a=x.astype(np.float64)
    u=a.mean(1)
    centered=a-u[:,None,:]
    cols=[u,a.std(1)]
    moment=np.column_stack(cols)
    cols.extend([a.min(1),a.max(1),np.sqrt(np.mean(np.diff(a,axis=1)**2,1)),
                 np.mean(centered[:,1:]*centered[:,:-1],1)])
    coef=np.fft.rfft(centered,axis=1)
    power=np.abs(coef)**2
    for lo,hi in [(1,2),(2,4),(4,8),(8,16),(16,32),(32,63)]:
        cols.append(np.sqrt(2*power[:,lo:hi].sum(1))/125)
    cov=centered.transpose(0,2,1)@centered/125
    i,j=np.triu_indices(9,1)
    cols.append(cov[:,i,j])
    spectrum=np.column_stack(cols)
    if spectrum.shape!=(len(a),144) or not np.isfinite(spectrum).all():
        raise ValueError('design')
    return {'moment':moment,'spectrum':spectrum}


def fit(z,y,train):
    x=z[train]
    u,s=x.mean(0),x.std(0)
    s=np.where(s<1e-6,1,s)
    x=(x-u)/s
    target=np.eye(int(y.max())+1)[y[train]]
    prior=target.mean(0)
    gram=x.T@x+len(x)*0.01*np.eye(x.shape[1])
    weights=np.linalg.solve(gram,x.T@(target-prior))
    return u,s,weights,prior



def solve(summary):
    n,u,counts,aa,ab = summary
    sd = np.sqrt(np.maximum(0, np.diag(aa)/n))
    sd = np.where(sd<1e-6,1,sd)
    lhs = aa/np.outer(sd,sd) + n*0.01*np.eye(len(u))
    rhs = ab/sd[:,None]
    beta = np.linalg.solve(lhs,rhs)
    residual = np.max(np.abs(lhs@beta-rhs))/max(1,abs(rhs).max())
    return (u,sd,beta,counts/n), float(residual)


def scores(f,par):
    mu,sd,b,prior = par
    a = ((f-mu)/sd)@b+prior
    need(np.isfinite(a).all(),'scores')
    return a


def verify(x,y,g,folds):
    out = []
    c = int(y.max())+1
    for i in range(folds):
        before = time.monotonic()
        test = (g-1)//2==i
        val = (g-1)//2==(i+1)%folds
        train = ~(test | val)
        people = sorted(map(int,np.unique(g[train])))
        need(len(people)==2*(folds-2),'participants')
        first = {j:points(x[g==j]) for j in people}
        origin = x[train].astype(np.float64)
        u,s = origin.mean((0,1)),origin.std((0,1))
        z = (np.clip((x-u)/s,-5,5)/5).astype('<f4')
        f = features(z)['spectrum']
        direct = fit(f,y,train)
        expected = scores(f[val|test],direct)
        used = test[val|test]
        idx = expected.argmax(1)
        top = np.sort(expected,axis=1)
        gap = float(np.min(top[:,-1]-top[:,-2]))
        row = dict(fold=i,people=people,train=int(train.sum()),validation=int(val.sum()),test=int(test.sum()),
            raw=int(x[train].nbytes+y[train].nbytes),points=sum(map(len,first.values())),
            reference_input=digest(z[test]),reference=digest(idx[used].astype('<i8')),
            minimum_margin=gap,orders=[])
        for order in ('serial','reverse','tree'):
            moments = reduce_rows([decode_points(first[j]) for j in people], combine_points, order)
            need(moments[0]==125*train.sum(),'points count')
            messages = {}
            changed = 0
            for j in people:
                subset = g==j
                local = transform(x[subset],moments)
                changed += int(np.count_nonzero(z[subset]!=local))
                features_j = features(local)['spectrum']
                messages[j] = contribution(features_j,y[subset],c)
            need(sorted(messages)==people,'training owners')
            second = [decode(messages[j],c) for j in people]
            stats = reduce_rows(second, combine, order)
            need(stats[0]==train.sum() and np.array_equal(stats[2],np.bincount(y[train])),'labels')
            params,residual = solve(stats)
            data = transform(x[val|test],moments)
            new = scores(features(data)['spectrum'],params)
            pred = new.argmax(1)
            err = float(np.max(abs(new-expected)))
            inputs = digest(data[used])
            identity = digest(pred[used].astype('<i8'))
            row['orders'].append(dict(name=order,
                input=inputs,output=identity,score_error=err,residual=residual,
                changed_in_train=changed,wrong_validation=int(np.sum((pred!=idx)&~used)),
                wrong_test=int(np.sum((pred!=idx)&used)),correct_test=int(np.sum(pred[used]==y[test])),
                correct_validation=int(np.sum(pred[~used]==y[val])),
                second=sum(map(len,messages.values())),normalizer=2*9*8*len(people),
                model=sum(field.nbytes for field in params),margin_sufficient=2*err<gap))
        row['seconds']=time.monotonic()-before
        out.append(row)
    return out


def from_windows(path,folds):
    arrays=np.load(path,allow_pickle=False)
    x,y,g,k=[arrays[key]for key in ('x','y','g','k')]
    return dict(x=digest(x),y=digest(y),g=digest(g),k=digest(k),numpy=np.__version__,
                records=verify(x,y,g,folds))


if __name__=='__main__':
    import sys
    for name,path,folds in zip(['motion','sports'],sys.argv[1:],[5,4],strict=True):
        result=from_windows(path,folds)
        with open(name+'_shards.json','x')as fh:json.dump(result,fh,indent=1,sort_keys=True,allow_nan=False)
        print(name,len(result['records']),max(r['wrong_test']for d in result['records']for r in d['orders']),
              max(r['score_error']for d in result['records']for r in d['orders']),flush=True)
