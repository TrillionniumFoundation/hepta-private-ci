"""Interleaved paired runs, with atomic local payload replacement for changed branches."""
from model import (d, compare, np, X, y, Y, build, gates, Direct, Replay, unpack,
                   reference, BASE, R13)
import hashlib
import json
from pathlib import Path
import platform
import tempfile
import time
import scipy

MODES = ('r13', 'split', 'same', 'mix', 'anchor', 'quick_bp', 'domain_bp', 'split_bp')
SEEDS = (13, 17, 23)
OPS = [*compare.OPS, -6]


def digest(wire):
    return hashlib.sha256(wire).digest()


def clock():
    return time.perf_counter_ns(), time.process_time_ns()


def infer(model, target, group, rows, bp):
    z = np.empty((len(rows), 27))
    for b, net in model.items():
        part = group[rows] == b
        ids = rows[part]
        if bp:
            a, w = net
            z[part] = np.tanh(compare.bpx(ids) @ a) @ w
        else:
            idx, w = net
            z[part] = d.feat(X[ids], idx) @ w
    target[:] = z.argmax(1)
    return z


def replay(lib, modes=MODES, seeds=SEEDS, limit=20, verify=False):
    logs = []
    trace = np.full((len(seeds), len(modes), len(OPS), len(y)), 255, 'u1')
    differ = []
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        for s, seed in enumerate(seeds):
            for fid, blocks, te in d.splits(True):
                if fid >= limit:
                    break
                rooms, served, lineage, first = {}, {}, {}, {}
                rng = np.random.default_rng(9197*seed+fid)
                active = np.zeros(len(y), bool)
                base = np.zeros(len(y), bool)
                base[blocks[0]] = True
                choice = np.random.default_rng(7573+fid).choice(np.unique(d.owner[blocks[0]]))
                blocks = [*blocks, blocks[0][d.owner[blocks[0]] == choice]]
                group = {mode: gates(mode) for mode in modes}
                for step, op in enumerate(OPS):
                    chunk = blocks[abs(op)]
                    active[chunk] = op >= 0
                    resident = np.flatnonzero(active & base)
                    added = np.flatnonzero(active & ~base)
                    for slot in rng.permutation(len(modes)):
                        mode = modes[slot]
                        bp = mode in MODES[4:]
                        g = group[mode]
                        pred = np.empty(len(te), 'u1')
                        t0 = clock()
                        if step == 0:
                            rooms[mode] = Replay(mode, seed) if bp else Direct(mode, lib)
                            served[mode], lineage[mode] = {}, {}
                        machine = rooms[mode]
                        if not bp:
                            machine.update(chunk, 1 if op >= 0 else -1)
                        changed = np.unique(g[chunk])
                        packet = {}
                        for branch in changed:
                            if bp:
                                packet[branch] = machine.fit(branch, resident[g[resident] == branch],
                                                            added[g[added] == branch])
                            else:
                                packet[branch] = machine.fit(branch)
                        t1 = clock()
                        body = b''.join(packet.values())
                        path = root / 'staging'
                        path.write_bytes(body)
                        path.replace(root / 'serving')
                        payload = (root / 'serving').read_bytes()
                        assert body == payload
                        offset = 0
                        for b, msg in packet.items():
                            data = payload[offset:offset+len(msg)]
                            offset += len(msg)
                            lineage[mode][b] = digest(data)
                            if bp:
                                w = np.frombuffer(data, '<f8')
                                cut = 62*machine.width
                                net = w[:cut].reshape(62, -1), w[cut:].reshape(-1, 27)
                            else:
                                net = unpack(data)
                            served[mode][b] = net
                        ident = digest(b''.join(lineage[mode][i] for i in sorted(lineage[mode])))
                        z = infer(served[mode], pred, g, te, bp)
                        t2 = clock()
                        trace[s, slot, step, te] = pred
                        if not step:
                            first[mode] = ident
                        if step == 10:
                            assert ident == first[mode]
                        if not bp:
                            assert np.array_equal(active, machine.active)
                            if s:
                                assert np.array_equal(trace[0, slot, step, te], pred)
                        if verify and not s and not bp:
                            # Rebuild from the rows retained, even for branches left untouched.
                            ref = {}
                            fresh = Direct(mode, lib)
                            fresh.update(np.flatnonzero(active), 1)
                            for b in served[mode]:
                                assert digest(fresh.fit(b)) == lineage[mode][b]
                                rows = np.flatnonzero(active & (g == b))
                                ref[b] = reference(rows, mode, machine.k, machine.lam)
                                assert np.array_equal(ref[b][0], served[mode][b][0]), (mode, fid, step, b)
                            p = np.empty_like(pred)
                            zz = infer(ref, p, g, te, False)
                            err = float(np.max(np.abs(zz-z)))
                            assert err < 1e-10, err
                            differ.append((mode, err, int((pred != p).sum())))
                        logs.append([int(s), fid, step, int(slot), len(body), t1[0]-t0[0], t1[1]-t0[1],
                                     t2[0]-t0[0], t2[1]-t0[1]])
                print('checked' if verify else 'timed', seed, fid, flush=True)
    return trace, np.array(logs), differ


def main():
    lib = build()
    check, _, diffs = replay(lib, seeds=(13,), verify=True)
    comparisons = {}
    for m, filename in [('anchor', 'bp'), ('r13', 'hist16')]:
        archived = np.load(R13/'lowcost'/f'{filename}.npz', allow_pickle=False)['p'][:, 0]
        comparisons[m] = int((check[0, MODES.index(m)] != archived).sum())
        assert comparisons[m] == 0
    trace, logs, _ = replay(lib)
    assert trace.max() < 27 and np.array_equal(trace[0], check[0])
    output = dict(modes=MODES, seeds=SEEDS, ops=OPS, columns='seedIndex fold step modeIndex bytes fitWall fitCPU totalWall totalCPU',
                  numpy=np.__version__, scipy=scipy.__version__, python=platform.python_version(),
                  machine=platform.machine(), prior_prediction_differences=comparisons,
                  independent={m: [max(x[1] for x in diffs if x[0] == m),
                                   sum(x[2] for x in diffs if x[0] == m)] for m in MODES[:4]})
    from stats import summarize
    output['results'] = summarize(trace, logs, MODES)
    (BASE/'results.json').write_text(json.dumps(output, indent=2)+'\n')
    (BASE/'timing.csv').write_text(output['columns'].replace(' ', ',')+'\n'+
                                    ''.join(','.join(map(str, r))+'\n' for r in logs))


if __name__ == '__main__':
    main()
