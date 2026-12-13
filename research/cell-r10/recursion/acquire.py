"""Frozen R10 panel. Fetch exact upstream files only into an external scratch directory."""
import os
for key in ["OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"]:
    os.environ[key] = "1"

import argparse
import subprocess as sp
import time
import concurrent.futures
import io
import hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.io.arff import loadarff
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
from sklearn.svm import SVC
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.impute import SimpleImputer

from ledger import HOME, ACTIONS, COLUMNS, HEADER, read, save, check, sha

SOURCES = {
    "data": ("vincentarelbundock/Rdatasets", "1dcc2bf5f955cc1224a3e1307256e1fe86b68dae"),
    "arff": ("renatopp/arff-datasets", "c59f172882592bb58982cc54d2d3c8a2b57e9b73"),
}


def tasks():
    for line in (HOME/"tasks.txt").read_text().splitlines():
        name, target, *drop = line.split()
        pkg, base = name.split("/", 1)
        if pkg in ("classification", "regression", "statlib"):
            family, path = "arff", name + ".arff"
            group = base.split("/")[-1].split("_")[0]
            if group == "breast.w":
                group = "breast.cancer"
        else:
            family, path, group = "data", "csv/" + name + ".csv", pkg
        yield family, group, name, path, target, drop


def fetch(root):
    for panel, (repo, pin) in SOURCES.items():
        folder = root/panel
        if folder.exists():
            continue
        sp.run(["git", "init", "-q", folder], check=True)

        def run(*args, **kw):
            sp.run(["git", "-C", folder, *args], check=True, **kw)

        run("remote", "add", "origin", f"https://github.com/{repo}.git")
        run("fetch", "--quiet", "--depth=1", "--filter=blob:none", "origin", pin)
        paths = "".join(f"/{t[3]}\n" for t in tasks() if t[0] == panel)
        run("sparse-checkout", "set", "--no-cone", "--stdin", input=paths.encode())
        run("checkout", "-q", "--detach", pin)


def encode(a, b, nums):
    x, y = [], []
    if nums.any():
        im = SimpleImputer(strategy="median", keep_empty_features=True)
        z = im.fit_transform(a[:, nums].astype(float))
        t = im.transform(b[:, nums].astype(float))
        scale = StandardScaler()
        x.append(scale.fit_transform(z))
        y.append(scale.transform(t))
    if (~nums).any():
        u, v = a[:, ~nums].astype(str), b[:, ~nums].astype(str)
        keep = [j for j in range(u.shape[1]) if len(set(u[:, j])) <= 64]
        if keep:
            one = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
            x.append(one.fit_transform(u[:, keep]))
            y.append(one.transform(v[:, keep]))
    A, B = np.concatenate(x, axis=1), np.concatenate(y, axis=1)
    assert A.shape[1] and np.isfinite(A).all() and np.isfinite(B).all()
    return A, B


def model(j, seed):
    if j >= 69:
        return SVC(C={69: 1., 70: 3., 71: 10.}[j], gamma="scale", random_state=seed)
    cls = RandomForestClassifier if j == 53 else ExtraTreesClassifier
    p, leaf = (1., 1) if j == 50 else (.5, 2)
    return cls(n_estimators=16, max_features=p, min_samples_leaf=leaf, random_state=seed, n_jobs=1)


def frame(raw, family):
    if family == "data":
        try:
            f = pd.read_csv(io.BytesIO(raw), low_memory=False)
        except UnicodeDecodeError:
            f = pd.read_csv(io.BytesIO(raw), low_memory=False, encoding="latin1")
        return f.drop(columns=["rownames"])
    rows, _ = loadarff(io.StringIO(raw.decode("latin1")))
    df = pd.DataFrame(rows)
    for col in df:
        if df[col].dtype == object:
            df[col] = df[col].str.decode("latin1")
    return df


def build(job):
    root, screen, task = job
    panel, cluster, name, path, label, drop = task
    target, cls = label.lstrip("!"), label.startswith("!")
    folder = root/panel
    pin = SOURCES[panel][1]
    raw = (folder/path).read_bytes()
    obj = sp.check_output(["git", "-C", folder, "rev-parse", pin + ":" + path]).strip().decode()
    assert hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == obj
    df = frame(raw, panel)
    count = len(df)
    df = df.drop(columns=drop).dropna(subset=[target])
    if panel == "arff":
        df = df[df[target] != "?"]
    Y = df.pop(target)
    mask = ~df.duplicated()
    nums = np.array([pd.api.types.is_numeric_dtype(df[k]) for k in df])
    x, y = df[mask].to_numpy(dtype=object), Y[mask].to_numpy()
    index = [panel, cluster, name, path, sha(raw), target, ("class" if cls else "median"),
             count, len(y), x.shape[1]]
    scores, costs = [], []
    for rep in range(4):
        seed = int(sha(f"inherit10:{name}:{rep}".encode())[:8], 16)
        ix = np.random.default_rng(seed).permutation(len(y))[:960]
        a = len(ix)//2
        b = (len(ix)-a)//2
        c = len(ix)-a-b
        z = y[ix]
        z = z.astype(str) if cls else (z > np.median(z[:a])).astype(int)
        assert b >= 15 and len(set(z[:a])) >= 2, name
        ts = time.process_time_ns()
        A, B = encode(x[ix[:a]], x[ix[a:]], nums)
        prep = time.process_time_ns()-ts
        if screen:
            continue
        gate, audit, cost = [], [], []
        for j in ACTIONS:
            est = model(j, seed)
            start = time.process_time_ns()
            pred = est.fit(A, z[:a]).predict(B)
            cost.append(time.process_time_ns()-start)
            ok = pred == z[a:]
            gate.append(int(ok[:b].sum()))
            audit.append(int(ok[b:].sum()))
        scores.append([panel, cluster, name, rep, a, b, c, seed, *gate, *audit])
        costs.append([name, rep, prep, *cost])
    return index, scores, costs


def run(root, screen, jobs):
    fetch(root)
    with concurrent.futures.ProcessPoolExecutor(max_workers=jobs) as p:
        index, scores, costs = zip(*p.map(build, [(root, screen, t) for t in tasks()]))
    assert len(index) == len({v[4] for v in index})
    old = read(HOME/"history-index.csv")
    for i, field in [(2, "project"), (3, "path"), (4, "sha256")]:
        assert not set(v[i] for v in index).intersection(v[field] for v in old)
    if screen:
        save(HOME/"index.csv", HEADER, index)
    else:
        assert [[m[k] for k in HEADER] for m in read(HOME/"index.csv")] == [
            list(map(str, m)) for m in index]
        save(HOME/"holdout.csv.gz", COLUMNS, sum(scores, []))
        save(HOME/"cost-ns.csv", ["project", "rep", "prep"] + list(ACTIONS), sum(costs, []))
        check(read(HOME/"index.csv"), read(HOME/"holdout.csv.gz"))
    print("projects", len(index), "clusters", len({(v[0], v[1]) for v in index}),
          "fits", sum(map(len, scores))*len(ACTIONS))


if __name__ == "__main__":
    q = argparse.ArgumentParser()
    q.add_argument("root", type=Path)
    q.add_argument("--screen", action="store_true")
    q.add_argument("--jobs", type=int, default=2)
    args = q.parse_args()
    run(args.root, args.screen, args.jobs)
