"""Fixed synthetic projection cases; no random generator or model data."""


def cases():
    out = [
        dict(name='empty', reference=[2, -1], matrix=[], bounds=[]),
        dict(name='duplicate', reference=[-1, 2], matrix=[[1, 0], [1, 0], [2, 0]], bounds=[0, -1, 0]),
        dict(name='zero_row', reference=[-1, 1], matrix=[[0, 0], [1, 0]], bounds=[0, 0]),
        dict(name='dependent_drop', reference=[-2, -2], matrix=[[1, 1], [1, 0], [0, 1]], bounds=[-1, 0, 0]),
        dict(name='two_sided_zero', reference=[1, 2], matrix=[[1, 0], [-1, 0]], bounds=[0, 0]),
        dict(name='nondyadic_optimum', reference=[-2, -2, -2], matrix=[[1, 1, 1]], bounds=[-1]),
        dict(name='below_tolerance_violation', reference=[-2, '-1/2199023255552'],
             matrix=[[1, 0], [1, '1/1099511627776']], bounds=[0, 0]),
        dict(name='oblique', reference=[-10, 7], matrix=[[3, 4], [-4, 3]], bounds=[-1, -1]),
    ]
    for n in range(1, 5):
        for variant in range(6):
            matrix, bounds = [], []
            for j in range(n):
                row = [0] * n
                row[j] = 1
                matrix.extend([row, [-v for v in row]])
                bounds.extend([f'-{1 + (variant+j)%3}/2', f'-{1 + (variant+2*j)%3}/2'])
            matrix.extend([[1]*n, [1 if j%2 == 0 else -1 for j in range(n)]])
            bounds.extend([f'-{variant%3}/2', f'-{(variant+1)%3}/2'])
            reference = [f'{((variant+2)*(j+3))%9-4}/2' for j in range(n)]
            out.append(dict(name=f'grid_n{n}_v{variant}', reference=reference,
                            matrix=matrix, bounds=bounds))
    if len(out) != 32 or len({x['name'] for x in out}) != 32:
        raise AssertionError('fixed synthetic axis')
    return out
