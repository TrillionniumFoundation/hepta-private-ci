"""Device-first exact action partitions for the frozen intent and telecom HIA pair."""
import argparse
from collections import Counter
import hashlib
from itertools import combinations, product
import json
from pathlib import Path
import sys
import tempfile

D = Path(__file__).resolve().parent
R = D.parent if (D.parent / 'intent').is_dir() else (D.parent / 'r20').resolve()
sys.path.insert(0, str(R / 'intent'))
from fuse import (ACTIONS, BOOK, GOALS, INITIAL, MEANING, SETS, Suite, combined,
                  compiler, inject, np, pack, run)
from world import act

NATIVE = R / 'intent/native'
DEVICE = R / 'telecom/evidence'
PINS = json.loads((NATIVE / 'native.json').read_bytes())
RESEAT = ACTIONS.index('reseat_sim_card')
SEMANTICS = [(int(flag) << 14) | 1 << dict(data=15, mms=16, service=17)[goal]
             for goal, flag in GOALS]
PAIRS = list(combinations(range(4), 2))


def flags(masks):
    return sum(int(masks[i] == masks[j]) << n for n, (i,j) in enumerate(PAIRS))


def request(masks):
    k = len(set(masks))
    if k > 2:
        return 8
    # 0 for a constant path. Otherwise the three low bits are the indicator
    # of the class that does not contain code 0, listed for codes 1, 2 and 3.
    return sum(int(masks[i] != masks[0]) << (i-1) for i in range(1,4))


def bits(op):
    return (0 if op == 0 else 2 if op == 8 else 1)


def respond(op, code):
    if op == 8:
        return code
    return 0 if code == 0 else (op >> (code-1)) & 1


def representative(op, value):
    assert 0 <= value < (1 << bits(op))
    if op == 8:
        return value
    return (op & -op).bit_length() if value else 0


def source():
    table = {flags(m): request(m) for m in product(range(4), repeat=4)}
    assert len(table) == 15
    lines = ['hia-asm.v1 hepta.hia.program.v6 query', 'exports(propose)',
             'fn propose(x:u32) -> (u32) effects() entry(entry)', 'block entry(x:u32)']

    def emit(op, ty='u32'):
        name = 'v' + str(len(lines)-4)
        lines.append('  '+name+':'+ty+' = '+op)
        return name

    def val(i):
        return emit('const() {"value":'+str(i)+'}')

    out = val(15)
    for f, op in sorted(table.items()):
        eq = emit('compare.eq(x,'+val(f)+')', 'bool')
        out = emit('select('+eq+','+val(op)+','+out+')')
    return ('\n'.join(lines + ['  ret('+out+')', 'end'])+'\n').encode()


def build_all(hepta, tmp):
    build = compiler(hepta, tmp)
    dec, dh = build(tmp / 'decoder.so', (NATIVE / 'decoder.hia').read_bytes())
    actfn, ah = build(tmp / 'merged.so', (DEVICE / 'merged.hia').read_bytes())
    query, qh = build(tmp / 'query.so', source())
    assert (dh, ah) == (PINS['decoder_sha256'], PINS['device_sha256'])
    assert actfn(INITIAL) & (1 << RESEAT)
    return dec, actfn, query, qh


def tails(x, initial, dec, actfn):
    assert x & MEANING == 1 << 17 and not x & (2 | (1 << 20)) and x & (1 << 19)
    probe = (initial >> 1) & 1
    assert (initial ^ pack(x)) & ~(2 | (probe << 14)) == 0
    symbols = [dec(4*initial + c) for c in range(4)]
    assert [BOOK[y] for y in symbols] == list(range(4))
    raw = [actfn((x & ~MEANING) | SEMANTICS[y]) for y in symbols]
    assert all((m >> len(ACTIONS)) == 0 and not m & (1 << RESEAT) for m in raw)
    return tuple(m if probe + m.bit_count() <= 12 else 0 for m in raw)


def defer(w, actfn):
    """Reuse combined's complete observation and prefix control flow.

    The continuation callback defers all writes by returning zero. The constant
    placeholder code selects service/domestic, the input tag of combined, so
    the unmodified physical vector is available to the final actor callback.
    """
    held = []

    def pause(x):
        if x == INITIAL:
            return actfn(x)
        assert len(held) == 1
        held.append(x)
        return 0

    def capture(p):
        assert p % 4 == 0 and not held
        held.append(p // 4)
        return 0

    seq, reads, _ = combined(w, 0, capture, pause)
    return seq, reads, held


def prepare(w, dec, actfn, query):
    seq, reads, held = defer(w, actfn)
    if not held:
        return seq, reads, (0,)*4, 0, 'early'
    initial, x = held
    assert int(bool(initial & 2)) == len(seq)
    m = tails(x, initial, dec, actfn)
    op = query(flags(m))
    assert op == request(m)
    return seq, reads, m, op, 'probe' if seq else 'direct'


def finish(w, state, reply):
    seq, reads, masks, op, _ = state
    mask = masks[representative(op, reply)]
    todo = [name for j,name in enumerate(ACTIONS) if mask >> j & 1]
    for name in todo:
        act(w, name)
    return seq + todo, reads


def exhaustive(dec, actfn, query):
    ah = hashlib.sha256(np.fromiter(map(actfn, range(1 << 21)), '<u4').tobytes()).hexdigest()
    dh = hashlib.sha256(np.fromiter(map(dec, range(1 << 19)), 'u1').tobytes()).hexdigest()
    assert ah == json.loads((DEVICE/'deployed.json').read_bytes())['check']['compared_sha256']
    assert dh == PINS['decision_sha256']
    valid = set()
    for row in product(range(4), repeat=4):
        op = query(flags(row))
        valid.add(flags(row))
        assert op == request(row)
        for code in range(4):
            assert row[representative(op, respond(op,code))] == row[code]
    assert len(valid) == 15
    assert all(query(v) == 15 for v in set(range(64)) - valid | {64, 2**31, 2**32-1})
    paths = {}
    for probe in (0,1):
        classes, opcodes, parts = Counter(), Counter(), Counter()
        for v in range(8192):
            for now in (0,1):
                x = (v & 1) | ((v >> 1) << 2) | (now << 18) | (1 << 19) | (1 << 17)
                for old in ((0,1) if probe else (now,)):
                    initial = pack(x ^ ((old ^ now) << 18) ^ (probe << 1))
                    m = tails(x, initial, dec, actfn)
                    op = query(flags(m))
                    k = len(set(m))
                    assert bits(op) == (k-1).bit_length()
                    for code in range(4):
                        assert m[representative(op, respond(op, code))] == m[code]
                    classes[k] += 1
                    opcodes[op] += 1
                    parts[''.join(str(m.index(z)) for z in m)] += 1
        paths['probe' if probe else 'direct'] = dict(classes=classes, requests=opcodes, partition=parts)
    return dict(device_inputs=2**21, decoder_inputs=2**19, query_inputs=64,
                invalid_query_high=3, continuations=49152, action_checks=49152*4, paths=paths)


def snapshot(w):
    return [t.db.model_dump(mode='json') for t in (w.tools,w.user_tools)]


def compare(s, key, idx, code, dec, actfn, w, state, reply, execute=finish):
    base = inject(s,key,idx)
    seq, n, obs = combined(base,code,dec,actfn)
    other, n2 = execute(w,state,reply)
    assert (seq,n) == (other,n2) and snapshot(w) == snapshot(base)
    assert bool(obs) == (state[-1] != 'early')
    ok = s.score(w,key)
    assert ok == s.score(base,key)
    return seq, n, ok


def sweep(s, functions, split, shift):
    dec, actfn, query, _ = functions
    name = split + '/' + ('joint' if shift else 'original')
    gold = json.loads((NATIVE / ('fuse_extra.json' if split == 'extra' else 'fuse.json')).read_bytes())[name]
    classes, requests, paths, counts = Counter(), Counter(), Counter(), Counter()
    h = hashlib.sha256()
    for key in s.groups[split]:
        idx = SETS[s.goal(key)[0]] if shift else ()
        for code in range(4):
            w = inject(s,key,idx)
            state = prepare(w,dec,actfn,query)
            _, _, m, op, path = state
            if code == 0:
                first = state
                classes[len(set(m))] += 1
                requests[op] += 1
                paths[path + '/' + str(bits(op))] += 1
            assert first == state
            seq, n, ok = compare(s,key,idx,code,dec,actfn,w,state,respond(op,code))
            counts.update(trials=1, device_reads=n, writes=len(seq), success=int(ok),
                          early_return=int(path=='early'), decoded=int(path!='early'),
                          after_reseat=int(path=='probe'))
            h.update(json.dumps([seq,n,ok],separators=(',',':')).encode()+b'\n')
    assert dict(counts,sha256=h.hexdigest(),retired_reads=13*counts['trials']) == gold
    return name, dict(tasks=sum(classes.values()), paired=counts['trials'], classes=classes,
                      requests=requests, paths=paths, baseline_sha256=h.hexdigest())


def arguments():
    p = argparse.ArgumentParser()
    p.add_argument('tau')
    p.add_argument('hepta')
    return p.parse_args()


if __name__ == '__main__':
    args = arguments()
    (D / 'query.hia').write_bytes(source())
    with tempfile.TemporaryDirectory() as tmp:
        fs = build_all(args.hepta,Path(tmp))
        proof = dict(query_sha256=fs[-1], **exhaustive(*fs[:3]))
        print(json.dumps(proof),flush=True)
        s = Suite(args.tau)
        experiments = {}
        for split in ('test','train','extra'):
            for shift in (False,True):
                name, result = sweep(s,fs,split,shift)
                print(name, result,flush=True)
                experiments[name] = result
        (D / 'all.json').write_text(json.dumps(dict(proof=proof, replay=experiments),
                                               sort_keys=True,indent=2)+'\n')
