"""Direct softmax check at every representative and every isolated root on T."""
from replay import (np, REGIMES, PIN, SAMPLE, OUT, sha, save_csv, calibration, read)
from roots import Arrangement, coefficients, directions, tilt
import audit


def check():
    assert sha(SAMPLE) == PIN and __debug__
    audit.load()
    out = []
    with np.load(SAMPLE, allow_pickle=False) as data:
        x = read(data, 'T', data)
        for regime in REGIMES:
            alpha, beta = calibration(data, regime)
            terms = x.coefficients(alpha, beta)
            for form, i, j in directions():
                arr = Arrangement(*coefficients(terms, i, j))
                decisions = 0
                ties = 0
                worst = 0.
                min_open = np.inf
                d = tilt(i, j)
                assert np.all(arr.stable)
                t = np.empty(2 * arr.count + 1)
                t[::2] = arr.doses
                t[1::2] = arr.points
                for offset in range(0, len(t), 96):
                    ids = np.arange(offset, min(len(t), offset + 96))
                    prob = np.exp(x.z[None, :, :] + t[ids, None, None] * d)
                    prob /= prob.sum(-1, keepdims=True)
                    calibrated = alpha * prob + beta
                    edges = np.einsum('bnk,nrsk->bnrs', calibrated, x.H)
                    # Only identified root equations are masked into ties. A
                    # near-zero result elsewhere is never forced to WAIT.
                    shape = ids[:, None, None, None]
                    event = (shape == arr.first) | (shape == arr.second)
                    if event.any():
                        worst = max(worst, float(np.max(np.abs(edges[event]))))
                    ties += int(event.sum())
                    regular = ids % 2 == 0
                    if regular.any():
                        min_open = min(min_open, float(np.abs(edges[regular]).min()))
                    edges[event] = 0.
                    decision = np.concatenate((np.zeros((*edges.shape[:-1], 1)), edges), axis=-1).argmax(-1)
                    assert np.array_equal(decision, arr.cells(ids))
                    decisions += decision.size
                assert worst < 1.e-12 and min_open > 0.
                out.append(dict(regime=regime, family=form, i=i, j=j, open_count=arr.count + 1,
                                isolated_count=arr.count, tied_equations=ties, decisions=decisions,
                                max_tie_error=worst, min_open_margin=min_open))
        save_csv(OUT / 'direct_checks.csv', out)
        print('decisions', sum(r['decisions'] for r in out), 'max tie error',
              max(r['max_tie_error'] for r in out), 'min open margin',
              min(r['min_open_margin'] for r in out), flush=True)


if __name__ == '__main__':
    check()
