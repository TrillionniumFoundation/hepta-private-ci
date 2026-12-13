"""Source-wise additive counts -> dynamic dictionary -> native two-head forward."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / 'wsp'))
from fixed import Editor, native, splits, OPS, encode, X, source, y, resolve, dump
import hashlib
import json
import numpy as np
import subprocess
import struct

def run(exe, strict):
    label = 'purged' if strict else 'events'
    h = native()
    proc = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    ref = np.load(ROOT.parent / 'wsp' / (label+'.npz'))['direct']
    saved = json.loads((ROOT.parent / 'wsp' / ('fixed_'+label+'.json')).read_text())['events']
    archive = json.loads((ROOT.parent / 'wsp' / (label+'.json')).read_text())['events']
    counters = dict(rows=0, correct=0, roundoff_ties=0, exact_actions=0, exact_wire=0,
                    exact_floats=0, native_logits=0, batches=0, source_events=0)
    digests = {key: hashlib.sha256() for key in ['wire','outputs','top','floats','heads']}
    gen = 0
    for fold, blocks, te in splits(strict):
        available = sorted(set(source[np.concatenate(blocks)]))
        assert len(available) == 3
        nodes = {key: Editor(h) for key in available}
        central = Editor(h)
        merged = Editor(h)
        initial = None
        for step, op in enumerate(OPS):
            gen += 1
            sign = 1 if op >= 0 else -1
            ids = blocks[abs(op)]
            central.change(ids, sign)
            for key, ed in nodes.items():
                sub = ids[source[ids] == key]
                if len(sub):
                    ed.change(sub, sign)
                    counters['source_events'] += 1
            total = np.sum([ed.z for ed in nodes.values()], axis=0, dtype=np.int64)
            assert np.array_equal(total, central.z)
            assert np.all(total >= 0) and total.max() < 2**31
            merged.z[:] = total
            m = merged.fit()
            data = dump(m)
            if step == 0:
                initial = data
            if step == 10:
                assert initial == data
            wire, q, _ = encode(m, gen)
            assert len(wire) == 162824
            bits = X[te].astype('<u8') @ (1 << np.arange(61)).astype('<u8')
            proc.stdin.write(struct.pack('<Q',len(te)) + wire + bits.astype('<u8').tobytes())
            proc.stdin.flush()
            out = proc.stdout.read(32 + 27 * 8 * len(te))
            assert len(out) == 32 + 27 * 8 * len(te)
            logits = np.frombuffer(out[32:], '<i8').reshape(-1,27)
            pred, definite = resolve(m, q, te, logits)
            # resolve also checks all 27 native logits against independent matrix products.
            assert np.array_equal(pred, ref[step,te]), (fold,step)
            counters['roundoff_ties'] += int((~definite).sum())
            counters['batches'] += 1
            counters['rows'] += len(te)
            counters['exact_actions'] += int(np.sum(pred == ref[step,te]))
            counters['correct'] += int(np.sum(pred == y[te]))
            counters['exact_wire'] += int(hashlib.sha256(wire).hexdigest() == saved[gen-1][-1])
            counters['exact_floats'] += int(hashlib.sha256(data).hexdigest() == archive[gen-1]['digest']['direct'])
            counters['native_logits'] += int(logits.size)
            for k, v in [('wire', wire), ('outputs', out[32:]), ('top', pred.astype('u1').tobytes()),
                         ('floats', data), ('heads', out[:32])]:
                digests[k].update(v)
    proc.stdin.close()
    assert proc.wait() == 0
    assert gen == 220 and counters['rows'] == 171677
    return dict(counters, **{k: v.hexdigest() for k,v in digests.items()})

if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError("enable assertions")
    print(json.dumps({label: run(sys.argv[1], strict) for strict,label in enumerate(['regular','purged'])},
                     sort_keys=True,indent=2))
