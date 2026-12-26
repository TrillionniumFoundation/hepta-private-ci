"""Isolated W1 diagnostics on archived E6 with *injected* observation faults.

No export, live mutation or v6 candidate admission. Requires the project tree.
"""
import os
for name in ("MKL_NUM_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[name] = "1"
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
import scipy

if __package__:
    from .wsp4vla import protected_delta
else:
    from wsp4vla import protected_delta

if not __debug__:
    raise SystemExit("Do not disable pinned integrity and numerical checks.")

SOURCE = "research/wsp_continuation_20261226_e044/safe_action_margin_v6"
CKPT = "research/wsp_root_policy_edit_20261222_a467/confirmation_models/e6.json.gz"
PINS = """12f219fd3ede5261756eb2fac4ab3b9601362e5000c7bd0ae2aa1425dfc9203d  worlds.py
eff8fc8d4cb983fc91b7d9c4831b5a98f0f6d23e4c1b39538625ed973d2e8d2f  context.py
c619d468b039f6e2717a570d661828729a8a18e0c2f2a9b4464693c9ef699a66  checkpoint_edit.py
c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26  source/joint_deploy.py
2e7f19a2534567e31370eea24dec096a309e4db4aa42770efbf544bed84bcf65  source/joint_law.py
51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5  source/joint_task.py
d8e88364932bb344e4df811f40163550e9c198b8e34778b5664c72367f4bde06  source/legacy_task.py
2fbd9b00861d3ff932c81b975b60e39dc9d4e9138e160a99222e6fdc6eb0a687  source/planning.py
a178d048f0028e543e7552f6fc0745e5a91f81b85106a03d52c853ed13843b2d  source/policy.py
8373b737b47aa2bfd89abfe04c20db7aeb30b8209b9e564a9a124238c7e65c4f  source/risk_graph.py
c638f8b7c1c45922a776eb7f348b7a669755e411e89c715949484ee9c4a9fe11  source/risk_summary.py"""
SEEDS = {"calibration": 109277361, "state": 85712033, "test": 962153404,
         "random_control": 682330, "bootstrap": 7300612}
FAULTS = {"half_gain": .5, "erase": 0.}
MASK = np.arange(85) != 3
ETA = Fraction(1)


def setup(root):
    global ctx, actor, own, enumerate_states, model, W, archive, codec, worlds, context
    source = root / SOURCE
    for line in PINS.splitlines():
        expected, relative = line.split()
        assert sha256((source / relative).read_bytes()).hexdigest() == expected
    archive = (root / CKPT).read_bytes()
    assert sha256(archive).hexdigest() == "da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d"
    sys.path.insert(0, str(source))
    import checkpoint_edit as codec
    import worlds
    import context
    model = codec.decode(archive)
    del model["nominal_raw"]
    ctx, actor, own, enumerate_states = context.load_model_context(model)
    assert not actor.network["w1"][:, 3].any()
    W = actor.network["w1"][:, MASK].copy()


def inputs(representations, gain):
    return np.array([np.r_[pub, gain * mass, gain * bank][MASK]
                     for mass, bank, pub in representations])


def calibration(public, rng):
    states = list(enumerate_states(ctx, public, True, 5461).values())
    ids = rng.choice(len(states), 64, replace=False)
    return inputs([actor.represent(public, states[i]) for i in ids], 1.)


def edits(c, gain):
    x = c.copy()
    x[:, 42:] *= gain
    rng = np.random.default_rng(SEEDS["random_control"])
    direct = protected_delta(W, x, c, precision="reference")
    random = rng.normal(size=W.shape)
    random *= np.linalg.norm(direct) / np.linalg.norm(random)
    plans = {
        "base": np.zeros_like(W),
        "protected": direct,
        "paper_precision": protected_delta(W, x, c),
        "unprotected": protected_delta(W, x, c, protection=0, precision="reference"),
        "shuffled": protected_delta(W, x, c[rng.permutation(len(c))], precision="reference"),
        "random_matched": random,
    }
    if gain > 0:
        exact = np.zeros_like(W)
        exact[:, 42:] = (1/gain - 1)*W[:, 42:]
        plans["known_inverse"] = exact
    ridge = np.sort(np.linalg.norm(x, axis=1))[(len(x)-1)//2]**2
    gram = x.T @ x + 2 * c.T @ c + ridge * np.eye(W.shape[1])
    rhs = x.T @ ((c-x) @ W.T)
    eig = np.linalg.eigvalsh(gram)
    lr = 2 / (eig[0]+eig[-1])
    u = np.zeros_like(W.T)
    for step in range(1, 4097):
        u -= lr * (gram @ u - rhs)
        if step in (64, 4096):
            plans[f"gd_{step}"] = u.T.copy()
    assert np.linalg.norm(gram @ direct.T - rhs) < 1e-8
    norms = {k: float(np.linalg.norm(v.astype(float))) for k, v in plans.items()}
    return plans, dict(frobenius=norms, condition=float(eig[-1]/eig[0]), gd_step=float(lr),
                       gd4096_distance=float(np.linalg.norm(u.T-direct)))


def make_actor(delta):
    # W1 differs from the 147-coordinate v6 scope. Isolate this diagnostic in memory.
    temp = codec.decode(archive)
    w = np.array(temp["network"]["w1"], dtype=np.float64)
    w[:, MASK] += delta
    assert np.isfinite(w).all() and not w[:, 3].any()
    temp["network"]["w1"] = w.tolist()
    saved = gzip.compress(codec.canonical(temp), mtime=0)
    recovered = codec.decode(saved)
    assert np.array_equal(np.asarray(recovered["network"]["w1"]).view("u8"), w.view("u8"))
    recovered["network"]["w1"] = model["network"]["w1"]
    assert recovered == codec.decode(archive)
    recovered = codec.decode(saved)
    del recovered["nominal_raw"]
    return ctx.deploy["NumpyPolicy"](recovered)


def init_workers(root, plans):
    global actors, independent
    setup(root)
    actors = {fault: {k: make_actor(v) for k, v in variants.items()}
              for fault, variants in plans.items()}
    independent = context.load_independent(codec.decode(archive)["nominal_raw"], 31)


def collision_floor(x, target, actions, masks):
    # Separate within each world; public non-fee inputs and legality remain visible.
    groups = defaultdict(list)
    for i, (row, mask) in enumerate(zip(x, masks)):
        groups[(tuple(row), tuple(mask))].append(i)
    mismatches, sse = 0, 0.
    for ids in groups.values():
        mismatches += len(ids) - max(Counter(actions[i] for i in ids).values())
        y = target[ids]
        sse += np.square(y-y.mean(axis=0)).sum()
    return [mismatches/len(x), sse/target.size]


def choose(policy, world, views):
    # Use archived NumpyPolicy.predict. Only replace the sensor interface.
    index = {id(s): i for i, s in enumerate(world["states"])}
    policy.represent = lambda pub, state: views[index[id(state)]]
    try:
        predictions = [policy.predict(world["public"], s) for s in world["states"]]
    finally:
        del policy.represent
    q = np.asarray([p["q"] for p in predictions])
    assert np.isfinite(q).all()
    return np.argmax(np.where(world["law"]["masks"], q, -np.inf), axis=1).astype("u1")


def observe(public):
    world = worlds.prepare(ctx, actor, own, enumerate_states, public, model, ETA, Counter(), teacher=False)
    states = world["states"]
    _, law2, posterior2, _ = worlds.graph(ctx, actor, independent, enumerate_states, public,
                                         model, existing_states=states)
    cache = {}

    def pmf(choices):
        key = choices.tobytes()
        if key not in cache:
            actions = bytes(choices[i] for i, _ in world["augmented"]["keys"])
            cache[key] = [worlds.evaluate(world, actions, evaluation)
                          for evaluation in (None, (law2, posterior2))]
        return cache[key]

    orig = np.frombuffer(world["e6"], dtype="u1")
    c = inputs(world["representations"], 1.)
    target = c @ W.T
    measures, outcomes, bounds = {}, {}, {}
    for fault, gain in FAULTS.items():
        shifted = [(mass*gain, bank*gain, pub) for mass, bank, pub in world["representations"]]
        x = inputs(world["representations"], gain)
        bounds[fault] = collision_floor(x, target, orig, world["law"]["masks"])
        for arm, policy in actors[fault].items():
            w = policy.network["w1"][:, MASK]
            for condition, reps, features in (("clean", world["representations"], c),
                                               ("fault", shifted, x)):
                key = fault, arm, condition
                choices = choose(policy, world, reps)
                error = np.square(features @ w.T - target).mean()
                if (condition == "clean" and arm == "base") or (
                        condition == "fault" and arm == "known_inverse"):
                    assert np.array_equal(choices, orig) and error < 1e-24
                measures[key] = [error, np.mean(choices != orig)]
                outcomes[key] = pmf(choices)
    return len(states), bounds, measures, outcomes


def summarize(pmfs, weights):
    metrics = worlds.pool(pmfs, ETA)
    points = [float(metrics[k]) for k in ("J", "pooled_CVaR95", "mean", "calls")]
    support = sorted({r for p in pmfs for r in p["payoff"]})
    matrix = np.array([[float(p["payoff"].get(r, 0)) for r in support] for p in pmfs])
    calls = np.array([float(p["calls"]) for p in pmfs])
    reward = np.array(support, dtype=float)
    def objective(w):
        mass = w @ matrix
        tail = -20 * (np.minimum(mass, np.maximum(.05-(mass.cumsum(axis=1)-mass), 0)) @ reward)
        return mass @ reward - tail/4 - (w @ calls)/100
    assert abs(objective(np.full((1, len(pmfs)), 1/len(pmfs)))[0] - points[0]) < 1e-10
    return points, objective(weights)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="project tree containing archived E6 and v6")
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    root = args.root or next(p for p in Path(__file__).resolve().parents if (p / SOURCE).is_dir())
    setup(root)
    nfit, ntest = (2, 3) if args.smoke else (16, 64)
    cal = worlds.sample(SEEDS["calibration"], nfit, "e6-sensor-fit")
    rng = np.random.default_rng(SEEDS["state"])
    c = np.concatenate([calibration(p, rng) for p in cal])
    plans, fitting = {}, {}
    for fault, gain in FAULTS.items():
        plans[fault], fitting[fault] = edits(c, gain)
    test = worlds.sample(SEEDS["test"], ntest, "e6-sensor-test")
    sig = lambda p: context.canonical({k: p[k] for k in worlds.DOMAIN})
    assert len(set(map(sig, cal+test))) == len(cal+test)
    with ProcessPoolExecutor(args.workers, initializer=init_workers, initargs=(root, plans)) as pool:
        results = list(pool.map(observe, test))
    draws = np.random.default_rng(SEEDS["bootstrap"]).multinomial(
        ntest, [1/ntest]*ntest, size=4096) / ntest
    study = {}
    for fault in plans:
        table, samples = {}, {}
        for arm in plans[fault]:
            table[arm] = {}
            for condition in ("clean", "fault"):
                k = fault, arm, condition
                entry = dict(zip(("preactivation_mse", "action_mismatch"),
                                 np.mean([v[2][k] for v in results], axis=0).round(10).tolist()))
                for i, law in enumerate(("learned", "independent")):
                    points, boot = summarize([v[3][k][i] for v in results], draws)
                    samples[arm, condition, law] = boot
                    diff = boot - samples["base", condition, law]
                    entry[law] = {"J_CVaR95_mean_calls": np.round(points, 10).tolist(),
                                  "J_delta_vs_same_view_base_ci95":
                                      np.round(np.quantile(diff, [.025, .975]), 10).tolist()}
                table[arm][condition] = entry
        floor = np.mean([v[1][fault] for v in results], axis=0)
        contrasts = {}
        for condition in ("clean", "fault"):
            contrasts[condition] = {}
            for law in ("learned", "independent"):
                direct = samples["protected", condition, law]
                gradient = samples["gd_4096", condition, law]
                a = table["protected"][condition][law]["J_CVaR95_mean_calls"][0]
                b = table["gd_4096"][condition][law]["J_CVaR95_mean_calls"][0]
                contrasts[condition][law] = dict(
                    J_delta=round(a-b, 10),
                    paired_95pct=np.quantile(direct - gradient, [.025, .975]).round(10).tolist())
        study[fault] = {"mismatch_and_mse_lower_bounds": np.round(floor, 10).tolist(),
                        "fit": fitting[fault], "arms": table, "protected_minus_gd4096": contrasts}
    assert archive == (root / CKPT).read_bytes()
    print(json.dumps(dict(scope="archived E6 W1 diagnostics only, injected faults, no adoption",
                          checkpoint=codec.pin(archive), seeds=SEEDS, smoke=args.smoke,
                          calibration_worlds=nfit, calibration_pairs=len(c), test_worlds=ntest,
                          test_states=sum(v[0] for v in results), bootstrap_worlds_draws=len(draws),
                          version=[sys.version.split()[0], np.__version__, scipy.__version__],
                          study=study), sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
