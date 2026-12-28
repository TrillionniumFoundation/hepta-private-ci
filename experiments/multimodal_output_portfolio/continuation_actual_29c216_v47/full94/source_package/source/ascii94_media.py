"""New full-ASCII family with lossless reuse of one original numeric bundle.

Library only: no outer, target loader, sampler, resource admission or execution.
The first ASCII outcome uses original media.compose. The other 93 are actual
text-only serializer/decoder returns, not invented old compose returns.
"""
from fractions import Fraction
import hashlib
import numpy as np
import gc_contract as C
import natural400_media as media
import memory_codec as memory
import neural_media_codecs as codec
import text_block
from natural400_common import checked, owned
from modal_recording import codec_hooks, cost
from ascii94_exact_quality import quality_table, joint_table

ASCII = tuple(range(33, 127))
PROFILE = 'ndu.text-slot0.full94-explicit-output-law.v1'
GENERATION_SCHEMA = 'ndu.text-slot0.full94-payload-map.v1'


def _node(node):
    C.sha(node['identity'], 'Actual GC terminal node')
    if type(node['outputs']) is not tuple or len(node['outputs']) != 4:
        raise ValueError('Four complete actual terminal outputs')
    for value, shape in zip(node['outputs'], C.SHAPES):
        checked(value, shape, 'Actual terminal output')


def _support(record, node):
    _node(node)
    if (type(record) is not dict or set(record) != {'schema', 'packet_identity',
            'key', 'origin_node_identity', 'position', 'ascii', 'identity'}):
        raise ValueError('Complete explicit fixed-support record')
    bare = {k: v for k, v in record.items() if k != 'identity'}
    if (record['schema'] != PROFILE + '.support' or record['ascii'] != ASCII
            or record['identity'] != C.value_identity('ascii94.support', bare)
            or record['packet_identity'] != node['packet_identity'] or record['key'] != node['key']
            or type(record['position']) is not int or not 0 <= record['position'] < 63):
        raise ValueError('Same input-only position and complete ordered 94-character support')
    C.sha(record['origin_node_identity'], 'Actual pre-target support origin')
    return record


def freeze_support(packet, node, *, retain):
    """Support selection has no target argument and no top-k filter."""
    media.validate_packet(packet); _node(node)
    positions = C.call(retain, 'ascii94.public_positions', text_block.positions, packet)
    if (packet.identity != node['packet_identity'] or len(positions) != 4
            or positions[0] not in packet.memories[0].missing):
        raise ValueError('Actual first of four input-visible text repair slots')
    result = {'schema': PROFILE + '.support', 'packet_identity': packet.identity,
              'key': node['key'], 'origin_node_identity': node['identity'],
              'position': positions[0], 'ascii': ASCII}
    result['identity'] = C.value_identity('ascii94.support', result)
    C.keep(retain, 'ascii94.input_support.return', result)
    return _support(result, node)


def _anchor_outputs(node, support):
    _support(support, node)
    text = np.array(node['outputs'][0], dtype='<f8', order='C', copy=True)
    pos = support['position']; text[pos, 33:127] = 0.0; text[pos, 33] = 1.0
    return (owned(text), *node['outputs'][1:])


def payload_pin(raw):
    if type(raw) is not bytes:
        raise TypeError('Complete actual serialized payload bytes')
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def emit_family(packet, node, support, *, recorder, retain):
    """One complete original compose plus 93 actual canonical text emissions.

All 94 bundles are explicit mappings to already retained payload objects.
The caller must seal the complete 18-node endpoint before target release.
"""
    _support(support, node); media.validate_packet(packet)
    if packet.identity != node['packet_identity'] or support['position'] not in packet.memories[0].missing:
        raise ValueError('The same real packet and missing byte')
    original_outputs = C.call(retain, 'ascii94.anchor_forced_outputs', _anchor_outputs, node, support)
    with codec_hooks(recorder):
        emitted = recorder.call('ascii94.original_compose', cost(compose=1),
                                media.compose, packet, original_outputs)
    anchor_ack = C.keep(retain, 'ascii94.original_anchor.return', {
        'packet_identity': packet.identity, 'node_identity': node['identity'],
        'support_identity': support['identity'], 'outputs': original_outputs, 'emitted': emitted})
    if (emitted['observation_identity'] != packet.identity or emitted['target_accesses'] != 0
            or emitted['complete_heads_consumed'] != 4 or len(emitted['payloads']) != 4
            or emitted['decoded'][0][0] is not True
            or emitted['decoded'][0][1][support['position']] != 33):
        raise ValueError('Complete actual canonical anchor, after retention')
    actual = []; pos = support['position']; anchor_values = emitted['decoded'][0][1]
    numeric_pins = tuple(payload_pin(raw) for raw in emitted['payloads'][1:])
    for character in ASCII:
        if character == 33:
            raw, decoded, visible = emitted['payloads'][0], emitted['decoded'][0], emitted['visible'][0]
            kind = 'original_compose_anchor'
        else:
            values = list(anchor_values); values[pos] = character
            # This is the declared categorical generator's real byte operation.
            # It is algebraically equal to forcing that argmax entry; it does
            # not claim to have computed 93 additional full head matrices.
            with codec_hooks(recorder):
                raw = memory.serialize_integers(0, tuple(values))
                decoded = codec.decode(0, raw)
                memory.assert_visible(packet.memories[0], decoded)
            visible = {'mode': 0, 'visible_sample_count': packet.memories[0].visible_count,
                       'missing_sample_count': len(packet.memories[0].missing),
                       'output_bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
            kind = 'new_text_only_with_original_numeric_references'
        # A NEW reference mapping: the one complete original numeric return
        # is the retained anchor, not 93 invented original compose calls.
        value = {'kind': kind, 'ascii': character,
                 'text_payload': raw, 'text_decoded': decoded, 'text_visible': visible,
                 'payload_pins': (payload_pin(raw), *numeric_pins),
                 'original_numeric_anchor': anchor_ack}
        receipt = C.keep(retain, 'ascii94.complete_bundle_mapping.return', value)
        if (decoded[0] is not True or len(decoded[1]) != len(anchor_values)
                or decoded[1][pos] != character or decoded[1][:pos] != anchor_values[:pos]
                or decoded[1][pos + 1:] != anchor_values[pos + 1:]):
            raise ValueError('Only the input-selected byte changes in all actual outcomes')
        actual.append({'value': value, 'receipt': receipt})
    value = {'schema': PROFILE + '.family', 'node_identity': node['identity'],
             'packet_identity': packet.identity, 'key': node['key'], 'support': support,
             'anchor_original_emitted': emitted, 'anchor_original_receipt': anchor_ack,
             'outcomes': tuple(actual), 'logical_bundles': 94, 'logical_payload_references': 376,
             'actual_serializer_calls': 97, 'actual_decode_calls': 97,
             'actual_visible_calls': 97, 'actual_original_compose_calls': 1,
             'target_reads': 0, 'deployment_sampler_implemented': False}
    value['identity'] = C.value_identity('ascii94.family', value)
    receipt = C.keep(retain, 'ascii94.complete_family.return', value)
    return {'value': value, 'receipt': receipt}


def score_family(packet, node, family, targets, generation, release, *, recorder, retain):
    """One original hard score plus the proved exact fixed-byte table.

No release authority is granted by this library. The new outer must establish
the full endpoint seal, origin/readback and exposed-development release.
"""
    value = family['value']; _support(value['support'], node)
    bare = {k: v for k, v in value.items() if k != 'identity'}
    if (value['identity'] != C.value_identity('ascii94.family', bare)
            or value['node_identity'] != node['identity'] or value['packet_identity'] != packet.identity
            or value['key'] != node['key'] or len(value['outcomes']) != 94):
        raise ValueError('Complete actual generated family and same node')
    if (generation.get('schema') != GENERATION_SCHEMA or generation.get('bundles') != 1692
            or generation.get('payload_references') != 6768
            or generation.get('actual_serializer_calls') != 1746
            or generation.get('full_typed_readback_passed') is not True
            or release.get('generation_identity') != generation.get('identity')
            or release.get('old_exposed_development_targets_only') is not True):
        raise ValueError('New complete endpoint seal and actual old-target release')
    C.sha(generation['identity'], 'Complete endpoint identity')
    with codec_hooks(recorder):
        original = recorder.call('ascii94.original_hard_reward', cost(), media.exact_reward,
                                 packet, value['anchor_original_emitted'], targets)
    anchor = C.keep(retain, 'ascii94.original_hard_anchor.return', {
        'original': original, 'family_receipt': family['receipt'],
        'generation_receipt': generation['receipt'], 'release_receipt': release['receipt']})
    decoded = tuple(outcome['value']['text_decoded'] for outcome in value['outcomes'])
    table = C.call(retain, 'ascii94.exact_text_quality_table', quality_table,
                   decoded, targets[0], value['support']['position'])
    joint = C.call(retain, 'ascii94.exact_joint_quality_table', joint_table,
                   table, original['per_modality'][1:], original)
    result = {'schema': PROFILE + '.scores', 'node_identity': node['identity'],
              'packet_identity': packet.identity, 'key': node['key'],
              'support_identity': value['support']['identity'],
              'family_identity': value['identity'], 'family_receipt': family['receipt'],
              'generation_identity': generation['identity'], 'generation_receipt': generation['receipt'],
              'release_receipt': release['receipt'], 'original_hard_anchor_receipt': anchor,
              'original_hard_anchor': original, 'text_table': table, 'joint_table': joint,
              'original_hard_calls': 1, 'new_exact_table_calls': 2,
              'hard_codec_gradient_claimed': False, 'fees_added_here': Fraction()}
    result['identity'] = C.value_identity('ascii94.scores', result)
    receipt = C.keep(retain, 'ascii94.complete_scores.return', result)
    return {'value': result, 'receipt': receipt}
