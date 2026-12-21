"""Real-artifact framing and cached-scalar encoding; no coordinate arithmetic."""
import struct
from actual_inputs import need, sha, finite_head, cached_sum_bytes
from r4_layout import *


def pack_words(words):
    return b''.join(struct.pack('<Q', word) for word in words)


def body(reference, candidate):
    finite_head(reference); finite_head(candidate)
    return b''.join(struct.pack('<Q', i) + reference[i*8:(i+1)*8]
                    + candidate[i*8:(i+1)*8] + b'\0'*8 for i in range(DIM))


def bound_wire(reference, candidate, specification_sha, reference_artifact, candidate_artifact):
    need(len(bytes.fromhex(specification_sha)) == 32, 'specification SHA')
    rows = body(reference, candidate)
    commitments = [specification_sha, sha(reference_artifact), sha(reference),
                   sha(candidate_artifact), sha(candidate), sha(rows)]
    metadata = pack_words([MAGIC, VERSION, DIM, ROW_BYTES, OUTPUT_BYTES,
                           RADIUS_SQUARED, SQUARED_GRID_POWER, FLAGS])
    header = metadata + b''.join(bytes.fromhex(item) for item in commitments)
    need(len(header) == HEADER_BYTES, 'fixed header')
    return header + rows


def admit_bound_wire(wire, header, whole_sha, specification_sha, reference_artifact,
                     candidate_artifact, reference, candidate):
    need(sha(wire) == whole_sha, 'frozen full wire SHA')
    need(len(wire) == INPUT_BYTES and len(header) == HEADER_BYTES, 'bound shape')
    expected = bound_wire(reference, candidate, specification_sha, reference_artifact, candidate_artifact)
    need(wire == expected and wire[:HEADER_BYTES] == header, 'full rows, finite words, original roles and six bindings')
    need(len(reference_artifact) == 686*8 and reference_artifact[490*8:686*8] == reference,
         'original R196 exact stored container slice')
    fixed_b = reference_artifact[441*8:490*8]
    need(candidate[147*8:] == fixed_b, 'candidate original F64 B49 retained')
    need(reference[147*8:] != fixed_b, 'original R B49 not silently replaced by candidate B49')
    return {'all_rows_and_bindings_verified': True, 'host_norm_evaluations': 0,
            'model_JSON_reparsed': False, 'owner_or_quality_admitted': False}


def cached_expected_output(header, saved_fraction):
    need(len(header) == HEADER_BYTES, 'expected header length')
    encoded, comparison = cached_sum_bytes(saved_fraction)
    out = bytearray(OUTPUT_BYTES)
    fields = [DONE, VERSION, DIM, RADIUS_SQUARED, SQUARED_GRID_POWER,
              int(comparison != 2), SUM_LIMBS, DIM, comparison, MAX_SUM_BITS]
    out[:80] = pack_words(fields)
    out[512:768] = header
    out[SUM_AT:SUM_AT+SUM_BYTES] = encoded
    return bytes(out)


def sentinel(size):
    return bytes((37 * i + 165) & 255 for i in range(size))
