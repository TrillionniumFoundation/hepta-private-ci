"""Declared finite artifacts and raw inputs; no Python model prediction."""
from fractions import Fraction as F
from pathlib import Path
import struct

from . import gain
from ..compiled_build import BINARY_SHA256
from ..io_bound import read_bounded
from ..records import Endpoint, QUERY_PROFILE, decoded, digest, encoded, require
from ..verify_binding import Q12_PROFILE

PROTOCOL_SHA256 = "5968058fa686703ca9718731b7e494ef5ccd1b2aa3d2ded954f2b196b58e0057"
DEVICE = digest(b"hepta.memory-feedback.fixture-device.v1:not-hardware-attestation")
CASE_NAMES = tuple("F"+str(i).zfill(2) for i in range(1, 9))


def protocol():
    path = Path(__file__).with_name("PROTOCOL_V1.json")
    raw = read_bounded(path, 65536)
    require(digest(raw) == PROTOCOL_SHA256, "frozen_feedback_protocol")
    value = decoded(raw, 65536)
    require(tuple(case["id"] for case in value["cases"]) == CASE_NAMES,
            "exact_eight_feedback_cases")
    require(gain.INNER_QUERY_PROFILE == QUERY_PROFILE, "unchanged_inner_query_profile")
    return value


def artifact(specification, *, heads_override=None):
    header = specification["header"]
    dimension, hidden = header["input_dimension"], header["hidden_width"]
    heads = header["output_bits"] if heads_override is None else heads_override
    require(dimension == 8 and hidden in (1, 2) and heads in (3, 4),
            "registered_fixture_dimensions")
    first = [0]*((dimension+1)*hidden)
    seen = set()
    for item in specification["first_nonzero"]:
        row, column, word = item["input_row"], item["hidden_column"], item["word"]
        require(type(row) is int and type(column) is int and 0 <= row < dimension
                and 0 <= column < hidden and (row, column) not in seen,
                "unique_fixture_feature_coordinate")
        seen.add((row, column))
        first[row*hidden+column] = word
    require(len(specification["hidden_bias"]) == hidden, "hidden_bias_width")
    first[dimension*hidden:] = specification["hidden_bias"]
    rows = specification["head_rows"]
    require(len(rows) == hidden+1 and all(len(row) == 4 for row in rows),
            "four_declared_head_columns")
    words = tuple(first)+tuple(word for row in rows for word in row[:heads])
    require(all(type(word) is int and -32768 <= word <= 32767 for word in words),
            "declared_signed_i16_words")
    return (struct.pack("<8sHHHHII", b"HMCELL3\0", 1, dimension, hidden,
                        heads, gain.S, len(words))
            +struct.pack("<"+"h"*len(words), *words))


def replace_word(raw, index, word):
    require(type(raw) is bytes and type(index) is int and index >= 0
            and type(word) is int and -32768 <= word <= 32767
            and 24+2*(index+1) <= len(raw), "declared_word_edit")
    edited = bytearray(raw)
    struct.pack_into("<h", edited, 24+2*index, word)
    return bytes(edited)


def endpoint(name, raw_artifact, state):
    require(name in ("U", "H", "N"), "registered_feedback_fixture")
    parsed = gain.decode(raw_artifact)
    words, query = gain.encode_state(state)
    generation = 1
    weights_digest = digest(raw_artifact)
    head_digest = digest(b"hepta.memory.integer-head.v1"+bytes.fromhex(weights_digest)+Q12_PROFILE)
    model_id = "memory.feedback."+name.lower()
    inner = digest(QUERY_PROFILE)
    source = digest(("fixture.memory-feedback."+name+".v1").encode())
    manifest = encoded(dict(schema="hepta.memory.native-model.v1", model_id=model_id,
        generation=generation, weights_sha256=weights_digest, encoder_sha256=inner,
        preprocessor_sha256=inner, source_set_sha256=source,
        input_dimension=8, hidden_width=parsed.hidden, output_bits=parsed.heads))
    abstain = digest(b"fixture.memory-feedback.always-abstain")
    calibration = dict(calibration_artifact_digest=abstain, ood_artifact_digest=abstain,
        generation=generation, valid_from_sequence=100, expires_after_sequence=101,
        zero_confidence_error_q24=16*gain.Q, maximum_in_domain_error_q24=16*gain.Q,
        minimum_confidence_ppm=1000000, maximum_ood_ppm=0, minimum_active_ppm=0,
        maximum_active_ppm=1000000, maximum_projection_count=256,
        measured_ece_ppm=0, maximum_ece_ppm=0, measured_false_acceptance_ppm=0,
        maximum_false_acceptance_ppm=0)
    selected = dict(config_id=model_id+".v1", generation=generation, model_id=model_id,
        model_manifest_digest=digest(manifest), encoder_digest=inner,
        head_digest=head_digest, weights_digest=weights_digest,
        tokenizer_digest=digest(b"fixture.memory-feedback.no-tokenizer"),
        preprocessor_digest=inner, quantization_digest=digest(Q12_PROFILE),
        runtime_digest=BINARY_SHA256, device_digest=DEVICE, normalization_digest=inner,
        native_config_digest=digest(b"fixture.memory-feedback.unused-native-config:not-admission"),
        input_feature_dimension=8, state_width=max(parsed.heads, 5), modulator_dimension=1,
        calibration=calibration, resource_envelope=dict(p95_latency_micros=1000000,
            p99_latency_micros=10000000, transient_allocation_bytes=1048576,
            checkpoint_bytes=1048576, write_amplification_ppm=4000000))
    actual = Endpoint(raw_artifact, manifest, encoded(selected), query)
    outer = dict(schema="hepta.memory-feedback.materialized-fixture-input.v1",
        fixture=name, actual_trajectory=False, state_q24=state,
        state_digest=digest(encoded(state)), encoded_q12=words,
        query_bytes=list(query), query_digest=digest(query),
        outer_encoder_profile=digest(gain.OUTER_PROFILE),
        inner_query_profile=inner, endpoint_identity=actual.identity,
        artifact_digest=weights_digest, selected_real_heads=(0, 1, 2, 3),
        source_set=source, authority_scope="local declared fixture only; no production lease")
    return actual, outer


def function(specifications, name, coupling=None):
    value = specifications[name]
    return gain.Function(artifact(value), F(value["lambda"]) if coupling is None else coupling)
