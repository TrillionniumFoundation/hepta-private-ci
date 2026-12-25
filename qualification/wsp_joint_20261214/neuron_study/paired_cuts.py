"""Retrospective tests on read-only R15 two-right research heads. No order interface."""
import os
for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[key] = '1'
import argparse
import hashlib
import itertools
import json
from fractions import Fraction as F
from pathlib import Path

import numpy as np

# Inputs live outside the source tree. Only aggregate observations are emitted.
FILES = {
    'inputs/R13/control/sample.npz': 'd48d8d4ebb8eb3ef9a4af42a21b100d02a4b030c57580d836215d797ecea935a',
    'inputs/R14/interaction/weights.npz': 'a2112950d60333061e7d3c7757c40fe1b6eb3906acdab43d75d6e07657d6012e',
    'neuron_work/results/joint_words.npz': '09ca18962426dcbfef571d50aa97ac511e089bae2705457139156b17afcc23db',
    'neuron_work/results/patch.npz': 'fde8741f39e871326d24f649ef57bce18cec0f9bc71c93cc61b547c3424592bb',
    'neuron_work/results/tapes.npz': '61d3afcfd5453f78cf5d09edea42bcc660eb99742f163aa754511f1adb102db5',
    'neuron_work/results/joint_tapes.npz': '862b34c6d6380a2292d4ab82115f14497ae37cf905d90c6170768dbaad62e961',
}
DAY = 86400000
H = ['gate', 'common_q', 'side_q', 'instant_side', 'price', 'first_proxy', 'reset_proxy', 'belief']


def require(condition):
    if not condition:
        raise ValueError('failed integrity or replay check')


def read(root):
    out = []
    for name, digest in FILES.items():
        path = root / name
        require(hashlib.sha256(path.read_bytes()).hexdigest() == digest)
        with np.load(path, allow_pickle=False) as archive:
            out.append(dict(archive))
    db, weights, edits, patch, parents, tapes = out
    tapes.update({k: parents[k + '_parent'] for k in 'NDYWXZ'})
    base = {k[5:]: v for k, v in weights.items() if k.startswith('edit_')}
    require(np.array_equal(base['odd_1'][:, 0], patch['parent'][0]))
    return db, base, edits, patch['candidate'][0], tapes


def panel(db, base, key):
    source = 'A' if key in 'DN' else key
    q = {k[2:]: v for k, v in db.items() if k.startswith(source + '_')}
    day = q['t'] // DAY
    keep = day < 20788 if key == 'N' else day >= 20788 if key == 'D' else day >= 0
    require((keep.reshape(-1, 4) == keep[::4, None]).all())
    rows = keep[q['ix']]
    ix = keep.cumsum()[q['ix'][rows]] - 1
    stamp = q['t'][keep][ix]
    z = q['z'][rows]
    z = z - z.mean(1, keepdims=True)
    code, post, cost = q['code'][rows], q['post'][rows], q['cost'][rows]
    phase = (stamp % DAY / DAY) * (2 * np.pi)
    theta = (ix % 4) * np.pi * .5
    even = np.c_[(z[:, :3] + z[:, 6:3:-1]) * .5, code // 2, post[:, 0],
                 np.log(post[:, 2].clip(1.e-12)), cost, np.log1p(q['age'][rows]),
                 np.cos(phase), np.sin(phase), np.cos(2 * phase), np.sin(2 * phase),
                 np.cos(theta), np.sin(theta)]
    odd = np.c_[(z[:, 6:3:-1] - z[:, :3]) * .5, 2. * (code % 2) - 1.]
    even = ((even - base['mu']) / base['s']).clip(-4, 4)
    odd = (odd / base['r']).clip(-4, 4)

    def prod(a, b, upper):
        outer = a[:, :, None] * b[:, None, :]
        if upper:
            i, j = np.triu_indices(a.shape[1])
            return outer[:, i, j] / np.sqrt(18.)
        return outer.reshape(len(a), -1) / np.sqrt(18.)

    e = np.c_[even, prod(even, even, True), prod(odd, odd, True)]
    o = np.c_[odd, prod(odd, even, False)]
    require((e.shape[1], o.shape[1]) == (129, 60))
    return e, o, ix, cost, day[keep][::4], q['pay'][keep]


def rational_dot(x, w):
    return sum(F(a) * F(b) for a, b in zip(x, w, strict=True))


def fraction_summary(x):
    return {'value': float(x), 'ratio': str(x)}


def positive_cut(data, base, edits):
    e, o, ix, cost, hour_day, pay = data
    days = np.unique(hour_day)
    require(len(days) == 3)
    d = hour_day[ix // 4]
    gate = base['gate_1'][:, 0]
    axis = 13
    # Both fitted gates use the identical, single, positively oriented change.
    for arm in ('T_gate', 'TN_gate'):
        v = edits[arm + '__gate_1'][:, 0]
        require(np.flatnonzero(v != gate).tolist() == [axis] and v[axis] > gate[axis])
    require(np.array_equal(edits['T_gate__gate_1'], edits['TN_gate__gate_1']))
    size = F(v[axis]) - F(gate[axis])
    threshold = F(.90)
    min_amp, radius, biggest = [], [], []
    for a in e[d == days[-1]]:
        initial = rational_dot(a, gate) + F(base['gate_0'][0])
        gap = threshold - initial
        require(gap > 0)
        biggest.append(initial + max(F(0), F(a[axis]) * size))
        if a[axis] > 0:
            min_amp.append(gap / (F(a[axis]) * size))
        radius.append(gap / F(max(1., np.max(abs(a)))))
    require(max(biggest) < threshold and min(min_amp) > 1)
    # Hardest nominal stress cell in this test. Only first-day positive-cash
    # actions could make that day survive the two-date deletion.
    lo, hi = F(0), F(.999)
    frontiers, at_one, opportunities = [], [], 0
    for i in np.flatnonzero(d == days[0]):
        g, spread = map(F, pay[ix[i], 2])
        for sign in (1, -1):
            if sign * g - spread - F(.5) <= 0:
                continue
            opportunities += 1
            slot = str(ix[i] % 4)
            for r in (0, 1):
                def bound(name, x, right, s=1):
                    before = base[name + '_1'][:, right]
                    after = edits.get('T_gate__' + name + '_1', base[name + '_1'])[:, right]
                    origin = s * (rational_dot(x, before) + F(base[name + '_0'][right]))
                    slope = sum(max(lo, s * F(t) * (F(a) - F(b)))
                                for t, a, b in zip(x, after, before, strict=True))
                    return origin, slope
                m0, m1 = bound(slot + '_mean', e[i], r)
                m0 += bound('even', e[i], 0)[0] - F(cost[i]) - F(.1)
                z0, z1 = bound(slot + '_diff', o[i], r, sign)
                z0 += bound('odd', o[i], 0, sign)[0]
                hole = min(lo, max(F(-8), bound(slot + '_hole', e[i], r)[0]))
                a0 = hi * (m0 + z0) + (1 - hi) * hole
                a1 = hi * (m1 + z1)
                # Q > 0 iff it can be positive at p=hi, because hole <= 0.
                at_one.append(a0 + a1)
                if (z0 < 0 and z1 == 0) or (a0 <= 0 and a1 == 0):
                    continue
                frontiers.append((max(lo, -a0/a1 if a1 else lo, -z0/z1 if z1 else lo),
                                  int(ix[i] % 4), r + 1, sign, z0, z1, a0, a1))
    require(max(at_one) < 0)
    rho, j, rights, side, z0, z1, a0, a1 = min(frontiers)
    require(rights == 2 and rho > 1 and z0 + rho * z1 > 0 and a0 + rho * a1 == 0)
    require(z0 + (rho + F(1, 1000)) * z1 > 0 and a0 + (rho + F(1, 1000)) * a1 > 0)
    return {
        'gate_union': {'max_score': float(max(biggest)),
                       'min_scale_to_open': fraction_summary(min(min_amp)),
                       'min_abs_change_if_any_single_gate_word': fraction_summary(min(radius))},
        'downstream_T': {'positive_row_sides': opportunities, 'max_hi_advantage_at_scale_one': float(max(at_one)),
                         'min_scale_infimum': fraction_summary(rho), 'slot_zero_based': j,
                         'rights': rights, 'side': side, 'local_open_plus_0.001': float((rho+F(1,1000))*a1+a0)},
    }


def feature_tags():
    ev = np.array([16, 16, 16, 64, 128, 128] + [0] * 8)
    od = np.array([16, 16, 16, 32])

    def square(t):
        return (t[:, None] | t)[np.triu_indices(len(t))]

    return np.r_[ev, square(ev), square(od)], np.r_[od, (od[:, None] | ev).ravel()]


def heads(base, edits, instant, arm):
    e, o = feature_tags()
    changes = []
    for name, source in base.items():
        goal = edits.get(arm + '__' + name)
        if name == 'odd_1':
            goal, tag = instant[:, None], o | 8
        elif goal is None:
            continue
        elif name == 'gate_1':
            tag = e | 1
        elif name.endswith('_mean_1'):
            tag = e | 2
        elif name.endswith('_diff_1'):
            tag = o | 4
        else:
            raise ValueError('unexpected fitted coordinates')
        changes.append((name, goal, tag[:, None]))
    words = []
    for mask in range(256):
        w = base.copy()
        for name, goal, tag in changes:
            w[name] = np.where((tag & mask) == tag, goal, base[name])
        words.append(w)
    count = np.array([sum(np.count_nonzero(w[k] != base[k]) for k in base) for w in words])
    require(count[0] == 0 and count[247] == (29 if arm == 'T_gate' else 63))
    return words, count


def simulate(data, weights):
    e, o, ix, cost, hd, _ = data
    n = len(weights)

    def head(name, f):
        matrix = np.stack([w[name + '_1'] for w in weights])
        bias = np.stack([w[name + '_0'] for w in weights])
        return f @ matrix + bias[:, None, :]

    p = head('gate', e).clip(.001, .999)
    even = head('even', e) - cost[None, :, None] - .1
    odd = head('odd', o)
    table = np.zeros((n, len(hd)*4, 2), dtype=np.int8)
    for j in range(4):
        mask = ix % 4 == j
        q = p[:, mask]
        mean = even[:, mask] + head(f'{j}_mean', e[mask])
        directional = odd[:, mask] + head(f'{j}_diff', o[mask])
        hole = head(f'{j}_hole', e[mask]).clip(-8, 0)
        common = q * mean + (1 - q) * hole
        contrast = q * directional
        table[:, ix[mask]] = np.where((q >= .9) & (common + abs(contrast) > 0),
                                      np.where(contrast >= 0, 1, -1), 0)
    remaining = np.full((n, len(hd)), 2)
    moves = np.zeros((n, len(hd), 4), np.int8)
    for j in range(4):
        a = np.take_along_axis(table[:, j::4], (remaining-1)[:, :, None], axis=2)[:, :, 0]
        moves[:, :, j] = np.where(remaining > 0, a, 0)
        remaining -= abs(moves[:, :, j])
    require((remaining >= 0).all())
    return moves


def independent_passes(data, tape):
    """Recheck by occupied-slot discounting and dropping the two best positive days."""
    hd, pay = data[-2:]
    days = np.unique(hd)
    counts = np.zeros(len(tape), int)
    hits = tape != 0
    first = np.argmax(hits, axis=2)
    last = 3 - np.argmax(hits[:, :, ::-1], axis=2)
    n = hits.sum(2)
    row, episode = np.indices(first.shape)
    require((n <= 2).all() and len(days) >= 3)

    def strict(totals):
        daily = np.stack([totals[:, hd == date].sum(1) for date in days], axis=1)
        removal = np.maximum(np.sort(daily, axis=1)[:, -2:], 0.).sum(1)
        return daily.sum(1) - removal > 1.e-10

    for lag in range(3):
        g, c = pay[:, lag].T
        raw = np.where(hits, tape * g.reshape(-1, 4) - c.reshape(-1, 4), 0.)
        observed = np.isfinite(raw).all((1, 2))
        for fee in (0., .1, .25, .5):
            cash = raw.sum(axis=2) - fee * n
            earlier = raw[row, episode, first] - fee
            later = (raw[row, episode, last] - fee).clip(-4, 4)
            tail = np.where(n == 2, .9375**(last-first) * later, 0.)
            u = np.where(n > 0, (earlier + tail).clip(-4, 4) * .9375**first, 0.)
            counts += observed & strict(cash) & strict(u)
    return counts


def evaluate(data, tape):
    hd, pay = data[-2:]
    dates = np.unique(hd)
    kept = np.stack([~np.isin(hd, drop) for n in range(3)
                     for drop in itertools.combinations(dates, n)], axis=1)
    kept = kept / kept.sum(axis=0)
    passed = np.zeros(len(tape), dtype=int)
    metrics = {}
    for lag, fee in itertools.product(range(3), (0., .1, .25, .5)):
        gross, cost = pay[:, lag].T
        pnl = np.where(tape != 0, tape * gross.reshape(-1, 4) - cost.reshape(-1, 4) - fee, 0.)
        cash = np.nansum(pnl, axis=2)
        unknown = ~np.isfinite(pnl).all((1, 2))
        utility = 0.
        for j in (3, 2, 1, 0):
            utility = np.nan_to_num((pnl[:, :, j] + .9375 * utility).clip(-4, 4), nan=-4.)
        passed += ((cash @ kept).min(axis=1) > 0) & ((utility @ kept).min(axis=1) > 0) & ~unknown
        if (lag, fee) == (1, .1):
            metrics = {'ndu_sum': utility.sum(1), 'known_cash': cash.sum(1),
                       'trades': abs(tape).sum((1, 2)), 'unpriced': (~np.isfinite(pnl)).sum((1, 2))}
    require(np.array_equal(independent_passes(data, tape), passed))
    return dict(**metrics, passes=passed)


def study(db, base, edits, instant, tapes, arm):
    params, count = heads(base, edits, instant, arm)
    windows = 'NDYWXZ' if arm == 'T_gate' else 'DYWXZ'
    numbers, tapes_test, result, held = [], [], {}, []
    for k in 'TNDYWXZ':
        data = panel(db, base, k)
        tape = simulate(data, params)
        require(np.array_equal(tape[247].ravel(), tapes[f'{arm}__joint__{k}']))
        if k != 'T':
            require(np.array_equal(tape[0].ravel(), tapes[k]))
        m = evaluate(data, tape)
        result[k] = {'pass_peak': int(m['passes'].max()),
                     'masks_passing_any': int((m['passes'] > 0).sum()),
                     'full_fit_pass': int(m['passes'][247]),
                     'unique_actions': int(len(np.unique(tape, axis=0)))}
        if k in windows:
            held.append((data, tape))
            numbers.append(m)
            tapes_test.append(tape)
    full = np.concatenate(tapes_test, axis=1)
    total = {key: sum(u[key] for u in numbers) for key in numbers[0]}
    effects = {}
    for i, role in enumerate(H):
        x = np.arange(256)
        left = x[(x & (1 << i)) == 0]
        right = left + (1 << i)
        delta = total['ndu_sum'][right] - total['ndu_sum'][left]
        changed = (full[left] != full[right]).any((1, 2))
        effects[role] = dict(changed_pairs=int(changed.sum()), up=int((delta > 1.e-10).sum()),
                             down=int((delta < -1.e-10).sum()), min=float(delta.min()), max=float(delta.max()))
    landmarks = {}
    for mask in [0, 247, 245, 255, 254, 253, 251, 239, 223, 191, 127]:
        landmarks[str(mask)] = dict(words=int(count[mask]), **{k: v[mask].item() for k, v in total.items()})
    peak = total['passes'].max()
    return {'common_q_sensitivity': sensitivity(held), 'evaluation': windows, 'evaluated_hours': full.shape[1], 'reference_action_slots': sum(
        len(tapes[f'{arm}__joint__{k}']) for k in 'TNDYWXZ'),
        'panel': result, 'paired_interventions': effects, 'landmarks': landmarks,
        'distinct_test_tapes': int(len(np.unique(full, axis=0))),
        'pass_peak': int(peak), 'count_at_peak': int((total['passes'] == peak).sum())}


def sensitivity(held):
    """Matched pairs for common Q. Keep dates clustered across panels."""
    day = np.concatenate([x[0][-2] for x in held])
    pay = np.concatenate([x[0][-1] for x in held])
    moves = np.concatenate([x[1] for x in held], axis=1)
    dates = np.unique(day)
    groups = (day[:, None] == dates)
    lhs = np.arange(256)
    lhs = lhs[(lhs & 2) == 0]
    rhs = lhs + 2
    unchanged = (moves[lhs] == moves[rhs]).all(axis=2)
    score = {}
    for lag, fee in itertools.product(range(3), (0., .1, .25, .5)):
        g, c = pay[:, lag].T
        pnl = np.where(moves != 0, moves*g.reshape(-1, 4) - c.reshape(-1, 4) - fee, 0.)
        lo, hi = 0., 0.
        for j in (3, 2, 1, 0):
            lo = np.nan_to_num((pnl[:, :, j] + .9375*lo).clip(-4, 4), nan=-4.)
            hi = np.nan_to_num((pnl[:, :, j] + .9375*hi).clip(-4, 4), nan=4.)
        dif = lo[rhs] - lo[lhs]
        upper = np.where(unchanged, 0., hi[rhs] - lo[lhs])
        daily = upper @ groups
        total = daily.sum(1)
        # To maximize a deleted-day sum remove the most negative days.
        deletions = -np.minimum(np.sort(daily, axis=1)[:, :2], 0.)
        score[f'{(1,250,1000)[lag]}ms_{fee}bp'] = [
            int((dif.sum(1) < -1.e-10).sum()), int((total < -1.e-10).sum()),
            int((total + deletions[:, 0] < -1.e-10).sum()),
            int((total + deletions.sum(1) < -1.e-10).sum())]
    return score


def enumerate_common(data, base, trained):
    """Independent tables for each slot x rights. Factor the 16-bit product."""
    e, o, ix, cost, hd, pay = data
    names = [f'{j}_mean_1' for j in range(4)]
    bits = 0
    n = 2**16
    code = np.arange(n)
    count = np.zeros(n, int)

    def affine(k, f):
        return f @ trained[k+'_1'] + trained[k+'_0']

    p = affine('gate', e).clip(.001, .999)
    even = affine('even', e) - cost[:, None] - .1
    odd = affine('odd', o)
    lookup = []
    margin = np.inf
    for j, name in enumerate(names):
        keep = ix % 4 == j
        hole = affine(f'{j}_hole', e).clip(-8, 0)
        side = p * (odd + affine(f'{j}_diff', o))
        for r in range(2):
            original = base[name][:, r]
            target = trained[name][:, r]
            touched = np.flatnonzero(original != target)
            width = len(touched)
            local = np.arange(1 << width)
            on = (local[:, None] & (1 << np.arange(width))) != 0
            addr = (code >> bits) & ((1 << width)-1)
            bits += width
            count += on.sum(1)[addr]
            w = np.tile(original, (len(local), 1))
            w[:, touched] = np.where(on, target[touched], original[touched])
            common = e[keep] @ w.T + trained[f'{j}_mean_0'][r]
            b = p[keep] * (even[keep] + common) + (1 - p[keep]) * hole[keep, r, None]
            value = b + abs(side[keep, r, None])
            margin = min(margin, np.min(abs(value)))
            actions = np.zeros((len(local), len(hd)), np.int8)
            actions[:, ix[keep]//4] = np.where((p[keep] >= .90) & (value > 0),
                                               np.where(side[keep, r, None] >= 0, 1, -1), 0).T
            lookup.append((actions, addr))
    require(bits == 16 and margin > 1.e-10)
    moves = np.zeros((n, len(hd), 4), np.int8)
    for start in range(0, n, 2048):
        stop = start+2048
        remaining = np.full((2048, len(hd)), 2, np.int8)
        for j in range(4):
            choices = [a[idx[start:stop]] for a, idx in lookup[2*j:2*j+2]]
            take = np.where(remaining == 2, choices[1], np.where(remaining == 1, choices[0], 0))
            moves[start:stop, :, j] = take
            remaining -= abs(take)
        require((remaining >= 0).all())
    # Independent full matrix replay of endpoints and a deterministic sample.
    sample = np.r_[0, n-1, np.random.default_rng(147).choice(np.arange(1, n-1), 32, replace=False)]
    models = []
    for i in sample:
        m = trained.copy()
        bit = 0
        for name in names:
            m[name] = base[name].copy()
            for r in range(2):
                for k in np.flatnonzero(trained[name][:, r] != base[name][:, r]):
                    if i & (1 << bit):
                        m[name][k, r] = trained[name][k, r]
                    bit += 1
        models.append(m)
    require(np.array_equal(simulate(data, models), moves[sample]))
    row = moves.reshape(n, -1).view(np.dtype((np.void, moves.shape[1]*4))).ravel()
    _, ii, inv = np.unique(row, return_index=True, return_inverse=True)
    m = [evaluate(data, moves[chunk]) for chunk in np.array_split(ii, (len(ii)+255)//256)]
    return {k: np.concatenate([t[k] for t in m])[inv.ravel()] for k in m[0]}, count, len(ii), margin


def exhaustive(db, base, edits, instant):
    w = heads(base, edits, instant, 'T_gate')[0][247]
    summary = {}
    all_pass = np.zeros(2**16, int)
    for k in 'TNDYWXZ':
        metrics, count, unique, margin = enumerate_common(panel(db, base, k), base, w)
        passed = metrics['passes']
        if k == 'T':
            winners = np.flatnonzero(passed == 12)
            require(len(winners) > 0)
            # Priority: training gate, fewest changed mean words, highest T nominal
            # lower NDU, integer index. No December label is used for this choice.
            chosen = min(winners, key=lambda i: (count[i], -metrics['ndu_sum'][i], i))
        else:
            all_pass += passed
        summary[k] = dict(distinct_tapes=unique, min_abs_advantage=float(margin),
                          peak=int(passed.max()), full=int((passed == 12).sum()),
                          any=int((passed > 0).sum()), selected=int(passed[chosen]))
    return dict(panels=summary, selected_common_count=int(count[chosen]),
                selected_passes=int(all_pass[chosen]), peak=int(all_pass.max()),
                peak_training_admissible=int(all_pass[winners].max()),
                nonzero=int((all_pass > 0).sum()), full=int((all_pass == 72).sum()),
                independent_replays=7*34)


def main(root):
    db, base, edits, instant, tapes = read(root)
    r = {'cuts': positive_cut(panel(db, base, 'D'), base, edits)}
    for arm in ('T_gate', 'TN_gate'):
        r[arm] = study(db, base, edits, instant, tapes, arm)
    r["common_exhaustive"] = exhaustive(db, base, edits, instant)
    require(all(hashlib.sha256((root / name).read_bytes()).hexdigest() == digest
                for name, digest in FILES.items()))
    return r


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('archive', type=Path)
    print(json.dumps(main(cli.parse_args().archive), ensure_ascii=False, indent=2, allow_nan=False))
