"""Declared artifact bytes for M01..M16; predictions use the actual Rust API."""
from dataclasses import replace
import struct

from .compiled_build import BINARY_SHA256
from .records import Endpoint, QUERY_PROFILE, Q, decoded, digest, encoded, require
from .verify_binding import Q12_PROFILE

DEVICE = digest(b"hepta.memory-router.fixture-device.v1:not-hardware-attestation")


def endpoint(case, *, bias=0, heads=4, dimension=1, first=None, hidden_row=None,
             biases=None, query=None, generation=1, source="A"):
    require(case in tuple("M"+str(i).zfill(2) for i in range(1, 17)), "registered_fixture_case")
    require(heads in (2, 4, 5) and dimension in (1, 2) and source in ("A", "B", "C"),
            "registered_fixture_shape_or_source")
    first = (0,)*(dimension+1) if first is None else first
    hidden_row = (0,)*heads if hidden_row is None else hidden_row
    biases = (bias,)*heads if biases is None else biases
    query = (0,)*dimension if query is None else query
    require(all(type(row) is tuple for row in (first, hidden_row, biases, query))
            and len(first) == dimension+1 and len(hidden_row) == len(biases) == heads,
            "fixture_exact_tensor_shape")
    weights = first+hidden_row+biases
    require(all(type(x) is int and -32768 <= x <= 32767 for x in weights+query),
            "fixture_i16_words")
    artifact = struct.pack("<8sHHHHII", b"HMCELL3\0", 1, dimension, 1, heads,
                           4096, len(weights))+struct.pack("<"+"h"*len(weights), *weights)
    weights_digest = digest(artifact)
    head_digest = digest(b"hepta.memory.integer-head.v1"+bytes.fromhex(weights_digest)+Q12_PROFILE)
    model_id = "memory.router."+case.lower()
    profile = digest(QUERY_PROFILE)
    manifest = encoded(dict(schema="hepta.memory.native-model.v1", model_id=model_id,
        generation=generation, weights_sha256=weights_digest, encoder_sha256=profile,
        preprocessor_sha256=profile,
        source_set_sha256=digest(("fixture.memory-router."+case+"."+source).encode()),
        input_dimension=dimension, hidden_width=1, output_bits=heads))
    always_abstain = digest(b"fixture.memory-router.always-abstain")
    calibration = dict(calibration_artifact_digest=always_abstain,
        ood_artifact_digest=always_abstain, generation=generation, valid_from_sequence=100,
        expires_after_sequence=101, zero_confidence_error_q24=16*Q,
        maximum_in_domain_error_q24=16*Q, minimum_confidence_ppm=1000000,
        maximum_ood_ppm=0, minimum_active_ppm=0, maximum_active_ppm=1000000,
        maximum_projection_count=256, measured_ece_ppm=0, maximum_ece_ppm=0,
        measured_false_acceptance_ppm=0, maximum_false_acceptance_ppm=0)
    selected = dict(config_id=model_id+".v"+str(generation), generation=generation,
        model_id=model_id, model_manifest_digest=digest(manifest), encoder_digest=profile,
        head_digest=head_digest, weights_digest=weights_digest,
        tokenizer_digest=digest(b"fixture.memory-router.no-tokenizer"),
        preprocessor_digest=profile, quantization_digest=digest(Q12_PROFILE),
        runtime_digest=BINARY_SHA256, device_digest=DEVICE, normalization_digest=profile,
        native_config_digest=digest(b"fixture.memory-router.unused-native-config:not-runtime-admission"),
        input_feature_dimension=dimension, state_width=max(heads, 5), modulator_dimension=1,
        calibration=calibration, resource_envelope=dict(p95_latency_micros=1000000,
            p99_latency_micros=10000000, transient_allocation_bytes=1048576,
            checkpoint_bytes=1048576, write_amplification_ppm=4000000))
    # These complete caller-selected fields are retained in actual constructor
    # input. This experiment does not invoke NeuronRuntime or admit SparseConfig.
    return Endpoint(artifact, manifest, encoded(selected),
                    struct.pack("<"+"h"*len(query), *query))


def selected_change(original, **changes):
    selected = decoded(original.selected_json)
    selected.update(changes)
    return replace(original, selected_json=encoded(selected))


def authority_keys(case, build_identity):
    return tuple(endpoint(case, source=source).authority_key(build_identity)
                 for source in ("A", "B", "C"))
