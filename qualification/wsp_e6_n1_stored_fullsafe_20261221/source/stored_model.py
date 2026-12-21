"""One native-output Q147 vector in a complete unchanged-non-Q gzip model."""
import copy
import gzip
import json
import struct
from actual_inputs import strict_model, extract_head, f32_exact_word, need


def non_q(model):
    value = copy.deepcopy(model)
    for row in range(3):
        value['network']['w2'][row] = [0] * 48
        value['network']['b2'][row] = 0
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def build(compiled, original_e6, stored32, parameters, output, count, write, save, event):
    need(len(stored32) == 588 and len(parameters) == 5488, 'complete147 and686 stored words')
    need(count.get('stored_candidate_build_started', 0) == 0, 'one candidate construction')
    count['stored_candidate_build_started'] = 1
    event('STORED_CANDIDATE_BUILD_INTENT', maximum_candidates=1)
    e6, expanded = strict_model(original_e6)
    count['stored_source_model_JSON_parses'] = 1
    before = non_q(e6)
    need(before == non_q(compiled['model']), 'entire e6/R3 non-Q canonical fields identical')
    old_head = extract_head(e6)
    fixed = parameters[441*8:490*8]
    need(old_head[147*8:] == fixed == compiled['theta0'][147:].tobytes(), 'original full49 B words')
    count['stored_e6_head_word_checks'] = 196
    words = struct.unpack('<147I', stored32)
    lifted = b''.join(struct.pack('<Q', f32_exact_word(word)) for word in words)
    count['stored_F32_to_F64_exact_lifts'] = 147
    head = lifted + fixed
    candidate = copy.deepcopy(e6)
    values = struct.unpack('<147d', lifted)
    for row in range(3):
        candidate['network']['w2'][row] = list(values[49*row:49*row+48])
        candidate['network']['b2'][row] = values[49*row+48]
    need(extract_head(candidate) == head and non_q(candidate) == before, 'only Q147 fields changed')
    encoded = json.dumps(candidate, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    raw = gzip.compress(encoded, mtime=0)
    write('CANDIDATE_Q147.f32le', stored32)
    write('CANDIDATE_Q147_EXACT_LIFT.f64le', lifted)
    write('CANDIDATE_FULL196.f64le', head)
    count['candidate_checkpoint_writes_started'] = 1
    event('CANDIDATE_CHECKPOINT_WRITE_INTENT', maximum_full_files=1)
    artifact = write('QUARANTINED_CANDIDATE_MODEL.json.gz', raw)
    count['candidate_checkpoint_writes_completed'] = 1
    count['candidate_checkpoint_readbacks_started'] = 1
    readback = (output/'QUARANTINED_CANDIDATE_MODEL.json.gz').read_bytes()
    need(readback == raw, 'complete candidate gzip disk readback')
    restored, _ = strict_model(readback)
    count['stored_candidate_model_JSON_parses'] = 1
    need(extract_head(restored) == head and non_q(restored) == before,
         'all196 reloaded words and all non-Q canonical fields')
    count['stored_reloaded_head_word_checks'] = 196
    count['candidate_checkpoint_readbacks_completed'] = 1
    count['stored_candidate_build_completed'] = 1
    save('CANDIDATE_BINDING.json', dict(candidate=artifact, all_non_Q_canonical_fields_unchanged=True,
         original_B49_raw_bytes_unchanged=True, F32_lifts=147, complete_head_readback_words=196,
         full_raw_gzip_non_Q_substring_preservation_claimed=False, source_e6_expanded_bytes=expanded,
         exact_source='sole admitted N1 terminal plus frozen native inward-box projection',
         quality_or_actual_numpy_head_admitted=False))
    event('STORED_CANDIDATE_BUILD_COMPLETED', candidate_sha256=artifact['sha256'])
    return raw, head
