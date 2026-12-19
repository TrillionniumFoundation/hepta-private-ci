"""Explicit eager F32 operations; no dot, BLAS, Torch, or implicit reduction.

The math.erf primitive is operationally bound to the Python build. Its global
correct-rounding/error contract is not asserted. Actual z/h words admit a
separate pointwise GELU enclosure check in the diagnostic driver.
"""
import ctypes
import math
from pathlib import Path
import struct
import sys

from format_words import pin, require


def array_bytes(np, value):
    require(isinstance(value, np.ndarray) and value.dtype == np.dtype('<f4'), 'stored F32 array')
    require(bool(np.isfinite(value).all()), 'all stored F32 words finite')
    return value.tobytes(order='C')


def inspect_backend(np, profile):
    require(sys.flags.optimize == 0 and sys.byteorder == profile['byteorder'] == 'little', 'ordinary little-endian interpreter')
    require(sys.version == profile['python'] and str(np.__version__) == profile['numpy_version'] == '2.3.5', 'new independent Python/NumPy profile')
    expected = profile['python_executable_identity']
    require(pin(Path(sys.executable)) == {key: expected[key] for key in ('bytes', 'sha256')}, 'interpreter bytes')
    require(math.__spec__.origin == profile['math_spec_origin'] == 'built-in'
            and math.erf.__module__ == profile['math_erf_module'] == 'math', 'pinned built-in math.erf role')
    root = Path(np.__file__).parent
    observed = []
    for entry in profile['files']:
        relative = Path(entry['path']).relative_to(profile['numpy_root'])
        path = root / relative
        require(pin(path) == {key: entry[key] for key in ('bytes', 'sha256')}, 'named NumPy backend file')
        observed.append({'relative_path': relative.as_posix(), **pin(path)})
    libc = ctypes.CDLL(None)
    require(libc.fegetround() == 0, 'FE_TONEAREST observed before arithmetic')
    np.seterr(over='raise', invalid='raise', divide='raise', under='ignore')
    # These are fixed data-independent operational probes, not a formal global
    # proof that every implementation instruction obeys the abstract profile.
    one = np.array([1.0], dtype=np.float32)
    minimum = np.frombuffer(bytes.fromhex('01000000'), dtype='<f4').copy()
    probes = [np.multiply(minimum, np.float32(1), dtype=np.float32),
              np.multiply(minimum, np.float32(0.5), dtype=np.float32),
              np.add(one, np.float32(2.0 ** -24), dtype=np.float32),
              np.add(one, np.float32(3.0 * 2.0 ** -24), dtype=np.float32)]
    words = [array_bytes(np, value).hex() for value in probes]
    require(words == ['01000000', '00000000', '0000803f', '0200803f'], 'fixed gradual-underflow/tie-even probes')
    return {'python': sys.version, 'python_executable': sys.executable,
        'numpy_version': str(np.__version__), 'named_files': observed,
        'interpreter_identity': expected, 'math_erf_origin': math.__spec__.origin,
        'fegetround_before': 0, 'scalar_probe_words': words,
        'scalar_probe_operations': 4, 'Torch_imported': 'torch' in sys.modules,
        'operator_profile': 'hepta.act.explicit-eager-f32-pair-tree-erf64-cast.v1',
        'named_files_are_complete_dynamic_dependency_closure': False,
        'formal_IEEE_or_libm_conformance_proved': False,
        'original_Torch_profile_inherited': False}


class Head:
    def __init__(self, np, arrays, counts):
        self.np, self.arrays, self.counts = np, arrays, counts
        for name, shape in [('W1', (256, 772)), ('b1', (256,)), ('W2', (2, 256)),
                            ('b2', (2,)), ('A', (1, 64)), ('B', (2, 1))]:
            require(arrays[name].shape == shape, 'fixed head dimensions')
            array_bytes(np, arrays[name])
        self.half = np.float32(0.5)
        self.one = np.float32(1)
        self.sqrt_half = np.frombuffer(struct.pack('<I', 0x3f3504f3), dtype='<f4')[0]

    def finite(self, value):
        self.counts['finite_intermediate_array_checks'] += 1
        require(value.dtype == self.np.float32 and bool(self.np.isfinite(value).all()), 'finite materialized F32 intermediate')
        return value

    def mul(self, left, right, elements):
        self.counts['F32_multiply_elements_attempted'] += elements
        self.counts['F32_multiply_array_calls'] += 1
        value = self.np.multiply(left, right, dtype=self.np.float32)
        require(value.size == elements, 'multiply dimensions')
        return self.finite(value)

    def add(self, left, right, elements):
        self.counts['F32_add_elements_attempted'] += elements
        self.counts['F32_add_array_calls'] += 1
        value = self.np.add(left, right, dtype=self.np.float32)
        require(value.size == elements, 'add dimensions')
        return self.finite(value)

    def linear(self, x, weight, bias=None):
        require(x.ndim == 1 and weight.ndim == 2 and x.size == weight.shape[1], 'fixed linear shapes')
        rows, width = weight.shape
        products = self.mul(weight, x[None, :], rows * width)
        padded_width = 1 << (width - 1).bit_length()
        tree = self.np.zeros((rows, padded_width), dtype=self.np.float32)
        tree[:, :width] = products
        while padded_width > 1:
            tree = self.add(tree[:, 0:padded_width:2], tree[:, 1:padded_width:2], rows * (padded_width // 2))
            padded_width //= 2
            self.counts['balanced_reduction_levels'] += 1
        value = tree[:, 0].copy()
        if bias is not None:
            value = self.add(value, bias, rows)
        return value

    def gelu(self, z):
        # t=R32(z*k), e=R32(math.erf(float64(t))),
        # h=R32(R32(z*0.5)*R32(1+e)); k's F32 word is frozen above.
        t = self.mul(z, self.sqrt_half, z.size)
        erf_values = []
        for value in t:
            self.counts['GELU_erf64_calls_attempted'] += 1
            item = math.erf(float(value))
            require(math.isfinite(item), 'finite erf64 primitive result')
            erf_values.append(item)
        e = self.finite(self.np.array(erf_values, dtype=self.np.float32))
        p = self.add(e, self.one, z.size)
        half_z = self.mul(z, self.half, z.size)
        return self.mul(half_z, p, z.size)

    def forward(self, x):
        self.counts['ACT_rows_started'] += 1
        z = self.linear(x, self.arrays['W1'], self.arrays['b1'])
        self.counts['W1_linear_rows'] += 1
        h = self.gelu(z)
        self.counts['GELU_rows'] += 1
        base = self.linear(h, self.arrays['W2'], self.arrays['b2'])
        self.counts['base_W2_rows'] += 1
        inner = self.linear(h[:64], self.arrays['A'])
        self.counts['adapter_A_rows'] += 1
        outer = self.linear(inner, self.arrays['B'])
        self.counts['adapter_B_rows'] += 1
        current = self.add(base, outer, 2)
        self.counts['final_add_rows'] += 1
        return z, h, base, current, inner, outer
