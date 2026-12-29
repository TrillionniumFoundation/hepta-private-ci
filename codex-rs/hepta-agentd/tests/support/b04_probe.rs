//! Test-only reader. The separate process receives public caller pins over
//! stdin. It has no signing input, writer lease, effect grant or model bytes.
use std::fs::File;
use std::io::Read;
use std::io::Write;
use std::path::PathBuf;
use std::process::Command;
use std::process::Stdio;

use codex_hepta_contracts::Sha256Digest;
use serde::Deserialize;
use serde::Serialize;

use super::AgentId;
use super::AuthorityPosture;
use super::Digest32;
use super::Generation;
use super::LoadedTabularOperatorV1;
use super::OWNER_TIME;
use super::SCOPE;
use super::TabularPayloadPinV1;
use super::TestResult;
use super::art;
use super::id;
use super::memory;
use super::reload_ticket;

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Probe {
    pub root: PathBuf,
    pub owner: PathBuf,
    pub workspace: PathBuf,
    pub consumer: String,
    pub policy: Sha256Digest,
    pub revision: u64,
    pub support: [u8; 32],
    pub selection: [u8; 32],
    pub selector_key: [u8; 32],
    pub owner_key: [u8; 32],
    pub scope: [u8; 32],
    pub binding: [u8; 32],
    pub floor: [u8; 32],
    pub predecessor: [u8; 32],
    pub floor_signature: Vec<u8>,
    pub payload: [u8; 32],
    pub artifact: [u8; 32],
    pub objective: [u8; 32],
    pub dataset: [u8; 32],
    pub sensor: [u8; 32],
    pub profile: [u8; 32],
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Observation {
    pub pid: u32,
    pub value: Option<i64>,
    selection: [u8; 32],
}

impl Probe {
    pub fn launch(&self) -> TestResult<Observation> {
        let mut child = Command::new(std::env::current_exe()?)
            .args(["--ignored", "--exact", "reopen::read_only_reopen"])
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()?;
        let pid = child.id();
        assert_ne!(pid, std::process::id());
        let mut input = child.stdin.take().ok_or("missing probe stdin")?;
        let sent = input.write_all(&serde_json::to_vec(self)?);
        drop(input);
        let output = child.wait_with_output()?;
        assert!(
            output.status.success(),
            "B04 child failed: {} {}",
            String::from_utf8_lossy(&output.stdout),
            String::from_utf8_lossy(&output.stderr)
        );
        sent?;
        // A filter that accidentally selected zero tests cannot pass this check.
        let path = self.root.join(format!("reader-{pid}.json"));
        let result: Observation = serde_json::from_reader(File::open(path)?.take(4096))?;
        assert_eq!(result.pid, pid);
        assert_eq!(result.selection, self.selection);
        Ok(result)
    }

    // Match the fixed publication fixture's externally trusted public policy.
    // CURRENT is checked against the original independently retained signed
    // floor. Never promote a witness or a signer supplied by the ticket.
    fn reader(
        &self,
    ) -> TestResult<(
        art::ArtifactOwnerCurrentReaderV1,
        art::ArtifactOwnerTrustV1,
        art::TrustedArtifactSelectorV1,
    )> {
        let one = Generation::new(1)?;
        let signer = art::TrustedArtifactSignerV1 {
            signer_id: id("owner-authority"),
            verifying_key: self.owner_key,
            minimum_authority_epoch: 1,
            maximum_authority_epoch: 10,
            valid_from: 1,
            expires_at: 10_000,
            revoked_at: None,
        };
        let trust = art::ArtifactOwnerTrustV1 {
            registry_id: id("learning-artifacts"),
            withdrawal_scope_digest: Digest32::from_array(self.scope),
            minimum_registry_generation: one,
            genesis_predecessor_head_digest: Digest32::ZERO,
            minimum_authority_epoch: 1,
            writer_signers: vec![signer.clone()],
            head_signers: vec![signer.clone()],
        };
        let signed = art::SignedCurrentArtifactHeadV1 {
            withdrawal_scope_digest: trust.withdrawal_scope_digest,
            binding: Digest32::from_array(self.binding),
            witness: art::RegistryHeadWitnessV1 {
                registry_id: trust.registry_id.clone(),
                generation: one,
                head_digest: Digest32::from_array(self.floor),
                predecessor_head_digest: Digest32::from_array(self.predecessor),
                authority_epoch: 1,
                signer_id: signer.signer_id,
                signing_key_digest: Digest32::of_bytes(&self.owner_key),
                issued_at: OWNER_TIME,
                expires_at: 1_000,
            },
            signature: self.floor_signature.as_slice().try_into()?,
        };
        let reader = art::ArtifactOwnerCurrentReaderV1::open_existing(
            &self.owner,
            trust.clone(),
            signed,
            OWNER_TIME,
        )?;
        let selector = art::TrustedArtifactSelectorV1 {
            selector_id: id("b04.selector"),
            verifying_key: self.selector_key,
            minimum_authority_epoch: 1,
            maximum_authority_epoch: 1,
            valid_from: 1,
            expires_at: 100,
            revoked_at: None,
        };
        Ok((reader, trust, selector))
    }

    async fn observe(&self) -> TestResult<Option<i64>> {
        let (reader, trust, selector) = self.reader()?;
        let policy = art::ArtifactSelectionVerifierV1::new(
            art::ArtifactSelectionTrustV1 {
                registry_id: trust.registry_id.clone(),
                withdrawal_scope_digest: trust.withdrawal_scope_digest,
                minimum_authority_epoch: 1,
                selectors: vec![selector.clone()],
            },
            &trust,
        )?;
        let current = reader.current_registry_view(OWNER_TIME)?;
        let ticket = reload_ticket(
            &self.root,
            &current,
            &trust,
            &selector,
            &policy,
            Digest32::from_array(self.selection),
        )?;
        let source_id = AgentId::parse("00000000-0000-4000-8000-000000000031")
            .map_err(|error| error.to_string())?;
        let layout = codex_hepta_paths::HeptaFleetRoot::parse(self.root.join("source-fleet"))?
            .layout()
            .agent(&source_id);
        let source = memory::CognitiveStore::open(&layout).await?;
        let agent = AgentId::parse(&self.consumer).map_err(|error| error.to_string())?;
        let consumer = memory::FederationConsumerAccess::new(
            agent.clone(),
            memory::workspace_binding_digest(&self.workspace),
        );
        let purpose = memory::SharedExperiencePurposeV1::Replay {
            parameter_scope: SCOPE.to_owned(),
            artifact_consumer: agent,
        };
        let replay = match source
            .read_shared_experience(&consumer, &self.policy, &purpose)
            .await
        {
            Ok(receipt) => receipt,
            Err(memory::CognitiveStoreError::AccessDenied(_)) => return Ok(None),
            Err(error) => return Err(error.into()),
        };
        assert_eq!(replay.policy_revision(), self.revision);
        assert_eq!(
            replay.source_support_digest().as_str(),
            Digest32::from_array(self.support).to_string()
        );
        source.revalidate_shared_experience(&replay).await?;

        let receipt = current.receipt();
        let snapshot = self.owner.join("registries").join(format!(
            "{}-{}.snapshot",
            receipt.head_digest, receipt.file_digest
        ));
        let payload = self.owner.join("payloads").join(format!(
            "{}-{}.bin",
            ticket.artifact_id, ticket.content_digest
        ));
        let verified = policy.verify(&ticket, &current, OWNER_TIME)?;
        let mut selected =
            art::load_selected_candidate(File::open(snapshot)?, File::open(payload)?, verified)?;
        let pin = TabularPayloadPinV1 {
            payload_digest: Digest32::from_array(self.payload),
            artifact_digest: Digest32::from_array(self.artifact),
            objective_digest: Digest32::from_array(self.objective),
            dataset_digest: Digest32::from_array(self.dataset),
            sensor_core_digest: Digest32::from_array(self.sensor),
            training_profile_digest: Digest32::from_array(self.profile),
            generation: Generation::new(1)?,
        };
        let observed =
            selected.with_current(reader.current_registry_view(OWNER_TIME)?, |bytes| {
                let model = LoadedTabularOperatorV1::from_pinned_payload(bytes, &pin)?;
                model.predict(&id("b04-state"), &id("read"))
            })??;
        assert_eq!(observed.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(observed.artifact_id, ticket.artifact_id);
        assert!(observed.learned && observed.synthetic);
        source.revalidate_shared_experience(&replay).await?;
        policy.verify(
            &ticket,
            &reader.current_registry_view(OWNER_TIME)?,
            OWNER_TIME,
        )?;
        Ok(Some(observed.value.raw()))
    }
}

// No unconditional standalone pass. The parent explicitly executes this
// isolated libtest case twice and requires a fresh receipt for each child.
#[tokio::test]
#[ignore = "requires the calling B04 test's private stdin and independent owner pins"]
async fn read_only_reopen() -> TestResult<()> {
    let probe: Probe = serde_json::from_reader(std::io::stdin().lock().take(16 * 1024))?;
    let result = Observation {
        pid: std::process::id(),
        selection: probe.selection,
        value: probe.observe().await?,
    };
    let path = probe.root.join(format!("reader-{}.json", result.pid));
    let mut file = File::create_new(path)?;
    serde_json::to_writer(&mut file, &result)?;
    file.sync_all()?;
    Ok(())
}

// Independent reconstruction test. The parent supplies only public caller
// pins, a ledger checkpoint and the evaluator's original signed attestation.
// No model, previously selected candidate or expected result crosses stdin.
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct ColdPins {
    sequence: u64,
    chain: [u8; 32],
    segment: Option<usize>,
    sealed: bool,
    ledger: [u8; 32],
    witness: [u8; 32],
    evaluation: Vec<u8>,
    signature: Vec<u8>,
}

#[derive(Debug, Eq, PartialEq, Serialize, Deserialize)]
pub(super) enum ColdUse {
    SourceDenied,
    Observed { revision: u64, value: i64 },
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct ColdResult {
    pub pid: u32,
    pub outcome: ColdUse,
    selection: [u8; 32],
}

impl ColdPins {
    pub fn checkpoint(
        root: &std::path::Path,
        fixture: &super::cell::Fixture,
        frontier: super::log::LedgerWitnessFrontier,
        evaluation: &super::log::SignedLearningEvidenceV1,
    ) -> TestResult<Self> {
        let snapshot = |name: &str| -> TestResult<[u8; 32]> {
            let raw = std::fs::read(fixture.root.join(name))?;
            let mut dest = File::create_new(root.join(name))?;
            dest.write_all(&raw)?;
            dest.sync_all()?;
            Ok(Digest32::of_bytes(&raw).into_array())
        };
        Ok(Self {
            sequence: frontier.anchor.sequence,
            chain: frontier.anchor.chain_digest.into_array(),
            segment: frontier.segment,
            sealed: frontier.sealed,
            ledger: snapshot("ledger")?,
            witness: snapshot("witness")?,
            evaluation: evaluation.signing_bytes().to_vec(),
            signature: evaluation.signature.to_vec(),
        })
    }

    pub fn fresh(&self, probe: &Probe) -> TestResult<ColdResult> {
        let mut child = Command::new(std::env::current_exe()?)
            .args(["--ignored", "--exact", "reopen::cold_rebuild"])
            .stdin(Stdio::piped())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()?;
        let pid = child.id();
        assert_ne!(pid, std::process::id());
        let mut input = child.stdin.take().ok_or("missing cold probe stdin")?;
        let sent = input.write_all(&serde_json::to_vec(&(probe, self))?);
        drop(input);
        let status = child.wait()?;
        sent?;
        assert!(status.success(), "cold probe failed");
        let path = probe.root.join(format!("cold-{pid}.json"));
        let result: ColdResult = serde_json::from_reader(File::open(path)?.take(4096))?;
        assert_eq!(result.pid, pid);
        assert_eq!(result.selection, probe.selection);
        Ok(result)
    }

    async fn rebuild(&self, probe: &Probe) -> TestResult<ColdUse> {
        use super::log;
        let (reader, trust, selector) = probe.reader()?;
        let policy = art::ArtifactSelectionVerifierV1::new(
            art::ArtifactSelectionTrustV1 {
                registry_id: trust.registry_id.clone(),
                withdrawal_scope_digest: trust.withdrawal_scope_digest,
                minimum_authority_epoch: 1,
                selectors: vec![selector.clone()],
            },
            &trust,
        )?;
        let current = reader.current_registry_view(OWNER_TIME)?;
        let ticket = reload_ticket(
            &probe.root,
            &current,
            &trust,
            &selector,
            &policy,
            Digest32::from_array(probe.selection),
        )?;
        let receipt = current.receipt();
        let snapshot = probe.owner.join("registries").join(format!(
            "{}-{}.snapshot",
            receipt.head_digest, receipt.file_digest
        ));
        let payload = probe.owner.join("payloads").join(format!(
            "{}-{}.bin",
            ticket.artifact_id, ticket.content_digest
        ));
        let verified = policy.verify(&ticket, &current, OWNER_TIME)?;
        assert_eq!(verified.authority(), AuthorityPosture::DENY_ALL);
        let mut selected =
            art::load_selected_candidate(File::open(snapshot)?, File::open(payload)?, verified)?;
        assert_eq!(selected.spec().manifest.artifact_id, ticket.artifact_id);

        // A separate disposable copy for recovery. Neither the parent's ledger
        // nor the fixed checkpoint is opened for writing by this process.
        let fixture = super::cell::Fixture::new();
        for (name, expected) in [("ledger", self.ledger), ("witness", self.witness)] {
            let raw = std::fs::read(probe.root.join(name))?;
            assert_eq!(Digest32::of_bytes(&raw).into_array(), expected);
            let mut file = fixture.file(name);
            file.write_all(&raw)?;
            file.sync_all()?;
        }
        let frontier = log::LedgerWitnessFrontier {
            anchor: log::LedgerAnchor {
                sequence: self.sequence,
                chain_digest: Digest32::from_array(self.chain),
            },
            segment: self.segment,
            sealed: self.sealed,
        };
        let ledger = fixture.recover_writer(/*limit*/ 64, frontier);
        assert_eq!(ledger.witness_frontier()?, frontier);
        let plan = super::freeze_plan();
        let signed_payload = log::dataset_freeze_signing_payload_v2(&ledger.snapshot()?, &plan)?;
        let evidence = log::SignedLearningEvidenceV1 {
            evidence_id: id("evidence-evaluator"),
            principal_id: id("evaluator"),
            role: log::LearningEvidenceRoleV1::Evaluator,
            trust_digest: ledger.verifier().trust_digest(),
            scope_digest: super::digest("scope"),
            objective_digest: super::digest("objective"),
            authority_epoch: 7,
            issued_at: 20,
            expires_at: 90,
            payload_digest: Digest32::of_bytes(&signed_payload),
            signature: self.signature.as_slice().try_into()?,
        };
        assert_eq!(
            evidence.signing_bytes().as_slice(),
            self.evaluation.as_slice()
        );
        let data = ledger.freeze_dataset(plan, &evidence, OWNER_TIME)?;
        let source_id = AgentId::parse("00000000-0000-4000-8000-000000000031")
            .map_err(|error| error.to_string())?;
        let layout = codex_hepta_paths::HeptaFleetRoot::parse(probe.root.join("source-fleet"))?
            .layout()
            .agent(&source_id);
        let source = std::sync::Arc::new(memory::CognitiveStore::open(&layout).await?);
        let agent = AgentId::parse(&probe.consumer).map_err(|error| error.to_string())?;
        let consumer = memory::FederationConsumerAccess::new(
            agent.clone(),
            memory::workspace_binding_digest(&probe.workspace),
        );
        let host = super::AgentdSharedReplayHostV1::new(
            std::sync::Arc::clone(&source),
            consumer.clone(),
            SCOPE.into(),
            agent.clone(),
        )?;
        let candidate = match host
            .train(
                &probe.policy,
                &ledger,
                &data,
                super::cell_profile(),
                OWNER_TIME,
            )
            .await
        {
            Ok(candidate) => candidate,
            Err(super::SharedTerminalCellError::Source(
                memory::CognitiveStoreError::AccessDenied(_),
            )) => {
                return Ok(ColdUse::SourceDenied);
            }
            Err(error) => return Err(error.into()),
        };
        let purpose = memory::SharedExperiencePurposeV1::Replay {
            parameter_scope: SCOPE.to_owned(),
            artifact_consumer: agent,
        };
        let replay = source
            .read_shared_experience(&consumer, &probe.policy, &purpose)
            .await?;
        assert_eq!(
            replay.source_support_digest().as_str(),
            Digest32::from_array(probe.support).to_string()
        );
        let artifact = candidate.artifact();
        let encoded = codex_hepta_bellman_operator::encode_tabular_payload_v1(artifact)?;
        assert_eq!(Digest32::of_bytes(&encoded).into_array(), probe.payload);
        let pin = TabularPayloadPinV1 {
            payload_digest: Digest32::from_array(probe.payload),
            artifact_digest: Digest32::from_array(probe.artifact),
            objective_digest: Digest32::from_array(probe.objective),
            dataset_digest: Digest32::from_array(probe.dataset),
            sensor_core_digest: Digest32::from_array(probe.sensor),
            training_profile_digest: Digest32::from_array(probe.profile),
            generation: Generation::new(1)?,
        };
        let observation =
            selected.with_current(reader.current_registry_view(OWNER_TIME)?, |bytes| {
                assert_eq!(bytes, encoded.as_slice());
                let model = LoadedTabularOperatorV1::from_pinned_payload(bytes, &pin)?;
                model.predict(&id("b04-state"), &id("read"))
            })??;
        assert_eq!(observation.authority, AuthorityPosture::DENY_ALL);
        assert!(observation.learned && observation.synthetic);
        assert_eq!(observation.artifact_id, ticket.artifact_id);
        source.revalidate_shared_experience(&replay).await?;
        assert_eq!(ledger.witness_frontier()?, frontier);
        Ok(ColdUse::Observed {
            revision: replay.policy_revision(),
            value: observation.value.raw(),
        })
    }
}

#[tokio::test]
#[ignore = "requires the explicit ordinary cold-rebuild test and private stdin"]
async fn cold_rebuild() -> TestResult<()> {
    let (probe, pins): (Probe, ColdPins) =
        serde_json::from_reader(std::io::stdin().lock().take(16 * 1024))?;
    let result = ColdResult {
        pid: std::process::id(),
        selection: probe.selection,
        outcome: pins.rebuild(&probe).await?,
    };
    let mut file = File::create_new(probe.root.join(format!("cold-{}.json", result.pid)))?;
    serde_json::to_writer(&mut file, &result)?;
    file.sync_all()?;
    Ok(())
}

// Independent client of the existing local test issuer. This contains only
// verifier configuration, never a grant, a signer or a prior prediction.
#[derive(Clone, Copy, Default, Deserialize, Serialize, Eq, PartialEq)]
pub(super) enum ResponsePhase {
    #[default]
    Normal,
    DiscardAfterTerminal,
    ReadTerminal,
    ReadRestoredFourth,
    ReadDispatchCopy,
    ReadCheckpoint,
    Fifth,
    FifthReplay,
}

// Used only by this test's own disposable caller after the worker has exited.
const NO_CONSUMER_RECEIPT: i32 = 73;

#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct RenewedRequest {
    #[serde(default)]
    pub phase: ResponsePhase,
    pub public_route: bool,
    #[serde(default)]
    pub successor: bool,
    pub worker_pin: Option<WorkerPin>,
    pub control_socket: PathBuf,
    pub generation: u64,
    pub verifier: codex_hepta_infer_worker_host::final_use_authorizer::FinalUseAuthorizerConfig,
}

impl RenewedRequest {
    fn fifth(&self) -> bool {
        matches!(
            self.phase,
            ResponsePhase::Fifth | ResponsePhase::FifthReplay
        )
    }
    fn key(&self) -> &'static str {
        if self.fifth() { FIFTH } else { RENEWED }
    }
    fn journal_path(&self, probe: &Probe) -> PathBuf {
        let name = if self.phase == ResponsePhase::ReadDispatchCopy {
            "dispatch-copy.journal"
        } else if self.phase == ResponsePhase::ReadCheckpoint {
            "fourth-completed.journal"
        } else {
            "ordinary.journal"
        };
        probe.root.join(name)
    }
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct RenewedResult {
    pub pid: u32,
    pub value: i64,
    pub revision: u64,
    pub generation: u64,
    selection: [u8; 32],
}

pub(super) const RENEWED: &str = "b04-renewed";
pub(super) const FIFTH: &str = "b04-next-regrant";
pub(super) fn fifth_prompt(x: i64, prior: &str) -> String {
    format!(
        "Compute {FIFTH} square-plus-one[{x}] for source revision 5. Prior local state only.{prior}"
    )
}

pub(super) fn renewed_prompt(value: i64, suffix: &str) -> String {
    format!("Report the fixture observation {RENEWED} read {value}.{suffix}")
}

impl ColdPins {
    fn stock_fourth_request(
        template: &RenewedRequest,
        current_generation: u64,
        revision: u64,
    ) -> TestResult<RenewedRequest> {
        assert!(template.phase == ResponsePhase::Normal);
        assert!(template.public_route && template.successor);
        assert!(
            template
                .worker_pin
                .as_ref()
                .is_some_and(WorkerPin::stock_reopen)
        );
        assert!(current_generation > template.generation);
        let mut request = template.clone();
        request.phase = match revision {
            3 => ResponsePhase::ReadTerminal,
            5 => ResponsePhase::ReadRestoredFourth,
            _ => return Err("unexpected replay revision".into()),
        };
        Ok(request)
    }

    // Replay the completed fourth request, never its dispatch prefix. The live
    // supervisor has advanced, but the original request identity is immutable.
    pub(super) async fn read_stock_fourth(
        &self,
        probe: &Probe,
        template: &RenewedRequest,
        current_generation: u64,
        revision: u64,
    ) -> TestResult<RenewedResult> {
        let request = Self::stock_fourth_request(template, current_generation, revision)?;
        let journal = request.journal_path(probe);
        let before = std::fs::read(&journal)?;
        let pid = self.invoke_caller(probe, &request).await?;
        let result = Self::receipt(probe, &request, pid)?;
        assert_eq!(result.revision, revision);
        assert!(std::fs::read(&journal)? == before);
        Ok(result)
    }

    // The provider hook took the prefix before sending its response. A
    // complete copy is admissible here only because this owner observed the
    // original stock worker finish and still owns the entire committed log.
    pub(super) async fn hold_stock_prefix(
        &self,
        probe: &Probe,
        template: &RenewedRequest,
        prefix: &[u8],
    ) -> TestResult<Vec<u8>> {
        use std::os::unix::fs::OpenOptionsExt;

        assert!(template.phase == ResponsePhase::Normal);
        assert!(
            template
                .worker_pin
                .as_ref()
                .is_some_and(WorkerPin::stock_reopen)
        );
        let mut request = template.clone();
        request.phase = ResponsePhase::ReadDispatchCopy;
        let replica = request.journal_path(probe);
        let mut checkpoint = template.clone();
        checkpoint.phase = ResponsePhase::ReadCheckpoint;
        let full = checkpoint.journal_path(probe);
        let original = std::fs::read(template.journal_path(probe))?;
        assert!(original.len() > prefix.len() && original.starts_with(prefix));
        for (path, bytes) in [(&full, original.as_slice()), (&replica, prefix)] {
            let mut file = File::options()
                .write(true)
                .create_new(true)
                .mode(0o600)
                .open(path)?;
            file.write_all(bytes)?;
            file.sync_all()?;
        }
        let prior = {
            let saved = super::DurableInferenceControl::open(&full, 32)?;
            let done = saved.native_record(RENEWED).ok_or("no completed fourth")?;
            let dispatch = done.dispatch.as_ref().ok_or("no dispatch")?;
            let output = done.observation.as_ref().ok_or("no terminal")?;
            assert!(output.terminal_observed && output.succeeded());
            assert!(output.thread_id == dispatch.thread_id && !output.turn_id.is_empty());
            assert!(output.model_provider == dispatch.model_provider);
            assert_eq!(done.request.worker_generation, template.generation);
            let old = super::DurableInferenceControl::open(&replica, 32)?;
            let pending = old.native_record(RENEWED).ok_or("no live dispatch")?;
            assert!(pending.request == done.request && pending.dispatch == done.dispatch);
            assert!(pending.observation.is_none());
            if let Some(turn) = &pending.turn_id {
                assert!(turn == &output.turn_id);
            }
            assert!(old.native_record(super::STOP).is_none());
            assert!(saved.native_record(super::STOP).is_none());
            pending.clone()
        };
        assert!(std::fs::read(&replica)? == prefix);
        // Only the prefix is passed to the stock reconciliation path. Its
        // caller must never receive a result from this inspection.
        let pid = self.invoke_caller(probe, &request).await?;
        assert!(
            !probe
                .root
                .join(format!("renewed-{pid}.json"))
                .try_exists()?
        );
        let held = std::fs::read(&replica)?;
        assert!(held.len() > prefix.len() && held.starts_with(prefix));
        let reopened = super::DurableInferenceControl::open(&replica, 32)?;
        let item = reopened.native_record(RENEWED).ok_or("lost held fourth")?;
        assert!(item.request == prior.request && item.dispatch == prior.dispatch);
        assert!(item.observation.as_ref().is_some_and(held_without_evidence));
        assert!(std::fs::read(full)? == original);
        eprintln!(
            "B04_CHECKPOINT revision=3 exact_prefix=true same_dispatch=true prefix_worker_exit=1 held=true terminal=false caller_receipt=false"
        );
        Ok(held)
    }

    // Never settle or append to the held log. The old generation identifies
    // the saved request. The new one proves the owner restarted.
    pub(super) async fn read_stock_checkpoint(
        &self,
        probe: &Probe,
        template: &RenewedRequest,
        current: u64,
        original: &[u8],
        held: &[u8],
    ) -> TestResult<RenewedResult> {
        let mut request = Self::stock_fourth_request(template, current, 3)?;
        request.phase = ResponsePhase::ReadDispatchCopy;
        let replica = request.journal_path(probe);
        request.phase = ResponsePhase::ReadCheckpoint;
        let full = request.journal_path(probe);
        assert!(std::fs::read(&full)? == original);
        assert!(std::fs::read(&replica)? == held);
        let pid = self.invoke_caller(probe, &request).await?;
        let result = Self::receipt(probe, &request, pid)?;
        assert_eq!(result.revision, 3);
        assert!(std::fs::read(&full)? == original);
        assert!(std::fs::read(&replica)? == held);
        std::fs::remove_file(replica)?;
        std::fs::remove_file(full)?;
        eprintln!(
            "B04_CHECKPOINT revision=3 restarted=true checkpoint_worker_exit=0 terminal=true unchanged=true held_unchanged=true caller_receipt=true"
        );
        Ok(result)
    }

    pub async fn fifth(
        &self,
        probe: &Probe,
        template: &RenewedRequest,
        generation: u64,
        repeat: bool,
    ) -> TestResult<Option<RenewedResult>> {
        let req = Self::fifth_request(template, generation, repeat)?;
        let pid = self.invoke_caller(probe, &req).await?;
        let ok = probe.root.join(format!("renewed-{pid}.json"));
        let denied = probe.root.join(format!("denied-{pid}"));
        if denied.try_exists()? {
            assert!(std::fs::read(denied)? == pid.to_be_bytes() && !ok.try_exists()? && !repeat);
            return Ok(None);
        }
        let r: RenewedResult = serde_json::from_reader(File::open(ok)?.take(4096))?;
        assert!(
            r.pid == pid
                && r.generation == generation
                && r.selection == probe.selection
                && r.revision == 5
        );
        Ok(Some(r))
    }

    fn fifth_request(
        template: &RenewedRequest,
        generation: u64,
        repeat: bool,
    ) -> TestResult<RenewedRequest> {
        let mut req = template.clone();
        assert!(req.phase == ResponsePhase::Normal && generation > req.generation);
        req.phase = if repeat {
            ResponsePhase::FifthReplay
        } else {
            ResponsePhase::Fifth
        };
        req.generation = generation;
        req.public_route = false;
        req.successor = false;
        let pin = req.worker_pin.as_mut().ok_or("missing host")?;
        assert!(pin.fifth && pin.audit_revocation && !pin.disposable);
        pin.trial = None;
        Ok(req)
    }

    pub(super) async fn denied_stock_fourth(
        &self,
        probe: &Probe,
        template: &RenewedRequest,
        current_generation: u64,
    ) -> TestResult<u32> {
        let request = Self::stock_fourth_request(template, current_generation, 5)?;
        assert_eq!(request.key(), RENEWED);
        assert_eq!(request.generation, template.generation);
        let (pid, status) = self.caller_exit(probe, &request).await?;
        assert!(
            status
                .code()
                .is_some_and(|c| c != 0 && c != NO_CONSUMER_RECEIPT)
        );
        let marker = probe.root.join(format!("fourth-denied-{pid}"));
        assert_eq!(std::fs::read(marker)?, template.generation.to_be_bytes());
        let receipt = probe.root.join(format!("renewed-{pid}.json"));
        assert!(!receipt.try_exists()?);
        Ok(pid)
    }

    pub(super) async fn denied_fifth_replay(
        &self,
        probe: &Probe,
        template: &RenewedRequest,
        generation: u64,
    ) -> TestResult<u32> {
        let request = Self::fifth_request(template, generation, /*repeat*/ true)?;
        let (pid, status) = self.caller_exit(probe, &request).await?;
        assert!(
            status
                .code()
                .is_some_and(|c| c != 0 && c != NO_CONSUMER_RECEIPT)
        );
        let marker = probe.root.join(format!("replay-denied-{pid}"));
        assert_eq!(std::fs::read(marker)?, pid.to_be_bytes());
        assert!(
            !probe
                .root
                .join(format!("renewed-{pid}.json"))
                .try_exists()?
        );
        Ok(pid)
    }

    async fn invoke_caller(&self, probe: &Probe, request: &RenewedRequest) -> TestResult<u32> {
        let lost_receipt = request.phase == ResponsePhase::DiscardAfterTerminal;
        let (pid, status) = self.caller_exit(probe, request).await?;
        if lost_receipt {
            assert_eq!(status.code(), Some(NO_CONSUMER_RECEIPT));
        } else {
            assert!(status.success(), "independent renewed client failed");
        }
        Ok(pid)
    }

    async fn caller_exit(
        &self,
        probe: &Probe,
        request: &RenewedRequest,
    ) -> TestResult<(u32, std::process::ExitStatus)> {
        let entry = if request.worker_pin.is_some() {
            "reopen::cold_host_delivery"
        } else {
            "reopen::cold_delivery"
        };
        let bytes = serde_json::to_vec(&(probe, self, request))?;
        assert!(bytes.len() < 16 * 1024);
        tokio::task::spawn_blocking(move || -> TestResult<(u32, std::process::ExitStatus)> {
            let mut child = Command::new(std::env::current_exe()?)
                .args(["--ignored", "--exact", entry])
                .stdin(Stdio::piped())
                .stdout(Stdio::null())
                .stderr(Stdio::null())
                .spawn()?;
            let pid = child.id();
            assert_ne!(pid, std::process::id());
            let mut input = child.stdin.take().ok_or("missing renewed stdin")?;
            let sent = input.write_all(&bytes);
            drop(input);
            let status = child.wait()?;
            sent?;
            Ok((pid, status))
        })
        .await?
    }

    pub async fn consume(
        &self,
        probe: &Probe,
        recovery: Option<&super::route::Recovered>,
        mut request: RenewedRequest,
    ) -> TestResult<RenewedResult> {
        assert!(request.phase == ResponsePhase::Normal);
        let pid = if let Some(route) = recovery {
            assert!(request.worker_pin.is_some() && request.successor && request.public_route);
            request.phase = ResponsePhase::DiscardAfterTerminal;
            let interrupted = self.invoke_caller(probe, &request).await?;
            let receipt = probe.root.join(format!("renewed-{interrupted}.json"));
            assert!(!receipt.try_exists()?);
            let journal = probe.root.join("ordinary.journal");
            let prior = {
                let persisted =
                    super::DurableInferenceControl::open(&journal, /*capacity*/ 32)?;
                assert!(persisted.native_record(super::STOP).is_none());
                let record = persisted
                    .native_record(RENEWED)
                    .ok_or("no persisted worker completion")?;
                assert_eq!(record.request.worker_generation, request.generation);
                assert!(
                    record
                        .observation
                        .as_ref()
                        .is_some_and(|result| result.terminal_observed && result.succeeded())
                );
                record.clone()
            };
            if request
                .worker_pin
                .as_ref()
                .is_some_and(WorkerPin::temporary_history)
            {
                assert!(!probe.root.join("b04-temporary-history").try_exists()?);
                eprintln!(
                    "B04_HISTORY marker_consumed=true dispatch=fixture replay=stock copy=stock"
                );
            }
            let state = route.terminal_checkpoint()?;
            eprintln!(
                "B04_RECOVER dropped=true caller_exit=73 terminal=true client_receipt=false calls=8 frames=3 journal={state}"
            );
            // Pass the same request and disk inputs, never the prior result.
            request.phase = ResponsePhase::ReadTerminal;
            let resumed = self.invoke_caller(probe, &request).await?;
            assert_ne!(interrupted, resumed);
            assert!(!receipt.try_exists()?);
            let reopened = super::DurableInferenceControl::open(&journal, /*capacity*/ 32)?;
            assert!(reopened.native_record(super::STOP).is_none());
            assert!(
                reopened.native_record(RENEWED) == Some(&prior),
                "terminal request changed"
            );
            assert_eq!(route.terminal_checkpoint()?, state);
            eprintln!(
                "B04_RECOVER fresh_caller=true terminal_unchanged=true calls=8 frames=3 journal={state}"
            );
            drop(reopened);
            if let Some(bytes) = route.dispatch_copy()? {
                use std::os::unix::fs::OpenOptionsExt;

                // The outstanding operation already ran to completion on the
                // original. Check an exact copy of the earlier callback state.
                let original = std::fs::read(&journal)?;
                assert!(bytes.len() < original.len() && original.starts_with(bytes));
                request.phase = ResponsePhase::ReadDispatchCopy;
                let replica = request.journal_path(probe);
                assert!(replica != journal);
                let mut file = File::options()
                    .write(true)
                    .create_new(true)
                    .mode(0o600)
                    .open(&replica)?;
                file.write_all(bytes)?;
                file.sync_all()?;
                drop(file);
                let pending = {
                    let copied =
                        super::DurableInferenceControl::open(&replica, /*capacity*/ 32)?;
                    let item = copied
                        .native_record(RENEWED)
                        .ok_or("missing dispatched request")?;
                    assert!(item.request == prior.request);
                    assert!(item.dispatch.is_some() && item.dispatch == prior.dispatch);
                    assert!(item.observation.is_none());
                    assert!(copied.native_record(super::STOP).is_none());
                    item.clone()
                };
                assert!(std::fs::read(&replica)? == bytes);
                eprintln!(
                    "B04_SNAPSHOT prefix=true dispatched=true observation=false isolated=true"
                );
                let inspected = self.invoke_caller(probe, &request).await?;
                assert!(inspected != interrupted && inspected != resumed);
                assert!(
                    !probe
                        .root
                        .join(format!("renewed-{inspected}.json"))
                        .try_exists()?
                );
                let after = super::DurableInferenceControl::open(&replica, /*capacity*/ 32)?;
                assert!(after.native_record(super::STOP).is_none());
                let final_record = after.native_record(RENEWED).ok_or("missing check record")?;
                assert!(
                    final_record.request == pending.request
                        && final_record.dispatch == pending.dispatch
                );
                let result = final_record
                    .observation
                    .as_ref()
                    .ok_or("no check observation")?;
                let reference = prior.observation.as_ref().ok_or("no host observation")?;
                assert!(result.thread_id == reference.thread_id && result.model == reference.model);
                assert!(result.model_provider == reference.model_provider);
                if result.terminal_observed {
                    assert!(result.succeeded() && result.output == reference.output);
                    assert!(!result.turn_id.is_empty() && result.turn_id == reference.turn_id);
                    assert!(
                        result
                            .codex_terminal_correlation_digest
                            .as_ref()
                            .is_some_and(|id| !id.is_empty())
                    );
                    eprintln!(
                        "B04_SNAPSHOT terminal=true correlated=true same_output=true worker_exit=0"
                    );
                } else {
                    assert!(held_without_evidence(result));
                    eprintln!(
                        "B04_SNAPSHOT terminal=false correlated=false reservation_held=true worker_exit=1"
                    );
                }
                if request
                    .worker_pin
                    .as_ref()
                    .is_some_and(WorkerPin::temporary_history)
                {
                    assert!(
                        result.terminal_observed && result.succeeded(),
                        "stock worker could not recover the test turn"
                    );
                } else if request
                    .worker_pin
                    .as_ref()
                    .is_some_and(WorkerPin::stock_reopen)
                {
                    assert!(!result.terminal_observed && held_without_evidence(result));
                }
                let updated = std::fs::read(&replica)?;
                assert!(updated.len() > bytes.len() && updated.starts_with(bytes));
                assert!(std::fs::read(&journal)? == original);
                assert_eq!(route.terminal_checkpoint()?, state);
                drop(after);
                tokio::time::timeout(
                    std::time::Duration::from_secs(10),
                    read_existing_thread(
                        probe,
                        &request,
                        pending.dispatch.as_ref().ok_or("no dispatch")?,
                        reference,
                    ),
                )
                .await??;
                std::fs::remove_file(&replica)?;
                eprintln!(
                    "B04_SNAPSHOT primary_unchanged=true new_receipt=false calls=8 frames=3 journal={state}"
                );
            }
            resumed
        } else {
            self.invoke_caller(probe, &request).await?
        };
        Self::receipt(probe, &request, pid)
    }

    fn receipt(probe: &Probe, request: &RenewedRequest, pid: u32) -> TestResult<RenewedResult> {
        let path = probe.root.join(format!("renewed-{pid}.json"));
        let result: RenewedResult = serde_json::from_reader(File::open(path)?.take(4096))?;
        assert_eq!(result.pid, pid);
        assert_eq!(result.selection, probe.selection);
        assert_eq!(result.generation, request.generation);
        Ok(result)
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
#[ignore = "requires the local renewal test, an existing issuer and private stdin"]
async fn cold_delivery() -> TestResult<()> {
    deliver(false).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
#[ignore = "requires the local worker CLI test and its private stdin"]
async fn cold_host_delivery() -> TestResult<()> {
    deliver(true).await
}

async fn deliver(through_cli: bool) -> TestResult<()> {
    use codex_hepta_infer_worker_host::final_use_authorizer::UnixFinalUseAuthorizer;
    use std::os::unix::fs::FileTypeExt;
    use std::os::unix::fs::MetadataExt;

    let (probe, pins, request): (Probe, ColdPins, RenewedRequest) =
        serde_json::from_reader(std::io::stdin().lock().take(16 * 1024))?;
    let caller = AgentId::parse(&probe.consumer).map_err(|error| error.to_string())?;
    let status = super::local_task::Exchange::child_read()?;
    if request.fifth() {
        assert!(
            through_cli
                && !request.public_route
                && !request.successor
                && request
                    .worker_pin
                    .as_ref()
                    .is_some_and(|p| p.fifth && !p.disposable && p.trial.is_none())
        );
    }
    let ColdUse::Observed { revision, value } = pins.rebuild(&probe).await? else {
        if request.phase == ResponsePhase::Fifth {
            let pid = std::process::id();
            let mut f = File::create_new(probe.root.join(format!("denied-{pid}")))?;
            f.write_all(&pid.to_be_bytes())?;
            f.sync_all()?;
            return Ok(());
        }
        if request.phase == ResponsePhase::FifthReplay {
            // Only ColdUse::SourceDenied reaches this branch. Keep the original failed exit.
            let pid = std::process::id();
            let mut f = File::create_new(probe.root.join(format!("replay-denied-{pid}")))?;
            f.write_all(&pid.to_be_bytes())?;
            f.sync_all()?;
        }
        if request.phase == ResponsePhase::ReadRestoredFourth {
            // This branch can only follow a typed source denial. Never open the
            // inference journal or start the worker to obtain a denied receipt.
            assert!(through_cli && request.public_route && request.successor);
            assert!(
                request
                    .worker_pin
                    .as_ref()
                    .is_some_and(WorkerPin::stock_reopen)
            );
            assert_eq!(request.key(), RENEWED);
            let pid = std::process::id();
            let marker = probe.root.join(format!("fourth-denied-{pid}"));
            let mut file = File::create_new(marker)?;
            file.write_all(&request.generation.to_be_bytes())?;
            file.sync_all()?;
        }
        return Err("renewed source unavailable".into());
    };
    if request.phase == ResponsePhase::ReadRestoredFourth {
        assert!(
            through_cli
                && request
                    .worker_pin
                    .as_ref()
                    .is_some_and(WorkerPin::stock_reopen)
        );
        assert_eq!(revision, 5);
    } else {
        assert_eq!(revision, if request.fifth() { 5 } else { 3 });
    }
    let scope = probe.root.join("effect");
    assert_eq!(request.verifier.authority_state_dir, scope.join("verifier"));
    assert!(request.verifier.issuer_socket.ends_with("issuer.sock"));
    let uid = std::fs::metadata(&scope)?.uid();
    assert_eq!(uid, request.verifier.issuer_uid);
    for socket in [&request.control_socket, &request.verifier.issuer_socket] {
        let meta = std::fs::symlink_metadata(socket)?;
        assert!(socket.is_absolute() && meta.file_type().is_socket());
        assert_eq!(meta.uid(), uid);
    }
    assert_eq!(through_cli, request.worker_pin.is_some());
    let mut journal =
        super::DurableInferenceControl::open(&request.journal_path(&probe), /*capacity*/ 32)?;
    if request.phase != ResponsePhase::Normal && !request.fifth() {
        assert!(through_cli && request.public_route && request.successor);
    }
    if request.phase == ResponsePhase::ReadDispatchCopy {
        let pending = journal
            .native_record(RENEWED)
            .ok_or("absent pending dispatch")?;
        assert!(pending.request.worker_generation == request.generation);
        assert!(pending.dispatch.is_some() && pending.observation.is_none());
    } else if matches!(
        request.phase,
        ResponsePhase::ReadTerminal
            | ResponsePhase::ReadCheckpoint
            | ResponsePhase::ReadRestoredFourth
            | ResponsePhase::FifthReplay
    ) {
        if request.phase == ResponsePhase::ReadCheckpoint {
            assert!(
                request
                    .worker_pin
                    .as_ref()
                    .is_some_and(WorkerPin::stock_reopen)
            );
            assert_eq!(request.key(), RENEWED);
            assert_eq!(revision, 3);
        }
        let saved = journal
            .native_record(request.key())
            .ok_or("lost durable result")?;
        assert_eq!(saved.request.worker_generation, request.generation);
        assert!(
            saved
                .observation
                .as_ref()
                .is_some_and(|out| out.terminal_observed && out.succeeded())
        );
    } else {
        assert!(journal.native_record(request.key()).is_none());
    }
    assert!(journal.native_record(super::STOP).is_none());
    let owner = AgentId::parse("00000000-0000-4000-8000-000000000031")
        .map_err(|error| error.to_string())?;
    let layout = codex_hepta_paths::HeptaFleetRoot::parse(probe.root.join("source-fleet"))?
        .layout()
        .agent(&owner);
    let source = memory::CognitiveStore::open(&layout).await?;
    let consumer = memory::FederationConsumerAccess::new(
        caller.clone(),
        memory::workspace_binding_digest(&probe.workspace),
    );
    let purpose = memory::SharedExperiencePurposeV1::Replay {
        parameter_scope: SCOPE.to_owned(),
        artifact_consumer: caller.clone(),
    };
    let replay = source
        .read_shared_experience(&consumer, &probe.policy, &purpose)
        .await?;
    assert_eq!(replay.policy_revision(), revision);
    assert_eq!(
        replay.source_support_digest().as_str(),
        Digest32::from_array(probe.support).to_string()
    );
    let mut prompt = if request.fifth() {
        fifth_prompt(value, &status.suffix)
    } else {
        renewed_prompt(value, &status.suffix)
    };
    if request.public_route {
        assert!(through_cli);
        super::route::append(&mut prompt, request.successor);
    }
    if let Some(pin) = &request.worker_pin {
        // Release the writer before the genuine host opens this same journal.
        drop(journal);
        source.revalidate_shared_experience(&replay).await?;
        assert!(!pin.disposable);
        pin.recheck()?;
        if request.phase == ResponsePhase::DiscardAfterTerminal
            && let Some(trial) = &pin.trial
        {
            assert!(trial.disposable && trial.trial.is_none());
            trial.run(&request, &probe, &prompt)?;
            assert!(!probe.root.join("b04-temporary-history").try_exists()?);
        } else {
            pin.run(&request, &probe, &prompt)?;
        }
        pin.recheck()?;
        source.revalidate_shared_experience(&replay).await?;
        if request.phase == ResponsePhase::ReadDispatchCopy {
            // This check is not an additional consumption.
            return Ok(());
        }
        if request.phase == ResponsePhase::DiscardAfterTerminal {
            // Exit this test subprocess before the caller receipt is created.
            // The worker has exited and its journal has been reopened already.
            std::process::exit(NO_CONSUMER_RECEIPT);
        }
    } else {
        let verifier = UnixFinalUseAuthorizer::from_config(request.verifier)?;
        let driver = super::AppServerModelDriver::new(super::NativeWorkerConfig {
            agentd_socket: request.control_socket,
            agent_id: caller,
            generation: request.generation,
            model: "gpt-5.2".to_owned(),
            timeout: std::time::Duration::from_secs(20),
        })?
        .with_turn_start_authorizer(std::sync::Arc::new(verifier));
        source.revalidate_shared_experience(&replay).await?;
        let output = driver
            .run(
                &mut journal,
                super::NativeAdmission {
                    request_id: RENEWED.to_owned(),
                    maximum_in_flight: 1,
                },
                prompt,
                /*context_query*/ None,
                &super::CancellationToken::new(),
            )
            .await?;
        assert!(output.succeeded());
        let record = journal
            .native_record(RENEWED)
            .ok_or("missing fourth record")?;
        assert_eq!(record.request.worker_generation, request.generation);
        assert_eq!(record.observation.as_ref(), Some(&output));
        assert!(journal.native_record(super::STOP).is_none());
        source.revalidate_shared_experience(&replay).await?;
        drop(journal);
    }
    let result = RenewedResult {
        pid: std::process::id(),
        selection: probe.selection,
        generation: request.generation,
        revision,
        value,
    };
    let mut file = File::create_new(probe.root.join(format!("renewed-{}.json", result.pid)))?;
    serde_json::to_writer(&mut file, &result)?;
    file.sync_all()?;
    Ok(())
}

// The isolated Cargo build must have produced this exact sibling executable.
// The environment may supply only the expected digest, never a command.
#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct WorkerPin {
    #[serde(default)]
    pub inspect_after_restart: bool,
    #[serde(default)]
    pub audit_revocation: bool,
    #[serde(default)]
    pub fifth: bool,
    #[serde(default)]
    trial: Option<Box<WorkerPin>>,
    #[serde(default)]
    disposable: bool,
    device: u64,
    inode: u64,
    bytes: u64,
    change: i64,
    nanos: i64,
    sha256: String,
}

impl WorkerPin {
    fn binary(disposable: bool) -> TestResult<PathBuf> {
        let resolved = codex_utils_cargo_bin::cargo_bin("hepta-infer-worker")?;
        let mut sibling = std::env::current_exe()?;
        assert!(sibling.pop());
        if sibling.ends_with("deps") {
            assert!(sibling.pop());
        }
        sibling.push("hepta-infer-worker");
        assert_eq!(resolved, sibling);
        assert_eq!(resolved.canonicalize()?, resolved);
        assert!(std::fs::symlink_metadata(&resolved)?.is_file());
        if disposable {
            sibling.set_file_name("hepta-infer-worker-b04-retained");
            assert!(sibling.canonicalize()? == sibling);
            assert!(std::fs::symlink_metadata(&sibling)?.is_file());
            return Ok(sibling);
        }
        Ok(resolved)
    }

    pub(super) fn stock_reopen(&self) -> bool {
        self.inspect_after_restart
            && self.audit_revocation
            && self.fifth
            && !self.disposable
            && self.trial.is_none()
    }

    pub fn temporary_history(&self) -> bool {
        !self.disposable && self.trial.is_some()
    }

    pub fn with_temporary_history() -> TestResult<Self> {
        let mut stock = Self::verify_build()?;
        let trial = Self::verify_binary(true)?;
        assert!(trial.sha256 != stock.sha256);
        assert!((trial.device, trial.inode) != (stock.device, stock.inode));
        stock.trial = Some(Box::new(trial));
        Ok(stock)
    }

    pub fn verify_build() -> TestResult<Self> {
        Self::verify_binary(false)
    }

    fn verify_binary(disposable: bool) -> TestResult<Self> {
        use sha2::Digest;
        use std::os::unix::fs::MetadataExt;

        let expected = std::env::var(if disposable {
            "HEPTA_B04_RETAINED_SHA256"
        } else {
            "HEPTA_B04_WORKER_SHA256"
        })?;
        assert_eq!(expected.len(), 64);
        let path = Self::binary(disposable)?;
        let mut file = File::open(path)?;
        let meta = file.metadata()?;
        let mut hasher = sha2::Sha256::new();
        let mut buffer = vec![0_u8; 64 * 1024];
        loop {
            let count = file.read(&mut buffer)?;
            if count == 0 {
                break;
            }
            hasher.update(&buffer[..count]);
        }
        let sha256 = Digest32::from_array(hasher.finalize().into()).to_string();
        assert_eq!(sha256, expected);
        let pin = Self {
            fifth: false,
            inspect_after_restart: false,
            audit_revocation: false,
            trial: None,
            disposable,
            device: meta.dev(),
            inode: meta.ino(),
            bytes: meta.len(),
            change: meta.ctime(),
            nanos: meta.ctime_nsec(),
            sha256,
        };
        pin.recheck()?;
        if disposable {
            eprintln!(
                "B04_HISTORY verified_sha256={} bytes={}",
                pin.sha256, pin.bytes
            );
        } else {
            eprintln!(
                "B04_HOST verified_sha256={} bytes={}",
                pin.sha256, pin.bytes
            );
        }
        Ok(pin)
    }

    fn recheck(&self) -> TestResult<PathBuf> {
        use std::os::unix::fs::MetadataExt;

        let path = Self::binary(self.disposable)?;
        let meta = std::fs::metadata(&path)?;
        assert_eq!(meta.dev(), self.device);
        assert_eq!(meta.ino(), self.inode);
        assert_eq!(meta.len(), self.bytes);
        assert_eq!(meta.ctime(), self.change);
        assert_eq!(meta.ctime_nsec(), self.nanos);
        Ok(path)
    }

    fn run(&self, request: &RenewedRequest, probe: &Probe, prompt: &str) -> TestResult<()> {
        use std::os::unix::fs::OpenOptionsExt;
        let path = self.recheck()?;
        let config = probe.root.join("effect").join("local-verifier.json");
        let mut file = std::fs::OpenOptions::new()
            .create_new(true)
            .write(true)
            .mode(0o600)
            .open(&config)?;
        serde_json::to_writer(&mut file, &request.verifier)?;
        file.sync_all()?;
        drop(file);
        let journal = request.journal_path(probe);
        let mut worker = Command::new(&path)
            .env_clear()
            .env("HOME", &probe.root)
            .env("TMPDIR", &probe.root)
            .current_dir(&probe.root)
            .args(["--profile", "native-app-server", "--agentd-socket"])
            .arg(&request.control_socket)
            .arg("--agent-id")
            .arg(&probe.consumer)
            .arg("--generation")
            .arg(request.generation.to_string())
            .args(["--model", "gpt-5.2", "--journal"])
            .arg(&journal)
            .args(["--request-id", request.key(), "--maximum-in-flight", "1"])
            .args(["--timeout-ms", "20000", "--final-use-authority-config"])
            .arg(&config)
            .stdin(Stdio::piped())
            .stdout(if request.phase == ResponsePhase::DiscardAfterTerminal {
                Stdio::null()
            } else {
                Stdio::piped()
            })
            .stderr(Stdio::null())
            .spawn()?;
        assert_ne!(worker.id(), std::process::id());
        let mut input = worker.stdin.take().ok_or("missing worker stdin")?;
        let sent = input.write_all(prompt.as_bytes());
        drop(input);
        let output = worker.wait_with_output()?;
        std::fs::remove_file(&config)?;
        sent?;
        if request.phase != ResponsePhase::ReadDispatchCopy {
            assert!(output.status.success(), "host command failed");
        }
        self.recheck()?;
        let opened = super::DurableInferenceControl::open(&journal, /*capacity*/ 32)?;
        let record = opened
            .native_record(request.key())
            .ok_or("missing host record")?;
        assert_eq!(record.request.worker_generation, request.generation);
        let saved = record.observation.as_ref().ok_or("missing host output")?;
        if request.phase == ResponsePhase::ReadDispatchCopy {
            let host_output: serde_json::Value = serde_json::from_slice(&output.stdout)?;
            assert!(host_output == serde_json::to_value(saved)?);
            if saved.terminal_observed {
                assert!(output.status.success() && saved.succeeded());
            } else {
                assert!(output.status.code() == Some(1) && held_without_evidence(saved));
            }
            return Ok(());
        }
        assert!(saved.succeeded());
        if request.phase == ResponsePhase::DiscardAfterTerminal {
            assert!(output.stdout.is_empty() && saved.terminal_observed);
        } else {
            let host_output: serde_json::Value = serde_json::from_slice(&output.stdout)?;
            assert_eq!(host_output, serde_json::to_value(saved)?);
        }
        assert!(opened.native_record(super::STOP).is_none());
        Ok(())
    }
}

// An explicit hold is not a successful reconciliation.
fn held_without_evidence(
    result: &codex_hepta_infer_core::durable_control::native::NativeRunOutput,
) -> bool {
    use codex_hepta_infer_core::durable_control::native::NativeBoundaryStatus;
    use codex_hepta_infer_core::durable_control::native::NativeRunStatus;

    !result.terminal_observed
        && !result.succeeded()
        && result.output.is_empty()
        && result.status == NativeRunStatus::Indeterminate
        && result.boundary_status == NativeBoundaryStatus::Indeterminate
        && result.codex_terminal_correlation_digest.is_none()
        && result.stop_reason.as_deref()
            == Some(
                "reopened after possible dispatch; thread/read found no exact terminal evidence; reservation held, no replay",
            )
}

async fn read_existing_thread(
    probe: &Probe,
    request: &RenewedRequest,
    dispatch: &codex_hepta_infer_core::durable_control::native::NativeDispatch,
    reference: &codex_hepta_infer_core::durable_control::native::NativeRunOutput,
) -> TestResult<()> {
    use codex_app_server_client::RemoteAppServerClient;
    use codex_app_server_client::RemoteAppServerConnectArgs;
    use codex_app_server_client::RemoteAppServerEndpoint;
    use codex_app_server_client::RemoteObservedTypedRequestError;
    use codex_app_server_protocol::ClientRequest;
    use codex_app_server_protocol::RequestId;
    use codex_app_server_protocol::ThreadItem;
    use codex_app_server_protocol::ThreadReadParams;
    use codex_app_server_protocol::ThreadReadResponse;
    use codex_utils_absolute_path::AbsolutePathBuf;

    // Independent test observation after checking the worker result. No
    // turn/start, user content, identifiers or server messages are emitted.
    assert!(request.phase == ResponsePhase::ReadDispatchCopy);
    assert!(reference.thread_id == dispatch.thread_id);
    let owner = codex_hepta_agentd::AgentdClient::new(
        request.control_socket.clone(),
        AgentId::parse(&probe.consumer).map_err(|error| error.to_string())?,
        request.generation,
    )?;
    let health = owner.health().await?;
    assert!(health.ready && !health.fenced);
    let ingress = owner.session_ingress().await?;
    let socket_path = AbsolutePathBuf::from_absolute_path(ingress.socket_path)?;
    let client = RemoteAppServerClient::connect_with_bounded_events(
        RemoteAppServerConnectArgs {
            endpoint: RemoteAppServerEndpoint::UnixSocket { socket_path },
            client_name: "hepta-local-test-reader".to_owned(),
            client_version: env!("CARGO_PKG_VERSION").to_string(),
            experimental_api: true,
            mcp_server_openai_form_elicitation: false,
            opt_out_notification_methods: Vec::new(),
            channel_capacity: 32,
        },
        64,
    )
    .await?;
    let observed_home = client.codex_home().ok_or("missing local home")?.to_string();
    assert!(Some(observed_home.as_str()) == health.home_root.to_str());
    assert!(dispatch.app_server_version.is_some());
    assert!(client.server_version() == dispatch.app_server_version.as_deref());
    let result = client
        .request_typed_observed_response::<ThreadReadResponse>(ClientRequest::ThreadRead {
            request_id: RequestId::Integer(27),
            params: ThreadReadParams {
                thread_id: dispatch.thread_id.clone(),
                include_turns: true,
            },
        })
        .await;
    match result {
        Ok(view) => {
            let thread = &view.response().thread;
            assert!(thread.id == dispatch.thread_id);
            assert!(thread.model_provider == dispatch.model_provider);
            if let Some(turn) = thread
                .turns
                .iter()
                .find(|turn| turn.id == reference.turn_id)
            {
                let mut text = String::new();
                for item in &turn.items {
                    if let ThreadItem::AgentMessage { text: part, .. } = item {
                        text.push_str(part);
                    }
                }
                assert!(text == reference.output);
                eprintln!("B04_THREAD ready=true identity=true status=read turn=true output=true");
            } else {
                eprintln!(
                    "B04_THREAD ready=true identity=true status=read turn=false output=false"
                );
                assert!(
                    !request
                        .worker_pin
                        .as_ref()
                        .is_some_and(WorkerPin::temporary_history)
                );
            }
        }
        Err(RemoteObservedTypedRequestError::Server { observed }) => {
            let mentions_ephemeral = observed
                .error()
                .message
                .to_ascii_lowercase()
                .contains("ephemeral");
            eprintln!(
                "B04_THREAD ready=true identity=true status=server_error mentions_ephemeral={mentions_ephemeral}"
            );
            assert!(
                !request
                    .worker_pin
                    .as_ref()
                    .is_some_and(WorkerPin::temporary_history)
            );
        }
        Err(_) => return Err("thread/read did not receive an observed response".into()),
    }
    let _ = client.shutdown().await;
    Ok(())
}
