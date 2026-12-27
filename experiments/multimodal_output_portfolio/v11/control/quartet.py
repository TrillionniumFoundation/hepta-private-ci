"""Matched inventory. The policy never sees scores, actor names or beyond-clock data."""
import sys
from itertools import combinations
from pathlib import Path

DYNAMIC = Path(__file__).resolve().parents[2] / "v10" / "joint" / "dynamic"
sys.path.insert(0, str(DYNAMIC))
from control import A, B, BASE, ETA, IND, MAC, PRICE, WIDTH, g, np
from deployment import observe, advance

# Column 0/1: text then optional audio. Column 2/3: still then optional video.
PATHS = IND[[1, 1, 3, 3], [0, 2, 0, 4]]
PAIRS = np.array(list(combinations(range(4), 2)))
# In lexicographic order on 4 choose 2, edge 5-j complements edge j.
assert np.all(np.sort(np.c_[PAIRS, PAIRS[::-1]], axis=1) == np.arange(4))
assert np.all(PATHS >= 0)
GEN = 4 * (3 * 54 * 32 + 32 * sum(WIDTH)) + 32 * 1768
assert GEN == 290304
CAP = 320000
SEEDS = (412513, 412514, 412515)


def stream(actors, seed):
    """An actor has n/gcd(n,4) quartets with exactly 4/gcd(n,4) appearances per row."""
    rng = np.random.default_rng(seed)
    batches = []
    for actor in np.unique(actors):
        rows = np.flatnonzero(actors == actor)
        n = len(rows)
        if n < 4:
            raise ValueError("each actor needs at least four requests")
        repeated = np.tile(rng.permutation(rows), 4 // np.gcd(n, 4))
        batches.append(repeated.reshape(-1, 4))
    return np.vstack(batches)


def features(h, adaptation, z, side, audio, video, draft):
    """All inputs are sliced up to this clock. Use no additional projection heads."""
    sound = audio.reshape(len(h), -1, 4, 40).mean(2)
    first, now = video[:, 0], video[:, -1]
    motion = now - first
    step = now - video[:, -2]
    echo = video[:, -2] - video[:, -3]
    spectrum = sound[:, -1] - sound[:, 0]
    shift = sound[:, -1] - sound[:, -2]

    def avg(v):
        return v.reshape(len(h), -1).mean(1)

    def energy(v):
        return avg(v * v)

    # Within-prefix motion and acceleration, local energy, last-draft mismatch.
    state = np.column_stack([
        energy(motion), energy(step), energy(echo), energy(step - echo),
        avg(motion * step), avg(echo * step), avg(abs(motion)), avg(abs(step)),
        energy(np.diff(now, axis=1)), energy(np.diff(now, axis=2)),
        energy(spectrum), energy(shift), avg(shift * spectrum), avg(abs(shift)),
        avg(sound[:, -1]), avg(sound[:, -2]), avg(shift),
        energy(sound[:, -1]), energy(sound[:, -2]),
        avg(abs(np.diff(audio[:, -4:], axis=1))),
        draft[0].max(1), energy(draft[0]),
        energy(now.reshape(len(now), -1) - draft[2]),
        energy(now[:, None] - draft[3].reshape(len(now), 6, 10, 10)),
        energy(sound[:, -1] - draft[1].reshape(len(now), 24, 40).mean(1)),
    ])
    return np.column_stack([h, adaptation, z, side, state, state**2, np.sqrt(abs(state))])


def start(p, prep, words, audio, video):
    n = len(words)
    if audio.shape != (n, 12, 40) or video.shape != (n, 3, 10, 10):
        raise ValueError("middle accepts exactly three image frames and twelve audio bins")
    z, im, _ = observe(prep, words, audio[:, :4], video[:, :1], 0)
    h = np.zeros((n, 32))
    h, adapt = advance(p, "event", 0, h, h, z)
    draft = [g.raw(p, prep, h, im, j) for j in range(4)]
    z, im, aux = observe(prep, words, audio, video, 1)
    h, adapt = advance(p, "event", 1, h, adapt, z)
    x = features(h, adapt, z, aux, audio, video, draft)
    return x, h, adapt, im, draft


def finish(p, prep, words, audio, video, h, adapt, draft):
    n = len(words)
    if audio.shape != (n, 20, 40) or video.shape != (n, 5, 10, 10):
        raise ValueError("late accepts exactly five image frames and twenty audio bins")
    z, im, aux = observe(prep, words, audio, video, 2)
    h, adapt = advance(p, "event", 2, h, adapt, z)
    return features(h, adapt, z, aux, audio, video, draft), h, im


def edge_features(left, right, lpred, rpred):
    """Symmetric sufficient inputs for the *fitted* continuation, not a Markov claim."""
    gap = abs(left - right)
    half = abs(lpred - rpred) * .5
    return np.concatenate([.5 * (left + right), gap, gap**2, half, half**2], axis=-1)


def ridge_predict(x, model):
    return np.clip((x - model["mu"]) / model["sd"], -6., 6.) @ model["w"] + model["b"]


def middle_values(pred, continuation, blend):
    """Compute all six partition values under both commitment and recourse."""
    pairs = pred[:, PAIRS]
    # Positive d means buying the late update reduces loss.
    spread = .5 * abs(pairs[:, :, 0, :2] - pairs[:, :, 1, :2])
    # The common sum c_still(i) over all four requests cancels across allocations.
    level = pairs[:, :, :, 2].sum(2)
    fixed = level - spread[:, :, 0] - spread[:, ::-1, 1]
    option = level - continuation[:, :, 0] - continuation[:, ::-1, 1]
    return fixed, fixed + blend * (option - fixed)


def middle(policy, x, arm):
    if arm not in ("A", "B", "C") or len(x) % 4:
        raise ValueError("expected A/B/C and whole quartets")
    pred = ridge_predict(x, policy["mid"]).reshape(-1, 4, 3)
    pair = x.reshape(-1, 4, x.shape[-1])[:, PAIRS]
    edge = edge_features(pair[:, :, 0], pair[:, :, 1], pred[:, PAIRS[:, 0]], pred[:, PAIRS[:, 1]])
    cont = ridge_predict(edge, policy["option"])
    fixed, flexible = middle_values(pred, cont, policy["blend"])
    # All arms execute both reductions. A/B select the fixed allocation.
    base, option = fixed.argmin(1), flexible.argmin(1)
    return (option if arm == "C" else base), pred[:, :, :2]


def allocate(group, savings):
    """One winner per edge. Ties grant the update to the lower row index."""
    n = len(group)
    if savings.shape != (n, 4, 2):
        raise ValueError("two savings per request")
    rows = np.arange(n)
    out = np.empty((n, 4), dtype=int)
    for head, pair in enumerate((PAIRS[group], PAIRS[5 - group])):
        i, j = pair.T
        first = savings[rows, i, head] >= savings[rows, j, head]
        out[rows, i] = 2 * head + first
        out[rows, j] = 2 * head + (~first)
    return out


def linear_mac(policy):
    ctrl = 4 * (policy["mid"]["w"].size + policy["late"]["w"].size)
    ctrl += 6 * policy["option"]["w"].size
    return GEN + ctrl


def deliver(p, prep, policy, arm, words, audio, video):
    """Batched independent quartets. Late information never changes a first action."""
    n = len(words)
    if n % 4 or audio.shape != (n, 20, 40) or video.shape != (n, 5, 10, 10):
        raise ValueError("expected complete quartets and prefix-only media")
    x, h, adapt, im, draft = start(p, prep, words, audio[:, :12], video[:, :3])
    group, early = middle(policy, x, arm)
    first = np.full((len(group), 4), 3, dtype=int)
    first[np.arange(len(group))[:, None], PAIRS[group]] = 1
    first = first.ravel()
    output = [v.copy() for v in draft]
    mac = np.full(n, 3 * 54 * 32 + 32 * sum(WIDTH), dtype=int)

    def update(actions, hidden, image):
        for head in range(4):
            ids = np.flatnonzero(actions == head + 1)
            if len(ids):
                output[head][ids] = g.raw(p, prep, hidden[ids], image[ids], head)
                mac[ids] += 32 * WIDTH[head]

    update(first, h, im)
    # Freeze A's choices before the final observation.
    pre = allocate(group, early)
    z, h, im = finish(p, prep, words, audio, video, h, adapt, draft)
    late = ridge_predict(z, policy["late"]).reshape(-1, 4, 2)
    post = allocate(group, late)
    chosen = pre if arm == "A" else post
    ids = PATHS[chosen.ravel()]
    assert np.array_equal(A[ids], first)
    update(B[ids], h, im)
    for j in range(1, 4):
        output[j] = np.rint(output[j].clip(0., 1.) * 255.) / 255.
    assert np.all(mac.reshape(-1, 4).sum(1) == GEN)
    assert np.all(np.sort(chosen, axis=1) == np.arange(4))
    assert linear_mac(policy) <= CAP
    return output, chosen, linear_mac(policy) * (n // 4)

