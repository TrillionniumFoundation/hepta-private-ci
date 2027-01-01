//! Synthetic owner fixtures only. No real-user authorization or model adoption.
//! Actual original signature, artifact-load, compilation and journal APIs are
//! exercised by the authored tests; none has been executed for this candidate.

use super::*;
use std::path::PathBuf;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use crate::AgentdMemoryCellClockV1;
use crate::AgentdMemoryCellOpenModeV1;
use crate::AgentdMemoryCellPlanV1;
use crate::AgentdMemoryCellRunBindingV1;
use crate::AgentdMemoryCellRunV1;
use crate::AgentdSelectedMemoryCellV1;
use crate::CurrentCognitiveRegistry;
use codex_hepta_authbus::IssuerRegistration;
use codex_hepta_authbus::SignedMessage;
use codex_hepta_authbus::SignedMessageClaims;
use codex_hepta_intelligence::ObjectiveRunBindingsV1;
use codex_hepta_intelligence::compile_and_publish_objective_run_v1;
use codex_hepta_learning_artifacts::*;
use codex_hepta_learning_ledger::DurableRunStartJournal;
use codex_hepta_learning_ledger::RunStartAuthenticationV1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_neuron::*;

pub(super) const TEST_AGENT: &str = "00000000-0000-4000-8000-000000000032";

#[allow(dead_code, unused_imports)]
mod cell_fixture {
    use codex_hepta_neuron::*;
    use codex_hepta_types::Digest32;
    include!("../../hepta-neuron/src/cell_test_support.rs");
}

pub(super) struct TestClock {
    pub ticks: AtomicU64,
    pub changed: AtomicBool,
}

impl AgentdMemoryCellClockV1 for TestClock {
    fn epoch(&self) -> Digest32 {
        digest(if self.changed.load(Ordering::SeqCst) {
            "changed-clock"
        } else {
            "clock-v1"
        })
    }
    fn now_micros(&self) -> u64 {
        self.ticks.fetch_add(1, Ordering::SeqCst)
    }
}

struct Encoder {
    calls: Arc<AtomicUsize>,
    invalid: bool,
}

impl CellInputEncoderV1 for Encoder {
    fn encode(
        &self,
        request: &CellEncodingRequestV1<'_>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        Ok(CellEncodedInputV1 {
            encoder_digest: request.encoder_digest,
            feature_vector_q24: vec![if self.invalid { Q24 + 1 } else { Q24 }, Q24 / 2],
            consumed_bytes: request.observation.len(),
            truncated_bytes: 0,
        })
    }
}

pub(super) struct Current(pub Mutex<Option<(PathBuf, RegistrySnapshotReceipt, Digest32)>>);
impl CurrentCognitiveRegistry for Current {
    fn current(&self) -> Result<VerifiedCurrentRegistryViewV1, String> {
        let guard = self.0.lock().map_err(|error| error.to_string())?;
        let (path, receipt, predecessor) = guard.as_ref().ok_or("missing independent CURRENT")?;
        crate::cognitive_ranker::verified_fixture_current_view(
            File::open(path).map_err(|error| error.to_string())?,
            *receipt,
            *predecessor,
        )
    }
}

pub(super) struct ArtifactFixture {
    directory: tempfile::TempDir,
    registry: ArtifactRegistry,
    manifest: ArtifactManifest,
    pub view: Arc<Current>,
    selected: Option<AgentdSelectedMemoryCellV1>,
}

impl ArtifactFixture {
    pub fn revoke(&mut self) {
        let previous = self.registry.snapshot().head_digest;
        self.registry
            .append(ArtifactEvent::Revoke(StateChange {
                event_id: id("revoke"),
                artifact_id: self.manifest.artifact_id.clone(),
                evaluator_id: id("independent-fixture-evaluator"),
                reason_digest: digest("withdrawn"),
            }))
            .expect("original artifact revocation");
        let path = self.directory.path().join("revoked");
        let receipt = write_registry_snapshot(
            CreateOnlyArtifactFile::create(&path).expect("new snapshot"),
            &self.registry,
            digest("memory-test-registry-binding"),
        )
        .expect("original snapshot encoder");
        *self.view.0.lock().expect("view") = Some((path, receipt, previous));
    }
}

fn selected_model(
    binding: &AgentdMemoryCellRunBindingV1,
    plan: &AgentdMemoryCellPlanV1,
    payload: &[u8],
    native_manifest: Vec<u8>,
    encoder: Encoder,
) -> ArtifactFixture {
    let directory = tempfile::tempdir().expect("artifact owner directory");
    let manifest = ArtifactManifest {
        artifact_id: plan.definition.cell_id.clone(),
        kind: ArtifactKind::Model,
        generation: plan.definition.runtime.generation,
        predecessor_id: None,
        content_digest: Digest32::of_bytes(payload),
        objective_digest: plan.input.objective_digest,
        support_digest: binding.support_digest(),
        producer_id: id("model-fixture-producer"),
        compatibility_digest: plan
            .definition
            .semantic_digest()
            .expect("complete definition"),
        encoded_size_bytes: payload.len() as u64,
    };
    let mut registry = ArtifactRegistry::new();
    registry
        .append(ArtifactEvent::Register {
            event_id: id("register"),
            manifest: manifest.clone(),
        })
        .expect("original artifact register");
    let payload_path = directory.path().join("payload");
    write_candidate_payload(
        CreateOnlyArtifactFile::create(&payload_path).expect("payload file"),
        &registry,
        &manifest.artifact_id,
        payload,
    )
    .expect("original exact payload writer");
    let snapshot_path = directory.path().join("snapshot");
    let receipt = write_registry_snapshot(
        CreateOnlyArtifactFile::create(&snapshot_path).expect("snapshot file"),
        &registry,
        digest("memory-test-registry-binding"),
    )
    .expect("original snapshot writer");
    let view = Arc::new(Current(Mutex::new(Some((
        snapshot_path.clone(),
        receipt,
        Digest32::ZERO,
    )))));
    let current = view
        .current()
        .expect("original independently signed CURRENT");
    // Match the existing signed CURRENT fixture's real owner trust, while
    // giving the selector a separate key and identity.
    let owner_key = SigningKey::from_bytes(&[23; 32]);
    let owner = TrustedArtifactSignerV1 {
        signer_id: id("agentd-current-fixture-signer"),
        verifying_key: owner_key.verifying_key().to_bytes(),
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 10,
        valid_from: 1,
        expires_at: 1_000,
        revoked_at: None,
    };
    let owner_trust = ArtifactOwnerTrustV1 {
        registry_id: id("agentd-current-fixture-registry"),
        withdrawal_scope_digest: digest("agentd-current-fixture-scope"),
        minimum_registry_generation: generation(1),
        genesis_predecessor_head_digest: Digest32::ZERO,
        minimum_authority_epoch: 1,
        writer_signers: vec![owner.clone()],
        head_signers: vec![owner],
    };
    let selector_key = SigningKey::from_bytes(&[41; 32]);
    let verifier = ArtifactSelectionVerifierV1::new(
        ArtifactSelectionTrustV1 {
            registry_id: owner_trust.registry_id.clone(),
            withdrawal_scope_digest: owner_trust.withdrawal_scope_digest,
            minimum_authority_epoch: 1,
            selectors: vec![TrustedArtifactSelectorV1 {
                selector_id: id("independent-model-selector"),
                verifying_key: selector_key.verifying_key().to_bytes(),
                minimum_authority_epoch: 1,
                maximum_authority_epoch: 10,
                valid_from: 1,
                expires_at: 1_000,
                revoked_at: None,
            }],
        },
        &owner_trust,
    )
    .expect("original independent selector trust");
    let mut signed = SignedArtifactSelectionV1 {
        selection_id: id("selected-memory"),
        artifact_id: manifest.artifact_id.clone(),
        registry_id: owner_trust.registry_id.clone(),
        withdrawal_scope_digest: owner_trust.withdrawal_scope_digest,
        registry_head_digest: current.receipt().head_digest,
        current_witness_digest: current.witness_digest(),
        current_trust_digest: current.trust_digest(),
        artifact_kind: manifest.kind,
        artifact_generation: manifest.generation,
        predecessor_id: manifest.predecessor_id.clone(),
        content_digest: manifest.content_digest,
        objective_digest: manifest.objective_digest,
        support_digest: manifest.support_digest,
        compatibility_digest: manifest.compatibility_digest,
        encoded_size_bytes: manifest.encoded_size_bytes,
        selector_id: id("independent-model-selector"),
        selector_credential_digest: digest("selector-credential"),
        signing_key_digest: Digest32::of_bytes(&selector_key.verifying_key().to_bytes()),
        authority_epoch: 1,
        issued_at: 20,
        expires_at: 800,
        signature: [0; 64],
    };
    signed.signature = selector_key.sign(&signed.signing_bytes()).to_bytes();
    let selection = verifier
        .verify(&signed, &current, 30)
        .expect("real opaque selection");
    let selected = AgentdSelectedMemoryCellV1 {
        registry_snapshot: File::open(&snapshot_path).expect("selected registry"),
        payload: File::open(&payload_path).expect("selected payload"),
        selection,
        native_manifest,
        current: view.clone(),
        encoder: Box::new(encoder),
    };
    ArtifactFixture {
        directory,
        registry,
        manifest,
        view,
        selected: Some(selected),
    }
}

fn rfc3339(seconds: u64) -> String {
    let mut days = seconds / 86_400;
    let mut year = 1970_u64;
    let leap = |year: u64| {
        year.is_multiple_of(4) && (!year.is_multiple_of(100) || year.is_multiple_of(400))
    };
    loop {
        let length = if leap(year) { 366 } else { 365 };
        if days < length {
            break;
        }
        days -= length;
        year += 1;
        assert!(year <= 9999);
    }
    let months = [
        31,
        if leap(year) { 29 } else { 28 },
        31,
        30,
        31,
        30,
        31,
        31,
        30,
        31,
        30,
        31,
    ];
    let mut month = 1;
    for length in months {
        if days < length {
            break;
        }
        days -= length;
        month += 1;
    }
    let time = seconds % 86_400;
    format!(
        "{year:04}-{month:02}-{:02}T{:02}:{:02}:{:02}Z",
        days + 1,
        time / 3600,
        time / 60 % 60,
        time % 60
    )
}

pub(super) fn fresh_fixture() -> Fixture {
    let seconds = wall_clock_ms().expect("wall clock") / 1_000;
    let mut envelope = objective_envelope();
    envelope.observed_at = rfc3339(seconds);
    envelope.deadline = Some(rfc3339(seconds + 300));
    envelope.intent_digest =
        canonical_objective_intent_digest_v1(&envelope).expect("original intent");
    fixture_for_objective(owner_bindings(), envelope, seconds * 1_000_000)
}

fn published_record(
    value: &Fixture,
    run_id: StableId,
) -> (RunStartRecordV1, DurableRunStartJournal) {
    let now = wall_clock_ms().expect("clock");
    let key = SigningKey::from_bytes(&[77; 32]);
    let claims = SignedMessageClaims {
        issuer_id: id("memory-run-fixture-issuer"),
        key_epoch: generation(1),
        message_id: id(&format!("message:{run_id}")),
        subject_id: id("agent"),
        scope_digest: digest("memory-run-fixture-scope"),
        payload_digest: digest(&format!("synthetic-signed-run-body:{run_id}")),
        sequence: 1,
        expires_at_ms: now + 300_000,
    };
    let signature = key.sign(&claims.signing_bytes()).to_bytes();
    SignedMessage {
        claims: claims.clone(),
        signature,
    }
    .authenticate(
        &IssuerRegistration {
            issuer_id: claims.issuer_id.clone(),
            key_epoch: claims.key_epoch,
            verifying_key: key.verifying_key(),
            revoked: false,
        },
        claims.scope_digest,
        claims.payload_digest,
        now,
    )
    .expect("original AuthBus signature verification for synthetic issuer");
    let mut journal = DurableRunStartJournal::create(
        tempfile::tempfile().expect("run-start file"),
        digest("run-start-owner"),
        4,
    )
    .expect("original durable RunStart owner");
    compile_and_publish_objective_run_v1(
        &value.inputs.objective_envelope,
        &value.inputs.objective_profile,
        &value.inputs.objective_context,
        ObjectiveRunBindingsV1 {
            authentication: RunStartAuthenticationV1 {
                issuer_id: claims.issuer_id,
                key_epoch: claims.key_epoch.get(),
                message_id: claims.message_id,
                sequence: claims.sequence,
                expires_at_ms: claims.expires_at_ms,
                scope_digest: claims.scope_digest,
                signed_body_digest: claims.payload_digest,
                signature,
            },
            run_id: run_id.clone(),
            runtime_body_digest: digest("runtime-body"),
            preference_state_digest: digest("preferences"),
            model_tuple_digest: digest("original-prompt-model-tuple"),
            prompt_registry_digest: digest("original-prompt-registry"),
            artifact_set_digest: digest("original-artifact-set"),
            authority_epoch: value.request.snapshot.authority_epoch(),
            generation: value.request.snapshot.body_generation().get(),
            fence_digest: digest("synthetic-test-host-fence"),
            expected_run_start_head: Digest32::ZERO,
        },
        &mut journal,
    )
    .expect("original compile and durable publication");
    let record = journal
        .get(&run_id)
        .expect("read original")
        .expect("published")
        .clone();
    (record, journal)
}

fn model_definition(version: u64, index: usize) -> (CellDefinitionV1, Vec<u8>, Vec<u8>) {
    let mut bytes = b"HMCELL3\0".to_vec();
    for value in [1_u16, 2, 1, 2] {
        bytes.extend_from_slice(&value.to_le_bytes());
    }
    bytes.extend_from_slice(&4_096_u32.to_le_bytes());
    bytes.extend_from_slice(&7_u32.to_le_bytes());
    let bias = if version == 1 { 0 } else { 1_024 };
    // Output weights precede all output biases in the original HMCELL3 layout.
    for value in [4_096_i16, 0, 0, 4_096, 0, bias, 0] {
        bytes.extend_from_slice(&value.to_le_bytes());
    }
    let artifact = MemoryCellArtifactV1::from_bytes(&bytes).expect("actual HMCELL3");
    let mut definition = cell_fixture::definition();
    definition.cell_id = id(&format!("memory-cell-{index}"));
    definition.native.generation = generation(version);
    definition.runtime.generation = generation(version);
    definition.runtime.calibration.generation = generation(version);
    definition.max_input_bytes = 65_536;
    let manifest = serde_json::to_vec(&serde_json::json!({
        "schema": "hepta.memory.native-model.v1",
        "model_id": definition.runtime.model_id.as_str(),
        "generation": version,
        "weights_sha256": artifact.digest().to_string(),
        "encoder_sha256": definition.runtime.encoder_digest.to_string(),
        "preprocessor_sha256": definition.runtime.preprocessor_digest.to_string(),
        "source_set_sha256": digest("authored-models-no-training").to_string(),
        "input_dimension": artifact.input_dimension(),
        "hidden_width": artifact.hidden_width(),
        "output_bits": artifact.output_bits()
    }))
    .expect("native manifest");
    definition.native.model_digest = artifact.head_digest();
    definition.runtime.head_digest = artifact.head_digest();
    definition.runtime.weights_digest = artifact.digest();
    definition.runtime.model_manifest_digest = Digest32::of_bytes(&manifest);
    definition.runtime.quantization_digest = Digest32::of_bytes(MEMORY_CELL_Q12_PROFILE_V1);
    definition.runtime.native_config_digest = definition.native.digest().expect("Sparse profile");
    definition.bundle_digest = Digest32::of_parts(&[
        b"synthetic-memory-model-bundle",
        artifact.digest().as_array(),
        definition.runtime.model_manifest_digest.as_array(),
    ]);
    (definition, bytes, manifest)
}

pub(super) struct Case {
    pub record: RunStartRecordV1,
    pub binding: AgentdMemoryCellRunBindingV1,
    pub plans: Vec<AgentdMemoryCellPlanV1>,
    pub artifacts: Vec<ArtifactFixture>,
    pub calls: Vec<Arc<AtomicUsize>>,
    pub clock: Arc<TestClock>,
    pub stage: CanonicalPortInputV1,
    _run_start: DurableRunStartJournal,
}

impl Case {
    pub fn new(
        value: &Fixture,
        run_id: &str,
        version: u64,
        count: usize,
        invalid: Option<usize>,
    ) -> Self {
        let (record, run_start) = published_record(value, id(run_id));
        let clock = Arc::new(TestClock {
            ticks: AtomicU64::new(10),
            changed: AtomicBool::new(false),
        });
        let models: Vec<_> = (0..count)
            .map(|index| model_definition(version, index))
            .collect();
        let mut plans: Vec<_> = models
            .iter()
            .enumerate()
            .map(|(index, (definition, _, _))| {
                let mut input = cell_fixture::input(run_id);
                input.operation_id = id(&format!("step-{index}"));
                input.scope.cell_id = definition.cell_id.clone();
                input.scope.agent_id = id(TEST_AGENT);
                input.scope.principal_digest = record.authentication.scope_digest;
                input.objective_digest = record.snapshot.objective_digest;
                input.ndu_snapshot_digest = value.inputs.neural_tick.ndu_digest;
                input.deadline_micros = 1_000_000;
                input.observation = record.objective_function_v1_bytes.clone();
                AgentdMemoryCellPlanV1 {
                    definition: definition.clone(),
                    input,
                    writer_epoch: 1,
                }
            })
            .collect();
        let candidate_set_digest = codex_hepta_intelligence::build_legal_candidates(
            value.request.legal_candidates.clone(),
        )
        .expect("original complete legal candidates")
        .candidate_set_digest;
        let frontier = AgentdMemoryCellRunBindingV1::source_frontier(
            &record,
            &id(TEST_AGENT),
            value.request.snapshot.digest(),
            candidate_set_digest,
            clock.epoch(),
            &plans,
        )
        .expect("complete input/clock frontier");
        for plan in &mut plans {
            plan.input.source_frontier = frontier;
        }
        let binding = AgentdMemoryCellRunBindingV1::new(
            record.clone(),
            id(TEST_AGENT),
            value.request.snapshot.digest(),
            candidate_set_digest,
            clock.epoch(),
            plans.clone(),
        )
        .expect("complete original definition/input table");
        let calls: Vec<_> = (0..count).map(|_| Arc::new(AtomicUsize::new(0))).collect();
        let artifacts = models
            .into_iter()
            .zip(&plans)
            .enumerate()
            .map(|(index, ((_, bytes, manifest), plan))| {
                selected_model(
                    &binding,
                    plan,
                    &bytes,
                    manifest,
                    Encoder {
                        calls: calls[index].clone(),
                        invalid: invalid == Some(index),
                    },
                )
            })
            .collect();
        let stage = CanonicalPortInputV1 {
            run_id: record.snapshot.run_id.clone(),
            snapshot_digest: value.request.snapshot.digest(),
            objective_digest: record.snapshot.objective_digest,
            candidate_set_digest,
            predecessor_digest: value.inputs.neural_tick.ndu_digest,
            budget_micros: value.request.budget.neural_micros,
            stage: CanonicalStageV1::NeuralSignalCollected,
        };
        Self {
            record,
            binding,
            plans,
            artifacts,
            calls,
            clock,
            stage,
            _run_start: run_start,
        }
    }

    pub fn open(&mut self) -> Result<Arc<AgentdMemoryCellRunV1>, crate::AgentdError> {
        let witness = FileAnchorWitnessStore::open(
            tempfile::tempfile().expect("independent original witness"),
            JournalScope {
                scope_digest: digest("memory-run-owner"),
                objective_digest: self.record.snapshot.objective_digest,
            },
            generation(1),
            64,
        )
        .expect("original Cell witness");
        let selected = self
            .artifacts
            .iter_mut()
            .map(|artifact| artifact.selected.take().expect("consume each token once"))
            .collect();
        AgentdMemoryCellRunV1::open(
            self.binding.clone(),
            selected,
            tempfile::tempfile().expect("original Cell file"),
            witness,
            AgentdMemoryCellOpenModeV1::Fresh,
            self.clock.clone(),
        )
        .map(Arc::new)
    }

    pub fn receipt(&self, run: &AgentdMemoryCellRunV1, index: usize) -> CellDecisionReceiptV1 {
        let plan = &self.plans[index];
        run.cell_owner()
            .lock()
            .expect("same owner")
            .witnessed_checkpoint(
                &plan.input.scope,
                &plan.input.operation_id,
                canonical_cell_step_request_digest_v1(&plan.definition, &plan.input)
                    .expect("original request"),
            )
            .expect("original witnessed receipt")
            .receipt
    }
}
