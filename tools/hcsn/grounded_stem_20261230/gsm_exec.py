"""Checked HIA v9 nonnegative rational execution. No acquisition, training or device actions."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from gsm_hia import need, verify, SPEC, _load, _eval, CAP, payload
from meta_physical import VM, SOURCE

PIN = '8e296f61450ebd5c1f39b164a4ab2f5955215ae18c13b2559f82a67a34e56754'
TRIAL = '25d2ba1068f41d23e5fcdc824602103126f03c537622d5c95b408e6ec141593e'
CONSTANTS = {'1': [1, 1], 'w': [7, 1], 'y': [12, 1], 'm': [60, 1]}


def _vector(x, n):
    return type(x) in (tuple, list) and len(x) == n and all(
        type(k) is int and -(1 << 63) <= k < (1 << 63) for k in x)


def compile_arithmetic():
    source = (HERE / 'gsm_exec_hia.json').read_bytes()
    need(sha256(source).hexdigest() == PIN, 'arithmetic pin')
    program = VM.verify_program(source)
    need(program.canonical_bytes == source, 'noncanonical graph')
    SOURCE.check()
    log = dict(program=program.sha256, source=PIN, calls=0, returned=0, denied=0, steps_returned=0)

    def ratio(code, a, b, c, d):
        args = [code, a, b, c, d]
        if not _vector(args, 5):
            raise ValueError('i64 vector')
        log['calls'] += 1
        try:
            r = VM.execute_program(program, 'ratio', args, max_steps=128)
        except Exception as error:
            if getattr(error, 'code', None) != 'bounds':
                raise
            log['denied'] += 1
            return None
        need(r['status'] == 'returned' and r['word_bits'] == 64 and
             r['program_sha256'] == program.sha256 and _vector(r['values'], 2), 'HIA receipt')
        log['returned'] += 1
        log['steps_returned'] += r['steps']
        return list(r['values'])

    return ratio, log


def _syntax(expr, ops, strict):
    if (type(expr) is not str or type(ops) not in (list, tuple) or
            not 2 <= len(ops) <= 5 or not 3 <= len(expr) <= 9):
        return False
    if not all(_vector(p, 2) and 0 <= p[0] <= 10**8 and 1 <= p[1] <= 10**8 for p in ops):
        return False
    names = 'abcde'[:len(ops)]
    found, depth = [], 0
    for t in expr:
        if t in names:
            depth += 1
            found.append(t)
        elif not strict and t in CONSTANTS:
            depth += 1
        elif t in '+-*/' and depth >= 2:
            depth -= 1
        else:
            return False
    return depth == 1 and set(found) == set(names) and (not strict or len(found) == len(names))


def _execute(expr, ops, ratio, strict=True):
    if not _syntax(expr, ops, strict):
        return None
    stack = []
    for token in expr:
        op = '+-*/'.find(token)
        if op < 0:
            x = CONSTANTS[token] if token in CONSTANTS else ops[ord(token)-ord('a')]
            stack.append(x)
            continue
        rhs = stack.pop()
        lhs = stack.pop()
        result = ratio(op, *lhs, *rhs)
        if result is None:
            return None
        stack.append(result)
    final = ratio(4, *stack[0], 0, 1)
    return None if final is None else final[0]


def agree(programs, ops, ratio):
    """Reject any invalid or conflicting candidate. Does not verify semantic coverage."""
    if type(programs) not in (list, tuple) or not 1 <= len(programs) <= 16:
        return None
    first = None
    for expr in programs:
        value = _execute(expr, ops, ratio)
        if value is None or (first is not None and value != first):
            return None
        first = value
    return first


def _expected(code, a, b, c, d):
    if not (0 <= code <= 4 and 0 <= a <= CAP and 1 <= b <= CAP and 0 <= c <= CAP and 1 <= d <= CAP):
        return None
    if code == 4:
        return [a // b, 1] if c == 0 and d == 1 and a > 0 and a % b == 0 else None
    if code < 2 and max(a * d, b * c) > CAP:
        return None
    n, k = ((a*d+b*c, b*d), (a*d-b*c, b*d), (a*c, b*d), (a*d, b*c))[code]
    return [n, k] if 0 <= n <= CAP and 0 < k <= CAP else None


def check(exhaustive=False):
    ratio, log = compile_arithmetic()
    probes = [-1, 0, 1, 2, 3, 46341, CAP, CAP+1]
    n = 0
    for args in product(range(-1, 6), *([probes] * 4)):
        if exhaustive or n % 131 == 0:
            need(ratio(*args) == _expected(*args), 'arithmetic probe')
        n += 1
    probe = log.copy()
    x = [[6, 1], [3, 1], [2, 1]]
    for programs, expected in [
            (['ab+c*', 'cab+*'], 18), (['abc*+', 'ab+c*'], None),
            (['ab/c*'], 4), (['ab+c/'], None), (['ab+c-'], 7), (['ac-b-'], 1),
            (['ab+'], None), (['aa+bc++'], None), (['ab+c+1+'], None),
            (['ab+c+?'], None), (['a+bc+'], None), ([], None), (['ab+c+'] * 17, None)]:
        need(agree(programs, x, ratio) == expected, 'agreement')
    need(agree(['ab+'], [[True, 1], [1, 1]], ratio) is None, 'bad operand')
    need(agree(['ab+', 'ab*'], [[2, 1], [2, 1]], ratio) == 4, 'coincidence')
    need(agree(['ab+', 'ab*'], [[3, 1], [2, 1]], ratio) is None, 'separation')
    return dict(probe=probe, total=log, exhaustive=exhaustive)


def replay(path, weights=None, parent=None):
    """Replay both HIA programs. Optional child and initial weights are physical readbacks."""
    prior = verify(path, TRIAL, weights=weights, parent=parent)
    raw = Path(path).read_bytes()
    need(sha256(raw).hexdigest() == TRIAL, 'changed proposal')
    t = json.loads(raw)
    base = payload('init') if parent is None else parent
    forms = _load('gsm_weights.json', SPEC)['forms']
    ratio, log = compile_arithmetic()
    counts = {}
    for lang in ('en', 'zh'):
        tested = valid = branches = 0
        for item in t[lang]:
            x, out = item['obs'], item['out']
            if x is None:
                need(out == [None] * 6, 'missing')
                continue
            r, s = x['row'], x['col']
            values = []
            for f in forms[r-4]:
                value = _execute(f, x['ops'], ratio, False)
                need(value == _eval(f, x['ops']), 'rational replay')
                values.append(value)
                tested += 1
                valid += int(value is not None)
            order = [x['k'], base[r][s], *range(16)]
            j = next((k for k in order if values[k] is not None), -1)
            need(j == x['j'] and (None if j < 0 else values[j]) == out[4], 'result')
            branches += 1
        counts[lang] = dict(tested=tested, valid=valid, branches=branches)
    expected = _load('gsm_exec_shadow.json', 'c870afacd902df41125e7d59ef6a804cb5cfa35b557dccb118ce42111bfae269')
    need(counts == expected['byLanguage'], 'coverage')
    need(all(log[k] == expected['panel'][k] for k in ('calls', 'returned', 'denied')), 'call counts')
    SOURCE.check()
    return dict(controller=prior, arithmetic=log, by_language=counts)


if __name__ == '__main__':
    arg = sys.argv[1:]
    out = check(bool(arg)) if not arg or arg == ['--exhaustive'] else replay(arg[0])
    print(json.dumps(out, sort_keys=True, separators=(',', ':')))
