"""Exploratory exact row and feature edits of the affine visual-to-text ridge head."""
import json
import retrieve as r
from retrieve import np, pen
from photo_data import data, N, M

LAMBDA = .5
MODES = ("hx", "linear", "leak", "no_call", "no_panic")


def normal(x):
    # Last coordinate is the unpenalized intercept.
    eye = np.eye(x.shape[1])
    eye[-1, -1] = 0
    return x.T @ x + LAMBDA * eye


def base(x, y):
    a = normal(x)
    p = np.linalg.solve(a, np.eye(len(a)))
    return np.linalg.solve(a, x.T @ y), p


def update(w, p, x, y, sign):
    """Woodbury with sign +1 for insertion, -1 for deleting previously included rows."""
    if sign not in (1, -1):
        raise ValueError("invalid row edit")
    k = p @ x.T
    s = np.eye(len(x)) + sign * x @ k
    gain = sign * np.linalg.solve(s, k.T).T
    # P' X^T = P X^T (I +/- X P X^T)^-1.
    return w + gain @ (y - x @ w), p - gain @ k.T


def extend(x, y, z, w, p):
    """Optimize added features and refit the old coefficients in one block solve."""
    d = p @ (x.T @ z)
    s = z.T @ (z - x @ d) + LAMBDA * np.eye(z.shape[1])
    h = np.linalg.solve(s, z.T @ (y - x @ w))
    gain = float(np.sum(h * (s @ h)))
    return np.vstack([h, w-d@h]), gain


def objective(x,y,w):
    return float(np.sum((x@w-y)**2) + LAMBDA*np.sum(w[:-1]**2))


def error(a, b):
    return float(np.max(np.abs(a-b)))


def predict(x, w, origin, targets):
    return r.normalized(x @ w-origin) @ r.normalized(targets-origin).T


def row_edits(x, y, test_text):
    blocks = [slice(80+i*16, 80+(i+1)*16) for i in range(5)]
    w, p = base(x[:80],y[:80])
    history = []
    for sign in (1,-1):
        for ix in blocks if sign == 1 else reversed(blocks):
            w,p = update(w,p,x[ix],y[ix],sign)
            n = ix.stop if sign==1 else ix.start
            v,q = base(x[:n],y[:n])
            score = predict(x[N:],w,y[:n].mean(0),test_text)
            expected = predict(x[N:],v,y[:n].mean(0),test_text)
            history.append(dict(sign=sign, rows=n, weight_max=error(w,v), inverse_max=error(p,q),
                                score_max=error(score,expected), mean=round(float(np.mean(r.summary(score))),6)))
    return history


def main():
    x_tokens,_,_,grams,info = data()
    photos = r.fixed_visual(x_tokens)
    x = np.column_stack([photos, np.ones(len(photos))])
    text = r.normalized(grams.reshape(len(grams)*5, -1))
    y = text[:N*5].reshape(N,5,-1).mean(1)
    candidates = text[N*5:]
    origin = y.mean(0)
    out = dict(data=info, lambda_ridge=LAMBDA, exploratory=True,
               edits=row_edits(x,y,candidates), gains={}, retrieval={})
    w,p = base(x[:N],y)
    ref = predict(x[N:],w,origin,candidates)
    reference = r.metrics.by_image(ref)
    out["base"] = r.summary(ref)
    out["objective"] = objective(x[:N],y,w)
    rng = np.random.default_rng(35341)
    bootstrap = rng.multinomial(M, np.full(M,1/M), size=3000)
    for mode in MODES:
        records = []
        groups = []
        for seed in pen.SEEDS:
            net = pen.Tower(mode, x_tokens.shape[-1], seed)
            # No centering/scaling across the held-out set. Keep a single unit of
            # energy for the additional block, shared across every comparison.
            z = r.normalized(r.features(net,x_tokens,mode+"_time"))
            expanded = np.column_stack([z,x])
            edited, train_gain = extend(x[:N],y,z[:N],w,p)
            full = np.linalg.solve(normal(expanded[:N]), expanded[:N].T@y)
            measured_gain = out["objective"] - objective(expanded[:N],y,edited)
            actual = predict(expanded[N:],edited,origin,candidates)
            exact = predict(expanded[N:],full,origin,candidates)
            records.append(dict(seed=seed, gain=round(train_gain,9), gain_abs_err=abs(train_gain-measured_gain),
                         coefficient_max=error(edited,full),score_max=error(actual,exact)))
            groups.append(r.metrics.by_image(actual))
        d = (np.mean(groups,axis=0)-reference).mean(1)*100
        out["gains"][mode] = records
        out["retrieval"][mode] = dict(recall=np.round(np.mean(groups,axis=(0,1))*100,6).tolist(),
                                      delta_pp=np.round([d.mean(), *np.quantile(bootstrap@d/M,[.025,.975])],6).tolist())
    validate(out)
    (r.HERE/"edits.json").write_text(json.dumps(out,allow_nan=False,indent=1)+"\n")
    print("row edits",len(out["edits"]),"feature edits",sum(map(len,out["gains"].values())))
    print("max row error",max(t["weight_max"] for t in out["edits"]))
    for mode,row in out["retrieval"].items():
        print(mode, np.mean(row["recall"]), row["delta_pp"])


def validate(out):
    if [(t["sign"],t["rows"]) for t in out["edits"]] != [(1,i) for i in range(96,161,16)]+[
            (-1,i) for i in range(144,79,-16)]:
        raise ValueError("incomplete row replay")
    for t in out["edits"]:
        if not all(0 <= t[k] < 1e-9 for k in ("weight_max","inverse_max","score_max")):
            raise ValueError("row edit mismatch")
    for mode in MODES:
        if [t["seed"] for t in out["gains"][mode]] != list(pen.SEEDS):
            raise ValueError("feature run missing")
        for t in out["gains"][mode]:
            if not (t["gain"] >= 0 and all(0 <= t[k] < 1e-9 for k in ("gain_abs_err","coefficient_max","score_max"))):
                raise ValueError("feature edit mismatch")
        point,lo,hi = out["retrieval"][mode]["delta_pp"]
        np.testing.assert_allclose(np.mean(out["retrieval"][mode]["recall"])-np.mean(out["base"]),
                                   point,atol=2e-6)
        if lo>hi:
            raise ValueError("invalid confidence interval")


if __name__ == "__main__":
    with pen.threadpool_limits(limits=1):
        main()
