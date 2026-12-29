"""Counterfactual service on published BANKING77 first-layer responses.

Only aggregate numbers are emitted. No queries, logits, labels or predictions are saved.
"""
import io
import re
from replay import Path, csv, json, hashlib, np, sha, update, parameters, forward

PUBLIC = {"categories.json": "cdd2a5c77a4079a455f8fb7e751d1ecee0e2a5a4",
          "test.csv": "799687a8367359432985b8b13d85a2baf73f92dd"}
PIN = {"program.tsv": "d7ec1d30b0ccc9e0c0bc6831a46d0abffe087917b3e481e199d606fac13a8a50",
       "vocabulary.tsv": "3699ca30b7abc5e946ba5e916f0223b4f17688c4c6bb5d1767a1b8f88e066c17",
       "scored.json": "0eea6f185794af086ed68b1a4a0695a3382ee5677ae57245131cc226dfa47874",
       "grid.json": "9a55f4989bfea6cf1ae308e557aa5f919ccb7058a6402d9b4abe2aa10daea0ca"}
SHARES = [0., .01, .10, .2475, .25, .50, 1.]


def read(path):
    raw = path.read_bytes()
    if path.name in PUBLIC:
        assert hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest() == PUBLIC[path.name]
    else:
        assert sha(raw) == PIN[path.name]
    return raw.decode("utf-8-sig")


def reconstruct(repo, folder):
    tables = repo/"tools/hcsn/intent77_20261228"
    names = json.loads(read(folder/"categories.json"))
    rows = list(csv.reader(io.StringIO(read(folder/"test.csv"))))[1:]
    assert len(rows) == 3080 and len(set(names)) == 77
    def lex(s):
        return tuple(re.findall("[a-z0-9]+", s.lower().translate({39: None, 8217: None})))
    def terms(s):
        tokens = lex(s)
        return {tokens[i:i+k] for k in lengths for i in range(len(tokens)+1-k)}
    vocab = {name: set(map(lex, values.split("|"))) for name, values in
             (line.split("\t") for line in read(tables/"vocabulary.tsv").splitlines())}
    lengths = {len(s) for choices in vocab.values() for s in choices}
    stream = [terms(row[0]) for row in rows]
    bits = {name: np.array([bool(seq & options) for seq in stream], dtype=int)
            for name, options in vocab.items()}
    for src, dst in [("atm", "withdraw"), ("cheque", "cash")]:
        bits[dst] |= bits[src]
    u, c = [], []
    for line in read(tables/"program.tsv").splitlines():
        index, must, modifier = line.split("\t")
        assert int(index) == len(u)
        n = len(must.split())
        count = sum(bits[token] for token in must.split())
        value = (14-2*n)*count-5*n
        for token in modifier.split():
            word, weight = token.split(":")
            value += int(weight)*bits[word]
        u.append(value)
        c.append(2*count//n)
    y = np.array([names.index(row[1]) for row in rows])
    return np.array(u).T.copy(), np.array(c).T.copy(), y, np.stack(list(bits.values()), axis=1)


def rate(c):
    return 1/(1+np.exp(2.5-2*c))


def table(service=None, repair=False):
    # The integer domain is deliberately larger than the observed inputs.
    u, c = np.meshgrid(np.arange(-40, 41), np.arange(3), indexing="ij")
    old = .05+.95*rate(c)
    if service is None:
        dt = old
    else:
        if repair:
            v = (old/service-.05)/.75
            assert (v > 0).all() and (v < 1).all()
            time = np.log(v/(1-v))
        else:
            time = 2*c-2.5
        dt = service*(.05+.75/(1+np.exp(-time)))
    def b(sign):
        return update(.5, .5, sign*u/40., dt)[0]
    return 6*(b(1)-b(-1)), dt


def verify_scales(repo, runtime, u, c):
    saved = repo/"research/hcsn_intent77_20261228"
    scored = json.loads(read(saved/"scored.json"))["scales"]
    grid = json.loads(read(saved/"grid.json"))
    expected = dict(drive=np.stack((u, -u), axis=-1)/40.,
                    time=np.repeat((2*c-2.5)[:, :, None], 2, axis=2))
    bindings = {}
    for size in ["0.1B", "0.5B", "1B"]:
        ref = grid[size]
        bound = {}
        for name, v in expected.items():
            grid_hash = sha(v.astype("<f4").tobytes())
            assert ref[name] == grid_hash
            bound[name+"_grid"] = grid_hash
        if runtime is not None:
            with np.load(runtime/(size+".npz"), allow_pickle=False) as z:
                for name, v in expected.items():
                    raw = z[name]
                    assert raw.dtype == "<f4" and raw.shape == v.shape and np.isfinite(raw).all()
                    assert sha(raw.tobytes()) == scored[size][name]
                    delta = np.max(np.abs(raw-v))
                    assert delta <= 1e-4
                    assert np.array_equal(np.rint(raw.astype(float)*40), np.rint(v*40))
                    bound[name+"_preactivation"] = sha(raw.tobytes())
                    bound[name+"_max_abs_before_snap"] = delta
        bindings[size] = bound
    return bindings, grid["0.1B"]


def stats(s):
    pred = s.argmax(axis=1)
    best = np.partition(s, -2, axis=1)[:, -2:]
    gap = best[:, 1]-best[:, 0]
    return pred, (gap > 1e-4) & (best[:, 1] > 1e-4), gap


def evidence(repo, folder, runtime=None):
    u, c, y, bits = reconstruct(repo, folder)
    assert u.shape == c.shape == (3080, 77) and abs(u).max() <= 40 and 0 <= c.min() <= c.max() <= 2
    bindings, reference = verify_scales(repo, runtime, u, c)
    old_t, old_dt = table()
    old = old_t[u+40, c]
    pred, accepted, _ = stats(old)
    assert sha(pred.astype("<i8").tobytes()) == reference["output"]
    count = lambda event: int(event.sum())
    assert count(pred == y) == reference["correct"] and count(~accepted) == reference["deferred"]
    def evaluate(share=None, repair=False):
        scores, dt = table(share, repair)
        score = scores[u+40, c]
        candidate, direct, gap = stats(score)
        change = candidate != pred
        err = candidate != y
        rows_reordered = 0
        inversions = 0
        for i in range(0, len(old), 128):
            prev = old[i:i+128]
            after = score[i:i+128]
            switch = np.triu((prev[:, :, None]-prev[:, None, :]) *
                             (after[:, :, None]-after[:, None, :]) < 0, 1)
            rows_reordered += count(switch.any((1, 2)))
            inversions += count(switch)
        return dict(text_service=share, remap=repair, correct=count(~err), near=count(gap <= 1e-4),
                    strict_inversions=inversions, rows_with_inversions=rows_reordered,
                    candidates=count(direct), candidate_correct=count(~err & direct),
                    changed=count(change), changed_both_candidates=count(change & direct & accepted),
                    lost_old_candidate=count(accepted & ~direct), gained_candidate=count(direct & ~accepted),
                    right_to_wrong=count((pred == y) & err), wrong_to_right=count((pred != y) & ~err),
                    median_top_gap=float(np.median(gap)), max_grid_error=float(abs(scores-old_t).max()),
                    max_dt_error=float(abs(dt-old_dt).max()))
    repaired = evaluate(1.25, True)
    assert repaired["changed"] == repaired["lost_old_candidate"] == repaired["gained_candidate"] == 0
    assert repaired["max_grid_error"] < 2e-14
    v = (old_dt[0]/1.25-.05)/.75
    return dict(test_rows=len(y), data_blobs=PUBLIC, pinned_sources=PIN, tensor_bindings=bindings,
                direct_edit=direct_edit(repo, bits, u, c, y),
                actual_arrays_verified=runtime is not None, original=evaluate(),
                joint_B1=[evaluate(s) for s in SHARES], repaired_B5_q25=repaired,
                original_dt=old_dt[0].tolist(), remapped_time_pre=np.log(v/(1-v)).tolist(),
                strict_service_lower=float(old_dt.max()/.8), strict_service_upper=float(old_dt.min()/.05),
                strict_budget_lower_q25=float(4*old_dt.max()/.8))


def weights(repo, remap):
    """Generate a full JointClockPortfolio tensor dictionary with exact public task weights."""
    tables = repo/"tools/hcsn/intent77_20261228"
    words = [line.split("\t")[0] for line in read(tables/"vocabulary.tsv").splitlines()]
    index = {w: j for j, w in enumerate(words)}
    W = np.zeros((77, 73), dtype=int)
    C = np.zeros_like(W)
    intercept = np.zeros(77, dtype=int)
    for row in read(tables/"program.tsv").splitlines():
        j, keys, options = row.split("\t")
        j = int(j)
        required = [index[k] for k in keys.split()]
        n = len(required)
        intercept[j] = -5*n
        W[j, required] = 14-2*n
        C[j, required] = 2//n
        for item in options.split():
            word, value = item.split(":")
            W[j, index[word]] = int(value)
    p = parameters(w=154, d=77, zero=True)
    # Three non-text modalities have no known targets and zero readout.
    p["actor.bias"][:] = np.log([.25, .245, .245, .245, .015])
    p["encoders.0.weight"][:73, :73] = np.eye(73)
    p["encoders.0.weight"][73:150, :73] = C
    tan = np.tanh(1.)
    t = 2*np.arange(3)-2.5
    if remap:
        v = ((.05+.95*rate(np.arange(3)))/1.25-.05)/.75
        t = np.log(v/(1-v))
    nonlinear = (t[2]-2*t[1]+t[0])/(np.tanh(2.)-2*tan)
    linear = t[1]-t[0]-nonlinear*tan
    for offset, sign in enumerate((1., -1.)):
        drive = slice(offset, 154, 2)
        time = slice(154+offset, 308, 2)
        p["rates.0.weight"][drive, :73] = sign*W/(40*tan)
        p["rates.0.bias"][drive] = sign*intercept/40
        p["rates.0.weight"][time, :73] = linear*C/tan
        p["rates.0.weight"][time, 73:150] = nonlinear*np.eye(77)
        p["rates.0.bias"][time] = t[0]
        p["readouts.0.weight"][:, drive] = (6*sign)*np.eye(77)
    assert (np.minimum(W, 0).sum(axis=1)+intercept).min() >= -40
    assert (np.maximum(W, 0).sum(axis=1)+intercept).max() <= 40
    assert (C >= 0).all() and (C.sum(axis=1) == 2).all()
    return p, W, C, intercept, index


def execute(p, bits, budget):
    if bits.ndim != 2 or bits.shape[1] != 73 or not np.isin(bits, [0, 1]).all():
        raise ValueError("expected closed 73-bit text indicators")
    output = []
    for i in range(0, len(bits), 128):
        chunk = bits[i:i+128]
        n = len(chunk)
        mask = np.tile([True, False, False, False], (n, 1))
        x = np.zeros((n, 4, 77))
        x[:, 0, :73] = chunk
        result = forward(p, x, mask, 1, budget)
        assert np.max(abs(result["shares"][:, 0, 0]-.25)) < 1e-14
        assert np.max(abs(result["spent"]-.985*budget)) < 1e-14
        assert not result["prediction"][:, 1:].any()
        output.append(result["prediction"][:, 0])
    return np.vstack(output)


def direct_edit(repo, bits, u, c, y):
    profiles = []
    for repair, budget in ((False, 1.), (True, 5.)):
        p, W, C, offset, index = weights(repo, repair)
        assert np.array_equal(bits@W.T+offset, u) and np.array_equal(bits@C.T, c)
        # Deliberately selected Boolean stress case. These are public rule indices, not an utterance.
        case = np.zeros((1, 73), dtype=int)
        case[0, [0, 5, 41, 42]] = 1
        case[0, index["cash"]] |= case[0, index["cheque"]]
        assert not (bits == case).all(axis=1).any()
        result = execute(p, np.vstack((bits, case)), budget)
        score, synthetic = result[:-1], result[-1:]
        scalar = table(budget*.25, repair)[0]
        expected = scalar[u+40, c]
        diff = np.max(abs(score-expected))
        level_gap = float(np.diff(np.unique(scalar)).min())
        assert diff < 2e-14 and level_gap > 1e-10
        raw, active, _ = stats(score)
        # At real ties, the declared lowest-index rule requires resolving floating point noise.
        stable = (score >= score.max(axis=1, keepdims=True)-1e-12).argmax(axis=1)
        want, checked, _ = stats(expected)
        assert np.array_equal(want, stable) and np.array_equal(active, checked)
        assert np.array_equal(raw[active], stable[active])
        winner, ok, gap = stats(synthetic)
        expected_case = scalar[case@W.T+offset+40, case@C.T]
        assert np.max(abs(expected_case-synthetic)) < 2e-14
        assert ok[0] and winner[0] == (61 if repair else 2)
        profiles.append(dict(budget=budget, service_total=.985*budget, text_service=.25*budget,
                             remap=repair, dense_scalars=sum(v.size for v in p.values()),
                             nonzero_scalars=int(sum(np.count_nonzero(v) for v in p.values())),
                             tied_raw_disagreements=int((raw != want).sum()),
                             correct=int((stable == y).sum()), accepted=int(active.sum()),
                             accepted_correct=int((active & (stable == y)).sum()),
                             minimum_distinct_score_gap_on_grid=level_gap,
                             max_error_vs_scalar_grid=float(diff),
                             four_bit_probe_winner=int(winner[0]), four_bit_probe_gap=float(gap[0])))
    return profiles
