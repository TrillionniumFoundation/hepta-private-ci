use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

use crate::trajectory_head::tests::Echo;
use crate::trajectory_head::tests::Fixture;
use crate::trajectory_head::tests::Q;
use crate::trajectory_head::tests::digest;
use crate::trajectory_head::tests::fixture;
use crate::trajectory_head::tests::id;
use crate::trajectory_head::tests::must;
use crate::trajectory_head_mcp::tests::mcp_fixture;
use crate::*;

fn campaign(value: &Fixture, name: &str) -> AnchoredCellHeadCampaignV1 {
    must(AnchoredCellHeadCampaignV1::new(
        id(name),
        value.head.clone(),
        CellHeadLearningDeclarationV1 {
            semantic_owner_record_digest: digest("fixture:semantic-owner"),
            source_head_digest: value.head.head_digest(),
            contract: value.contract.clone(),
        },
        Q,
        AnchoredHeadCampaignLimitsV1 {
            maximum_partitions: 8,
            maximum_anchor_delta_l2_q24: 8 * Q as u64,
            maximum_step_delta_l2_q24: 16 * Q as u64,
        },
    ))
}

fn observed<'a>(
    value: &'a Fixture,
    campaign: &'a AnchoredCellHeadCampaignV1,
) -> TrajectoryCampaignObservationV1<'a> {
    TrajectoryCampaignObservationV1 {
        observation: value.observed(),
        campaign,
        current_head: campaign.head(),
        expected_campaign_digest: campaign.digest(),
    }
}

fn reencode(value: &mut Fixture, head: &CellHeadV1) {
    let input = value.features.feature_vector_q24().to_vec();
    let mut owner = must(SharedEncoderOwnerV1::new(
        head.encoder_digest(),
        head.generation(),
        Echo,
    ));
    value.features = must(owner.encode_for_cells(
        &SharedEncoderRequestV1 {
            request_id: id("encoder:campaign-current"),
            generation: head.generation(),
            encoder_digest: head.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&input),
            input_features_q24: input,
        },
        &[head.cell_id().clone(), id("cell:unrelated")],
    ));
    value.projection.input_digest = value.features.input_digest();
    value.projection.feature_digest = value.features.feature_digest();
}

fn add(
    campaign: &AnchoredCellHeadCampaignV1,
    batch: &TrajectoryHeadBatchV1,
    name: &str,
) -> AnchoredCellHeadCampaignV1 {
    let partition = must(HeadStatisticsPartitionV1::new(
        id(name),
        batch.digest(),
        batch.statistics().clone(),
    ));
    must(campaign.revise(campaign.digest(), &[], &[partition]))
}

#[test]
fn campaign_trajectory_real_encoder_advances_while_observation_contract_stays_fixed() {
    let first = fixture("campaign-first", Q, "left");
    let initial = campaign(&first, "campaign:continuation");
    let first_sample = must(TrajectoryHeadSampleV1::from_campaign_native(
        &observed(&first, &initial),
        &first.record,
    ));
    let first_batch = must(TrajectoryHeadBatchV1::from_samples(
        &first.contract,
        std::slice::from_ref(&first_sample),
    ));
    let current = add(&initial, &first_batch, "partition:first");
    let (mut next_mcp, request, response) = mcp_fixture("campaign-next-mcp", -Q);
    reencode(&mut next_mcp, current.head());
    let evaluated = must(current.head().evaluate(&next_mcp.features));
    assert_eq!(evaluated.head_digest, current.head().head_digest());
    assert_eq!(
        TrajectoryHeadSampleV1::from_mcp(&next_mcp.observed(), &request, &response),
        Err(TrajectoryHeadErrorV1::ProjectionMismatch)
    );
    let mcp_sample = must(TrajectoryHeadSampleV1::from_campaign_mcp(
        &observed(&next_mcp, &current),
        &request,
        &response,
    ));
    let mut next_native = fixture("campaign-next-native", Q / 2, "left");
    reencode(&mut next_native, current.head());
    assert_eq!(
        TrajectoryHeadSampleV1::from_native(&next_native.observed(), &next_native.record),
        Err(TrajectoryHeadErrorV1::ProjectionMismatch)
    );
    let native_sample = must(TrajectoryHeadSampleV1::from_campaign_native(
        &observed(&next_native, &current),
        &next_native.record,
    ));
    let next_batch = must(TrajectoryHeadBatchV1::from_samples(
        &first.contract,
        &[mcp_sample.clone(), native_sample.clone()],
    ));
    let next = add(&current, &next_batch, "partition:next");
    let joined = must(TrajectoryHeadBatchV1::from_samples(
        &first.contract,
        &[first_sample, mcp_sample, native_sample],
    ));
    assert_eq!(next.window().statistics(), Some(joined.statistics()));
    assert_eq!(next.anchor_declaration(), initial.anchor_declaration());
    assert_eq!(next.head().generation(), must(Generation::new(9)));
    assert_eq!(next_mcp.features.generation(), current.head().generation());
    assert_eq!(next_mcp.contract, first.contract);
}

#[test]
fn campaign_trajectory_rejects_stale_campaign_head_contract_and_projection() {
    let first = fixture("campaign-bindings-first", Q, "left");
    let initial = campaign(&first, "campaign:bindings");
    let batch = must(TrajectoryHeadBatchV1::from_samples(
        &first.contract,
        &[first.sample()],
    ));
    let current = add(&initial, &batch, "partition:first");
    let (mut value, request, response) = mcp_fixture("campaign-bindings-next", Q);
    assert_eq!(
        TrajectoryHeadSampleV1::from_campaign_mcp(&observed(&value, &current), &request, &response),
        Err(TrajectoryHeadErrorV1::ProjectionMismatch)
    );
    reencode(&mut value, current.head());
    let mut stale = observed(&value, &current);
    stale.expected_campaign_digest = initial.digest();
    assert_eq!(
        TrajectoryHeadSampleV1::from_campaign_mcp(&stale, &request, &response),
        Err(TrajectoryHeadErrorV1::ContractMismatch)
    );
    let mut wrong_head = observed(&value, &current);
    wrong_head.current_head = initial.head();
    assert_eq!(
        TrajectoryHeadSampleV1::from_campaign_mcp(&wrong_head, &request, &response),
        Err(TrajectoryHeadErrorV1::ContractMismatch)
    );
    let other = fixture("campaign-other-head", Q, "right");
    let other_batch = must(TrajectoryHeadBatchV1::from_samples(
        &other.contract,
        &[other.sample()],
    ));
    let other_head = add(&initial, &other_batch, "partition:other");
    assert_eq!(other_head.head().generation(), current.head().generation());
    let mut wrong_parameters = observed(&value, &current);
    wrong_parameters.current_head = other_head.head();
    assert_eq!(
        TrajectoryHeadSampleV1::from_campaign_mcp(&wrong_parameters, &request, &response),
        Err(TrajectoryHeadErrorV1::ContractMismatch)
    );
    value.contract.normalization_digest = digest("different-normalization");
    assert_eq!(
        TrajectoryHeadSampleV1::from_campaign_mcp(&observed(&value, &current), &request, &response),
        Err(TrajectoryHeadErrorV1::ContractMismatch)
    );
    value.contract = first.contract;
    value.projection.feature_digest = digest("stale-features");
    assert_eq!(
        TrajectoryHeadSampleV1::from_campaign_mcp(&observed(&value, &current), &request, &response),
        Err(TrajectoryHeadErrorV1::ProjectionMismatch)
    );
    value.projection.feature_digest = value.features.feature_digest();
    let another_cell = id("cell:unrelated");
    let mut wrong_cell = observed(&value, &current);
    wrong_cell.observation.cell_id = &another_cell;
    assert_eq!(
        TrajectoryHeadSampleV1::from_campaign_mcp(&wrong_cell, &request, &response),
        Err(TrajectoryHeadErrorV1::ContractMismatch)
    );
}

#[test]
fn campaign_trajectory_provenance_binds_context_without_recounting_occurrences() {
    let mut value = fixture("campaign-same-occurrence", Q, "left");
    let legacy = value.sample();
    let a = campaign(&value, "campaign:a");
    let b = campaign(&value, "campaign:b");
    let from_a = must(TrajectoryHeadSampleV1::from_campaign_native(
        &observed(&value, &a),
        &value.record,
    ));
    let from_b = must(TrajectoryHeadSampleV1::from_campaign_native(
        &observed(&value, &b),
        &value.record,
    ));
    assert_eq!(legacy.provenance().sample_id, from_a.provenance().sample_id);
    assert_eq!(from_a.provenance().sample_id, from_b.provenance().sample_id);
    assert_ne!(
        legacy.provenance().projection_digest,
        from_a.provenance().projection_digest
    );
    assert_ne!(
        from_a.provenance().projection_digest,
        from_b.provenance().projection_digest
    );
    let first = must(TrajectoryHeadBatchV1::from_samples(
        &value.contract,
        &[from_a.clone()],
    ));
    let current = add(&a, &first, "partition:first");
    reencode(&mut value, current.head());
    let advanced = must(TrajectoryHeadSampleV1::from_campaign_native(
        &observed(&value, &current),
        &value.record,
    ));
    assert_eq!(
        from_a.provenance().sample_id,
        advanced.provenance().sample_id
    );
    assert_ne!(
        from_a.provenance().projection_digest,
        advanced.provenance().projection_digest
    );
    let repeated = must(TrajectoryHeadBatchV1::from_samples(
        &value.contract,
        &[advanced],
    ));
    assert_eq!(first.statistics(), repeated.statistics());
    let partition = must(HeadStatisticsPartitionV1::new(
        id("partition:repeated"),
        repeated.digest(),
        repeated.statistics().clone(),
    ));
    assert_eq!(
        current.revise(current.digest(), &[], &[partition]),
        Err(AnchoredHeadCampaignErrorV1::Window(
            HeadStatisticsWindowErrorV1::Statistics(HeadLearningErrorV1::DuplicateSample)
        ))
    );
}

#[test]
fn campaign_trajectory_uses_the_same_mcp_wire_failures_as_the_fixed_entry() {
    let (mut value, request, _) = mcp_fixture("campaign-wire", Q);
    let current = campaign(&value, "campaign:wire");
    for (response, expected) in [
        (
            r#"{"jsonrpc":"2.0","id":7,"error":{"code":-32602,"message":"bad"}}"#,
            TrajectoryHeadErrorV1::RpcError,
        ),
        (
            r#"{"jsonrpc":"2.0","id":7,"result":{"resultType":"complete","content":[],"isError":true}}"#,
            TrajectoryHeadErrorV1::ToolError,
        ),
        (
            r#"{"jsonrpc":"2.0","id":7,"result":{"resultType":"input_required","content":[]}}"#,
            TrajectoryHeadErrorV1::IncompleteResult,
        ),
        (
            r#"{"jsonrpc":"2.0","id":"7","result":{"resultType":"complete","content":[]}}"#,
            TrajectoryHeadErrorV1::InvalidWire,
        ),
        (
            r#"{"jsonrpc":"2.0","id":7,"result":{"resultType":"complete","content":[],"isError":false,"isError":true}}"#,
            TrajectoryHeadErrorV1::InvalidWire,
        ),
    ] {
        value.projection.source_record_digest =
            must(trajectory_mcp_exchange_digest_v1(&request, response));
        assert_eq!(
            TrajectoryHeadSampleV1::from_mcp(&value.observed(), &request, response),
            Err(expected)
        );
        assert_eq!(
            TrajectoryHeadSampleV1::from_campaign_mcp(
                &observed(&value, &current),
                &request,
                response
            ),
            Err(expected)
        );
    }
}

#[test]
fn campaign_trajectory_uses_the_same_native_source_checks_as_the_fixed_entry() {
    let mut value = fixture("campaign-native-source", Q, "left");
    let current = campaign(&value, "campaign:native-source");
    value.record.cancel_requested = true;
    assert_eq!(
        TrajectoryHeadSampleV1::from_native(&value.observed(), &value.record),
        Err(TrajectoryHeadErrorV1::IncompleteNative)
    );
    assert_eq!(
        TrajectoryHeadSampleV1::from_campaign_native(&observed(&value, &current), &value.record),
        Err(TrajectoryHeadErrorV1::IncompleteNative)
    );
    value.record.cancel_requested = false;
    value.source.teacher_provider = id("provider:unrelated");
    assert_eq!(
        TrajectoryHeadSampleV1::from_native(&value.observed(), &value.record),
        Err(TrajectoryHeadErrorV1::SourceBindingMismatch)
    );
    assert_eq!(
        TrajectoryHeadSampleV1::from_campaign_native(&observed(&value, &current), &value.record),
        Err(TrajectoryHeadErrorV1::SourceBindingMismatch)
    );
}
