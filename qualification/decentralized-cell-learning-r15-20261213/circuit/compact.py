"""Calibrate a source independent of its slot, using confidence and eligibility."""
from heads import expanded, d, np, obs, teachers, t
from sklearn.ensemble import ExtraTreesRegressor


def visible():
    # A deliberately conservative subset of legal programs. No answer table or memory reads.
    flags = []
    for domain, (_, now, history, _, _) in zip(d, obs):
        have = set(now) | set(history)
        identity = bool(have & {'E', 'N'})
        item = ('O' if domain == 'retail' else 'R') in have
        flags.append([True, identity, 'U' in have, item, item, item, item,
                      {'H','D'} <= have, {'H','D'} <= have, 'P' in have, 'P' in have,
                      True, identity, identity, identity, item])
    return np.array(flags)


def signals(preview, mode, allowed):
    # Geometry of the best visible proposals and disagreement across peers.
    n, slots, width = preview.shape
    masked = np.where(allowed[:,None,:width], preview, -2.0)
    masked[:, :, 0] = np.where(mode[:,None] == 1, -2, masked[:,:,0])
    order = masked.argsort(axis=2, kind='stable')[:, :, ::-1]
    top = order[:,:,0]
    best = np.take_along_axis(masked, order[:,:,:2], axis=2)
    margin = best[:,:,0] - best[:,:,1]
    disagree = (top[:,:,None] != top[:,None,:]).sum(-1)
    global_top = np.take_along_axis(preview.mean(1), top, axis=1)
    return np.stack([top, disagree, margin, masked.max(2), global_top,
                     preview[:,:,0], preview[:,:,1], preview[:,:,2], preview[:,:,3],
                     preview[:,:,1:].max(2), preview.mean(2), preview.std(2)], axis=2)


def confidence(tr, te, peers, full, mode, gain, schedule, width, relative, eligibility):
    use = mode >= 0
    slots = np.flatnonzero(np.isin(teachers, peers))
    features = full[:, slots, :width]
    y = gain[use]
    if relative:
        y = y - y.mean(1, keepdims=True)

    def stack(rows, actions):
        local = signals(features[rows], actions % 2, eligibility[rows])
        context = np.column_stack([expanded[rows,0],
                                   expanded[rows, 1:9].sum(1), expanded[rows, 113:117], actions % 2])
        return np.column_stack([context.repeat(3, axis=0), local.reshape(-1, local.shape[-1])])

    m = ExtraTreesRegressor(n_estimators=24, min_samples_leaf=32, random_state=61452)
    m.fit(stack(tr[use], mode[use]), y.ravel())
    pred = m.predict(stack(te, schedule)).reshape(-1,3)
    return pred


def adjustment(pred, gain, mode, tr, peers):
    rows = mode >= 0
    values = gain[rows]
    y = t[tr[rows]]
    quality = np.vstack([values[y == peer].mean(0) for peer in peers])
    for name, bias in [('prior', values.mean(0)), ('inside', quality.diagonal()),
                       ('lead', quality.diagonal() - quality.mean(1))]:
        yield name, np.broadcast_to(bias, pred.shape)
        for weight in (0.5, 1, 2):
            yield f'{name}{weight}', pred + weight*bias


def conditional(pred, gain, mode, tr, peers, te, schedule):
    strength = np.zeros((len(te), 3))
    for j, peer in enumerate(peers):
        use = (mode >= 0) & (t[tr] == peer)
        score = gain[:, j] - gain.mean(1)
        strength[:, j] = score[use].mean()
    for tag in ('mode', 'domain', 'both'):
        values = strength.copy()
        for j, peer in enumerate(peers):
            score = gain[:, j] - gain.mean(1)
            local = (mode >= 0) & (t[tr] == peer)
            for stage in ([0,1] if tag != 'domain' else [None]):
                for domain in (['retail','airline'] if tag != 'mode' else [None]):
                    use = local.copy()
                    at = schedule >= 0
                    if stage is not None:
                        use &= mode % 2 == stage
                        at &= schedule % 2 == stage
                    if domain is not None:
                        use &= d[tr] == domain
                        at &= d[te] == domain
                    if use.any():
                        values[at, j] = score[use].mean()
        yield tag, pred + strength + values
        yield tag + '_pure', pred + 2 * values
    for threshold in (4,8,16):
        yield f'anchor{threshold}', pred + np.array([0,0,threshold])


def robust(pred, gain, mode, tr, peers):
    rows = mode >= 0
    transfer = np.vstack([gain[rows & (t[tr] == peer)].sum(0) for peer in peers])
    best = transfer.max(1, keepdims=True)
    criteria = {'mean': transfer.sum(0),
                'gap': (transfer - best).min(0),
                'fraction': ((transfer - best) / np.maximum(best, 1)).min(0),
                'strength': transfer.diagonal() - transfer.mean(1)}
    for key, metric in criteria.items():
        anchor = int(metric.argmax())
        base = np.broadcast_to(np.eye(3)[anchor], pred.shape)
        yield key, base
        for threshold in (4,8,16):
            yield f'{key}{threshold}', pred + threshold * base
