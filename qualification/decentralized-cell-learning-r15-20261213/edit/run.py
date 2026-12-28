"""Replay R14 while routing each publication through a second process."""
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import time
import zlib
import wire as w
import residual
from wire import np

D = Path(__file__).resolve().parent
R14 = Path(os.environ.get('R14', D.parents[1]/'decentralized-cell-learning-r14-20261213')).resolve()
sys.path.insert(0, str(R14/'edit'))
from model import X, y, d, Replay, Direct, build, compare

MODES = ('r13', 'anchor')
SEEDS = (13, 17, 23)
OPS = [*compare.OPS, -6]
POLICIES = dict(full=(64, 0), private16=(16, 2), guarded16=(16, 1), guarded8=(8, 1), query=(0, 1))
NEW = dict(**POLICIES, raw64=(64, 5), progress16=(16, 3), delta16=(16, 4))
COLUMNS = 'seed fold step mode policy input fit_ns link_ns down up ambiguous queried rounded_changed residual_count'.split()
OWNER = np.dtype([('id', '<u2'), ('owner', 'u1'), ('mask', '<u8'), ('label', 'u1')])


def encode_input(rows, positive):
    if positive:
        a = np.empty(len(rows), OWNER)
        a['id'] = rows
        a['owner'] = d.owner[rows]
        a['mask'] = X[rows] @ w.WEIGHTS
        a['label'] = y[rows]
        return zlib.compress(a.view('u1').reshape(-1, OWNER.itemsize).T.tobytes(), 1)
    owner, = np.unique(d.owner[rows])
    return struct.pack('<B', owner)


def receive_input(data, positive, ledger):
    if positive:
        a = np.frombuffer(zlib.decompress(data), 'u1')
        r = a.reshape(OWNER.itemsize, -1).T.copy().view(OWNER).ravel()
        rows = r['id'].astype(int)
        assert np.unique(rows).size == len(rows) and (ledger[rows] == -1).all()
        # The R14 implementation indexes the original projection. Every new row has
        # to match the local trusted event payload, including its original order.
        assert np.array_equal(X[rows], w.bits_to_x(r['mask']))
        assert np.array_equal(y[rows], r['label']) and np.array_equal(d.owner[rows], r['owner'])
        ledger[rows] = r['owner']
    else:
        owner, = struct.unpack('<B', data)
        rows = np.flatnonzero(ledger == owner)
        assert len(rows)
        ledger[rows] = -1
    return rows


def publication(s, version, raw, current, direct, policy, cache):
    bits, kind = NEW[policy]
    head = struct.pack('<BBB', direct, bits, kind)
    if kind in (3,4):
        changed = {b: w.encode(msg, direct, bits) for b, msg in raw.items()}
        body = residual.transmit(cache, changed, direct, kind == 4)
    else:
        body = w.packet(raw, direct, bits, kind != 5) if bits else b''
    down = w.send(s, version, b'M', head+body)
    v, op, reply, up = w.receive(s)
    assert v == version
    if op == b'R':
        down += w.send(s, version, b'!', residual.extra(current, cache, direct))
        v, op, reply, uplink = w.receive(s)
        up += uplink
        assert v == version
    if op in (b'?', b'F'):
        if op == b'?':
            masks = np.frombuffer(zlib.decompress(reply), '<u8')
            # Server needs model decoding only for the addressed masks. Charge it here.
            net = {b: w.decode(msg, direct, 64) for b, msg in current.items()}
            data = w.evaluate(net, direct, w.bits_to_x(masks)).tobytes()
        else:
            data = w.packet(current, direct, 64)
        down += w.send(s, version, b'!', data)
        v, op, reply, uplink = w.receive(s)
        up += uplink
    assert v == version and op == b'K'
    if len(reply) == 72:
        n, k = struct.unpack_from('<II', reply)
        return down, up, n, k, reply[8:40], reply[40:], 0
    n, k, hard = struct.unpack_from('<III', reply)
    return down, up, n, k, reply[12:44], reply[44:], hard


def stream(peer, lib, groups, seeds, policies):
    seq, log = 0, []
    heldout = np.full((len(seeds), len(MODES), len(OPS), len(y)), 255, 'u1')
    for si,seed in enumerate(seeds):
        for fid, parts, te in groups:
            seq += 1
            w.send(peer, seq, b'I', (X[te] @ w.WEIGHTS).astype('<u8').tobytes())
            assert w.receive(peer)[:2] == (seq, b'K')
            founders = parts[0]
            target = np.random.default_rng(7573+fid).choice(np.unique(d.owner[founders]))
            chunks = [*parts, founders[d.owner[founders] == target]]
            founder = np.zeros(len(y), bool)
            founder[founders] = True
            ledger = np.full(len(y), -1, 'i4')
            lab, cache = {}, {}
            schedules = np.random.default_rng(seed*817+fid)
            snapshots = {mode: {} for mode in MODES}
            for j,op in enumerate(OPS):
                block = chunks[abs(op)]
                positive = op >= 0
                start = time.perf_counter_ns()
                inbound = encode_input(block, positive)
                chunk = receive_input(inbound, positive, ledger)
                resident = np.flatnonzero(founder & (ledger >= 0))
                added = np.flatnonzero(~founder & (ledger >= 0))
                tinput = time.perf_counter_ns() - start
                assert np.array_equal(block, chunk)
                for mode in schedules.permutation(MODES):
                    tic = time.perf_counter_ns()
                    direct = mode == 'r13'
                    if j == 0:
                        lab[mode] = Direct(mode, lib) if direct else Replay(mode, seed)
                    learner = lab[mode]
                    if direct:
                        learner.update(chunk, 1 if positive else -1)
                        patch = {int(b): learner.fit(b) for b in np.unique(X[chunk, 47])}
                    else:
                        patch = {0: learner.fit(0, resident, added)}
                    snapshots[mode].update(patch)
                    total_fit = time.perf_counter_ns() - tic + tinput
                    if direct:
                        assert np.array_equal(learner.active, ledger >= 0)
                    receipts = {}
                    for policy in schedules.permutation(policies):
                        seq += 1
                        tic = time.perf_counter_ns()
                        obs = publication(peer, seq, patch, snapshots[mode], direct, policy, cache.setdefault((mode, policy), {}))
                        receipts[policy] = obs, time.perf_counter_ns()-tic
                    # Audit outside timing, after all predictions. The client sends only digests.
                    native = {b: w.decode(msg, direct, 64) for b,msg in snapshots[mode].items()}
                    expected = w.evaluate(native, direct, X[te])
                    heldout[si, MODES.index(mode), j, te] = expected
                    correct = sha256(expected.tobytes()).digest()
                    for policy,(obs,elapsed) in receipts.items():
                        down, up, unsure, asked, raw_tag, tag, hard = obs
                        assert tag == correct, (mode, fid, j, policy)
                        changed = 0
                        if raw_tag != correct:
                            bits, _ = NEW[policy]
                            calibration = {b: w.decode(w.encode(msg, direct, bits), direct, bits)
                                           for b, msg in snapshots[mode].items()}
                            p, unsure_mask = w.evaluate(calibration, direct, X[te], True)
                            assert sha256(p.tobytes()).digest() == raw_tag
                            assert np.all(unsure_mask[p != expected])
                            changed = int((p != expected).sum())
                        log.append([seed, fid, j, mode, policy, len(inbound), total_fit, elapsed,
                                    down, up, unsure, asked, changed, hard])
            print('replayed', seed, fid, flush=True)
    w.send(peer, seq+1, b'X')
    return heldout, log


def run(quick, first):
    lib = build()
    a, b = socket.socketpair()
    seeds = SEEDS[:1] if quick else SEEDS
    groups = list(d.splits(True))
    if quick:
        groups = groups[:1]
    cmd = [sys.executable, '-B', str(D/'wire.py'), str(b.fileno())]
    if first:
        cmd.append('--first')
    with a, b, subprocess.Popen(cmd, pass_fds=(b.fileno(),)) as proc:
        b.close()
        try:
            pred, log = stream(a, lib, groups, seeds, tuple(POLICIES if first else NEW))
        finally:
            a.close()
        assert proc.wait() == 0
    if quick:
        print('quick smoke replay passed')
        return
    ref = json.loads((R14/'edit/results.json').read_text())['results']
    for i,mode in enumerate(MODES):
        assert sha256(pred[:, i].tobytes()).hexdigest() == ref[mode]['sha256']
    path = D/('first.csv' if first else 'cost.csv')
    with path.open('w', newline='') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow(COLUMNS[:-1] if first else COLUMNS)
        out.writerows((r[:-1] for r in log) if first else log)


if __name__ == '__main__':
    run('--quick' in sys.argv, '--first' in sys.argv)
