"""Lower the entire query decision from observed device bits into a reduced HIA DAG."""
from protocol import (ACTIONS, BOOK, D, MEANING, SEMANTICS, act, arguments, build_all,
                      compiler, defer, hashlib, json, np, pack, Path, request, tails, tempfile)

# Fixed order for reducing redundant nodes. Position 0 is tested at the root.
ORDER = [4, 5, 6, 9, 10, 8, 7, 0, 1, 12, 14, 13, 15, 3, 2, 11]
INVALID = 256


def ranks(row):
    keys = list(dict.fromkeys(row))
    return tuple(keys.index(y) for y in row)


def index(x, initial):
    return ((x & 1) | ((x >> 1) & 8190) | (((x >> 18) & 1) << 13) |
            ((initial & 2) << 13) | (((initial >> 14) & 1) << 15))


def table(dec, actfn):
    out = np.full(65536,INVALID,dtype='<u2')
    for a in range(65536):
        v, now, probe, old = a & 8191, (a >> 13) & 1, (a >> 14) & 1, a >> 15
        if not probe and old != now:
            continue
        x = (v & 1) | ((v >> 1) << 2) | (now << 18) | (1 << 19) | (1 << 17)
        initial = pack(x ^ ((old ^ now) << 18) ^ (probe << 1))
        assert index(x,initial) == a
        m = tails(x,initial,dec,actfn)
        out[a] = sum(c << (2*j) for j,c in enumerate(ranks(m)))
    return out


def emit(values):
    lines = ['hia-asm.v1 hepta.hia.program.v6 physical', 'exports(propose)',
             'fn propose(x:u32) -> (u32) effects() entry(entry)', 'block entry(x:u32)']
    def op(expr, ty='u32'):
        name = 'v'+str(len(lines)-4)
        lines.append(f'  {name}:{ty} = {expr}')
        return name

    constants, tests, nodes = {}, {}, {}
    def val(x):
        if x not in constants:
            constants[x] = op('const() {"value":'+str(x)+'}')
        return constants[x]

    def branch(depth, base):
        if depth == len(ORDER):
            return val(int(values[base]))
        j = ORDER[depth]
        lo = branch(depth+1,base)
        hi = branch(depth+1,base | (1 << j))
        if lo == hi:
            return lo
        key = (j,lo,hi)
        if key not in nodes:
            if j not in tests:
                mask = val(1 << j)
                got = op(f'bit.and(x,{mask})')
                tests[j] = op(f'compare.eq({got},{mask})','bool')
            nodes[key] = op(f'select({tests[j]},{hi},{lo})')
        return nodes[key]

    root = branch(0,0)
    valid = op('compare.le(x,'+val(65535)+')','bool')
    out = op('select('+valid+','+root+','+val(INVALID)+')')
    return ('\n'.join(lines+['  ret('+out+')','end'])+'\n').encode(), len(nodes)


def verify(hepta, tmp, fs):
    target = table(*fs[:2])
    asm, nodes = emit(target)
    fn, sha = compiler(hepta,tmp)(tmp/'physical.so',asm)
    compiled = np.fromiter(map(fn,range(65536)),dtype='<u4')
    assert np.array_equal(target,compiled)
    assert all(fn(a)==INVALID for a in (65536,1<<31,2**32-1))
    assert (target==INVALID).sum() == 16384
    proof = dict(nodes=nodes, input_bits=16, invalid_high=3, invalid_low=16384, checked=65536,
                 machine_sha256=sha, target_u16le_sha256=hashlib.sha256(target.tobytes()).hexdigest())
    return fn, proof, asm


def prepare(w, actfn, fn):
    seq, reads, held = defer(w,actfn)
    if not held:
        return seq, reads, (0,)*4, 0, None, 'early'
    initial, x = held
    value = fn(index(x,initial))
    assert value < INVALID
    row = tuple((value >> (2*j)) & 3 for j in range(4))
    return seq, reads, row, request(row), (x,initial), 'probe' if seq else 'direct'


def execute(dec,actfn,w,state,code):
    seq, reads, _, _, held, _ = state
    if held is None:
        return seq, reads
    x, initial = held
    y = dec(4*initial+code)
    assert BOOK[y] == code
    mask = actfn((x & ~MEANING) | SEMANTICS[y])
    todo = [name for j,name in enumerate(ACTIONS) if mask >> j & 1]
    if len(seq)+len(todo) <= 12:
        for name in todo:
            act(w,name)
        seq = seq + todo
    return seq, reads


if __name__ == '__main__':
    args = arguments()
    with tempfile.TemporaryDirectory() as root:
        tmp = Path(root)
        fs = build_all(args.hepta,tmp)
        _, proof, asm = verify(args.hepta,tmp,fs)
        print(proof)
        (D/'physical.hia').write_bytes(asm)
        (D/'physical.json').write_text(json.dumps(proof,sort_keys=True,indent=2)+'\n')
