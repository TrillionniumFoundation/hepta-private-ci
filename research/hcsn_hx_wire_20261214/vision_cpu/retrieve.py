"""Matched BP and closed-form alignment on natural Flickr8k pairs."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from paired_cpu import pen
from paired_image import metrics
import numpy as np
import scipy
from PIL import __version__ as pil_version
import photo_data
from photo_data import N, M, T

EPOCHS = 25
BATCH = 32
BP = pen.BP
CCA = ("hx", "linear", "leak", "attention", "hx_time", "linear_time",
       "leak_time", "hx_time_wrong", "hx_tfidf", "leak_tfidf")
STATIC = ("raw_cca", "raw_ridge", "raw_ridge_wrong")
K = (1,5,10)
SEEDS = pen.SEEDS


def utility(score, count=5):
    """Entry i,j is the contribution if group j, in place of i, is correct.

    Works for arbitrary one-to-one permutations of the true image-caption map.
    Returns six directions/cutoffs per assignment, including tie expectation.
    """
    n = len(score)
    if score.shape != (n, n*count) or n < max(K) or not np.isfinite(score).all():
        raise ValueError("invalid gallery")
    groups = np.arange(n*count).reshape(n, count)
    itr = np.stack([metrics.hit(score, np.tile(row, (n,1))) for row in groups], axis=1)
    tt = np.stack([metrics.hit(score.T, np.full((n*count,1), idx))
                   for idx in range(n)]).reshape(n, n, count, 3).mean(2)
    result = np.concatenate([itr, tt], axis=2)
    np.testing.assert_allclose(result[np.arange(n), np.arange(n)], metrics.by_image(score, count))
    return result


def summary(scores):
    return np.round(metrics.by_image(scores).mean(0)*100, 6).tolist()


def views(x, ids, lookup, seed, mode):
    vision = pen.Tower(mode, x.shape[-1], seed)
    text = pen.Tower(mode, lookup.shape[-1], seed+100)
    # Unit token mass. Input weights act as a trainable word embedding table.
    text.p["win" if text.hx else "input"] *= np.sqrt(lookup.shape[-1])
    return vision, text


def batches(seed):
    rng = np.random.default_rng(7000 + seed)
    for epoch in range(EPOCHS):
        if epoch % 5 == 0:
            caption_order = rng.random((N,5)).argsort(1)
        order = rng.permutation(N)
        for batch in np.split(order, N//BATCH):
            yield batch, caption_order[batch, epoch%5]


def predict(net, x):
    return pen.normalize(net.forward(x))[0]


def bp(method, seed, x, ids, lookup):
    timer = pen.start()
    pair = views(x, ids, lookup, seed, method)
    states = [[{k:np.zeros_like(v) for k,v in model.p.items()} for _ in range(2)] for model in pair]
    epoch_loss = np.zeros(EPOCHS)
    for step,(batch,index) in enumerate(batches(seed), 1):
        image = pair[0].forward(x[batch])
        words = pair[1].forward(lookup[ids[batch,index]])
        loss, grads = pen.contrastive(image, words)
        epoch_loss[(step-1)//(N//BATCH)] += len(batch)*loss/N
        for model, grad, state in zip(pair, grads, states):
            pen.adam(model.p, model.backward(grad), *state, step, lr=.004)
    timing = pen.timing(timer)
    if not np.isfinite(epoch_loss).all():
        raise FloatingPointError("loss")
    params = sum(a.size for net in pair for a in net.p.values())
    valid = ids[N:].reshape(-1,T)
    vi = predict(pair[0], x[N:])
    tx = predict(pair[1], lookup[valid])
    score = vi @ tx.T
    row = dict(params=params, seconds=timing, ce=np.round(epoch_loss[[0,-1]],6).tolist())
    if pair[0].hx:
        row["down_pct"] = [round(float(net.stats[0]/(n*T*pen.H))*100,6)
                           for net,n in zip(pair, (M,5*M))]
    if method in ("hx", "attention"):
        # Keep the right-padding length; reverse the observed word order.
        pos = np.arange(T)[None,:]
        reverse = np.where(valid>=0, (valid>=0).sum(1, keepdims=True)-1-pos, pos)
        reversed_ids = np.take_along_axis(valid, reverse, axis=1)
        row.update(reverse_x=summary(predict(pair[0], x[N:,::-1]) @ tx.T),
                   reverse_y=summary(vi @ predict(pair[1], lookup[reversed_ids]).T))
    return row, score


def normalized(a):
    return pen.normalize(a)[0]


def fixed_visual(x):
    # Global moments and four spatial quadrants of the same descriptors.
    quadrants = x.reshape(-1, 2,2,2,2, x.shape[-1]).mean((2,4)).reshape(len(x),-1)
    return np.column_stack([normalized(x.mean(1)), normalized(x.std(1)), normalized(quadrants)])


def features(net, x, method):
    net.forward(x)
    if "_time" in method or "tfidf" in method:
        return net.tape[1][:,1:].reshape(len(x),4,T//4,pen.H).mean(2).reshape(len(x), -1)
    return net.hidden


def input_features(method, pair, x, ids, lookup, grams):
    if method.startswith("raw"):
        return fixed_visual(x), normalized(grams.reshape(len(x)*5,-1))
    a = features(pair[0], x, method)
    if method.endswith("_tfidf"):
        return a, normalized(grams.reshape(len(x)*5,-1))
    rows = [features(pair[1],lookup[part],method)
            for part in np.array_split(ids.reshape(-1,T), 5)]
    return a, np.vstack(rows)


def fit_heads(a,b,method):
    # One supervised pair per image. The training target is the mean of five
    # text vectors. At evaluation each original sentence forms a separate query.
    labels = b.reshape(len(a),5,-1).mean(1)
    if "ridge" in method:
        x0,y0 = a.mean(0),labels.mean(0)
        A = a-x0
        w = np.linalg.solve(A.T @ A + .5*np.eye(A.shape[1]), A.T @ (labels-y0))
        return [(w,-x0@w),(None,-y0)], None
    return pen.maps(a,labels)


def cca(method,seed,x,ids,lookup,grams):
    start = pen.start()
    pair = None if method in STATIC else views(x, ids, lookup, seed, method.split("_")[0])
    a,b = input_features(method,pair,x[:N],ids[:N],lookup,grams[:N])
    if method.endswith("_wrong"):
        perm = pen.derange(np.zeros(N),seed)
        b = b.reshape(N,5,-1)[perm].reshape(5*N,-1)
    maps,corr = fit_heads(a,b,method)
    timing = pen.timing(start)
    fitted = sum((0 if w is None else w.size)+bias.size for w,bias in maps)
    a,b = input_features(method,pair,x[N:],ids[N:],lookup,grams[N:])
    vi,tx = [normalized((u if w is None else u @ w) + bias)
             for u,(w,bias) in zip((a,b),maps)]
    return dict(fitted=fitted, seconds=timing,
                train_corr=None if corr is None else round(corr,6)), vi@tx.T


def statistics(results, draws=5000):
    """Shared pair-label permutations and fixed-gallery paired query bootstrap."""
    methods = sorted(results)
    rng = np.random.default_rng(94811)
    permutations = rng.random((draws,M)).argsort(1)
    boot = rng.multinomial(M,np.full(M,1/M), size=3000)
    rows = {}
    points = {}
    for key in methods:
        matrix = np.mean(results[key],axis=0)
        observed = matrix[np.arange(M),np.arange(M)]
        values = observed.mean(0)*100
        points[key] = observed.mean(1)*100
        null = matrix.mean(2)[np.arange(M)[None,:], permutations].mean(1)*100
        p = ((null >= values.mean()-1e-10).sum()+1)/(draws+1)
        rows[key] = dict(recall=np.round(values,6).tolist(), mean=round(float(values.mean()),6),
                         permutation_p=round(float(p),7), bonf=round(min(1., float(p)*len(methods)),7),
                         null_mean=round(float(null.mean()),6))
    estimates = {}
    for key,other in [("bp/hx","bp/"+s) for s in BP if s!="hx"] + [
            ("bp/hx","cca/hx"), ("bp/hx","cca/raw_ridge"),
            ("cca/hx_time","cca/hx_time_wrong"), ("cca/hx_time","cca/leak_time"),
            ("cca/hx_tfidf","cca/leak_tfidf"), ("cca/raw_ridge","cca/raw_ridge_wrong")]:
        d = points[key]-points[other]
        estimates[key+" minus "+other] = np.round([d.mean(), * np.quantile(boot@d/M,[.025,.975])],6).tolist()
    return rows,estimates


def run():
    x, ids, lookup, grams, info = photo_data.data()
    # Exact zeros for padded positions. Real words have one nonzero component.
    lookup = lookup/np.sqrt(lookup.shape[1])
    out = dict(data=info, protocol=dict(numpy=np.__version__, scipy=scipy.__version__,
               pillow=pil_version, epochs=EPOCHS, batch=BATCH, seeds=SEEDS, width=pen.H,
               out=pen.D, times="wall_s thread_s", recall_pct="image-text 1,5,10 then text-image 1,5,10",
               permutations=5000, boot=3000), rows=[],
               chance_pct=np.round(np.asarray(metrics.chance(M))*100,6).tolist())
    runs = {}
    for seed in SEEDS:
        rng = np.random.default_rng(2023+seed)
        for algo,modes in (("bp",BP), ("cca",CCA+STATIC)):
            for mode in rng.permutation(modes).tolist():
                if mode in ("raw_cca","raw_ridge") and seed != SEEDS[0]:
                    continue
                key = algo+"/"+mode
                args = (mode,seed,x,ids,lookup)
                row, score = bp(*args) if algo=="bp" else cca(*args,grams)
                row.update(name=key,seed=seed,recall=summary(score))
                out["rows"].append(row)
                runs.setdefault(key,[]).append(utility(score))
                print(key, seed, round(float(np.mean(row["recall"])),3),row["seconds"],flush=True)
    if len(set(row["params"] for row in out["rows"] if "params" in row)) != 1:
        raise ValueError("unequal BP counts")
    out["summary"],out["differences"] = statistics(runs)
    (HERE/"result.json").write_text(json.dumps(out,indent=1,allow_nan=False)+"\n")


if __name__ == "__main__":
    with pen.threadpool_limits(limits=1):
        run()
