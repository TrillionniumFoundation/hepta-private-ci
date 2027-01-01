//! Actual signed UpdateCandidates -> original append/anchor -> retained context
//! -> the root's exact non-authorizing bias materializer. Synthetic qualification
//! inputs do not constitute production efficacy, publication, selection or adoption.

use codex_hepta_infer_worker_host::ParameterMaterializationInputV1;
use codex_hepta_infer_worker_host::SequenceHeadBiasMaterializerV1;
use codex_hepta_infer_worker_host::materialize_parameter_candidate_v1;
use codex_hepta_infer_worker_host::model_worker::SequenceCellHeadV3;
use codex_hepta_intelligence::ParameterPlasticityDispositionV1;
use codex_hepta_intelligence::ParameterPlasticityProductErrorV1;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_plasticity::ParameterCandidateKindV2;
use codex_hepta_plasticity::ParameterProposalV2;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

use super::native;
use super::publication;
use super::support;
use crate::AgentdPlasticityHostErrorV1;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::shared_terminal_runtime::SharedTerminalRuntimeOwnerV1;

#[cfg(target_os = "linux")]
#[path = "shared_terminal_parameter_adoption_tests.rs"]
mod adoption_tests;
#[path = "shared_terminal_parameter_artifact_read_tests.rs"]
mod artifact_read_tests;
#[path = "shared_terminal_parameter_update_cohort.rs"]
mod cohort;
#[path = "shared_terminal_parameter_update_evaluation.rs"]
mod evaluation;
#[path = "shared_terminal_parameter_update_head.rs"]
mod head;
#[path = "shared_terminal_parameter_update_source.rs"]
mod source;

#[cfg_attr(not(target_os = "linux"), allow(dead_code))]
struct NativeUpdateCase {
    root: tempfile::TempDir,
    fixture: native::Fixture,
    baseline: publication::PublishedContextArtifact,
    proposal: ParameterProposalV2,
    payload: Vec<u8>,
    output_generation: Generation,
}

#[tokio::test]
async fn signed_native_update_retains_cell_admission_and_materializes_exact_evaluated_bias_bytes() {
    let _case = materialized_case().await;
}

// Shared synthetic qualification factory. Every original V1 assertion remains
// here; later stages add actual publication/selection/worker boundaries.
async fn materialized_case() -> NativeUpdateCase {
    let (root, mut fixture, deferred) = support::bootstrap().await;
    let baseline_head = head::baseline();
    let baseline_bytes = baseline_head.to_canonical_bytes_v1();
    assert_eq!(baseline_head.digest(), Digest32::of_bytes(&baseline_bytes));
    let baseline = publication::publish(
        &mut fixture,
        "artifact:baseline",
        ArtifactKind::Model,
        baseline_bytes.clone(),
        /*registry_generation*/ 1,
    );
    let source::UpdateSources {
        input,
        resolver,
        action,
    } = source::build(&mut fixture, &baseline, &baseline_head);
    let candidate = input
        .generated
        .candidates
        .iter()
        .find(|candidate| candidate.kind == ParameterCandidateKindV2::Update)
        .expect("actual V3 update candidate");
    let candidate_id = candidate.candidate_id.clone();
    let delta = candidate.parameter_deltas[0].delta;
    assert_eq!(delta.raw(), 512);
    // Evaluation necessarily precedes proposal admission. Generate its payload
    // with the original pure exact transform, then require the post-admission
    // materializer to reproduce these exact evaluated bytes.
    let evaluated_head = baseline_head
        .materialize_bias_delta_q32_v1(delta)
        .expect("exact original pre-evaluation numerical transform");
    let evaluated_bytes = evaluated_head.to_canonical_bytes_v1();
    let evaluated = evaluation::evaluate(
        &fixture,
        &input,
        &candidate_id,
        &baseline_bytes,
        &evaluated_bytes,
    );
    assert_eq!(
        (
            head::score(&baseline_head, &[0, 0]),
            head::score(&evaluated_head, &[0, 0])
        ),
        (0, 2),
    );
    support::install(&deferred, resolver);
    let request = support::signed_request_from_input(
        &fixture,
        input,
        &deferred,
        "proposal:native-exact-bias-update",
        vec![evaluated.admission],
    );
    assert_eq!(
        request.admission.selected_artifact_digest,
        action.weights_digest()
    );
    assert_eq!(
        request.admission.eligibility_digest,
        action.eligibility_digest()
    );
    assert!(request.no_change_attestation.is_none());
    let ledger_before = fixture
        .learning
        .with_writer(|writer| writer.snapshot())
        .expect("original learning owner")
        .expect("actual ledger snapshot");
    let registry_before = fixture
        .owner
        .as_ref()
        .expect("owner")
        .artifacts
        .registry()
        .snapshot();
    let proposal_bytes_before = std::fs::read(root.path().join("proposal.registry"))
        .expect("actual proposal journal before admission");
    let anchor_bytes_before = std::fs::read(root.path().join("proposal.anchor"))
        .expect("actual independent proposal anchor before admission");

    // A structurally valid generated update without its actual independent
    // evaluation must fail before append, anchor or retained-context insertion.
    let mut missing_evaluation = request.clone();
    missing_evaluation.evaluations.clear();
    let owner = fixture.owner.as_mut().expect("original native owner");
    let refused = owner
        .execute(
            Request::ProposeParameter {
                request: Box::new(missing_evaluation),
            },
            &fixture.state,
            &fixture.cancellation,
        )
        .await;
    assert!(matches!(
        refused,
        Err(Error::Parameter(AgentdPlasticityHostErrorV1::Product(
            ParameterPlasticityProductErrorV1::MissingEvaluation(_)
        )))
    ));
    assert_eq!(
        std::fs::read(root.path().join("proposal.registry")).expect("journal"),
        proposal_bytes_before
    );
    assert_eq!(
        std::fs::read(root.path().join("proposal.anchor")).expect("anchor"),
        anchor_bytes_before
    );

    let reply = owner
        .execute(
            Request::ProposeParameter {
                request: Box::new(request.clone()),
            },
            &fixture.state,
            &fixture.cancellation,
        )
        .await
        .expect("original native owner verifies all sources, roles and evaluation");
    let Reply::ParameterProposal(receipt) = owner
        .finish_reply(reply, &fixture.state, &fixture.cancellation)
        .expect("original post-transaction lifecycle check")
    else {
        panic!("expected actual parameter proposal");
    };
    assert_eq!(
        receipt.disposition,
        ParameterPlasticityDispositionV1::UpdateCandidates
    );
    let parameter_owner = owner
        .parameter_plasticity
        .as_ref()
        .expect("original parameter owner");
    assert_eq!(
        parameter_owner
            .get_v2(
                &receipt.proposal.proposal_id,
                receipt.proposal.proposal_digest
            )
            .expect("actual independently anchored proposal read"),
        Some(&receipt.proposal),
    );
    assert_eq!(
        parameter_owner.anchor.anchor(),
        Some(receipt.committed_registry_anchor)
    );

    let output = fixture
        .learning
        .with_writer(|writer| {
            SharedTerminalRuntimeOwnerV1::require_admission(&fixture.state, &fixture.cancellation)
                .expect("original lifecycle gate before retained-context consumption");
            parameter_owner
                .with_current_parameter_context(
                    &receipt.proposal.proposal_id,
                    receipt.proposal.proposal_digest,
                    &owner.artifacts,
                    writer,
                    support::clock,
                    |proposal, admission, selected_manifest, now| {
                        assert_eq!(proposal, &receipt.proposal);
                        assert_eq!(admission, &request.admission);
                        assert_eq!(selected_manifest, &baseline.projection);
                        owner
                            .artifacts
                            .with_current_published_artifact_v1(
                                selected_manifest,
                                admission.artifact_registry_head_digest,
                                /*maximum_payload_bytes*/ 16_764,
                                || Ok(native::owners::now_ms().expect("actual owner read clock")),
                                |full, payload, checked_at| {
                                    assert!(checked_at >= now);
                                    assert_eq!(
                                        full,
                                        &baseline.request.admission.validated_manifest
                                    );
                                    assert_eq!(payload, baseline.request.payload);
                                    let materialization = ParameterMaterializationInputV1::new(
                                        proposal,
                                        receipt.proposal.proposal_digest,
                                        &candidate_id,
                                        selected_manifest,
                                        full,
                                        payload,
                                        checked_at,
                                    )
                                    .expect("root complete proposal/manifest/content verifier");
                                    materialize_parameter_candidate_v1(
                                        &SequenceHeadBiasMaterializerV1::new(native::id("cell")),
                                        materialization,
                                    )
                                    .expect(
                                        "actual host adapter recomputes the whole-head denominator",
                                    )
                                },
                            )
                            .expect(
                                "original full V2 sidecar and exact payload under retained CURRENT",
                            )
                    },
                )
                .expect("original context, live verifier, CURRENT and frontiers revalidated")
        })
        .expect("original synchronized native ledger owner");

    let split = baseline_bytes.len() - 8;
    assert_eq!(output.payload(), evaluated_bytes);
    assert_eq!(&output.payload()[..split], &baseline_bytes[..split]);
    assert_eq!(&output.payload()[split..], &2_i64.to_be_bytes());
    let decoded = SequenceCellHeadV3::from_canonical_bytes_v1(output.payload())
        .expect("actual canonical consumer accepts materialized bytes");
    assert_eq!(decoded, evaluated_head);
    assert_eq!(head::score(&decoded, &[0, 0]), 2);
    assert_eq!(
        (
            output.receipt().proposal_digest(),
            output.receipt().candidate_id(),
            output.receipt().baseline_content_digest(),
            output.receipt().baseline_manifest_digest(),
            output.receipt().output_digest(),
            output.receipt().output_generation(),
            output.receipt().authority(),
        ),
        (
            receipt.proposal.proposal_digest,
            &candidate_id,
            baseline_head.digest(),
            baseline
                .request
                .admission
                .validated_manifest
                .manifest_digest,
            decoded.digest(),
            Generation::new(/*value*/ 2).expect("candidate generation"),
            AuthorityPosture::DENY_ALL,
        ),
    );
    assert_eq!(evaluated.temporal.holdout.sequence, 1);
    assert_eq!(owner.artifacts.registry().snapshot(), registry_before);
    assert_eq!(
        fixture
            .learning
            .with_writer(|writer| writer.snapshot())
            .expect("original learning owner")
            .expect("snapshot"),
        ledger_before,
    );
    NativeUpdateCase {
        root,
        fixture,
        baseline,
        proposal: receipt.proposal,
        payload: output.payload().to_vec(),
        output_generation: output.receipt().output_generation(),
    }
}
