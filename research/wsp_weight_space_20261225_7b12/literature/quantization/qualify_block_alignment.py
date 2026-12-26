"""Pinned author permutation and upstream GGUF quantizers on synthetic tensors.

This tests the mechanism, not published LLM accuracy or a Hepta checkpoint.
"""
import argparse
import ast
import hashlib
import importlib
import json
import math
from pathlib import Path
import platform
import sys
import time
import types
import numpy as np
from scipy.special import erf

AUTHOR_COMMIT = '92bf7bf72f24d52fa289c685f18faeb37917eea5'
GGUF_COMMIT = '5090ef2882aa8c665218b633b840ef48afd186c0'
SOURCE_BLOBS = {
    'author/src/wsp/gguf_patch.py': 'f75a9a7a471ff8fcb88d4290a3f094708597b9e4',
    'gguf/gguf-py/gguf/quants.py': '4d0159af46d68f2f9e083156b51e4c1f9a42a1ba',
    'gguf/gguf-py/gguf/constants.py': '4b9c42bd410dfa4c0cb9c195bc78ed53cfc1c3aa',
    'gguf/gguf-py/gguf/lazy.py': '3aa10ec5e3d58a0576e6732e821bd1b2dd438e7e',
}


def identity(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
            'git_blob': hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()}


def load_sources(author_root, gguf_root):
    pins = {}
    for name, expected in SOURCE_BLOBS.items():
        prefix, relative = name.split('/', 1)
        path = (author_root if prefix == 'author' else gguf_root) / relative
        pins[name] = identity(path.read_bytes())
        if pins[name]['git_blob'] != expected:
            raise ValueError('SOURCE_IDENTITY_MISMATCH:' + name)
    path = author_root / 'src/wsp/gguf_patch.py'
    source = path.read_text()
    node = next(n for n in ast.parse(source).body
                if isinstance(n, ast.FunctionDef) and n.name == 'build_block_aligned_permutation')
    fragment = ast.get_source_segment(source, node)
    scope = {'np': np}
    exec(compile(fragment, str(path) + '#build_block_aligned_permutation', 'exec'), scope)
    pins['executed_author_fragment'] = identity(fragment.encode())
    # Use full, unmodified upstream modules, with an isolated namespace package.
    package = types.ModuleType('wsp25_gguf_quantization')
    package.__path__ = [str(gguf_root / 'gguf-py/gguf')]
    sys.modules[package.__name__] = package
    quants = importlib.import_module(package.__name__ + '.quants')
    constants = importlib.import_module(package.__name__ + '.constants')
    return scope['build_block_aligned_permutation'], quants, constants, pins


def metrics(base, edited, qbase, qedit):
    delta = edited.astype(np.float64) - base.astype(np.float64)
    quant_delta = qedit.astype(np.float64) - qbase.astype(np.float64)
    mask = delta != 0
    norm = np.linalg.norm(delta)
    qnorm = np.linalg.norm(quant_delta)
    inner = np.vdot(delta, quant_delta).real
    return {'edit_frobenius': float(norm),
            'quantized_edit_frobenius': float(qnorm),
            'cosine': float(inner / (norm * qnorm)),
            'projection_retention': float(inner / (norm * norm)),
            'collateral_to_signal': float(np.linalg.norm(quant_delta[~mask]) / norm),
            'unedited_entries_changed': int(np.count_nonzero(quant_delta[~mask])),
            'unedited_entries': int(np.count_nonzero(~mask))}


def swiglu(gate, up, down, x):
    a = x @ gate.T
    hidden = (a / (1 + np.exp(-a))) * (x @ up.T)
    return hidden @ down.T


def arithmetic_scope(perm_fn):
    rng = np.random.default_rng(1225001)
    gate = rng.normal(scale=.25, size=(256, 16))
    up = rng.normal(scale=.25, size=(256, 16))
    down = rng.normal(scale=.25, size=(8, 256))
    x = rng.normal(size=(32, 16))
    selected = list(range(0, 256, 8))
    perm = perm_fn(256, selected, block_size=32)
    equivalence = []
    for dtype in (np.float64, np.float32):
        g, u, d, inp = [v.astype(dtype) for v in (gate, up, down, x)]
        base = swiglu(g, u, d, inp)
        changed = swiglu(g[perm], u[perm], d[:, perm], inp)
        eta = dtype(3.25)
        scaled = swiglu(g, eta * u, d / eta, inp)
        equivalence.append({'dtype': str(np.dtype(dtype)),
                            'permutation_max_absolute_difference': float(np.max(np.abs(base - changed))),
                            'permutation_bitwise_identical': bool(base.tobytes() == changed.tobytes()),
                            'up_down_gauge_max_absolute_difference': float(np.max(np.abs(base - scaled))),
                            'up_down_gauge_bitwise_identical': bool(base.tobytes() == scaled.tobytes())})
    # A fixed IEEE-754 counterexample to a universal bitwise-permutation claim.
    a = np.float32(2**24)
    b = np.float32(1)
    c = np.float32(-2**24)
    left = np.float32(np.float32(a + b) + c)
    reordered = np.float32(np.float32(a + c) + b)
    if left != 0 or reordered != 1:
        raise AssertionError('EXPECTED_F32_REDUCTION_WITNESS')
    grid = np.array([-2., -1., -.5, .5, 1., 2.])
    gelu = lambda z: .5 * z * (1 + erf(z / math.sqrt(2)))
    factor = 2.
    return {'swiglu_synthetic_forward': equivalence,
            'explicit_F32_reduction': {'original': float(left), 'permuted': float(reordered),
                                      'inputs': [2**24, 1, -(2**24)],
                                      'scope': 'sequential rounded reduction, not a claim about every BLAS kernel'},
            'nonhomogeneous_activation_counterexamples': {
                'scale': factor, 'input_grid': grid.tolist(),
                'GELU_max_abs_gelu_scaled_over_scale_minus_gelu': float(np.max(np.abs(gelu(factor * grid) / factor - gelu(grid)))),
                'tanh_max_abs_tanh_scaled_over_scale_minus_tanh': float(np.max(np.abs(np.tanh(factor * grid) / factor - np.tanh(grid))))},
            'transfer_rule': 'SwiGLU up/down gauge leaves the nonlinear gate unchanged; it does not authorize scaling the argument of GELU or tanh.'}


def run(author_root, gguf_root):
    start, cpu = time.perf_counter(), time.process_time()
    perm_fn, quant, constants, sources = load_sources(author_root, gguf_root)
    rng = np.random.default_rng(20261225)
    rows = []
    for width in (256, 1024):
        indices = np.linspace(0, width - 1, 32, dtype=int).tolist()
        base = rng.normal(scale=.02, size=(16, width)).astype(np.float32)
        base[:, indices] = 0.0
        edited = base.copy()
        edited[:, indices] = np.linspace(.375, 1.25, 16, dtype=np.float32)[:, None]
        perm = perm_fn(width, indices, block_size=32)
        if set(perm[:32]) != set(indices) or sorted(perm.tolist()) != list(range(width)):
            raise AssertionError('AUTHOR_PERMUTATION_INVARIANT')
        hidden = rng.normal(size=(32, width)).astype(np.float32)
        for qname in ('Q4_0', 'Q4_1', 'Q8_0'):
            qtype = getattr(constants.GGMLQuantizationType, qname)
            record = {'width': width, 'rows': 16, 'edited_neurons': 32, 'quantizer': qname,
                      'quantizer_backend': 'pinned upstream gguf-py, no llama-quantize subprocess'}
            raw_base = quant.quantize(base, qtype)
            qbase = quant.dequantize(raw_base, qtype)
            for label, order in (('scattered', np.arange(width)), ('aligned', perm)):
                b = np.ascontiguousarray(base[:, order])
                e = np.ascontiguousarray(edited[:, order])
                qb_raw = quant.quantize(b, qtype)
                qe_raw = quant.quantize(e, qtype)
                qb = quant.dequantize(qb_raw, qtype)
                qe = quant.dequantize(qe_raw, qtype)
                result = metrics(b, e, qb, qe)
                touched = np.any((b != e).reshape(16, width // 32, 32), axis=2)
                bytes_per_block = constants.GGML_QUANT_SIZES[qtype][1]
                byte_changed = np.any((qb_raw != qe_raw).reshape(16, width // 32, bytes_per_block), axis=2)
                result['untouched_blocks_byte_changed'] = int(np.count_nonzero(byte_changed & ~touched))
                result['mixed_blocks'] = int(np.count_nonzero(touched & ~np.all((b != e).reshape(16, width // 32, 32), axis=2)))
                result['matched_noop_comparison'] = 'quantize(base[:,permutation]) before edit; no use of permuted previously quantized weights'
                result['permutation_noop_forward_max_abs_vs_original_quantized'] = float(np.max(np.abs(hidden[:, order] @ qb.T - hidden @ qbase.T)))
                record[label] = result
            if record['aligned']['unedited_entries_changed'] != 0:
                raise AssertionError('ALIGNED_SINGLE_LEVEL_COLLATERAL')
            if record['aligned']['untouched_blocks_byte_changed'] != 0:
                raise AssertionError('UNTOUCHED_BLOCK_BYTES')
            rows.append(record)
    scope = arithmetic_scope(perm_fn)
    return {'schema': 'wsp.block-alignment-mechanism-replay.v1', 'completed': True,
            'author_commit': AUTHOR_COMMIT, 'gguf_commit': GGUF_COMMIT,
            'sources': sources, 'script': identity(Path(__file__).read_bytes()),
            'python': platform.python_version(), 'numpy': np.__version__,
            'seed': 20261225, 'results': rows, 'arithmetic_scope': scope,
            'actual_checkpoint_weights_used': False, 'fresh_LLM_responses': 0,
            'production_mutations': 0, 'neural_optimizer_steps': 0,
            'model_quality_improvement_claimed': False,
            'uncovered': ['GGUF K-quant superblocks', 'BitsAndBytes double quantization',
                          'actual large-model quality', 'Pocket4 or Hepta quantized checkpoint deployment'],
            'wall_seconds': time.perf_counter() - start, 'cpu_seconds': time.process_time() - cpu}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--author-root', type=Path, required=True)
    p.add_argument('--gguf-root', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    if args.output.exists():
        raise ValueError('REFUSE_RESULT_OVERWRITE')
    result = run(args.author_root, args.gguf_root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x') as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write('\n')
    print(json.dumps({'completed': result['completed'], 'cases': len(result['results']),
                      'wall_seconds': result['wall_seconds'], 'cpu_seconds': result['cpu_seconds']}))
