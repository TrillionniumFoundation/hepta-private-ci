"""Frozen-reader transfer on ten synthetic digits. No fitting or audio file I/O."""
from hashlib import sha256
from pathlib import Path
import json
import sys

import numpy as np

ENGINE = Path(__file__).resolve().parents[1]
WEIGHTS = ENGINE.parent / 'knowledge_weights'
sys.path.insert(0, str(ENGINE))
PINS = {
    "audio_cell.py": "9d3724b2460fea10a10961926ae39c90811ce82daaa8dcb7f02ce606a6557392",
    "stem.py": "ceffc3bd724bc4c1ce120678b502d27782057e9fb0c225aae18881809f55da25",
    "hia_theta.py": "f67fe08b53e875d30ea919b33634603a19daf5479293f7d3fd4b9ec586daa1e7",
    "knowledge_stem/direct.py": "c97494319f6197538c55c6b77d989a81e19f427b5fb58a19688ced9712562718",
    "knowledge_stem/WEIGHTS.json": "224b575342696dc9e5855e40869e12f908c2dfe243d56da19df83d94385ef5fb",
    "audio_weights.json": "e1f166207acf5fbe44a047f0bada30e8a35b2bc25dff188b2c6d14bdbe7c4150",
    "audio_v2/transfer.py": "8809b14d837637c3298ace19abaf7835f523cb8bfcd7619775a495bae52f2a1c",
    "voice_return/check.py": "f6980e17c49acdc1fa9e94e8c12abdba07f3c6423fa5f3942928cc7eb9de6a9c",
    "voice_return/LOCK.json": "75df74e4b52c3d7971d34b68767279e8c3d42a387bd697cd75fa26665b07ef5b",
    "voice_return/RESULTS.json": "aaf9a498f961b0eaf09e3814af87cb0bf3cd17411faae57e7fdd7f0ecdfd31b6",
    "AUDIO_LOCK.json": "9ab426fbcd064e432ebdc8c3a9b9f48ee8543e9d0a4f9c751ae710ea5fa68d61",
    "audio_v2/LOCK.json": "13e01dbb953f0b4187b85286e53e9ee645e339e14c952823a34882e7c611ddf1"
}
ARMS = ('full', 'no_theta', 'reset', 'raw', 'attention')


def require(flag):
    if not flag:
        raise ValueError('independent-reader replay mismatch')


def verify():
    for name, digest in PINS.items():
        require(sha256((ENGINE / name).read_bytes()).hexdigest() == digest)
    from voice_return import check as C
    C.verify()
    k = json.loads((ENGINE / 'knowledge_stem/WEIGHTS.json').read_text())
    a = json.loads((ENGINE / 'AUDIO_LOCK.json').read_text())
    b = json.loads((ENGINE / 'audio_v2/LOCK.json').read_text())
    require(a['train'] == b['training'] and a['train']['rows'] == 80)
    require(a['sources']['audio_sha256'] == PINS['audio_cell.py'])
    require(a['sources']['theta_sha256'] == PINS['hia_theta.py'])
    require(set(k) == set(ARMS))
    return k, a, b


def witnesses(k, a):
    from knowledge_stem import direct as D
    from voice_output.synthesis import _render
    import audio_cell as A
    # Reproduce only the authored voice recipes in D.programs, never rebuild a file.
    waves = [_render(d, pitch_scale=p, tract_scale=t)
             for d in range(10) for p in (.8, 1., 1.3) for t in (.9, 1., 1.1)]
    field = D.voice(waves)
    out = {}
    for arm in ARMS:
        frozen, y = D.load(WEIGHTS, arm, 'voice')
        pin = k[arm]['voice']
        require(D.stem.fingerprint(frozen, y) == pin['fingerprint'])
        require(list(frozen.shape) == pin['shape'])
        require(np.array_equal(y, np.repeat(np.arange(10), 9)))
        require(np.array_equal(frozen, D.field(field, arm)))
        v1 = A.parameters(arm)
        require(sha256(v1.tobytes()).hexdigest() == a['parameter_sha256'][arm])
        out[arm] = dict(direct=pin['fingerprint'], direct_rows=len(y),
                        v1=a['parameter_sha256'][arm], v1_width=v1.shape[1])
    return waves, out


def cases(original):
    from voice_return import check as C
    from voice_return.model import _make
    from voice_output import synthesize
    waves = []
    for j, (speed, pitch, snr) in enumerate([(1., 1., None)] + C.conditions()):
        for d in range(10):
            x = _make(d, original=original, speed=speed, pitch=pitch)
            if snr is not None:
                x, clips = C.add_noise(x, snr, 20261230 + 10*(j - 1) + d)
                require(clips == 0)
            if original and j == 0:
                require(np.array_equal(x, synthesize(d)))
            waves.append(x)
    require(len(waves) == 150)
    return waves


def scores(waves, k):
    from knowledge_stem import direct as D
    from audio_v2 import transfer
    import audio_cell as A
    d = D.voice(waves)
    n = np.array(list(map(len, waves)), np.int32)
    x = np.zeros((len(waves), 4096), np.float32)
    for i, w in enumerate(waves):
        x[i, :len(w)] = w.astype(np.float32) / 32768.
    result = {'v2_full': transfer.logits(x, n)}
    for arm in ARMS:
        result['direct_' + arm] = D.scores(WEIGHTS, arm, 'voice', d,
                                          k[arm]['voice']['fingerprint'])
        result['v1_' + arm] = A.logits(x, n, arm)
    for s in result.values():
        require(s.shape == (300, 10) and np.isfinite(s).all())
    return result


def check_v2(predictions):
    frozen = json.loads((ENGINE / 'voice_return/RESULTS.json').read_text())
    for name, arr in zip(('original', 'edited'), predictions, strict=True):
        rows = [frozen['controls'][name]] + frozen['holdout'][name]['rows']
        for row, predicted in zip(rows, arr, strict=True):
            require(row['n'] == 10 and row['missed'] == np.flatnonzero(predicted != np.arange(10)).tolist())


def compare(s, labels, changed):
    # [before/after, clean+14 protocols, ten digits, ten scores]
    z = s.reshape(2, 15, 10, 10)
    pred = np.argmax(z, axis=3)
    tied = (z == z.max(axis=3, keepdims=True)).sum(3) > 1
    ok = pred == labels
    require(np.array_equal(pred[0, :, ~changed], pred[1, :, ~changed]))
    def totals(mask):
        a, b = (t[mask] for t in ok)
        return [int(x) for x in (len(a), a.sum(), b.sum(), ((~a) & b).sum(), (a & (~b)).sum())]
    group = np.arange(15)[:, None]
    masks = dict(clean=group == 0, speed=(group >= 1) & (group <= 2),
                 pitch=(group >= 3) & (group <= 4), noise=(group >= 5) & (group <= 6),
                 combined=group >= 7, all_perturbed=group != 0)
    by_group = {k: totals(np.broadcast_to(m, (15, 10))) for k, m in masks.items()}
    for name in ('clean', 'all_perturbed'):
        by_group['changed_' + name] = totals(masks[name] & changed)
    return dict(groups=by_group, ties=int(tied.sum()),
                clean_missed=[np.flatnonzero(~t[0]).tolist() for t in ok],
                per_perturbation_correct=ok[:, 1:].sum(2).tolist(),
                per_digit_perturbed_correct=ok[:, 1:].sum(1).tolist(),
                prediction_sha256=sha256(pred.astype('u1').tobytes()).hexdigest())


def run():
    k, a, b = verify()
    from voice_return import check as C
    from voice_return.edits import CHOSEN
    templates, proof = witnesses(k, a)
    before, after = cases(True), cases(False)
    labels = np.arange(10)
    changed = np.isin(labels, sorted(CHOSEN))
    require(sorted(CHOSEN) == [2, 4, 7, 9])
    for j, (x, y) in enumerate(zip(before, after, strict=True)):
        require(np.array_equal(x, y) != changed[j % 10])
    library = {t.tobytes() for t in templates}
    exact = [[sum(x.tobytes() in library for x in part)
              for part in (v[:10], v[10:])] for v in (before, after)]
    out = scores(before + after, k)
    check_v2(out['v2_full'].argmax(1).reshape(2, 15, 10))
    report = {key: compare(s, labels, changed) for key, s in out.items()}
    require(verify() == (k, a, b))
    return dict(program_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                numpy=np.__version__, source_sha256=PINS, readouts=proof,
                training_v1_v2_identical=True, shared_fit_rows=a['train']['rows'],
                exact_template_count_before_after_clean_perturbed=exact,
                features_from_same_drives=True, changed=sorted(CHOSEN),
                speed_pitch_snr=C.conditions(), order=['n','original_correct','edited_correct',
                                                       'gained','lost'],
                v2_matches_original_judgments=300, results=report, human_ratings=0,
                waveform_files=0, effect_authority='DENY_ALL')


if __name__ == '__main__':
    print(json.dumps(run(), sort_keys=True, indent=2, allow_nan=False))
