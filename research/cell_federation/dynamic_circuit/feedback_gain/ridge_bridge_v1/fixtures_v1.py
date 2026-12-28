"""Literal original source only; the trained candidate comes solely from Rust."""
import struct

from research.cell_federation.memory_router_adapter.records import (
    QUERY_PROFILE, digest, encoded, require)
from ..online_head_owner.records_v1 import Model, Q, S
from ..ridge_producer_v1.codec_v1 import Q12_PROFILE, SOURCE_WORDS

DEVICE = digest(b"hepta.ridge-bridge.synthetic-device.v1:not-attestation")
IDENTITIES = {name:digest(("hepta.ridge-bridge.B01."+name+".v1").encode())
    for name in ("epoch_id", "observation_id", "objective_digest", "target_projection_digest")}


def original_model(protocol, runtime_digest):
    spec = protocol["source"]
    words = tuple(spec["first_layer_words"]+spec["head_words"])
    require(words == SOURCE_WORDS and spec["generation"] == 1,
            "registered_original_ridge_source")
    artifact = struct.pack("<8sHHHHII", b"HMCELL3\0", 1, 8, 1, 4, S, len(words))
    artifact += struct.pack("<"+"h"*len(words), *words)
    weights_digest = digest(artifact)
    head_digest = digest(b"hepta.memory.integer-head.v1"
        +bytes.fromhex(weights_digest)+Q12_PROFILE)
    model_id, generation = "memory.ridge.bridge.synthetic.source", 1
    profile = digest(QUERY_PROFILE)
    manifest = encoded(dict(schema="hepta.memory.native-model.v1",
        model_id=model_id, generation=generation, weights_sha256=weights_digest,
        encoder_sha256=profile, preprocessor_sha256=profile,
        source_set_sha256=digest(b"hepta.ridge-bridge.original-synthetic-source.v1"),
        input_dimension=8, hidden_width=1, output_bits=4))
    abstain = digest(b"ridge-bridge.synthetic.always-abstain:no-runtime-grant")
    calibration = dict(calibration_artifact_digest=abstain, ood_artifact_digest=abstain,
        generation=generation, valid_from_sequence=100, expires_after_sequence=101,
        zero_confidence_error_q24=16*Q, maximum_in_domain_error_q24=16*Q,
        minimum_confidence_ppm=1000000, maximum_ood_ppm=0, minimum_active_ppm=0,
        maximum_active_ppm=1000000, maximum_projection_count=256,
        measured_ece_ppm=0, maximum_ece_ppm=0,
        measured_false_acceptance_ppm=0, maximum_false_acceptance_ppm=0)
    selected = dict(config_id=model_id+".v1", generation=generation,
        model_id=model_id, model_manifest_digest=digest(manifest), encoder_digest=profile,
        head_digest=head_digest, weights_digest=weights_digest,
        tokenizer_digest=digest(b"ridge-bridge.synthetic.no-tokenizer"), preprocessor_digest=profile,
        quantization_digest=digest(Q12_PROFILE), runtime_digest=runtime_digest,
        device_digest=DEVICE, normalization_digest=profile,
        native_config_digest=digest(b"ridge-bridge.synthetic.unused-native-config:no-admission"),
        input_feature_dimension=8, state_width=5, modulator_dimension=1,
        calibration=calibration, resource_envelope=dict(p95_latency_micros=1000000,
            p99_latency_micros=10000000, transient_allocation_bytes=1048576,
            checkpoint_bytes=1048576, write_amplification_ppm=4000000))
    return Model(artifact, manifest, encoded(selected))
