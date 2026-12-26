"""Historical, non-target utterances. All ground-truth operations live in the evaluator."""
import sys
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
V10 = HERE.parents[1] / "v10" / "drift"
sys.path.insert(0, str(V10))
from pose import augment, c, m, np, PARAM, local_mean, residual_bank, scale
from residual import LIMIT, sample, score_batch, weights, summary, batches
from acquire_history import eligible, WORDS


def read_history(folder, expected=None):
    """Validate on-site cache and reject any phrase outside the actor-specific allowlist."""
    if folder is None:
        return {}, None
    raw, meta = [(folder / f).read_bytes() for f in ("events.npz", "sources.json")]
    digest = [m.sha(x) for x in (raw, meta)]
    if expected is not None and digest != expected:
        raise ValueError("history digest mismatch")
    doc = json.loads(meta)
    assert tuple(doc["words"]) == WORDS and tuple(doc["emotions"]) == m.LABELS
    assert doc["revision"] == "1658cd342dff90010aa843eaeebd53610a08b1dc"
    assert doc["summary_sha256"] == "fb0e382700d32c0d9adc0c6815292215a36bcf912f2657048862c91e3bd2b317"
    with np.load(m.io.BytesIO(raw), allow_pickle=False) as data:
        labels, a, v = [data[key] for key in ("labels", "A", "V")]
    assert a.shape == (len(labels), 48, 40) and v.shape == (len(labels), 13, 10, 10)
    assert a.dtype == v.dtype == np.uint8
    rows, hashes = {}, set()
    for i, ((p, code, e), row) in enumerate(zip(labels.tolist(), doc["clips"], strict=True)):
        word = WORDS[code]
        if not eligible(p, word):
            raise ValueError("unavailable recording")
        name, h, _, na, nv, n, iv = row
        assert name == f"{p+1001}_{word}_{m.LABELS[e]}_XX"
        assert h not in hashes and n == min(na, nv*8000//24)
        assert len(set(iv)) == 13 and max(iv[:5]) < iv[12] < min(iv[6:12])
        assert int(n*19.5/48)+160 <= min(n/2, int(n*24.5/48)-160)
        hashes.add(h)
        key = p, word, e
        assert key not in rows
        rows[key] = (a[i] / 255., v[i] / 255.)
    return rows, digest


def references(source, actors, mode, more, excluded):
    """Select the original reference at the same label and phrase as V9.

    Missing labels fall back to that neutral reference. An incomplete *new*
    recording group is excluded. All requests of one person share the same input.
    """
    people, words, codes, spectra, frames = source
    if mode not in ("neutral", "original", "archive"):
        raise ValueError("unknown reference set")
    views = {}
    coverage = dict(actors=0, original_fallback=0, extra_complete=0)
    for person in np.unique(actors):
        indices = np.flatnonzero(people == person)
        chosen, neutral = min((words[i], i) for i in indices if codes[i] == 3)
        mask = {int(codes[i]):i for i in indices if words[i] == chosen}
        assert chosen not in excluded
        # Never read other source media to construct the input.
        ix = [neutral]*4 if mode == "neutral" else [mask.get(e, neutral) for e in range(4)]
        sounds = [spectra[ix]]
        movies = [frames[ix]]
        coverage["actors"] += 1
        coverage["original_fallback"] += int(mode != "neutral" and len(mask) < 4)
        if mode == "archive":
            for word in WORDS:
                if not eligible(person, word):
                    continue
                if word in excluded or word in words:
                    raise ValueError("a reference cannot double as a target")
                rows = [more.get((person, word, e)) for e in range(4)]
                if any(e is None for e in rows):
                    continue
                sounds.append(np.stack([item[0] for item in rows]))
                movies.append(np.stack([item[1] for item in rows]))
                coverage["extra_complete"] += 1
        views[person] = (np.stack(sounds), np.stack(movies))
    # Strip identity and keying metadata before inference.
    return [views[p] for p in actors], coverage


def observation(views):
    """Per-actor long-run profile and time-local profile, under the same annotation."""
    fields = []
    for audio, video in views:
        pooled = audio.mean((0, 2))
        phase = audio[:, :, 24:].mean(0)
        face = video.reshape(len(video), 4, 13, 100)
        fields.append((pooled, phase, face.mean((0, 2)), face[:, :, 12].mean(0),
                       face[:, :, 6:12].mean(0)))
    return tuple(np.stack(y) for y in zip(*fields, strict=True))


def features(obs, style, head):
    sound, phase, image, still, motion = obs
    # Modes interpolate the per-label profile with the pooled actor profile.
    lam, sync = style
    if head == 1:
        z = np.broadcast_to(sound[:, :, None], phase.shape)
        z = z + sync * (phase - z)
    elif head == 2:
        z = image + sync * (still - image)
    elif head == 3:
        z = np.broadcast_to(image[:, :, None], motion.shape)
        z = z + sync * (motion - z)
    else:
        raise ValueError("bad head")
    z = z.reshape(len(z), 4, -1)
    center = z.mean(1, keepdims=True)
    return center + lam * (z - center)


def fit(training, seen, spec):
    """Fit centering and draw innovations from fitting actors only."""
    actor, _, target, _ = training
    tr = observation(seen)
    style, speech = spec[:2]
    mu = []
    for h in range(1, 4):
        read = features(tr, style, h)
        gain = speech if h == 1 else 1.
        mu.append(np.einsum("n,nij->ij", weights(actor), target[h] - gain * read))
    return mu


def predict(center, seen, bank, spec):
    """Inference consumes reference measurements and frozen coefficients only."""
    style, speech, amplitude_a, amplitude_v = spec
    obs = observation(seen)
    mu = [np.broadcast_to(np.eye(4), (len(seen), 4, 4))]
    for h in range(1, 4):
        gain = speech if h == 1 else 1.
        mu.append(center[h-1] + gain * features(obs, style, h))
    return sample(mu, bank, (amplitude_a, amplitude_v, amplitude_v))


def grid():
    for style in ((0., 0.), (.5, 0.), (1., 0.), (.5, .5), (1., .5), (1., 1.)):
        for speech in (.35, .70):
            for da, dv in ((.55, 0.), (.7, .25), (.9, .25), (.65, .45), (.8, .5)):
                yield style, speech, da, dv

