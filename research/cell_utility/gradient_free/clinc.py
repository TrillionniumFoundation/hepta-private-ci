"""Two-phase CLINC150 coarse routing. No use of validation for selection."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import platform
import re
import subprocess
from time import perf_counter_ns
import unicodedata

import numpy as np
import scipy
import sklearn
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits

import hybrid as h
from . import g1, g4

REV = "828f8093932c8fe6ca7936c3d2e52903b1c523de"
METHODS = ("bp", "variable_projection", "column_search", "frozen", "g4_p")
POLITE = {"please", "hey", "hi", "hello", "kindly", "thanks", "thank"}
HERE = Path(__file__).parent


def digest(obj):
    return hashlib.sha256(obj).hexdigest()


def canonical(obj):
    return json.dumps(obj, separators=(",", ":"), sort_keys=True, allow_nan=False).encode()


def corpus(root, name):
    return subprocess.check_output(["git", "-C", str(root), "show", REV+":data/"+name+".json"])


def array(raw, split):
    """Decode only the selected array. Neither validation nor out-of-scope is needed."""
    if split not in ("train", "test"):
        raise ValueError("unknown split")
    matches = list(re.finditer(rb'"'+split.encode()+rb'"\s*:\s*(?=\[)', raw))
    if len(matches) != 1:
        raise ValueError("missing or duplicate split")
    start = matches[0].end()
    depth, quoted, escaped = 0, False, False
    for i in range(start, len(raw)):
        char = raw[i]
        if escaped:
            escaped = False
        elif quoted and char == 92:
            escaped = True
        elif char == 34:
            quoted = not quoted
        elif not quoted and char == 91:
            depth += 1
        elif not quoted and char == 93:
            depth -= 1
            if depth == 0:
                return json.loads(raw[start:i+1])
    raise ValueError("incomplete array")


def key(intent):
    return digest(("cell-g4-held-20261224/"+intent).encode())


def partition(domains):
    if len(domains) != 10 or any(len(v) != 15 for v in domains.values()):
        raise ValueError("unexpected domain structure")
    labels, held = {}, set()
    for cls, domain in enumerate(sorted(domains)):
        group = domains[domain]
        held.update(sorted(group, key=key)[:3])
        labels.update(dict.fromkeys(group, cls))
    if len(labels) != 150 or len(held) != 30:
        raise ValueError("non-unique intent")
    return labels, held


def select(rows, labels, held, count, novel):
    if Counter(r[1] for r in rows) != dict.fromkeys(labels, count):
        raise ValueError("unexpected official split coverage")
    return [(text, intent) for text, intent in rows if (intent in held) == novel]


def signature(text):
    words = re.findall("[a-z]+|[0-9]+", unicodedata.normalize("NFKC", text).casefold())
    return tuple("#" if w.isdigit() else w for w in words if w not in POLITE)


class Templates:
    def __init__(self, texts):
        self.exact = {signature(text) for text in texts}
        self.bags = list(set(map(frozenset, self.exact)))
        self.postings = defaultdict(list)
        for i, bag in enumerate(self.bags):
            for word in bag:
                self.postings[word].append(i)

    def near(self, sig):
        terms = frozenset(sig)
        if not terms:
            return True
        candidates = set(i for word in terms for i in self.postings.get(word, ()))
        # 5 * intersection >= 4 * union, with a necessary length bound.
        for i in candidates:
            bag = self.bags[i]
            if 5*min(len(bag), len(terms)) >= 4*max(len(bag), len(terms)):
                if 9*len(bag & terms) >= 4*(len(bag)+len(terms)):
                    return True
        return False

    def indices(self, texts):
        seen, ids = set(), []
        removed = dict(exact=0, near=0, duplicate=0)
        for i, text in enumerate(texts):
            sig = signature(text)
            if sig in self.exact:
                removed["exact"] += 1
            elif self.near(sig):
                removed["near"] += 1
            elif sig in seen:
                removed["duplicate"] += 1
            else:
                ids.append(i)
                seen.add(sig)
        return np.asarray(ids, dtype=int), removed


def fit_features(texts, y):
    vectors = FeatureUnion([
        ("word", TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=8192,
                                 sublinear_tf=True)),
        ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2,
                                 max_features=8192, sublinear_tf=True)),
    ])
    raw = normalize(vectors.fit_transform(texts))
    centroids = normalize(np.asarray(raw.T @ y).T)
    svd = TruncatedSVD(n_components=96, n_iter=4, random_state=17)
    dense = svd.fit_transform(raw)
    mean, sd = dense.mean(axis=0), dense.std(axis=0)
    sd[sd < 1e-10] = 1.
    state = vectors, centroids, svd, mean, sd
    return state, h.augment((dense-mean)/sd)


def feature_digest(state):
    vectors, centroids, svd, mean, sd = state
    ordered = vectors.get_feature_names_out().tolist()
    idf = np.concatenate([v.idf_ for _, v in vectors.transformer_list])
    return digest(canonical(ordered)+b"".join(a.tobytes() for a in (centroids, svd.components_, mean, sd, idf)))


def endpoint(x, y, seed, method):
    """Match HYBRID/G4 parameter updates, without a validation argument."""
    if method == "g4_p":
        lib = g4.Exchange(x, y, g4.dictionary(x, y, seed, "P"))
        for step in range(max(h.CHECKPOINTS)+1):
            if step:
                lib.step()
            if step in h.CHECKPOINTS:
                b, z = lib.model()
                w = h.readout(z, y)
                if abs(lib.objective()/(2*len(x))-h.loss(z, y, b, w)) > 1e-10:
                    raise ArithmeticError("rank update drift")
                lib.reset()
        return b, w
    if method not in METHODS:
        raise ValueError(method)
    rng, b, w = g1.init(x, y, seed)
    z = h.hidden(x, b)
    if method != "bp":
        w = h.readout(z, y)
    if method == "frozen":
        return b, w
    partial = method == "variable_projection"
    params = (b,) if partial else (b, w)
    state = [(np.zeros_like(a), np.zeros_like(a)) for a in params]
    for step in range(1, max(h.CHECKPOINTS)+1):
        if method == "column_search":
            h.replace_column(x, y, b, z, rng, step)
            if step in h.CHECKPOINTS:
                w = h.readout(z, y)
        else:
            grad = h.gradients(x, z, y, b, w, body_only=partial)
            h.adam(params, grad, state, step)
            z = h.hidden(x, b)
            if partial:
                w = h.readout(z, y)
    return b, w


def model_hash(model):
    b, w = model
    return digest(b.tobytes()+w.tobytes())


def fit(root):
    start = perf_counter_ns()
    metadata = corpus(root, "domains")
    raw = corpus(root, "data_full")
    labels, held = partition(json.loads(metadata))
    rows = select(array(raw, "train"), labels, held, 100, False)
    texts = [text for text, _ in rows]
    targets = np.eye(10)[[labels[intent] for _, intent in rows]]
    loaded = perf_counter_ns()
    state, x = fit_features(texts, targets)
    embedded = perf_counter_ns()
    linear = h.readout(x, targets)
    times = dict(prepare_ms=(loaded-start)/1e6, features_ms=(embedded-loaded)/1e6,
                 linear_ms=(perf_counter_ns()-embedded)/1e6)
    fixed = dict(commit=REV, data=digest(raw), domains=digest(metadata), train=len(rows),
                 held=digest(canonical(sorted(held))), features=feature_digest(state),
                 sparse_width=state[1].shape[1], linear=digest(linear.tobytes()),
                 code={p.name: digest(p.read_bytes()) for p in
                       (Path(__file__), Path(h.__file__), Path(g1.__file__), Path(g4.__file__))},
                 environment=dict(python=platform.python_version(), numpy=np.__version__,
                                  sklearn=sklearn.__version__, scipy=scipy.__version__),
                 models={})
    models = {}
    for seed in h.SEEDS:
        order = np.random.default_rng(16000+seed).permutation(METHODS).tolist()
        models[seed], times[str(seed)], fixed["models"][str(seed)] = {}, {}, {}
        for method in order:
            begin = perf_counter_ns()
            model = endpoint(x, targets, seed, method)
            times[str(seed)][method] = (perf_counter_ns()-begin)/1e6
            models[seed][method] = model
            fixed["models"][str(seed)][method] = model_hash(model)
    return dict(identity=fixed, clocks=times), (labels, held, raw, texts, state, linear, models)


def aggregate(groups, accuracy, domain_ids):
    """Intent-macro estimates. Resample intents in each domain, preserving pairs."""
    n = len(groups)
    by_domain = [np.flatnonzero(domain_ids == d) for d in range(10)]
    if n < 1 or any(not len(g) for g in by_domain):
        raise ValueError("missing domain")
    rng = np.random.default_rng(5419)
    draws = np.column_stack([rng.choice(group, (5000, len(group))) for group in by_domain])
    means = {k: a.mean(axis=0) for k, a in accuracy.items()}
    estimates = {}
    for name, values in means.items():
        diff = values-means["bp"]
        estimates[name] = dict(
            macro=float(values.mean()), per_seed=accuracy[name].mean(axis=1).tolist(),
            by_intent=values.tolist(), delta_bp=float(diff.mean()),
            paired_percentiles=np.quantile(diff[draws].mean(axis=1), [.025, .975]).tolist())
    return estimates


def panel(rows, labels, inputs, templates):
    texts = [text for text, _ in rows]
    intents = np.asarray([intent for _, intent in rows])
    truth = np.asarray([labels[i] for i in intents])
    names = sorted(set(intents), key=key)
    domain_ids = np.asarray([labels[i] for i in names])
    state, linear, models = inputs
    vectors, centroid, svd, mean, sd = state
    sparse = normalize(vectors.transform(texts))
    x = h.augment((svd.transform(sparse)-mean)/sd)
    pred = {"centroid": np.asarray(sparse @ centroid.T).argmax(axis=1)[None, :],
            "linear": (x @ linear).argmax(axis=1)[None, :]}
    for method in METHODS:
        output = []
        for seed in h.SEEDS:
            b, w = models[seed][method]
            output.append((h.hidden(x, b) @ w).argmax(axis=1))
        pred[method] = np.asarray(output)
    keep, removed = templates.indices(texts)
    report = dict(removed=removed, domain_ids=domain_ids.tolist(), intent_order=digest(canonical(names)))
    for tag, indices in (("all", np.arange(len(rows))), ("filtered", keep)):
        groups = [indices[intents[indices] == name] for name in names]
        counts = [len(g) for g in groups]
        metrics = None
        if min(counts):
            accuracy = {k: np.column_stack([(a[:, g] == truth[g]).mean(axis=1) for g in groups])
                        for k, a in pred.items()}
            metrics = aggregate(groups, accuracy, domain_ids)
        report[tag] = dict(rows=len(indices), counts=counts, scores=metrics)
    return report


def decision(novel):
    final = novel["filtered"]
    s = final["scores"]
    tests = dict(coverage=min(final["counts"]) >= 10,
                 floor=s is not None and s["g4_p"]["macro"] >= .25,
                 vs_bp=s is not None and s["g4_p"]["delta_bp"] >= -.03,
                 vs_centroid=s is not None and s["g4_p"]["macro"] >= s["centroid"]["macro"])
    return dict(tests=tests, passed=all(tests.values()))


def evaluate(current, saved, context):
    if current["identity"] != saved["identity"]:
        raise ValueError("frozen inputs, implementation or models changed")
    labels, held, raw, texts, *inputs = context
    rows = array(raw, "test")
    templates = Templates(texts)
    novel = panel(select(rows, labels, held, 30, True), labels, inputs, templates)
    known = panel(select(rows, labels, held, 30, False), labels, inputs, templates)
    return dict(receipt=digest(canonical(saved)), novel=novel, known=known,
                decision=decision(novel), replay_clocks=current["clocks"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("fit", "score"))
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        receipt, data = fit(args.root)
        if args.phase == "score":
            receipt = evaluate(receipt, json.loads((HERE/"clinc_freeze.json").read_bytes()), data)
        print(canonical(receipt).decode())
