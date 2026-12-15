"""Compile the pinned HIA v8 producer and a bounded array transport loop."""

import ctypes
import hashlib
import json
import platform
import subprocess
import sys
import zipfile
from pathlib import Path

from kernels import ADMITTED_UPDATE, KERNELS, PACK_BASE, Q, SHIFT_UPDATE, W

HERE = Path(__file__).resolve().parent

TRANSPORT = r'''
#include <stdint.h>
#include <stddef.h>
extern int64_t update_pair(int64_t, int64_t, int64_t, int64_t, int64_t, int64_t);
int update_array(int64_t *w, int64_t *e, const int64_t *phi,
                 int dim, int actions, int selected, int64_t decay, int64_t step) {
    const int64_t q = 1048576, bound = 1048576000, base = 1048577;
    if (!w || !e || !phi || dim < 1 || dim > 577 || actions < 1 || actions > 3 ||
        selected < 0 || selected >= actions || decay < 0 || decay > q ||
        step < -5*q || step > 5*q) return -1;
    const int n = dim * actions;
    for (int i = 0; i < dim; ++i) if (phi[i] < 0 || phi[i] > q) return -1;
    for (int i = 0; i < n; ++i)
        if (w[i] < -bound || w[i] > bound || e[i] < 0 || e[i] > q) return -1;
    int64_t next_w[1731], next_e[1731];
    for (int i = 0; i < n; ++i) {
        int64_t packed = update_pair(w[i], e[i], phi[i % dim],
                                     i / dim == selected, decay, step);
        if (packed < 0) return -1;
        next_w[i] = packed / base - bound;
        next_e[i] = packed % base;
    }
    // No caller state is changed until the complete bounded vector is accepted.
    for (int i = 0; i < n; ++i) { w[i] = next_w[i]; e[i] = next_e[i]; }
    return 0;
}
'''


def sha(data):
    return hashlib.sha256(data).hexdigest()


def extract_producer(directory):
    provenance = json.loads((HERE / 'input/provenance.json').read_text())
    for name in ('hia_sources.zip', 'upstream.json'):
        assert sha((HERE / 'input' / name).read_bytes()) == provenance[name]
    upstream = json.loads((HERE / 'input/upstream.json').read_text())
    with zipfile.ZipFile(HERE / 'input/hia_sources.zip') as archive:
        assert set(archive.namelist()) == set(upstream)
        for name, expected in upstream.items():
            raw = archive.read(name)
            assert hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == expected
            target = directory / name
            assert target.resolve().is_relative_to(directory.resolve())
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
    return provenance


def build(output, admitted=False, shifts=False):
    if platform.system() != 'Linux' or platform.machine() not in ('x86_64', 'AMD64'):
        raise RuntimeError('This pinned HIA native producer requires Linux x86_64')
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    producer = output / 'producer'
    producer.mkdir(exist_ok=True)
    provenance = extract_producer(producer)
    sys.path.insert(0, str(producer))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import build_program_machine
    if shifts and not admitted:
        raise ValueError('shift variant requires the checked array transport')
    meta = {'producer': provenance, 'kernels': {},
            'transport_mode': ('array-admitted-shifts' if shifts else 'array-admitted') if admitted else 'guarded-scalar'}
    emitted = dict(KERNELS)
    if admitted:
        emitted['update_pair_shift' if shifts else 'update_pair_admitted'] = SHIFT_UPDATE if shifts else ADMITTED_UPDATE
    for name, (assembly, source, _) in emitted.items():
        artifact = output / (name + '.so')
        (output / (name + '.hepta')).write_bytes(source)
        result = build_program_machine(assemble_program(source), artifact, linker='ld')
        assert result['exports'] == [name]
        assert result['claims']['direct_machine_code']
        assert not result['claims']['fallback_used']
        assert sha(artifact.read_bytes()) == result['artifact_sha256']
        meta['kernels'][name] = {'source_sha256': sha(source),
                                  'native_sha256': sha(artifact.read_bytes()),
                                  'bounds': assembly.bounds}
    kernel_name = ('update_pair_shift' if shifts else 'update_pair_admitted') if admitted else 'update_pair'
    transport_source = TRANSPORT.replace('update_pair', kernel_name)
    (output / 'transport.c').write_text(transport_source)
    command = ['cc', '-std=c11', '-O2', '-fPIC', '-shared', '-Wall', '-Wextra', '-Werror',
               str(output / 'transport.c'), str(output / (kernel_name + '.so')),
               '-Wl,-rpath,$ORIGIN', '-o', str(output / 'transport.so')]
    subprocess.run(command, check=True, capture_output=True)
    meta['transport_source_sha256'] = sha(transport_source.encode())
    (output / 'native.json').write_text(json.dumps(meta, indent=2, sort_keys=True) + '\n')
    return Native(output), meta


class Native:
    def __init__(self, output):
        self.libraries = []
        self.functions = {}
        for name, (assembly, _, _) in KERNELS.items():
            library = ctypes.CDLL(str(output / (name + '.so')))
            self.libraries.append(library)
            fun = getattr(library, name)
            fun.argtypes = [ctypes.c_int64] * len(assembly.bounds)
            fun.restype = ctypes.c_int64
            self.functions[name] = fun
        transport = ctypes.CDLL(str(output / 'transport.so'))
        self.libraries.append(transport)
        self.transport = transport.update_array
        pointer = ctypes.POINTER(ctypes.c_int64)
        self.transport.argtypes = [pointer, pointer, pointer, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int64, ctypes.c_int64]
        self.transport.restype = ctypes.c_int

    def update(self, w, e, phi, action, decay, step):
        """Mutate contiguous int64 state only after complete validation."""
        import numpy as np
        if (w.dtype != np.int64 or e.dtype != np.int64 or phi.dtype != np.int64
                or not all(v.flags.c_contiguous for v in (w, e, phi))
                or not w.flags.writeable or not e.flags.writeable
                or np.shares_memory(w, e) or np.shares_memory(w, phi) or np.shares_memory(e, phi)
                or w.ndim != 2 or e.shape != w.shape or phi.shape != (w.shape[1],)
                or not 1 <= w.shape[0] <= 3 or not 1 <= w.shape[1] <= 577
                or not 0 <= action < w.shape[0]
                or not 0 <= decay <= Q or not -5 * Q <= step <= 5 * Q):
            raise ValueError('bounded contiguous Q20 arrays required')
        pointer = ctypes.POINTER(ctypes.c_int64)
        result = self.transport(w.ctypes.data_as(pointer), e.ctypes.data_as(pointer),
                                phi.ctypes.data_as(pointer), w.shape[1], w.shape[0],
                                action, decay, step)
        if result:
            raise ValueError('Q20 update refused without mutation')

    def td(self, current, expected, reward, gamma, terminal):
        result = self.scalar('td_error', current, expected, reward, gamma, terminal)
        return result - 5 * Q

    def step(self, alpha, error, norm):
        result = self.scalar('step_delta', alpha, error, norm)
        return result - 5 * Q

    def scalar(self, name, *values):
        import operator
        bounds = KERNELS[name][0].bounds.values()
        try:
            values = tuple(map(operator.index, values))
        except TypeError as exc:
            raise ValueError('integer Q20 inputs required') from exc
        if len(values) != len(KERNELS[name][0].bounds) or any(
                not lo <= v <= hi for v, (lo, hi) in zip(values, bounds)):
            raise ValueError('Q20 inputs outside admitted bounds')
        result = self.functions[name](*values)
        if result < 0:
            raise ValueError('native Q20 input refused')
        return result
