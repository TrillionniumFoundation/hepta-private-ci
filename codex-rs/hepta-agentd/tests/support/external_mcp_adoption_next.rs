//! A second actual ordinary request uses the installed generation and original
//! selected base/adapter. Counterfactual coefficients do not authorize old use.
use codex_hepta_agentd::LoadedPublishedCellHeadV1;
use codex_hepta_infer_worker_host::{ExternalMcpAdoptedCellHeadV1, ExternalMcpCellObservationV1,
    ExternalMcpCellReplayV1};
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_neuron::{CellHeadError, CellHeadOutputV1, CellHeadV1, SharedEncoderRequestV1,
    canonical_shared_encoder_input_digest_v1};
use codex_hepta_types::Digest32;
use crate::{TestResult, external_live, final_use};
use crate::cell_support::id;
use crate::external_adoption::AdoptionFixture;
use crate::q24_publication::{Q, milliseconds};

pub struct NextRequest {
    pub observed: ExternalMcpCellObservationV1,
    pub grant: SharedExperienceUseV1,
    pub request: SharedEncoderRequestV1,
    pub source_binding: Digest32,
    pub expected: CellHeadOutputV1,
}

pub async fn observe(live: &mut external_live::ExternalLive, case: &mut AdoptionFixture,
    adopted: &ExternalMcpAdoptedCellHeadV1, parameter_scope: &str) -> TestResult<NextRequest>
{
    let original = live.next_original().await?;
    let (replay, grant) = live.grant(&original, parameter_scope).await?;
    let source_binding = replay.binding_digest();
    let bound = ExternalMcpCellReplayV1::from_replay(replay, &live.store,
        live.profile(parameter_scope, "native_projection")?).await?;
    let previous = case.fixture.candidate.head().clone();
    std::assert_eq!(previous.head_digest(), case.transition.predecessor.runtime.head_digest);
    let candidate = case.proposal.prepared().ok_or("retained actual update missing")?.candidate().clone();
    let now = milliseconds()?;
    let files = case.fixture.publication.files_for_payload_at(&case.fixture.artifacts,
        &case.published.manifest.manifest.artifact_id, case.published.manifest.manifest.bytes_digest, now);
    case.fixture.head = LoadedPublishedCellHeadV1::load(&case.fixture.artifacts,
        files.0, files.1, case.published.manifest.clone(), &case.published.source, now)?;
    case.fixture.head_manifest = case.published.manifest.clone();
    case.fixture.candidate = candidate;
    case.fixture.renew_selections()?;
    let contract = case.fixture.contract()?;
    std::assert_eq!(contract.generation, case.transition.successor.runtime.generation);
    std::assert_eq!(case.fixture.bundles.current(), Some(adopted.receipt().successor_bundle()));
    let cell = case.state.scope.cell_id.clone();
    let input = original.request_payload().iter().map(|b| i64::from(*b) << 16).collect::<Vec<_>>();
    assert!(!input.is_empty() && input.len() < 1024);
    let base = case.fixture.base.payload_digest();
    let adapter = case.fixture.adapter.payload_digest();
    let mut loaded = case.fixture.load()?;
    let prepared = bound.prepare_q24_encoder(&live.store, case.fixture.session(&mut loaded),
        final_use::runtime()?, final_use::context(milliseconds()? + 60_000)).await?;
    let request = prepared.request().clone();
    std::assert_eq!(request.request_id, id("external-mcp.next-independent"));
    std::assert_eq!(request.input_features_q24, input);
    std::assert_eq!(request.input_digest, canonical_shared_encoder_input_digest_v1(&input));
    std::assert_eq!(request.generation, contract.generation);
    let plan = prepared.plan().clone();
    let mut issuer = final_use::Issuer::new(contract.generation, /*authorized*/ true)?;
    let signed = issuer.signed(&plan, milliseconds()? + 30_000)?;
    let mut encoder = prepared.into_shared_encoder(&mut issuer.worker, &signed)?;
    let observed = bound.observe_cell_head(&live.store, &mut encoder, &contract, &cell).await?;
    let base0 = (i128::from(Q / 8) * i128::from(Q)
        + input.iter().map(|x| i128::from(*x) * i128::from(Q / 1024)).sum::<i128>()) / i128::from(Q);
    let base1 = (i128::from(-Q / 16) * i128::from(Q)
        + i128::from(input[0]) * i128::from(Q / 2)) / i128::from(Q);
    let feature = i64::try_from((i128::from(Q / 16) * i128::from(Q)
        + base0 * i128::from(Q) + base1 * i128::from(Q / 2)) / i128::from(Q))?;
    std::assert_eq!(observed.features().features_for_cell(&cell), Some([feature].as_slice()));
    std::assert_eq!(observed.features().request_id(), &request.request_id);
    std::assert_ne!(observed.features().request_id(), case.observed.features().request_id());
    std::assert_ne!(observed.features().generation(), case.observed.features().generation());
    let driver = encoder.into_driver();
    std::assert_eq!((driver.work().authorized_backend_entries, driver.work().projection_invocations), (1, 2));
    std::assert_eq!(driver.weight_binding().base_payload_digest(), base);
    std::assert_eq!(driver.weight_binding().adapter_payload_digest(), adapter);
    std::assert_eq!(driver.execution_receipt().ok_or("actual next physical ACK missing")?.plan_digest, plan.digest());
    drop(driver);
    issuer.readback(plan.digest(), /*expected_sequence*/ 2)?;
    let expected = case.fixture.candidate.head().evaluate(observed.features())?;
    std::assert_eq!(previous.evaluate(observed.features()), Err(CellHeadError::GenerationMismatch));
    // Independent scalar affine sums with one signed truncation per output.
    // Old coefficients here are a numerical comparison, never an old-use API.
    let logits = |head: &CellHeadV1| -> TestResult<Vec<i64>> {
        std::assert_eq!(head.input_width(), 1);
        (0..head.action_width()).map(|row| {
            let numerator = i128::from(head.bias_q24()[row]) * i128::from(Q)
                + i128::from(head.weights_q24()[row]) * i128::from(feature);
            Ok(i64::try_from(numerator / i128::from(Q))?)
        }).collect()
    };
    let new_logits = logits(case.fixture.candidate.head())?;
    std::assert_eq!(expected.action_logits_q24.as_ref(), new_logits.as_slice());
    std::assert_ne!(logits(&previous)?, new_logits, "adopted numeric coefficients did not change the second input");
    Ok(NextRequest { observed, grant, request, source_binding, expected })
}
