//! Synthetic source heads and rows; no independent users or authority asserted.

use codex_hepta_agentd::CellHeadPublicationSourceV1;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::support::FixtureValue;
use super::support::PublicationFixture;

const Q: i64 = 1 << 24;

pub fn id(value: &str) -> StableId {
    StableId::new(value).fixture()
}
pub fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

pub fn learning_inputs() -> (CellHeadV1, CellHeadLearningDeclarationV1, HeadStatisticsV1) {
    let cell = id("cell:durable-ridge");
    let generation = Generation::new(7).fixture();
    let encoder = digest("fixture:encoder");
    let weights = vec![0; 4];
    let bias = vec![0, 0, Q / 8, Q / 4];
    let head_digest = canonical_cell_head_digest_v1(
        &cell,
        generation,
        encoder,
        /*input_width*/ 1,
        /*action_width*/ 2,
        &weights,
        &bias,
        Q / 2,
    );
    let source = CellHeadV1::new(
        cell,
        generation,
        encoder,
        head_digest,
        /*input_width*/ 1,
        /*action_width*/ 2,
        weights,
        bias,
        Q / 2,
    )
    .fixture();
    let action_ids = vec![id("left"), id("right")];
    let prior = AnchoredHeadPriorV1::from_cell_head(&source, action_ids.clone(), Q).fixture();
    let contract = HeadLearningContractV1 {
        encoder_digest: encoder,
        feature_schema_digest: digest("fixture:feature"),
        normalization_digest: digest("fixture:normalization"),
        target_units_digest: digest("fixture:units"),
        objective_digest: anchored_head_ridge_objective_v1(),
        prior_digest: prior.digest(),
        generation,
        feature_width: 1,
        action_ids,
    };
    let rows = [-Q, Q]
        .iter()
        .enumerate()
        .map(|(index, &x)| HeadTrainingRowV1 {
            sample_id: Digest32::of_bytes(&index.to_be_bytes()),
            features_q24: vec![x],
            targets_q24: if index == 0 { vec![Q, 0] } else { vec![0, Q] },
        })
        .collect::<Vec<_>>();
    let statistics = HeadStatisticsV1::from_rows(contract.clone(), &rows).fixture();
    let declaration = CellHeadLearningDeclarationV1 {
        semantic_owner_record_digest: digest("fixture:semantic-owner-record"),
        source_head_digest: source.head_digest(),
        contract,
    };
    (source, declaration, statistics)
}

pub fn candidate() -> CellHeadRidgeCandidateV1 {
    let (source, declaration, statistics) = learning_inputs();
    propose_cell_head_ridge_v1(&source, &declaration, &statistics, Q, 8 * Q as u64).fixture()
}

pub fn source() -> CellHeadPublicationSourceV1 {
    CellHeadPublicationSourceV1 {
        dataset_digest: digest("fixture:dataset"),
        source_use_digest: digest("fixture:source-use"),
    }
}

pub fn request(
    fixture: &PublicationFixture,
    owner: &LearningArtifactOwnerService,
    candidate: &CellHeadRidgeCandidateV1,
    extra_lineage: &[Digest32],
) -> LearningArtifactPublishRequestV1 {
    let declaration = candidate.declaration();
    let contract = &declaration.contract;
    let payload = encode_cell_head_ridge_payload_v1(candidate).fixture();
    let mut lineage_digests = vec![
        candidate.candidate_digest(),
        candidate.solution().statistics_digest,
        candidate.head().head_digest(),
        declaration.semantic_owner_record_digest,
        declaration.source_head_digest,
        contract.encoder_digest,
        contract.digest().fixture(),
        source().binding_digest(),
    ];
    lineage_digests.extend_from_slice(extra_lineage);
    fixture.request_payload(
        owner,
        LearningArtifactManifestV2 {
            artifact_id: id("artifact:ridge-generation-8"),
            kind: ArtifactKind::Policy,
            generation: candidate.head().generation(),
            provenance_mode: ProvenanceModeV1::DatasetDerived,
            source_dataset_digests: vec![source().dataset_digest],
            lineage_digests,
            predecessor_ids: Vec::new(),
            rollback_predecessor: None,
            bytes_digest: Digest32::of_bytes(&payload),
            encoded_size_bytes: payload.len() as u64,
            training_code_digest: digest("fixture:code"),
            runtime_tuple_digest: digest("fixture:runtime"),
            device_profile_digest: digest("fixture:host"),
            objective_class_digest: contract.objective_digest,
            compatibility_digest: contract.digest().fixture(),
            schema_profile_digest: cell_head_ridge_payload_schema_v1(),
            normalization_digest: contract.normalization_digest,
            producer_id: id("fixture:producer"),
            created_at: 50,
            expires_at: 500,
        },
        payload,
    )
}

pub struct Echo;
impl SharedEncoderDriver for Echo {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

pub fn batch(head: &CellHeadV1) -> SharedFeatureBatchV1 {
    let mut owner =
        SharedEncoderOwnerV1::new(head.encoder_digest(), head.generation(), Echo).fixture();
    let input = vec![Q / 2];
    owner
        .encode_for_cells(
            &SharedEncoderRequestV1 {
                request_id: id("request:cold-predict"),
                generation: head.generation(),
                encoder_digest: head.encoder_digest(),
                input_digest: canonical_shared_encoder_input_digest_v1(&input),
                input_features_q24: input,
            },
            std::slice::from_ref(head.cell_id()),
        )
        .fixture()
}

pub fn withdraw(owner: &mut LearningArtifactOwnerService) {
    let mut withdrawals = owner.withdrawal_registry().clone();
    withdrawals
        .append(DatasetWithdrawalNoticeV1 {
            notice_id: id("fixture:withdraw"),
            dataset_digest: source().dataset_digest,
            source_tombstone_digest: digest("fixture:tombstone"),
            authority_id: id("fixture:dataset-owner"),
            credential_chain_digest: digest("fixture:credential"),
            signing_key_digest: digest("fixture:key"),
            authority_epoch: 1,
            issued_at: 51,
        })
        .fixture();
    owner.install_withdrawal_frontier(withdrawals).fixture();
}
