"""Independent Fraction solution of the already-published 16-row fixture."""
from fractions import Fraction as F
import json
from pathlib import Path


def solve(a, b):
    matrix = [list(row) + [target] for row, target in zip(a, b)]
    n = len(a)
    for j in range(n):
        pivot = next(i for i in range(j, n) if matrix[i][j])
        matrix[j], matrix[pivot] = matrix[pivot], matrix[j]
        scale = matrix[j][j]
        matrix[j] = [value / scale for value in matrix[j]]
        for i in range(n):
            if i == j:
                continue
            factor = matrix[i][j]
            matrix[i] = [x - factor * y for x, y in zip(matrix[i], matrix[j])]
    return [row[-1] for row in matrix]


def main():
    gram = [[F(i == j, 8) for j in range(4)] for i in range(4)]
    rhs = [[F(0) for _ in range(4)] for _ in range(2)]
    rhs[0][-1] = rhs[1][-1] = F(1, 16)
    for i in range(16):
        x = [F(i % 5 - 2, 4), F(3 * i % 7 - 3, 4), F(i * i % 11 - 5, 8), F(1)]
        first = int((5 * i + 1) % 7 < 3)
        for j in range(4):
            for k in range(4):
                gram[j][k] += x[j] * x[k]
            for a, target in enumerate([first, 1 - first]):
                rhs[a][j] += target * x[j]
    expected = [value for target in rhs for value in solve(gram, target)]
    records = [json.loads(line) for line in Path('run.stdout.jsonl').read_text().splitlines()]
    actual = next(row['action_major'] for row in records if row['kind'] == 'exact-fixture-weights')
    errors = [abs(F.from_float(a) - b) for a, b in zip(actual, expected)]
    maximum = max(errors)
    result = {'schema': 'hepta.incremental-ridge.exact-reference.v1',
              'expected_fractions': [str(v) for v in expected],
              'absolute_errors_exact': [str(v) for v in errors],
              'maximum_absolute_error': float(maximum),
              'pass': maximum <= F(1, 10**10),
              'independent_task_quality_tested': False}
    Path('EXACT_REFERENCE.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))
    assert result['pass']


if __name__ == '__main__':
    main()
