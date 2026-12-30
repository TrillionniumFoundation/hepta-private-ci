#!/usr/bin/env python3
"""Author, verify and directly emit the real HIA tensor boundary program.

The AArch64 producer is the exact upstream hosted reference backend. Its
declared target remains Linux AArch64 LP64; Android/Bionic linkage and device
qualification are explicit additional boundaries, never inherited claims.
"""
from pathlib import Path
import argparse, hashlib, json, os, sys

UPSTREAM = Path(os.environ['HEPTA_HIA_UPSTREAM']).resolve(strict=True)
sys.path.insert(0, str(UPSTREAM))
from hepta.hia_program import verify_program
from hepta.hia_agent_assembly import render_assembly
from hepta.hia_program_aarch64_direct import emit_program_aarch64_direct, compile_program_aarch64_direct
from hepta.hia_program_native import build_program_machine

FUNCTION = 'hepta_hia_hcsn_check'
EXTENT = 256

def parameter(name, typ): return {'name': name, 'type': typ}
def op(name, args=(), out=(), **attrs):
    return {'op': name, 'args': list(args), 'out': [parameter(*x) for x in out], 'attrs': attrs}
def const(name, typ, value): return op('const', out=[(name, typ)], value=value)
def block(name, params, ops, term):
    return {'id': name, 'params': [parameter(*x) for x in params], 'ops': ops, 'term': term}
def ret(*names): return {'op': 'ret', 'values': list(names)}
def jump(target, *args): return {'op': 'jump', 'target': target, 'args': list(args)}
def branch(cond, yes, no):
    return {'op': 'branch', 'cond': cond, 'then': {'target': yes[0], 'args': list(yes[1:])},
            'else': {'target': no[0], 'args': list(no[1:])}}

def program():
    params = [('source', 'readbuf'), ('kind', 'u32')]
    blocks = [
        block('entry', params, [const('maximum_kind', 'u32', 2),
            op('compare.le', ['kind', 'maximum_kind'], [('valid_kind', 'bool')])],
            branch('valid_kind', ('shape', 'source', 'kind'), ('bad_kind',))),
        block('shape', [('shape_source', 'readbuf'), ('shape_kind', 'u32')], [
            const('kind_features', 'u32', 0), const('kind_state', 'u32', 1), const('kind_heads', 'u32', 2),
            const('features_bytes', 'usize', 128), const('state_bytes', 'usize', 256),
            const('heads_bytes', 'usize', 112), const('start', 'usize', 0),
            op('compare.eq', ['shape_kind', 'kind_features'], [('is_features', 'bool')]),
            op('compare.eq', ['shape_kind', 'kind_state'], [('is_state', 'bool')]),
            op('compare.ne', ['shape_kind', 'kind_heads'], [('needs_unit', 'bool')]),
            op('select', ['is_state', 'state_bytes', 'heads_bytes'], [('state_or_head_bytes', 'usize')]),
            op('select', ['is_features', 'features_bytes', 'state_or_head_bytes'], [('expected_bytes', 'usize')]),
            op('buffer.len', ['shape_source'], [('actual_bytes', 'usize')]),
            op('compare.eq', ['actual_bytes', 'expected_bytes'], [('shape_ok', 'bool')])],
            branch('shape_ok', ('loop', 'shape_source', 'needs_unit', 'expected_bytes', 'start'), ('bad_shape',))),
        block('loop', [('loop_source', 'readbuf'), ('loop_unit', 'bool'), ('loop_size', 'usize'), ('loop_at', 'usize')], [
            op('compare.lt', ['loop_at', 'loop_size'], [('more', 'bool')])],
            branch('more', ('load', 'loop_source', 'loop_unit', 'loop_size', 'loop_at'), ('success',)))
    ]
    loads = []
    for n in range(4):
        loads += [const('byte_offset_' + str(n), 'usize', n),
            op('int.add.checked', ['load_at', 'byte_offset_' + str(n)], [('byte_index_' + str(n), 'usize')]),
            op('buffer.load', ['load_source', 'byte_index_' + str(n)], [('byte_' + str(n), 'u8')]),
            op('int.cast', ['byte_' + str(n)], [('word_' + str(n), 'u32')], mode='wrap')]
        if n:
            loads += [const('shift_' + str(n), 'u32', n * 8),
                op('int.shl.checked', ['word_' + str(n), 'shift_' + str(n)], [('shifted_' + str(n), 'u32')])]
    loads += [op('bit.or', ['word_0', 'shifted_1'], [('low_words', 'u32')]),
        op('bit.or', ['shifted_2', 'shifted_3'], [('high_words', 'u32')]),
        op('bit.or', ['low_words', 'high_words'], [('bits', 'u32')]),
        const('exponent_mask', 'u32', 0x7f800000),
        op('bit.and', ['bits', 'exponent_mask'], [('exponent', 'u32')]),
        op('compare.ne', ['exponent', 'exponent_mask'], [('finite', 'bool')])]
    blocks += [block('load', [('load_source', 'readbuf'), ('load_unit', 'bool'), ('load_size', 'usize'), ('load_at', 'usize')],
        loads, branch('finite', ('range', 'load_source', 'load_unit', 'load_size', 'load_at', 'bits'), ('bad_nonfinite',))),
        block('range', [('range_source', 'readbuf'), ('range_unit', 'bool'), ('range_size', 'usize'), ('range_at', 'usize'), ('range_bits', 'u32')], [],
            branch('range_unit', ('unit', 'range_source', 'range_unit', 'range_size', 'range_at', 'range_bits'),
                ('advance', 'range_source', 'range_unit', 'range_size', 'range_at'))),
        block('unit', [('unit_source', 'readbuf'), ('unit_required', 'bool'), ('unit_size', 'usize'), ('unit_at', 'usize'), ('unit_bits', 'u32')], [
            const('magnitude_mask', 'u32', 0x7fffffff), const('negative_mask', 'u32', 0x80000000),
            const('one_bits', 'u32', 0x3f800000), const('zero_bits', 'u32', 0),
            op('bit.and', ['unit_bits', 'magnitude_mask'], [('magnitude', 'u32')]),
            op('bit.and', ['unit_bits', 'negative_mask'], [('negative', 'u32')]),
            op('compare.eq', ['negative', 'zero_bits'], [('nonnegative', 'bool')]),
            op('compare.eq', ['magnitude', 'zero_bits'], [('signed_zero', 'bool')]),
            op('bool.or', ['nonnegative', 'signed_zero'], [('lower_ok', 'bool')]),
            op('compare.le', ['magnitude', 'one_bits'], [('upper_ok', 'bool')]),
            op('bool.and', ['lower_ok', 'upper_ok'], [('unit_ok', 'bool')])],
            branch('unit_ok', ('bias', 'unit_source', 'unit_required', 'unit_size', 'unit_at', 'unit_bits'), ('bad_range',))),
        block('bias', [('bias_source', 'readbuf'), ('bias_unit', 'bool'), ('bias_size', 'usize'), ('bias_at', 'usize'), ('bias_bits', 'u32')], [
            const('bias_feature_bytes', 'usize', 128), const('bias_index', 'usize', 124),
            const('bias_one_bits', 'u32', 0x3f800000),
            op('compare.eq', ['bias_size', 'bias_feature_bytes'], [('bias_is_features', 'bool')]),
            op('compare.eq', ['bias_at', 'bias_index'], [('bias_is_last', 'bool')]),
            op('bool.and', ['bias_is_features', 'bias_is_last'], [('bias_required', 'bool')]),
            op('bool.not', ['bias_required'], [('bias_not_required', 'bool')]),
            op('compare.eq', ['bias_bits', 'bias_one_bits'], [('bias_is_one', 'bool')]),
            op('bool.or', ['bias_not_required', 'bias_is_one'], [('bias_ok', 'bool')])],
            branch('bias_ok', ('advance', 'bias_source', 'bias_unit', 'bias_size', 'bias_at'), ('bad_bias',))),
        block('advance', [('advance_source', 'readbuf'), ('advance_unit', 'bool'), ('advance_size', 'usize'), ('advance_at', 'usize')], [
            const('float_bytes', 'usize', 4), op('int.add.checked', ['advance_at', 'float_bytes'], [('next_at', 'usize')])],
            jump('loop', 'advance_source', 'advance_unit', 'advance_size', 'next_at'))]
    for name, code in [('success', 0), ('bad_kind', 1), ('bad_shape', 2), ('bad_nonfinite', 3), ('bad_range', 4), ('bad_bias', 5)]:
        blocks.append(block(name, [], [const(name + '_status', 'u32', code)], ret(name + '_status')))
    function = {'name': FUNCTION, 'params': [parameter(*x) for x in params], 'returns': ['u32'],
                'effects': ['read', 'trap'], 'entry': 'entry', 'blocks': blocks}
    return {'schema': 'hepta.hia.program.v8', 'module': 'hepta_hcsn_tensor_boundary_v1', 'functions': [function]}

def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--host-reference', action='store_true'); args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    doc = program(); checked = verify_program(doc)
    assembly = render_assembly(checked)
    (args.out / 'hcsn_tensor_gate.core.hepta').write_bytes(checked.canonical_bytes)
    (args.out / 'hcsn_tensor_gate.hepta').write_text(assembly)
    image = emit_program_aarch64_direct(checked, foreign_buffer_exports=((FUNCTION, EXTENT),))
    result = compile_program_aarch64_direct(image, program=checked, output=args.out / 'hia_gate.o')
    result.update(upstream_commit='632c7a928a762b2de842fed56f4d658ad07ff675',
        target_scope='Upstream Linux AArch64 LP64 object; Android linkage and execution are separate explicit qualification',
        android_executed=False, hcsn_gpu_executed=False, tool_authority_granted=False,
        tensor_kinds={'0': {'floats': 32, 'range': '[0,1]'}, '1': {'floats': 64, 'range': '[0,1]'},
                      '2': {'floats': 28, 'range': 'finite IEEE754 binary32'}},
        statuses={'0': 'accepted', '1': 'kind', '2': 'shape', '3': 'nonfinite', '4': 'unit_range', '5': 'feature_bias'},
        maximum_loop_iterations=64, pointer_abi='const uint8_t *source, uint64_t length, uint32_t kind -> uint64_t ABI/Core status')
    if args.host_reference:
        host = build_program_machine(checked, args.out / 'hia_gate.host.so', linker='ld',
                                     foreign_buffer_exports=((FUNCTION, EXTENT),))
        result['host_reference_build'] = host
    (args.out / 'BUILD-HIA.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'passed': True, 'core_sha256': checked.sha256, 'object_sha256': image.sha256,
        'text_bytes': len(image.text_bytes), 'object_bytes': len(image.object_bytes),
        'android_executed': False, 'output': str(args.out)}))

if __name__ == '__main__': main()
