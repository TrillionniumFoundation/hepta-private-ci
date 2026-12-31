//! Real external capture, source grant, physical matrices, dual candidate,
//! publication and actual owner preparation. Calibration values are fixtures.
use codex_hepta_agentd::*;
use codex_hepta_infer_worker_host::{ExternalMcpCellObservationV1, ExternalMcpCellProposalV1,
    ExternalMcpCellReplayV1};
use codex_hepta_learning_artifacts::SignedArtifactSelectionV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_neuron::{CellDefinitionAdoptionV1, CellStateOwnerV1, NeuronCalibrationProfileV1};
use codex_hepta_types::Digest32;
use crate::{TestResult, external_live, external_publication, final_use};
use crate::cell_support::{digest, id};
use crate::external_publication::PublishedObservedHead;
use crate::q24_artifacts::Q24Artifacts;
use crate::q24_learning::CurrentLearning;
use crate::q24_publication::{LIVE_MS, milliseconds};
use crate::state_support::{NativeCellState, PARAMETER_SCOPE};

pub struct AdoptionFixture {
    pub fixture: Q24Artifacts,
    pub state: NativeCellState,
    pub observed: ExternalMcpCellObservationV1,
    pub proposal: ExternalMcpCellProposalV1,
    pub published: PublishedObservedHead,
    pub predecessor: LoadedPublishedCellHeadV1,
    pub original_grant: SharedExperienceUseV1,
    pub training_source_binding: Digest32,
    pub selection: SignedArtifactSelectionV1,
    pub plan: PreparedPublishedCellHeadAdoptionV1,
    pub transition: CellDefinitionAdoptionV1,
}

impl AdoptionFixture {
    pub async fn prepare(live: &mut external_live::ExternalLive) -> TestResult<Self> {
        let original = live.capture().await?;
        let (replay, original_grant) = live.grant(&original, PARAMETER_SCOPE).await?;
        let training_source_binding = replay.binding_digest();
        let bound = ExternalMcpCellReplayV1::from_replay(replay, &live.store,
            live.profile(PARAMETER_SCOPE, "native_projection")?).await?;
        let mut fixture = Q24Artifacts::new(/*width*/ 1024)?;
        let mut learning = CurrentLearning::load(&mut fixture)?;
        let state = NativeCellState::from_current(fixture.candidate.head(),
            fixture.bundles.current().ok_or("actual bundle missing")?, learning.contract.normalization_digest,
            &live.consumer)?;
        let mut loaded = fixture.load()?;
        let mut host = CellHeadObservationHostV1::new_dual_q24(&fixture.artifacts, &fixture.bundles,
            (&mut learning.head, &mut learning.semantics), (&fixture.selector.verifier, &learning.selection),
            state.config(&live.consumer))?;
        let contract = host.current_contract()?;
        let session = loaded.session(&fixture.artifacts, &fixture.bundles, &mut fixture.head,
            NativeQ24EncoderSelectionsV1 {
                base: (&fixture.selector.verifier, &fixture.base_selection),
                adapter: (&fixture.selector.verifier, &fixture.adapter_selection),
            });
        let encoder = bound.prepare_q24_encoder(&live.store, session, final_use::runtime()?,
            final_use::context(milliseconds()? + 60_000)).await?;
        let physical_plan = encoder.plan().clone();
        let mut issuer = final_use::Issuer::new(contract.generation, /*authorized*/ true)?;
        let signed = issuer.signed(&physical_plan, milliseconds()? + 30_000)?;
        let mut encoder = encoder.into_shared_encoder(&mut issuer.worker, &signed)?;
        let observed = bound.observe_cell_head(&live.store, &mut encoder, &contract, &state.scope.cell_id).await?;
        let request = state.request(observed.trajectories().digest(), observed.source_bytes())?;
        let proposal = observed.propose(&live.store, &mut host, &state.definition, &state.owner, &request).await?;
        let prepared = proposal.prepared().ok_or("actual dual-gated candidate missing")?.clone();
        assert!(prepared.q24_objective_change().ok_or("represented gate missing")?.is_strict_decrease());
        assert!(prepared.runtime_objective_change().ok_or("actual output gate missing")?.is_strict_decrease());
        let driver = encoder.into_driver();
        std::assert_eq!(driver.work().projection_invocations, 2);
        std::assert_eq!(driver.work().authorized_backend_entries, 1);
        std::assert_eq!(driver.execution_receipt().ok_or("actual physical ACK missing")?.plan_digest, physical_plan.digest());
        drop(driver);
        drop(host);
        issuer.readback(physical_plan.digest(), /*expected_sequence*/ 2)?;
        let mut predecessor = learning.head;
        let mut published = external_publication::publish_and_readback(&mut fixture, live,
            &proposal, observed.features()).await?;
        let now = milliseconds()?;
        let selection = fixture.selector.sign(&fixture.artifacts,
            &published.manifest.manifest.artifact_id, now, now + LIVE_MS);
        let plan = PreparedPublishedCellHeadAdoptionV1::prepare(&fixture.artifacts, &fixture.bundles,
            (&mut predecessor, &mut published.head), (&fixture.selector.verifier, &selection), &prepared,
            CellHeadAdoptionIdsV1 {
                operation_id: id("fixture:adopt-external-head"), bundle_id: id("fixture:external-adopted-bundle"),
                child_id: id("fixture:external-adopted-child"), manifest_id: id("fixture:external-adopted-manifest"),
            })?;
        let head = prepared.candidate().head();
        let mut successor = state.definition.clone();
        successor.bundle_digest = plan.successor_bundle().bundle_digest;
        successor.state_schema_digest = plan.successor_bundle().state_schema_digest;
        successor.native.generation = head.generation();
        successor.native.model_digest = head.head_digest();
        successor.runtime.generation = head.generation();
        successor.runtime.head_digest = head.head_digest();
        successor.runtime.weights_digest = head.head_digest();
        successor.runtime.model_manifest_digest = published.manifest.manifest_digest;
        successor.runtime.native_config_digest = successor.native.digest()?;
        // Actual definition admission is explicit; these copied fixture numbers
        // do not constitute new calibration or model-quality evidence.
        successor.runtime.calibration = NeuronCalibrationProfileV1 {
            generation: head.generation(), calibration_artifact_digest: digest("fixture:external-successor-calibration"),
            ood_artifact_digest: digest("fixture:external-successor-ood"),
            ..state.definition.runtime.calibration.clone()
        };
        successor.semantic_digest()?;
        let transition = CellDefinitionAdoptionV1 {
            operation_id: id("fixture:adopt-external-head"), expected: state.owner.snapshot(&state.scope)?,
            predecessor: state.definition.clone(), successor,
        };
        Ok(Self { fixture, state, observed, proposal, published, predecessor, original_grant,
            training_source_binding, selection, plan, transition })
    }
}
