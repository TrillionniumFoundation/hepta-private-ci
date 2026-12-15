//! Real SQLite owner construction with an explicit checkpoint protocol fixture.
//! These tests do not establish a Root deployment, signer or durable peer.

use super::*;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_memory::CognitiveCheckpointCommand;
use codex_hepta_memory::CognitiveCheckpointHead;
use codex_hepta_memory::CognitiveCheckpointPeerLifetime;
use codex_hepta_memory::CognitiveCheckpointRequest;
use codex_hepta_memory::CognitiveCheckpointResponse;
use codex_hepta_memory::CognitiveCheckpointRetainedProposal;
use codex_hepta_memory::CognitiveCheckpointRetainedRequest;
use codex_hepta_memory::CognitiveCheckpointStatus;
use codex_hepta_memory::CognitiveCheckpointToken;
use codex_hepta_memory::ObjectiveSenderCheckpointError;
use codex_hepta_memory::ProductionAuthorityToken;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use std::error::Error;
use std::fs;
use std::path::PathBuf;
use std::sync::Mutex;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

const LEASE: &str = "protected-factory-construction";

struct ConstructionPeer {
    receipt: Mutex<CognitiveCheckpointReceipt>,
    calls: AtomicUsize,
}

impl ConstructionPeer {
    fn exchange_fixture(&self, bytes: &[u8]) -> anyhow::Result<Vec<u8>> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        let request: CognitiveCheckpointRequest = serde_json::from_slice(bytes)?;
        let mut current = self
            .receipt
            .lock()
            .unwrap_or_else(|_| panic!("construction fixture receipt mutex poisoned"));
        match request.command {
            CognitiveCheckpointCommand::ReadHead => {}
            CognitiveCheckpointCommand::BeginWrites => {
                assert_eq!(request.expected, Some(current.token.clone()));
                assert_eq!(current.head.phase, CognitiveCheckpointPhase::Current);
                let predecessor_token = current.token.clone();
                current.head.phase = CognitiveCheckpointPhase::Dirty;
                current.head.counter += 1;
                current.head.last_mutation_sequence =
                    u64::from_str_radix(&request.request_id[16..], 16)?;
                current.head.last_request = Some(CognitiveCheckpointRetainedRequest {
                    request_id: request.request_id.clone(),
                    request_sha256: Sha256Digest::for_bytes(bytes),
                    command: request.command,
                    predecessor_token,
                });
                current.token.counter = current.head.counter;
                current.token.head_sha256 =
                    Sha256Digest::for_bytes(&serde_json::to_vec(&current.head)?);
            }
            CognitiveCheckpointCommand::PreparePublication
            | CognitiveCheckpointCommand::CommitPublication => {
                assert_eq!(request.expected, Some(current.token.clone()));
                let predecessor_token = current.token.clone();
                if request.command == CognitiveCheckpointCommand::PreparePublication {
                    assert_eq!(current.head.phase, CognitiveCheckpointPhase::Dirty);
                    let proposal = request
                        .proposal
                        .ok_or_else(|| anyhow::anyhow!("fixture publication proposal missing"))?;
                    current.head.phase = CognitiveCheckpointPhase::Publishing;
                    current.head.proposal = Some(CognitiveCheckpointRetainedProposal {
                        request_id: request.request_id.clone(),
                        cut: proposal.cut,
                        writer_fence: proposal.writer_fence,
                    });
                } else {
                    assert_eq!(current.head.phase, CognitiveCheckpointPhase::Publishing);
                    current.head.last_current = current
                        .head
                        .proposal
                        .take()
                        .ok_or_else(|| anyhow::anyhow!("fixture retained proposal missing"))?
                        .cut;
                    current.head.phase = CognitiveCheckpointPhase::Current;
                }
                current.head.counter += 1;
                current.head.last_mutation_sequence =
                    u64::from_str_radix(&request.request_id[16..], 16)?;
                current.head.last_request = Some(CognitiveCheckpointRetainedRequest {
                    request_id: request.request_id.clone(),
                    request_sha256: Sha256Digest::for_bytes(bytes),
                    command: request.command,
                    predecessor_token,
                });
                current.token.counter = current.head.counter;
                current.token.head_sha256 =
                    Sha256Digest::for_bytes(&serde_json::to_vec(&current.head)?);
            }
            CognitiveCheckpointCommand::FencePublisher => {
                return Err(ObjectiveSenderCheckpointError::Refused.into());
            }
        }
        Ok(serde_json::to_vec(&CognitiveCheckpointResponse {
            schema_version: 1,
            request_id: request.request_id,
            status: CognitiveCheckpointStatus::Ack,
            reason: None,
            token: Some(current.token.clone()),
            head: Some(current.head.clone()),
        })?)
    }
}

impl CognitiveCheckpointTransport for ConstructionPeer {
    async fn exchange(&self, bytes: &[u8]) -> Result<Vec<u8>, ObjectiveSenderCheckpointError> {
        self.exchange_fixture(bytes).map_err(|error| {
            match error.downcast::<ObjectiveSenderCheckpointError>() {
                Ok(error) => error,
                // A malformed fixture must fail the test, never masquerade as
                // an expected owner refusal in a negative product assertion.
                Err(error) => panic!("invalid construction checkpoint fixture: {error}"),
            }
        })
    }
}

struct BindingVerifier {
    authority: ProductionAuthorityLease,
    checks: AtomicUsize,
    deny_on_check: usize,
}

impl ProductionAuthorityVerifier for BindingVerifier {
    fn verify(&self, authority: &ProductionAuthorityLease, owner: &AgentId) -> Result<(), String> {
        if authority != &self.authority || &authority.agent_id != owner {
            return Err("fixture authority or owner differs".into());
        }
        Ok(())
    }

    fn verify_sender_process_binding(
        &self,
        authority: &ProductionAuthorityLease,
        owner: &AgentId,
        lease_id: &str,
        local_generation: u64,
        spawn_generation: u64,
    ) -> Result<(), String> {
        self.verify(authority, owner)?;
        let check = self.checks.fetch_add(1, Ordering::SeqCst) + 1;
        if check >= self.deny_on_check
            || lease_id != LEASE
            || local_generation != 1
            || spawn_generation != 1
        {
            return Err("fixture process binding is no longer authorized".into());
        }
        Ok(())
    }
}

struct OwnerFixture {
    _directory: tempfile::TempDir,
    config: AgentdConfig,
    authority: ProductionAuthorityLease,
    verifier: Arc<BindingVerifier>,
    source_path: PathBuf,
    source_bytes: Vec<u8>,
    anchor: CognitiveRecoveryAnchor,
    peer: Arc<ConstructionPeer>,
}

impl OwnerFixture {
    async fn new(deny_on_check: usize) -> Result<Self, Box<dyn Error>> {
        let directory = tempfile::tempdir()?;
        let root = directory.path().canonicalize()?;
        let fleet_path = root.join("fleet");
        let fleet = HeptaFleetRoot::parse(fleet_path.clone())?;
        let registry = FleetRegistry::initialize(fleet.clone())?;
        let workspace = root.join("workspace");
        fs::create_dir(&workspace)?;
        let owner = AgentId::parse("00000000-0000-4000-8000-00000000c072")?;
        let record = registry.register(AgentManifest::new(
            owner.clone(),
            WorkspaceBinding::new(workspace.clone(), &fleet)?,
            ResourceBudget::local_default(),
        )?)?;
        registry.compare_and_transition(
            &owner,
            /*expected_generation*/ 0,
            AgentLifecycle::Starting,
        )?;
        let config = AgentdConfig::load(
            fleet_path,
            owner.clone(),
            /*spawn_generation*/ 1,
            record.layout.home_root().to_path_buf(),
            record.layout.run_root().to_path_buf(),
            record.layout.home_root().to_path_buf(),
            workspace,
        )?;
        // Fresh genesis is a test fixture; production construction below
        // receives only its independently retained exact cut, not this store handle.
        let store = CognitiveStore::open(&record.layout).await?;
        let anchor = store.recovery_anchor().await?;
        let source_path = store.path().to_path_buf();
        store.close().await;
        let source_bytes = fs::read(&source_path)?;
        let now = SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs();
        let authority = ProductionAuthorityLease::from_verified_parts(
            owner.clone(),
            Sha256Digest::for_bytes(root.to_string_lossy().as_bytes()),
            /*authority_epoch*/ 13,
            /*owner_epoch*/ 17,
            now + 300,
            ProductionAuthorityToken::from_verified_bytes(
                root.join("fixture-fence")
                    .to_string_lossy()
                    .as_bytes()
                    .to_vec(),
            )?,
        )?;
        let verifier = Arc::new(BindingVerifier {
            authority: authority.clone(),
            checks: AtomicUsize::new(0),
            deny_on_check,
        });
        let head = CognitiveCheckpointHead {
            schema_version: 1,
            owner_agent_id: owner,
            publisher_epoch: 1,
            counter: 1,
            last_mutation_sequence: 0,
            writer_binding: CognitiveCheckpointWriterBinding {
                lease_id: LEASE.into(),
                generation: 1,
                authority_epoch: authority.authority_epoch,
                owner_epoch: authority.owner_epoch,
                authority_grant_digest: authority.grant_digest.clone(),
                fencing_token_digest: authority.fencing_token_digest()?,
                expires_at_unix_seconds: authority.lease_expires_at_unix_seconds,
            },
            peer_lifetime: CognitiveCheckpointPeerLifetime {
                uid: 1,
                pid: 1,
                boot_id: "construction-protocol-fixture".into(),
                process_start_ticks: 1,
            },
            phase: CognitiveCheckpointPhase::Current,
            last_current: anchor.clone(),
            proposal: None,
            last_request: None,
        };
        let token = CognitiveCheckpointToken {
            publisher_epoch: head.publisher_epoch,
            counter: head.counter,
            head_sha256: Sha256Digest::for_bytes(&serde_json::to_vec(&head)?),
        };
        let peer = Arc::new(ConstructionPeer {
            receipt: Mutex::new(CognitiveCheckpointReceipt { head, token }),
            calls: AtomicUsize::new(0),
        });
        Ok(Self {
            _directory: directory,
            config,
            authority,
            verifier,
            source_path,
            source_bytes,
            anchor,
            peer,
        })
    }

    fn inputs(&self) -> AgentdProtectedCheckpointInputs<ConstructionPeer> {
        AgentdProtectedCheckpointInputs {
            transport: Arc::clone(&self.peer),
            current_receipt: self.peer.receipt.lock().unwrap().clone(),
            deadline: Duration::from_secs(2),
        }
    }
}

#[tokio::test]
async fn protected_factory_checks_all_current_bindings_and_reuses_the_recovered_owner()
-> Result<(), Box<dyn Error>> {
    let fixture = OwnerFixture::new(/*deny_on_check*/ usize::MAX).await?;
    for field in 0..10 {
        let mut inputs = fixture.inputs();
        let binding = &mut inputs.current_receipt.head.writer_binding;
        match field {
            0 => binding.lease_id.push('x'),
            1 => binding.generation += 1,
            2 => binding.authority_epoch += 1,
            3 => binding.owner_epoch += 1,
            4 => binding.authority_grant_digest = Sha256Digest::for_bytes(b"wrong grant"),
            5 => binding.fencing_token_digest = Sha256Digest::for_bytes(b"wrong token"),
            6 => binding.expires_at_unix_seconds += 1,
            7 => {
                inputs.current_receipt.head.owner_agent_id =
                    AgentId::parse("00000000-0000-4000-8000-00000000c073")?
            }
            8 => inputs.current_receipt.head.phase = CognitiveCheckpointPhase::Dirty,
            9 => inputs.current_receipt.head.phase = CognitiveCheckpointPhase::Fenced,
            _ => unreachable!(),
        }
        let result = AgentdProductionWriterHost::open_with_protected_recovery(
            &fixture.config,
            fixture.authority.clone(),
            fixture.verifier.clone(),
            LEASE,
            /*lease_generation*/ 1,
            inputs,
        )
        .await;
        assert!(matches!(result, Err(AgentdError::GenerationFenced(_))));
    }
    assert_eq!(fixture.peer.calls.load(Ordering::SeqCst), 0);
    assert_eq!(fixture.verifier.checks.load(Ordering::SeqCst), 0);
    assert_eq!(fs::read(&fixture.source_path)?, fixture.source_bytes);

    let (host, _checkpoint) = AgentdProductionWriterHost::open_with_protected_recovery(
        &fixture.config,
        fixture.authority.clone(),
        fixture.verifier.clone(),
        LEASE,
        /*lease_generation*/ 1,
        fixture.inputs(),
    )
    .await?;
    assert_eq!(fixture.verifier.checks.load(Ordering::SeqCst), 2);
    assert_eq!(host.recovered_source_anchor(), Some(&fixture.anchor));
    assert!(host.production_mutation().is_some());
    assert_eq!(
        fixture.peer.receipt.lock().unwrap().head.phase,
        CognitiveCheckpointPhase::Dirty
    );
    let runtime = host.cognitive_runtime();
    let store = runtime
        .available_store()
        .ok_or("original owner unavailable")?;
    // Exact-cut recovery publishes a fresh generation; the retained input
    // database remains immutable. Read the publication pointer independently
    // so this checks the same recovered owner used by the writer and read side.
    let cognitive_root = fixture.config.identity().layout.cognitive_root();
    let active_generation = fs::read_to_string(cognitive_root.join(".cognitive-active-v1"))?;
    let recovered_path = cognitive_root.join(active_generation.trim());
    assert_ne!(recovered_path, fixture.source_path);
    assert_eq!(store.path(), recovered_path.as_path());
    assert_eq!(fs::read(&fixture.source_path)?, fixture.source_bytes);
    let writer = host.writer();
    writer
        .admit("protected-construction-proof", "test", "{}")
        .await?;
    let live = writer.recovery_anchor().await?;
    assert_ne!(live, fixture.anchor);
    assert_eq!(store.recovery_anchor().await?, live);
    assert_eq!(host.recovered_source_anchor(), Some(&fixture.anchor));
    assert_eq!(fs::read(&fixture.source_path)?, fixture.source_bytes);
    assert_eq!(
        fs::read_to_string(cognitive_root.join(".cognitive-active-v1"))?,
        active_generation
    );
    store.as_ref().clone().close().await;
    Ok(())
}

#[tokio::test]
async fn revoked_sender_binding_refuses_both_factories_before_recovery_io()
-> Result<(), Box<dyn Error>> {
    let fixture = OwnerFixture::new(/*deny_on_check*/ 1).await?;
    let result = AgentdProductionWriterHost::open_with_protected_recovery(
        &fixture.config,
        fixture.authority.clone(),
        fixture.verifier.clone(),
        LEASE,
        /*lease_generation*/ 1,
        fixture.inputs(),
    )
    .await;
    assert!(matches!(result, Err(AgentdError::GenerationFenced(_))));
    let legacy = AgentdProductionWriterHost::open_with_recovery(
        &fixture.config,
        CognitiveRecoveryRequirement::ExactCurrentCut(&fixture.anchor),
        fixture.authority.clone(),
        fixture.verifier.clone(),
        LEASE,
        /*lease_generation*/ 1,
    )
    .await;
    assert!(matches!(legacy, Err(AgentdError::GenerationFenced(_))));
    assert_eq!(fixture.verifier.checks.load(Ordering::SeqCst), 2);
    assert_eq!(fixture.peer.calls.load(Ordering::SeqCst), 0);
    assert_eq!(fs::read(&fixture.source_path)?, fixture.source_bytes);
    assert_eq!(
        fixture.peer.receipt.lock().unwrap().head.phase,
        CognitiveCheckpointPhase::Current
    );
    Ok(())
}

#[tokio::test]
async fn sender_revoked_during_recovery_returns_no_host_and_keeps_checkpoint_dirty()
-> Result<(), Box<dyn Error>> {
    let fixture = OwnerFixture::new(/*deny_on_check*/ 2).await?;
    let result = AgentdProductionWriterHost::open_with_protected_recovery(
        &fixture.config,
        fixture.authority.clone(),
        fixture.verifier.clone(),
        LEASE,
        /*lease_generation*/ 1,
        fixture.inputs(),
    )
    .await;
    assert!(matches!(result, Err(AgentdError::GenerationFenced(_))));
    assert_eq!(fixture.verifier.checks.load(Ordering::SeqCst), 2);
    assert!(
        fixture.peer.calls.load(Ordering::SeqCst) > 0,
        "post-acquisition refusal must follow the actual checkpoint protocol"
    );
    assert_eq!(
        fixture.peer.receipt.lock().unwrap().head.phase,
        CognitiveCheckpointPhase::Dirty
    );
    Ok(())
}

#[cfg(target_os = "linux")]
#[path = "notes_local_handoff_tests.rs"]
mod local_handoff;
