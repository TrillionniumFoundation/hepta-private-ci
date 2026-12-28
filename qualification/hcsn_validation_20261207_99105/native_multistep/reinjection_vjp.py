"""Exact dual-number and adjoint checks for the independent pre-solve reset.

Forward derivatives propagate through Gaussian elimination over rational
dual numbers. Reverse derivatives use the proposed closed-form VJP. Neither
path imports a training implementation or the existing sealed VarPro kernel.
"""

from dataclasses import dataclass
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import platform
import time

from verify import inverse, number


@dataclass(frozen=True)
class Dual:
    value: F
    derivative: F = F(0)

    def __add__(self, other):
        other = other if isinstance(other, Dual) else Dual(F(other))
        return Dual(self.value + other.value, self.derivative + other.derivative)

    __radd__ = __add__

    def __neg__(self):
        return Dual(-self.value, -self.derivative)

    def __sub__(self, other):
        return self + (-other)

    def __rsub__(self, other):
        return other + (-self)

    def __mul__(self, other):
        other = other if isinstance(other, Dual) else Dual(F(other))
        return Dual(self.value * other.value,
                    self.derivative * other.value + self.value * other.derivative)

    __rmul__ = __mul__

    def __truediv__(self, other):
        other = other if isinstance(other, Dual) else Dual(F(other))
        return Dual(self.value / other.value,
                    (self.derivative * other.value - self.value * other.derivative)
                    / (other.value * other.value))


def dot(a, b):
    return sum((x * y for x, y in zip(a, b)), F(0))


def generator(up, down):
    n = len(down)
    q = [[F(0)] * n for _ in range(n)]
    for j in range(n):
        q[j][j] = -(up[j] + down[j])
        if j:
            q[j - 1][j] = down[j]
        if j < n - 1:
            q[j + 1][j] = up[j]
    return q


def forward_dual(parameters, direction, n, length, cotangent):
    z = [Dual(v, d) for v, d in zip(parameters, direction)]
    p, queue = z[:n], z[n:n + length]
    start = n + length
    up = z[start:start + n - 1] + [Dual(F(0))]
    start += n - 1
    down, reset = z[start:start + n], z[start + n:start + 2 * n]
    h = z[-1]
    q = generator(up, down)
    rhs = [p[i] + reset[i] * queue[0] for i in range(n)]
    system = [[Dual(F(i == j)) - h * q[i][j] for j in range(n)] + [rhs[i]]
              for i in range(n)]
    # Forward automatic differentiation of an independent elimination solve.
    for j in range(n):
        pivot = next(k for k in range(j, n) if system[k][j].value)
        system[j], system[pivot] = system[pivot], system[j]
        scale = system[j][j]
        system[j] = [v / scale for v in system[j]]
        for i in range(n):
            if i != j:
                factor = system[i][j]
                system[i] = [v - factor * w for v, w in zip(system[i], system[j])]
    active = [row[-1] for row in system]
    output = active + queue[1:] + [h * down[0] * active[0]]
    return dot(output, cotangent)


def adjoint(parameters, n, length, cotangent):
    p, queue = parameters[:n], parameters[n:n + length]
    start = n + length
    up = parameters[start:start + n - 1] + [F(0)]
    start += n - 1
    down, reset = parameters[start:start + n], parameters[start + n:start + 2 * n]
    h = parameters[-1]
    q = generator(up, down)
    resolvent = inverse([[F(i == j) - h * q[i][j] for j in range(n)] for i in range(n)])
    rhs = [p[i] + queue[0] * reset[i] for i in range(n)]
    active = [dot(row, rhs) for row in resolvent]
    output = active + queue[1:] + [h * down[0] * active[0]]
    active_cotangent = cotangent[:n]
    active_cotangent[0] += h * down[0] * cotangent[-1]
    lam = [dot(col, active_cotangent) for col in zip(*resolvent)]
    state_gradient = lam + [dot(reset, lam)] + cotangent[n:-1]
    up_gradient = [h * active[j] * (lam[j + 1] - lam[j]) for j in range(n - 1)]
    down_gradient = [h * active[0] * (cotangent[-1] - lam[0])]
    down_gradient += [h * active[j] * (lam[j - 1] - lam[j]) for j in range(1, n)]
    reset_gradient = [queue[0] * v for v in lam]
    step_gradient = dot(lam, [dot(row, active) for row in q])
    step_gradient += down[0] * active[0] * cotangent[-1]
    gradient = state_gradient + up_gradient + down_gradient + reset_gradient + [step_gradient]
    direct_down0_escape = h * active[0] * cotangent[-1]
    return dot(output, cotangent), gradient, direct_down0_escape


def case(n, length, all_coordinates):
    state = [F(i + 1, (n + length) * (n + length + 1) // 2)
             for i in range(n + length)]
    up = [F(4 + j % 3, 4) for j in range(n - 1)]
    down = [F(7 + j % 5, 4) for j in range(n)]
    reset = [F(i + 1, n * (n + 1) // 2) for i in range(n)]
    h = F(13421773, 2**29) if n == 26 else F(1, 10)
    parameters = state + up + down + reset + [h]
    cotangent = [F((-1)**i * (i + 1), n + length) for i in range(n + length)]
    value, gradient, direct_escape = adjoint(parameters, n, length, cotangent)
    directions = []
    if all_coordinates:
        for j in range(len(parameters)):
            directions.append((f'coordinate_{j}', [F(i == j) for i in range(len(parameters))]))
    else:
        # Critical direct and indirect paths at the native dimension.
        chosen = {'active_0': 0, 'queue_0': n, 'down_0': 2 * n + length - 1,
                  'up_middle': n + length + n // 2, 'step_size': len(parameters) - 1}
        for label, j in chosen.items():
            directions.append((label, [F(i == j) for i in range(len(parameters))]))
    directions.append(('dense_mixed', [F((-1)**i * (1 + i % 7), 13)
                                      for i in range(len(parameters))]))
    reset_start = 3 * n + length - 1
    tangent = [F(0)] * len(parameters)
    tangent[reset_start] = F(1)
    tangent[reset_start + n - 1] = F(-1)
    directions.append(('simplex_tangent_reset', tangent))
    output = []
    for label, direction in directions:
        dual = forward_dual(parameters, direction, n, length, cotangent)
        contracted = dot(gradient, direction)
        assert dual.value == value
        assert dual.derivative == contracted
        output.append({'direction': label, 'exact_match': True,
                       'derivative': number(contracted)})
    # This direction must see the escape's direct down[0] dependence.
    d0_index = 2 * n + length - 1
    assert direct_escape != 0 and gradient[d0_index] != 0
    return {'grid': n, 'queue_length': length, 'parameters': len(parameters),
            'directional_checks': output, 'loss': number(value),
            'omitting_direct_down0_term_changes_gradient_by': number(direct_escape)}


def main():
    started = time.perf_counter()
    cases = [case(3, 1, True), case(4, 2, True), case(26, 2, False)]
    root = Path(__file__).parent
    result = {'schema': 'hepta.hcsn.pre-solve-reset.exact-vjp.v1', 'passed': True,
              'arithmetic': 'exact Fraction dual numbers versus analytic adjoint',
              'python': platform.python_version(),
              'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'helper_sha256': hashlib.sha256((root / 'verify.py').read_bytes()).hexdigest(),
              'cases': cases, 'elapsed_seconds': time.perf_counter() - started,
              'tested_old_training_kernel': False, 'tested_floating_point': False,
              'tested_native_backward': False,
              'step_derivative_scope': 'Fixed queue length; physical delay changes with h.'}
    target = root / 'REINJECTION_VJP_RESULTS.json'
    with target.open('x') as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write('\n')
    print(json.dumps({'passed': True, 'cases': len(cases),
                      'directional_checks': sum(len(c['directional_checks']) for c in cases),
                      'elapsed_seconds': result['elapsed_seconds'], 'result': str(target)}))


if __name__ == '__main__':
    main()
