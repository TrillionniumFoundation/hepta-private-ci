//! Real source -> two matrices -> dual update -> durable publication preparation.
//! Successor runtime/calibration values below are explicit numeric fixtures,
//! never independent quality evidence or a production-ready declaration.
use codex_hepta_agentd::*;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_learning_artifacts::SignedArtifactSelectionV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_neuron::{CellDefinitionAdoptionV1, CellStateOwnerV1, NeuronCalibrationProfileV1};
use crate::{TestResult, final_use, live, observed_publication};
use crate::cell_support::{digest, id};
use crate::observed_publication::PublishedObservedHead;
use crate::q24_artifacts::Q24Artifacts;
use crate::q24_learning::CurrentLearning;
use crate::q24_publication::{LIVE_MS, milliseconds};
use crate::state_support::{NativeCellState, PARAMETER_SCOPE};

pub struct AdoptionFixture {
    pub fixture: Q24Artifacts,
    pub state: NativeCellState,
    pub observed: NativeReplayCellObservationV1,
    pub proposal: NativeReplayCellProposalV1,
    pub published: PublishedObservedHead,
    pub predecessor: LoadedPublishedCellHeadV1,
    pub original_grant: SharedExperienceUseV1,
    pub original_profile: NativeCellReplayProfileV1,
    pub selection: SignedArtifactSelectionV1,
    pub plan: PreparedPublishedCellHeadAdoptionV1,
    pub transition: CellDefinitionAdoptionV1,
}

impl AdoptionFixture {
    pub async fn prepare(live: &live::Live, runtime: &NativeQ24EncoderRuntimeV1) -> TestResult<Self> {
        let (replay, original_grant, original_profile) =
            live.grant(PARAMETER_SCOPE, live::seconds()? + 3600).await?;
        let mut fixture = Q24Artifacts::new(/*width*/ 1024)?;
        let mut learning = CurrentLearning::load(&mut fixture)?;
        let state = NativeCellState::from_current(fixture.candidate.head(),
            fixture.bundles.current().ok_or("current bundle")?, learning.contract.normalization_digest,
            &live.consumer)?;
        let mut loaded = fixture.load()?;
        let mut host = CellHeadObservationHostV1::new_dual_q24(
            &fixture.artifacts, &fixture.bundles, (&mut learning.head, &mut learning.semantics),
            (&fixture.selector.verifier, &learning.selection), state.config(&live.consumer),
        )?;
        let contract = host.current_contract()?;
        let session = loaded.session(&fixture.artifacts, &fixture.bundles, &mut fixture.head,
            NativeQ24EncoderSelectionsV1 {
                base: (&fixture.selector.verifier, &fixture.base_selection),
                adapter: (&fixture.selector.verifier, &fixture.adapter_selection),
            });
        let prepared_encoder = replay.prepare_native_q24_encoder(
            &live.store, &live.control, &original_profile, session, runtime.clone(),
            final_use::context(milliseconds()? + 60_000),
        ).await?;
        let physical_plan = prepared_encoder.plan().clone();
        let mut issuer = final_use::Issuer::new(contract.generation, /*authorized*/ true)?;
        let signed = issuer.signed(&physical_plan, milliseconds()? + 30_000)?;
        let mut encoder = prepared_encoder.into_shared_encoder(&mut issuer.worker, &signed)?;
        let observed = replay.observe_cell_head(&live.store, &live.control, &original_profile, &mut encoder,
            NativeCellObservationTargetV1 { contract: &contract, cell_id: &state.scope.cell_id }).await?;
        let request = state.request(observed.trajectories().digest(), observed.source_bytes())?;
        let proposal = observed.propose(&live.store, &mut host, &state.definition, &state.owner, &request).await?;
        let prepared = proposal.prepared().ok_or("dual update did not retain candidate")?.clone();
        assert!(prepared.q24_objective_change().ok_or("represented gate")?.is_strict_decrease());
        assert!(prepared.runtime_objective_change().ok_or("actual output gate")?.is_strict_decrease());
        let driver = encoder.into_driver();
        std::assert_eq!(driver.work().projection_invocations, 2);
        std::assert_eq!(driver.weight_binding().base_payload_digest(), fixture.base.payload_digest());
        std::assert_eq!(driver.weight_binding().adapter_payload_digest(), fixture.adapter.payload_digest());
        assert!(driver.execution_receipt().is_some());
        drop(driver);
        drop(host);
        let mut predecessor = learning.head;
        issuer.readback(physical_plan.digest(), /*expected_sequence*/ 2)?;
        let mut published = observed_publication::publish_and_readback(
            &mut fixture, live, &proposal, observed.features(),
        ).await?;
        let now = milliseconds()?;
        let selection = fixture.selector.sign(&fixture.artifacts,
            &published.manifest.manifest.artifact_id, now, now + LIVE_MS);
        let plan = PreparedPublishedCellHeadAdoptionV1::prepare(
            &fixture.artifacts, &fixture.bundles, (&mut predecessor, &mut published.head),
            (&fixture.selector.verifier, &selection), &prepared,
            CellHeadAdoptionIdsV1 {
                operation_id: id("fixture:adopt-observed-head"), bundle_id: id("fixture:adopted-bundle"),
                child_id: id("fixture:adopted-child"), manifest_id: id("fixture:adopted-manifest"),
            },
        )?;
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
        // A declared test calibration for this exact generation. Reusing these
        // fixture numbers is not evaluation, score transfer or a quality grant.
        successor.runtime.calibration = NeuronCalibrationProfileV1 {
            generation: head.generation(),
            calibration_artifact_digest: digest("fixture:successor-calibration"),
            ood_artifact_digest: digest("fixture:successor-ood"),
            ..state.definition.runtime.calibration.clone()
        };
        successor.semantic_digest()?;
        let transition = CellDefinitionAdoptionV1 {
            operation_id: id("fixture:adopt-observed-head"), expected: state.owner.snapshot(&state.scope)?,
            predecessor: state.definition.clone(), successor,
        };
        Ok(Self { fixture, state, observed, proposal, published, predecessor, original_grant,
            original_profile, selection, plan, transition })
    }
}
