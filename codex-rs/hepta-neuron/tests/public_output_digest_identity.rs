//! Exercise the output identity fence through the public execution API.

use codex_hepta_neuron::CompatibleModelIndexV1;
use codex_hepta_neuron::FeatureSnapshotV1;
use codex_hepta_neuron::HeadExecutionRequestV1;
use codex_hepta_neuron::LightweightHeadV1;
use codex_hepta_neuron::ReferenceBackendBatchV1;
use codex_hepta_neuron::RetiredIdRegistryV1;
use codex_hepta_neuron::canonical_feature_vector_digest_v1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

#[test]
fn backend_output_digest_binds_distinct_request_and_model_boundaries()
-> Result<(), Box<dyn std::error::Error>> {
    const Q24: i64 = 1 << 24;
    let generation = Generation::new(/*value*/ 1)?;
    let encoder = Digest32::of_bytes(b"shared-encoder");
    let features = vec![Q24 / 2];
    let snapshot = FeatureSnapshotV1::new(
        encoder,
        generation,
        canonical_feature_vector_digest_v1(&features),
        features,
    )?;
    let head = LightweightHeadV1 {
        head_digest: Digest32::of_bytes(b"shared-head"),
        feature_width: 1,
        output_width: 1,
        weights_q24: vec![vec![Q24]],
        bias_q24: vec![0],
    };
    let mut models = CompatibleModelIndexV1::new();
    let mut requests = Vec::new();
    for (request, model) in [("a", "bc"), ("ab", "c")] {
        let model_id = StableId::new(model)?;
        models.register(model_id.clone(), generation, encoder, head.clone())?;
        requests.push(HeadExecutionRequestV1 {
            request_id: StableId::new(request)?,
            model_id,
            generation,
            snapshot: snapshot.clone(),
        });
    }
    let backend = ReferenceBackendBatchV1::try_new(models, RetiredIdRegistryV1::new())?;
    let outputs = backend.execute(&requests)?;
    assert_eq!(outputs.len(), 2);
    assert_eq!(outputs[0].output_q24, vec![Q24 / 2]);
    assert_eq!(outputs[0].output_q24, outputs[1].output_q24);
    assert_eq!(outputs[0].authority, AuthorityPosture::DENY_ALL);
    assert_eq!(outputs[1].authority, AuthorityPosture::DENY_ALL);
    assert_ne!(outputs[0].output_digest, outputs[1].output_digest);
    assert_eq!(outputs, backend.execute(&requests)?);
    Ok(())
}
