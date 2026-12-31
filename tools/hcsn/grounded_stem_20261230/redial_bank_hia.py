"""HIA v9 arithmetic for one address of the ReDial closed-dialogue count bank."""
from hashlib import sha256
from pathlib import Path
import json
import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from meta_physical import SOURCE, VM

PIN = '83d4c1968f0fa6e7186a92d92d490033ab19d937b1d7deaa8f7330a3454d509b'
CONTROL = '787af5143e5bbd71f5509157f1e521c1131ed00870d6c1c09fd801fa5cc110d9'
Q = 1 << 32
K = 65535


def _check(ok, message):
    if not ok:
        raise RuntimeError(message)


def _array(v, length):
    return (type(v) in (tuple, list) and len(v)==length and
            all(type(i) is int and -(1<<63)<=i<(1<<63) for i in v))


def compile_bank():
    """Return step(digits, delta), propose(digits, pair), and live aggregate counters."""
    raw = (HERE/'redial_bank_hia.json').read_bytes()
    _check(sha256(raw).hexdigest()==PIN, 'count graph digest')
    program = VM.verify_program(raw)
    _check(program.canonical_bytes==raw, 'count graph canonical form')
    SOURCE.check()
    log = dict(program=program.sha256, source=PIN, bytes=len(raw), good=0, updates=0, proposals=0,
               denied=0, bounds=0, invalid_type=0, steps=0, peak_steps=0)

    def run(name, digits, data, width, size):
        if not _array(digits, 12) or not _array(data, width):
            log['invalid_type'] += 1
            log['denied'] += 1
            raise ValueError('bank expects i64 vectors')
        try:
            r = VM.execute_program(program, name, list(digits)+list(data), max_steps=512)
        except Exception as e:
            if getattr(e, 'code', None)!='bounds':
                raise
            log['denied'] += 1
            log['bounds'] += 1
            raise ValueError('bank bounds') from e
        _check(r['status']=='returned' and r['word_bits']==64 and
               r['program_sha256']==program.sha256 and _array(r['values'], size), 'bank HIA receipt')
        log['good'] += 1
        log['updates' if name=='step' else 'proposals'] += 1
        log['steps'] += r['steps']
        log['peak_steps'] = max(log['peak_steps'], r['steps'])
        return list(r['values'])

    def step(digits, delta):
        return run('step', digits, delta, 3, 12)

    def propose(digits, pair):
        return run('propose', digits, pair, 2, 2)

    return step, propose, log


def _digits(row):
    return [(x>>(4*i))&15 for x in row for i in range(4)]


def _vectors():
    rows = [[0,0,0],[1,1,1],[15,9,2],[255,255,0],[4095,256,1],
            [K-1,K-1,K-1],[K,K,K],[K,1,0],[K,0,0]]
    for row in rows:
        old = _digits(row)
        for inc in [[0,0,0],[1,0,0],[1,1,0],[1,1,1],[K,0,0],[K,K,K]]:
            yield 0,old,inc
        for pair in [[1,1],[7,1],[8,8],[15,9],[Q-1,1],[Q-1,Q-1],[Q-8,Q-9],
                     [Q//2,Q//2],[Q//2+1,Q//2-1],[0xFEDCBA98,0x76543210]]:
            yield 1,old,pair
    d = _digits([5,3,1])
    for j in range(12):
        for z in (-1,16):
            bad = d.copy()
            bad[j] = z
            yield 0,bad,[1,1,1]
            yield 1,bad,[100,98]
    for row in [[1,2,0],[2,0,1]]:
        yield 0,_digits(row),[4,2,0]
        yield 1,_digits(row),[100,98]
    for v in [[0,1,0],[2,1,2],[K+1,0,0],[-1,0,0],[0,-1,0],[0,0,-1],[K,K+1,0],[K,K,K+1]]:
        yield 0,d,v
    for pair in [[0,0],[1,0],[Q,1],[1,2],[Q-1,Q],[0,-1]]:
        yield 1,d,pair


def _expected(entry, digits, aux):
    if any(d<0 or d>15 for d in digits):
        return None
    n,x,y = (sum(digits[i+j]<<(4*j) for j in range(4)) for i in (0,4,8))
    if not 0<=y<=x<=n<=K:
        return None
    if not entry:
        m,u,v = aux
        if not 0<=v<=u<=m<=K-n:
            return None
        return _digits((n+m,x+u,y+v))
    if not 1<=aux[1]<=aux[0]<Q:
        return None
    answer = []
    for p,s in zip(aux,(x,y),strict=True):
        bound = min(p,Q-p)//8
        # Floor of a signed residual, independent of the graph's positive division.
        move = (Q*s-n*p)//(16+n)
        answer.append(p+max(-bound,min(bound,move)))
    return answer


def selftest():
    step,propose,log = compile_bank()
    answers = []
    for i,old,aux in _vectors():
        expected = _expected(i,old,aux)
        try:
            got = (step,propose)[i](old,aux)
        except ValueError as e:
            _check(str(e)=='bank bounds','denial path')
            got = None
        _check(got==expected,'count bank mismatch')
        answers.append(got)
    stamp = sha256(json.dumps(answers,separators=(',',':')).encode('ascii')).hexdigest()
    _check(len(answers)==210 and stamp==CONTROL and
           (log['updates'],log['proposals'],log['bounds'])==(29,90,91), 'control parity')
    for entry,aux in enumerate(([1,1,0],[Q-1,1])):
        for v in [-(1<<63),(1<<63)-1]:
            for j in range(12+len(aux)):
                fields = [0]*12+aux
                fields[j] = v
                try:
                    (step,propose)[entry](fields[:12],fields[12:])
                except ValueError as e:
                    _check(str(e)=='bank bounds','expected HIA bounds')
                    continue
                raise RuntimeError('accepted extreme i64')
    for d,inc in [([0]*11,[0,0,0]),([0]*13,[0,0,0]),([True]+[0]*11,[1,1,0]),
                  ([0]*12,[1.,0,0]),([0]*12,[1<<63,0,0]),([0]*12,['1',0,0])]:
        try:
            step(d,inc)
        except ValueError as e:
            _check(str(e)=='bank expects i64 vectors','host type')
            continue
        raise RuntimeError('accepted host type')
    _check((log['bounds'],log['invalid_type'])==(149,6),'denial counters')
    SOURCE.check()
    return dict(control=stamp, shared=len(answers), extreme=58, host=6, log=log)


if __name__=='__main__':
    print(json.dumps(selftest(),sort_keys=True,separators=(',',':')))
