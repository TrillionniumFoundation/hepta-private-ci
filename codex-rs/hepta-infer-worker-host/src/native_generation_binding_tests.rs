//! Finite test producer only: original Cell journals, Q24 Reader, NDU evaluator.
//! The constant test encoder is not a deployment mapping or neural quality claim.
use super::*;
use crate::native_app_server::*;
use codex_hepta_contracts::AgentId;
use codex_hepta_ndu::AxisDirection;
use codex_hepta_ndu::AxisLimit;
use codex_hepta_ndu::AxisValue;
use codex_hepta_ndu::ContributionSet;
use codex_hepta_ndu::FeasibilityPosture;
use codex_hepta_ndu::RequiredOrganSet;
use codex_hepta_ndu::UtilityContribution;
use codex_hepta_ndu::UtilityProfile;
use codex_hepta_ndu::legacy_evaluation_policy;
use codex_hepta_types::FixedQ32;
use pretty_assertions::assert_eq;
use serde_json::json;
use std::sync::Arc;
use std::time::Duration;
use tokio_util::sync::CancellationToken;

#[path = "native_generation_binding_async_tests.rs"]
mod async_cases;
#[path = "native_generation_binding_cases.rs"]
mod cases;

fn native_profile_data() -> serde_json::Value {
    json!({
        "schema_version":1,
        "fields":[
            {"name":"answer","required":true,"minimum_bytes":1,"maximum_bytes":128},
            {"name":"detail","required":false,"minimum_bytes":1,"maximum_bytes":128}
        ],
        "states":[
            {"field_mask":0,"emission":null,"refinements":[
                {"cost_units":1,"utility_charge":0.0,"instruction":"produce answer",
                 "outcomes":[{"probability":1.0,"next_state":1}]},
                {"cost_units":2,"utility_charge":0.0,"instruction":"produce answer and detail",
                 "outcomes":[{"probability":1.0,"next_state":2}]}
            ]},
            {"field_mask":1,"emission":{"utility":0.4,"cost_units":1,"instruction":"emit answer"},"refinements":[]},
            {"field_mask":3,"emission":{"utility":0.9,"cost_units":1,"instruction":"emit both"},"refinements":[]}
        ],
        "initial_state":0,"budget_units":3,"horizon":1,
        "utility":{"kind":"expected_value"},"maximum_output_bytes":1024
    })
}
fn native_profile() -> issuer::Result<NativeGenerationProfileV1> {
    NativeGenerationProfileV1::from_json(&serde_json::to_vec(&native_profile_data())?)
}
fn native_profile_v2() -> issuer::Result<NativeGenerationProfileV2> {
    NativeGenerationProfileV2::from_json(&serde_json::to_vec(&json!({
        "schema_version":2,"completion_mode":"seal_observed_native_candidate",
        "profile":native_profile_data()
    }))?)
}
fn native_admission(key: &str) -> NativeGenerationAdmissionV1 {
    NativeGenerationAdmissionV1 {
        session_id: 9,
        request: NativeAdmission {
            request_id: key.into(),
            maximum_in_flight: 1,
        },
    }
}
fn native_config(path: std::path::PathBuf, agent_id: AgentId) -> NativeWorkerConfig {
    NativeWorkerConfig {
        agentd_socket: path,
        agent_id,
        generation: 1,
        model: "mock-model".into(),
        timeout: Duration::from_secs(20),
    }
}
fn empty_config() -> NativeWorkerConfig {
    native_config(
        std::env::temp_dir().join("never-contact-native-provider.sock"),
        AgentId::parse("00000000-0000-4000-8000-000000000001").expect("agent"),
    )
}
fn initial_query(
    config: &NativeWorkerConfig,
    request: &str,
) -> issuer::Result<NativeGenerationStepQueryV1> {
    let profile = native_profile()?;
    NativeGenerationStepQueryV1::new(
        config,
        &profile,
        1,
        codex_hepta_ndu::GenerationExecutionDecisionV1 {
            before: codex_hepta_ndu::GenerationExecutionSnapshotV1 {
                session_id: 9,
                version: 0,
                state: 0,
                remaining_refinements: 1,
                remaining_units: 3,
                observation_digest: d("task"),
            },
            version: 1,
            action: GenerationActionV1::Refine(1),
            value: 0.9,
            cost_units: 2,
        },
        request.into(),
        "task",
        "",
        Some("fixed actual prompt"),
    )
}
fn native_source(principal: &StableId, input: Digest32, expiry: u64) -> SequenceReaderProviderV1 {
    let mut selected = identity(FeatureModalityV3::Text);
    selected.base.principal_id = principal.clone();
    selected.base.input_digest = input;
    provider(
        sequence(
            selected,
            vec![Q, 0, 0, Q],
            vec![1, 1],
            vec![FeatureCoordinatesV3::default(); 2],
            expiry,
        ),
        3,
    )
}
fn native_table(
    reader: &CellSequenceReaderV1<'_>,
    principal: &StableId,
) -> Vec<CellJournalPartitionV1> {
    let mut specs = table(reader);
    for row in &mut specs {
        row.scope.agent_id = principal.clone();
        row.scope.principal_digest = Digest32::of_parts(&[
            b"native-binding-fixture-subject",
            principal.as_str().as_bytes(),
        ]);
    }
    specs
}
fn native_policy(
    config: &NativeWorkerConfig,
    native_digest: Digest32,
) -> issuer::Result<NativeGenerationNduPolicyV1> {
    let principal = id(&config.agent_id.to_string());
    let base = native_source(&principal, d("pending complete input"), unix_ms()? + 60_000);
    let reader = CellSequenceReaderV1::bind(
        &base,
        CellSequenceReadoutV1::new(5, 0)?,
        d("source-frontier"),
    )?;
    let specs = native_table(&reader, &principal);
    let utility = UtilityProfile {
        profile_id: id("native-fixture"),
        axis_registry_digest: d("fixture registered axes"),
        normalization_manifest_digest: d("fixture modeled-units only"),
        dimensions: vec![(id("value"), AxisDirection::Maximize)],
        risk_ceilings: vec![],
        resource_ceilings: vec![AxisLimit {
            axis: id("modeled-units"),
            maximum: FixedQ32::from_raw(3_i64 << 32),
        }],
        required_organs: RequiredOrganSet {
            organ_ids: vec![id("explicit-test-producer")],
        },
    };
    let evaluation = legacy_evaluation_policy(&utility)?;
    NativeGenerationNduPolicyV1::new(
        native_digest,
        specs[0].definition.semantic_digest()?,
        specs[0].scope.clone(),
        base.sequence.identity().clone(),
        utility,
        None,
        evaluation,
    )
}
fn contributions(
    policy: &NativeGenerationNduPolicyV1,
    query: &NativeGenerationStepQueryV1,
    cell: &crate::GenerationCellObservationV1,
    use_at: &NativeGenerationUseV1,
) -> issuer::Result<ContributionSet> {
    let objective = policy.objective_digest(query, cell, use_at)?;
    let generation = cell.source_identity().base.generation;
    let mut rows = Vec::new();
    for (candidate, cost, feasible, value) in query
        .catalog()
        .iter()
        .map(|row| {
            (
                row.candidate_id.clone(),
                row.modeled_cost_units,
                row.eligible,
                FixedQ32::ONE,
            )
        })
        .chain(std::iter::once((id("abstain"), 0, true, FixedQ32::ZERO)))
    {
        rows.push(UtilityContribution {
            candidate_id: candidate,
            organ_id: id("explicit-test-producer"),
            objective_digest: objective,
            generation,
            feasibility: if feasible {
                FeasibilityPosture::Feasible
            } else {
                FeasibilityPosture::HardConstraintViolation
            },
            utility: vec![AxisValue {
                axis: id("value"),
                value,
            }],
            risk: vec![],
            resource: vec![AxisValue {
                axis: id("modeled-units"),
                value: FixedQ32::from_raw(i64::from(cost) << 32),
            }],
            uncertainty: vec![AxisValue {
                axis: id("value"),
                value: FixedQ32::ZERO,
            }],
            support_digest: cell.observation_digest(),
        });
    }
    Ok(ContributionSet {
        objective_digest: objective,
        generation,
        contributions: rows,
    })
}
type CellView = CellOwnerJournalReadbackV1<FileAnchorWitnessStore>;
struct NativeCellHost {
    host: Host,
    specs: Vec<CellJournalPartitionV1>,
    latest: Option<(
        Arc<CellView>,
        crate::GenerationCellObservationV1,
        NativeGenerationStepQueryV1,
    )>,
    committed: usize,
}
impl NativeCellHost {
    fn new(policy: &NativeGenerationNduPolicyV1) -> issuer::Result<Self> {
        let host = Host::new(unix_ms()? + 60_000);
        let base = native_source(
            &policy.source_template().base.principal_id,
            d("pending complete input"),
            host.context.deadline_unix_ms,
        );
        let reader = CellSequenceReaderV1::bind(
            &base,
            CellSequenceReadoutV1::new(5, 0)?,
            d("source-frontier"),
        )?;
        let specs = native_table(&reader, &policy.source_template().base.principal_id);
        assert_eq!(specs[0].scope, *policy.cell_scope());
        assert_eq!(
            specs[0].definition.semantic_digest()?,
            policy.cell_definition()
        );
        Ok(Self {
            host,
            specs,
            latest: None,
            committed: 0,
        })
    }
    async fn observe(&mut self, query: &NativeGenerationStepQueryV1) -> issuer::Result<()> {
        let base = native_source(
            query.principal_id(),
            query.encoder_input_digest(),
            self.host.context.deadline_unix_ms,
        );
        self.observe_source(query, base).await
    }
    async fn observe_source(
        &mut self,
        query: &NativeGenerationStepQueryV1,
        base: SequenceReaderProviderV1,
    ) -> issuer::Result<()> {
        // Drop the prior shared readback before the SAME original journal writer
        // advances. No fresh journal is substituted for a later Cell state.
        self.latest = None;
        let reader = CellSequenceReaderV1::bind(
            &base,
            CellSequenceReadoutV1::new(5, 0)?,
            d("source-frontier"),
        )?;
        let mut input = input(&reader, &self.specs);
        let offset = query.decision().version * 1000;
        input.operation_id = id(&format!("native-cell-{}", query.decision().version));
        input.monotonic_micros = offset + 10;
        input.deadline_micros = offset + 1_000_000;
        let mut run = open_run(&self.host, self.specs.clone())?;
        let CellDeferredPreparationV1::Ready(prepared) =
            run.prepare_deferred_step(&reader, input.clone(), offset + 50)?
        else {
            return Err("expected new original Cell preparation".into());
        };
        bind_context(&mut self.host, &prepared);
        self.host.context.reservation_id =
            id(&format!("native-reservation-{}", query.decision().version));
        let plan = reader.freeze_cell_plan(&prepared.feature_request(), &self.host.context)?;
        let authority_directory = tempfile::tempdir()?;
        let (authorizer, listener) = issuer::endpoint(authority_directory.path()).await?;
        let mut caller = open_host(authorizer, &self.host)?;
        let mut control = self.host.control();
        let submitted = control.submit(
            self.host.now,
            codex_hepta_infer_core::durable_control::InferenceRequest {
                request_id: self.host.context.request_id.to_string(),
                principal_id: query.principal_id().to_string(),
                model_digest: plan.runtime().model_manifest_digest.to_string(),
                payload_digest: neuron_feature_request_digest_v1(plan.request())?.to_string(),
                maximum_tokens: 1,
                deadline_ms: self.host.context.deadline_unix_ms,
                semantic_digest: plan.digest().to_string(),
            },
        )?;
        let reserved = control.reserve(
            self.host.now,
            self.host.context.request_id.as_str(),
            submitted.revision,
            Reservation {
                reservation_id: self.host.context.reservation_id.to_string(),
                quota_units: 1,
                maximum_tokens: 1,
                authority_epoch: 1,
                valid_until_ms: self.host.context.deadline_unix_ms,
            },
        )?;
        control.assign(
            self.host.context.request_id.as_str(),
            reserved.revision,
            Assignment {
                worker_id: self.host.context.worker_id.to_string(),
                worker_generation: 1,
                assignment_digest: d("fixture assignment").to_string(),
            },
        )?;
        let path = self
            .host
            .root
            .path()
            .join(format!("acquire-{}", query.decision().version));
        let attempt = OpenOptions::new()
            .read(true)
            .write(true)
            .create_new(true)
            .mode(0o600)
            .open(path)?;
        attempt.sync_all()?;
        File::open(self.host.root.path())?.sync_all()?;
        let server = tokio::spawn(issuer::serve_once(listener, |request| {
            Ok(serde_json::to_value(issuer::response(request)?)?)
        }));
        let mut tick = 0;
        caller
            .dispatch_prepared_cell(
                &mut run,
                CellSequenceDispatchV1 {
                    reader: &reader,
                    context: &self.host.context,
                    control: &mut control,
                    attempt_file: attempt,
                    resources: NeuronHostResourceSampleV1::default(),
                    prepared: *prepared,
                },
                || {
                    tick += 1;
                    offset + 100 + tick * 20
                },
            )
            .await?;
        server.await??;
        drop(run);
        drop(caller);
        drop(control);
        let witness = FileAnchorWitnessStore::open(
            OpenOptions::new()
                .read(true)
                .write(true)
                .open(self.host.root.path().join("cell-witness"))?,
            JournalScope {
                scope_digest: d("fixture complete population"),
                objective_digest: d("fixture population owner"),
            },
            Generation::new(1)?,
            128,
        )?;
        let view = Arc::new(CellOwnerJournalReadbackV1::open(
            File::open(self.host.root.path().join("cell-journal"))?,
            witness,
            self.specs.clone(),
            128,
        )?);
        let cell = crate::GenerationCellObservationV1::from_cell_sequence(
            &view,
            &reader,
            &self.specs[0].definition,
            &input,
        )?;
        self.committed += 1;
        self.latest = Some((view, cell, query.clone()));
        Ok(())
    }
}
#[derive(Clone, Copy, Eq, PartialEq)]
enum Fault {
    None,
    StaleSecondAdmission,
    DenyFinalUse,
}
struct TestProvider {
    cells: NativeCellHost,
    fault: Fault,
    seen: Vec<(u64, &'static str, usize, u32, Digest32, Digest32)>,
}
impl TestProvider {
    fn new(policy: &NativeGenerationNduPolicyV1, fault: Fault) -> issuer::Result<Self> {
        Ok(Self {
            cells: NativeCellHost::new(policy)?,
            fault,
            seen: Vec::new(),
        })
    }
}
impl NativeGenerationStepProviderV1 for TestProvider {
    fn produce<'a>(
        &'a mut self,
        policy: &'a NativeGenerationNduPolicyV1,
        query: &'a NativeGenerationStepQueryV1,
        use_at: &'a NativeGenerationUseV1,
    ) -> NativeGenerationBindingFutureV1<'a> {
        Box::pin(async move {
            let phase = match use_at {
                NativeGenerationUseV1::Admission { .. } => "admission",
                NativeGenerationUseV1::LocalSeal { .. } => "local",
                NativeGenerationUseV1::FinalUse(_) => "effect",
            };
            self.seen.push((
                query.decision().version,
                phase,
                query.decision().before.state,
                query.decision().before.remaining_units,
                query.encoder_input_digest(),
                query.decision().before.observation_digest,
            ));
            if phase == "effect" && self.fault == Fault::DenyFinalUse {
                return Err("fixed current-resource NDU refusal".into());
            }
            let stale = phase == "admission"
                && query.decision().version > 1
                && self.fault == Fault::StaleSecondAdmission;
            if phase != "effect" && !stale {
                self.cells.observe(query).await?;
            }
            let (view, cell, old_query) =
                self.cells.latest.as_ref().ok_or("missing actual Cell")?;
            let used_query = if stale { old_query } else { query };
            let values = contributions(policy, used_query, cell, use_at)?;
            NativeGenerationStepInputsV1::evaluate_current(
                policy,
                used_query,
                use_at,
                Arc::clone(view),
                cell.clone(),
                values,
            )
        })
    }
}

#[path = "native_generation_projection_tests.rs"]
mod projection_cases;
