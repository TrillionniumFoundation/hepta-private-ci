"""Literal synthetic tensors; all actual predictions stay in the Rust bridge."""
import struct

from research.cell_federation.memory_router_adapter.records import (
    QUERY_PROFILE, digest, encoded, require)
from research.cell_federation.memory_router_adapter.verify_binding import Q12_PROFILE
from .records_v1 import Model, Q, S

DEVICE = digest(b"hepta.editable.fixture.device.v1:not-attestation")
NAMES = ("base", "plus", "far", "active_alias", "pending_conflict", "corner_equal")


def fixture(row, binary_digest):
    name, word, bias = row["id"], row["head_word"], row["bias_word"]
    require(name in NAMES and type(word) is int and type(bias) is int,
            "registered_editable_synthetic_model")
    first = (0, S, 0, 0, 0, 0, 0, 0, 0)
    weights = first+(word,)*4+(bias,)*4
    require(all(-32768 <= x <= 32767 for x in weights), "synthetic_i16_words")
    artifact = struct.pack("<8sHHHHII", b"HMCELL3\0", 1, 8, 1, 4, S, len(weights))
    artifact += struct.pack("<"+"h"*len(weights), *weights)
    weights_digest = digest(artifact)
    head_digest = digest(b"hepta.memory.integer-head.v1"
        +bytes.fromhex(weights_digest)+Q12_PROFILE)
    generation, profile = row["generation"], digest(QUERY_PROFILE)
    model_id = "memory.editable.synthetic."+name
    manifest = encoded(dict(schema="hepta.memory.native-model.v1",
        model_id=model_id, generation=generation, weights_sha256=weights_digest,
        encoder_sha256=profile, preprocessor_sha256=profile,
        source_set_sha256=digest(("editable.synthetic.source."+row["source"]).encode()),
        input_dimension=8, hidden_width=1, output_bits=4))
    abstain = digest(b"editable.synthetic.always-abstain:no-runtime-grant")
    calibration = dict(calibration_artifact_digest=abstain, ood_artifact_digest=abstain,
        generation=generation, valid_from_sequence=100, expires_after_sequence=101,
        zero_confidence_error_q24=16*Q, maximum_in_domain_error_q24=16*Q,
        minimum_confidence_ppm=1000000, maximum_ood_ppm=0, minimum_active_ppm=0,
        maximum_active_ppm=1000000, maximum_projection_count=256,
        measured_ece_ppm=0, maximum_ece_ppm=0,
        measured_false_acceptance_ppm=0, maximum_false_acceptance_ppm=0)
    selected = dict(config_id=model_id+".v"+str(generation), generation=generation,
        model_id=model_id, model_manifest_digest=digest(manifest), encoder_digest=profile,
        head_digest=head_digest, weights_digest=weights_digest,
        tokenizer_digest=digest(b"editable.synthetic.no-tokenizer"), preprocessor_digest=profile,
        quantization_digest=digest(Q12_PROFILE), runtime_digest=binary_digest,
        device_digest=DEVICE, normalization_digest=profile,
        native_config_digest=digest(b"editable.synthetic.unused-native-config:no-admission"),
        input_feature_dimension=8, state_width=5, modulator_dimension=1,
        calibration=calibration, resource_envelope=dict(p95_latency_micros=1000000,
            p99_latency_micros=10000000, transient_allocation_bytes=1048576,
            checkpoint_bytes=1048576, write_amplification_ppm=4000000))
    return Model(artifact, manifest, encoded(selected))


def models(protocol, binary_digest):
    rows = protocol["models"]
    require(tuple(row["id"] for row in rows) == NAMES, "exact_synthetic_model_order")
    result = {row["id"]:fixture(row, binary_digest) for row in rows}
    require(result["base"].artifact == result["active_alias"].artifact
            and result["base"] != result["active_alias"]
            and result["plus"].artifact == result["pending_conflict"].artifact
            and result["plus"] != result["pending_conflict"],
            "literal_alias_and_pending_provenance_shapes")
    return result
