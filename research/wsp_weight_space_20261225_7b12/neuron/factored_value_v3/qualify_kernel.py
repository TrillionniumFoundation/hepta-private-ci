"""Fixed, data-free exact qualification of shared-denominator linear kernels."""
from collections import defaultdict
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import time
from rational_kernel import Kernel

HERE = Path(__file__).resolve().parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    protocol = json.loads((HERE/'SYNTHETIC_PROTOCOL.json').read_text())
    assert protocol['kernel_sha256'] == sha((HERE/'rational_kernel.py').read_bytes())
    assert protocol['qualification_source_sha256'] == sha(Path(__file__).read_bytes())
    counts = defaultdict(int)
    kernel = Kernel(counts)
    started = time.process_time()
    cases = []
    checks = 0
    for n in protocol['dimensions']:
        for mode in protocol['modes']:
            denominator = (1 << 1024) + 159 if mode == 5 else 31 + 2*mode
            matrix = []
            for i in range(n):
                entries = [(i+1)*(j+1)+1 for j in range(n)]
                if mode == 5:
                    entries[-1] += denominator-sum(entries)
                total = sum(entries)
                matrix.append(tuple(F(x,total) for x in entries))
            if mode == 0:
                q = (F(0),)*n
            elif mode == 1:
                q = tuple(F(i == n-1) for i in range(n))
            elif mode == 2:
                q = (F(1,3*n),)*n
            elif mode == 5:
                entries = list(range(1,n+1))
                entries[-1] += denominator-sum(entries)
                q = tuple(F(x,denominator) for x in entries)
            else:
                q = tuple(F(i+1,n*(n+1)) for i in range(n))
            vector = tuple(F((-1)**i * (i+2), denominator+(i % 3)) for i in range(n))
            packed_matrix = kernel.matrix(matrix)
            reference = tuple(sum((q[i]*matrix[i][j] for i in range(n)),F(0)) for j in range(n))
            actual = kernel.advance(q,packed_matrix)
            assert actual == reference
            assert sum(actual,F(0)) == sum(q,F(0))
            reference_dot = sum((a*b for a,b in zip(q,vector)),F(0))
            actual_dot = kernel.dot(q,vector)
            assert actual_dot == reference_dot
            assert kernel.dot(vector,q) == reference_dot
            assert kernel.advance(tuple(x/7 for x in q),packed_matrix) == tuple(x/7 for x in actual)
            numerators,denominator_used = kernel.pack(q)
            assert tuple(F(x,denominator_used) for x in numerators) == q
            checks += 3*n+3
            cases.append(dict(dimension=n,mode=mode,scalar_equalities=3*n+3))
    assert len(cases) == 24
    # Both fail-closed guards reject before a scientific output can be returned.
    rejected = 0
    for values in ((F(1,(1<<65536)+1),),(0,)):
        try:
            kernel.pack(values)
        except AssertionError:
            rejected += 1
        else:
            raise AssertionError('malformed or over-budget vector was accepted')
    assert rejected == 2
    result = dict(schema='hepta-shared-denominator-kernel-qualification-v1',completed=True,
        cases=cases,scalar_equalities=checks,rejected_vectors=rejected,
        counts=dict(counts),statistics=kernel.statistics(),CPU_seconds=time.process_time()-started,
        exact_reference='independent scalar Python Fraction sums and products',
        real_models=0,real_worlds=0,real_value_DPs=0,model_gradients=0,
        protocol_sha256=sha((HERE/'SYNTHETIC_PROTOCOL.json').read_bytes()))
    raw=(json.dumps(result,sort_keys=True,indent=2)+'\n').encode()
    with (HERE/'SYNTHETIC_QUALIFICATION.json').open('xb') as stream:
        stream.write(raw)
    print(json.dumps(dict(completed=True,cases=len(cases),equalities=checks,
        CPU_seconds=result['CPU_seconds'],sha256=sha(raw))))


if __name__=='__main__':
    main()
