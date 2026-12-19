"""Partial readout weights for deciding which single remote head to consult."""
from heads import C, F, K, N, X, bits, expanded, np, readout, srcbit, teachers
from r15gate import replay
from sklearn.ensemble import ExtraTreesRegressor


def pack(head):
    # One scale followed by the signed coordinates per column.
    scale = np.maximum(np.abs(head).max(axis=0) / 127, 1e-12).astype('<f4')
    data = np.rint(head / scale).clip(-127, 127).astype('i1')
    out = np.column_stack([scale.view('u1').reshape(-1, 4), data.T.view('u1')])
    return out.tobytes()


def unpack(payload):
    table = np.frombuffer(payload, 'u1').reshape(-1, 4 + X.shape[1])
    scale = table[:, :4].copy().view('<f4').astype(float)
    return (scale * table[:, 4:].view('i1')).T


def features(h, count=16):
    # Preview on calibration accounts also excludes their fold.
    table = np.empty((N, 4, count), 'f')
    for v in range(5):
        rows = np.flatnonzero(K == v)
        for j, bit in enumerate(bits):
            fit = np.flatnonzero((K != h) & (K != v) & (srcbit == bit))
            head = readout(fit)[:, :count]
            packet = pack(head)
            assert len(packet) == (4 + X.shape[1]) * count
            assert np.array_equal(unpack(packet[:4*(4+X.shape[1])]), unpack(packet)[:, :4])
            table[rows,j] = np.round(X[rows] @ unpack(packet), 5)
    return table


def learn(tr, te, available, full, mode, gain, schedule, width, shared, leaf=32):
    ask = mode >= 0
    ix = np.flatnonzero(np.isin(teachers, available))
    sketch = full[:, ix, :width]
    target = gain[ask] - gain[ask].mean(1, keepdims=True)
    train = np.column_stack([expanded[tr[ask]], mode[ask] % 2])
    test = np.column_stack([expanded[te], schedule % 2])

    def stack(raw, rows):
        bids = sketch[rows]
        if shared:
            diffs = bids - bids.mean(1, keepdims=True)
            return np.column_stack([raw.repeat(3, axis=0), bids.reshape(-1, width),
                                    diffs.reshape(-1, width)])
        return np.column_stack([raw, bids.reshape(-1, 3*width)])

    model = ExtraTreesRegressor(n_estimators=48, min_samples_leaf=leaf, random_state=91573)
    model.fit(stack(train, tr[ask]), target.ravel() if shared else target)
    pred = model.predict(stack(test, te)).reshape(-1, 3)
    return np.where(schedule >= 0, 2 * pred.argmax(1) + schedule % 2, -1)
