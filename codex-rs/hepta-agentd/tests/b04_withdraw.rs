//! Isolated ed09 fixture. No network, effect grant, app-server or customer.
//! Keep Replay live throughout. Withdraw dataset A, then independently grant,
//! train, publish and select B. Never reinstate A, even after reopening.
#![cfg(unix)]

use std::fs::File;
use std::path::Path;
use std::sync::Arc;

use codex_hepta_agentd::AgentdSharedReplayHostV1;
use codex_hepta_agentd::PublishedSharedTerminalCandidateV1;
use codex_hepta_agentd::PublishedSharedTerminalModelV1;
use codex_hepta_agentd::SharedTerminalCandidateV1;
use codex_hepta_agentd::SharedTerminalCellError;
use codex_hepta_agentd::SharedTerminalPublicationErrorV1;
use codex_hepta_bellman_operator::LoadedTabularOperatorV1;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_learning_artifacts as art;
use codex_hepta_learning_ledger as log;
use codex_hepta_memory as memory;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

#[path = "support/terminal_cell_owner.rs"]
mod cell;
#[allow(dead_code, reason = "only the common clock and error alias are used")]
#[path = "../src/native_terminal_owners_test_support.rs"]
mod owners;
#[path = "support/terminal_publication_owner.rs"]
mod publication;
#[path = "support/b04_withdraw_probe.rs"]
mod reopen;

use cell::digest;
use cell::id;
use owners::TestResult;

const OWNER_TIME: u64 = 50;
const SCOPE: &str = "b04.terminal";

// A public current view is intentionally opaque. Require the exact signed
// record to exist, authenticate it through the owner reader, then match the
// latest witness and snapshot to both the expected record and service view.
fn assert_current(
    files: &publication::PublicationFixture,
    current: &art::VerifiedCurrentRegistryViewV1,
    expected: &art::SignedCurrentArtifactHeadV1,
) -> TestResult<()> {
    let trust = &files.config.trust;
    let reader = art::ArtifactOwnerCurrentReaderV1::open_existing(
        &files.config.root,
        trust.clone(),
        expected.clone(),
        OWNER_TIME,
    )?;
    let latest = reader.current_registry_view(OWNER_TIME)?;
    let proof = art::validate_registry_head_witness(
        &expected.witness,
        &art::RegistryHeadRequirementV1 {
            registry_id: trust.registry_id.clone(),
            minimum_generation: trust.minimum_registry_generation,
            expected_predecessor_head_digest: expected.witness.predecessor_head_digest,
            minimum_authority_epoch: trust.minimum_authority_epoch,
            now: OWNER_TIME,
        },
    )?;
    assert_eq!(proof.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(
        expected.withdrawal_scope_digest,
        trust.withdrawal_scope_digest
    );
    assert_eq!(expected.binding, files.config.storage_binding);
    assert_eq!(current.receipt().binding, expected.binding);
    assert_eq!(current.receipt().head_digest, expected.witness.head_digest);
    assert_eq!(current.witness_digest(), proof.witness_digest);
    assert_eq!(latest.receipt(), current.receipt());
    assert_eq!(latest.witness_digest(), current.witness_digest());
    assert_eq!(latest.trust_digest(), current.trust_digest());
    Ok(())
}

fn selection_fields(
    fresh: bool,
    head: &art::VerifiedCurrentRegistryViewV1,
    trust: &art::ArtifactOwnerTrustV1,
    trusted: &art::TrustedArtifactSelectorV1,
) -> TestResult<art::SignedArtifactSelectionV1> {
    let manifest = head
        .registry()
        .manifest(&id(if fresh { "b04.clean.cell" } else { "b04.cell" }))
        .ok_or("missing fixture manifest")?;
    Ok(art::SignedArtifactSelectionV1 {
        selection_id: id(if fresh {
            "b04.fresh.selection"
        } else {
            "b04.selection"
        }),
        artifact_id: manifest.artifact_id.clone(),
        registry_id: trust.registry_id.clone(),
        withdrawal_scope_digest: trust.withdrawal_scope_digest,
        registry_head_digest: head.receipt().head_digest,
        current_witness_digest: head.witness_digest(),
        current_trust_digest: head.trust_digest(),
        artifact_kind: manifest.kind,
        artifact_generation: manifest.generation,
        predecessor_id: manifest.predecessor_id.clone(),
        content_digest: manifest.content_digest,
        objective_digest: manifest.objective_digest,
        support_digest: manifest.support_digest,
        compatibility_digest: manifest.compatibility_digest,
        encoded_size_bytes: manifest.encoded_size_bytes,
        selector_id: trusted.selector_id.clone(),
        selector_credential_digest: digest("b04.selector-credential"),
        signing_key_digest: Digest32::of_bytes(&trusted.verifying_key),
        authority_epoch: 1,
        issued_at: OWNER_TIME,
        expires_at: 80,
        signature: [0; 64],
    })
}

fn persist_ticket(
    directory: &std::path::Path,
    fresh: bool,
    ticket: &art::SignedArtifactSelectionV1,
) -> TestResult<()> {
    use std::io::Write;
    let mut file = std::fs::File::create_new(directory.join(ticket_file(fresh)))?;
    file.write_all(&ticket.signing_bytes())?;
    file.write_all(&ticket.signature)?;
    file.sync_all()?;
    std::fs::File::open(directory)?.sync_all()?;
    Ok(())
}

fn ticket_file(fresh: bool) -> &'static str {
    if fresh {
        "fresh-selection.v1"
    } else {
        "selection.v1"
    }
}

struct PublicationSelection<'a> {
    files: &'a publication::PublicationFixture,
    owner: &'a art::LearningArtifactOwnerService,
    request: &'a art::LearningArtifactPublishRequestV1,
    publication: PublishedSharedTerminalCandidateV1,
    candidate: &'a SharedTerminalCandidateV1,
    replay: &'a memory::SharedExperienceUseV1,
    ledger: &'a log::LedgerWriter,
    selector: (
        &'a art::ArtifactSelectionVerifierV1,
        &'a art::TrustedArtifactSelectorV1,
        &'a SigningKey,
    ),
    fresh: bool,
}

struct Fixture<'a> {
    source: &'a memory::CognitiveStore,
    access: &'a memory::CognitiveAccess,
    agent: &'a AgentId,
    consumer: &'a memory::FederationConsumerAccess,
    host: &'a AgentdSharedReplayHostV1,
    root: &'a Path,
    workspace: &'a Path,
}

impl Fixture<'_> {
    async fn train(
        &self,
        ledger: &mut log::LedgerWriter,
        previous: Option<&memory::SharedExperienceUseV1>,
    ) -> TestResult<(memory::SharedExperienceUseV1, SharedTerminalCandidateV1)> {
        let source = self.source;
        let access = self.access;
        let agent = self.agent;
        let consumer = self.consumer;
        let host = self.host;
        let fresh = previous.is_some();
        let (label, description, rewards) = if fresh {
            (
                "b04.clean",
                "distinct replacement observations",
                [("read", FixedQ32::ZERO), ("abstain", FixedQ32::ONE)],
            )
        } else {
            (
                "b04.observed",
                "two synthetic observations",
                [("read", FixedQ32::ONE), ("abstain", FixedQ32::ZERO)],
            )
        };
        let now = i64::try_from(owners::now_ms()? / 1_000)?;
        let citation = source
            .append_source(
                access,
                &memory::SourceDraft {
                    scope: memory::CognitiveScope::AgentPrivate,
                    kind: memory::LedgerSourceKind::PersistedToolResult,
                    event_key: label.into(),
                    content: description.as_bytes().to_vec(),
                    observed_at_unix_seconds: now,
                },
            )
            .await?;
        let fact = source
            .remember_memory(
                access,
                &memory::MemoryDraft {
                    stable_key: label.into(),
                    revision: memory::MemoryRevisionDraft {
                        scope: memory::CognitiveScope::AgentPrivate,
                        content: description.into(),
                        verification: memory::MemoryVerification::Verified,
                        lifecycle: memory::MemoryLifecycleState::Active,
                        valid_from_unix_seconds: now,
                        valid_to_unix_seconds: None,
                        citations: vec![citation],
                    },
                },
            )
            .await?;
        let grant = memory::SharedExperienceGrantV1 {
            memory_id: fact.id.memory_id.clone(),
            memory_revision: fact.id.revision,
            consumer: consumer.clone(),
            purpose: memory::SharedExperiencePurposeV1::Replay {
                parameter_scope: SCOPE.into(),
                artifact_consumer: agent.clone(),
            },
            expires_at_unix_seconds: now + 3_600,
        };
        let replay = source
            .grant_shared_experience(access, &grant, /*expected_revision*/ 0)
            .await?;
        let support: Digest32 = replay
            .source_support_digest()
            .as_str()
            .parse()
            .map_err(|_| "invalid fixture support digest")?;
        for (action, reward) in rewards {
            let mut decision = cell::decision();
            decision.record_id = id(&format!("{label}.{action}.decision"));
            decision.episode_id = id(&format!("{label}.{action}.episode"));
            decision.selected_candidate_id = id(action);
            decision.support_digest = support;
            let mut outcome = cell::outcome(
                &format!("{label}.{action}.observed"),
                &format!("{label}.{action}.outcome"),
                /*predecessor*/ None,
                reward.raw(),
            );
            outcome.episode_id = decision.episode_id.clone();
            let generator = cell::sign(
                ledger.verifier(),
                "generator",
                log::LearningEvidenceRoleV1::Generator,
                &log::decision_signing_payload_v2(&decision)?,
            );
            let observer = cell::sign(
                ledger.verifier(),
                "observer",
                log::LearningEvidenceRoleV1::Observer,
                &log::outcome_signing_payload_v2(&outcome),
            );
            let head = ledger.witness_frontier()?.anchor.chain_digest;
            let result = ledger.append_decision(head, decision, &generator, OWNER_TIME)?;
            ledger.append_outcome(result.chain_digest, outcome, &observer, OWNER_TIME)?;
        }
        let plan = log::DatasetFreezePlanV2 {
            snapshot_id: id(if fresh {
                "b04.clean.frozen"
            } else {
                "b04.frozen"
            }),
            objective_digest: digest("objective"),
            inclusion_policy_digest: digest("b04.observations"),
        };
        let evaluation = cell::sign(
            ledger.verifier(),
            "evaluator",
            log::LearningEvidenceRoleV1::Evaluator,
            &log::dataset_freeze_signing_payload_v2(&ledger.snapshot()?, &plan)?,
        );
        let data = ledger.freeze_dataset(plan.clone(), &evaluation, OWNER_TIME)?;
        let profile = TerminalCellProfileV1 {
            artifact_id: id(if fresh { "b04.clean.cell" } else { "b04.cell" }),
            producer_id: id("b04.producer"),
            generation: Generation::new(1)?,
            sensor_id: id("b04-state"),
            objective_digest: digest("objective"),
            run_snapshot_digest: digest("run-snapshot"),
            unit_profile_digest: digest("reward-units"),
            action_ids: vec![id("abstain"), id("read")],
            minimum_samples_per_action: 1,
        };
        if let Some(old) = previous {
            assert_ne!(old.policy_id(), replay.policy_id());
            assert_ne!(old.source_support_digest(), replay.source_support_digest());
            source.revalidate_shared_experience(old).await?;
            // A live grant for the earlier source does not cover the new dataset.
            let prior = host
                .train(old.policy_id(), ledger, &data, profile.clone(), OWNER_TIME)
                .await;
            assert!(matches!(
                prior,
                Err(SharedTerminalCellError::Binding("decision source support"))
            ));
        }
        let candidate = host
            .train(replay.policy_id(), ledger, &data, profile, OWNER_TIME)
            .await?;
        Ok((replay, candidate))
    }

    async fn consume(&self, selection: PublicationSelection<'_>) -> TestResult<Live> {
        let PublicationSelection {
            files,
            owner,
            request,
            publication,
            candidate,
            replay,
            ledger,
            selector,
            fresh,
        } = selection;
        let (policy, trusted, test_key) = selector;
        let trust = &files.config.trust;
        let agent = self.agent;
        let workspace = self.workspace;
        let root = self.root;
        let artifact = candidate.artifact();
        let support: Digest32 = replay
            .source_support_digest()
            .as_str()
            .parse()
            .map_err(|_| "invalid fixture support digest")?;
        let floor = &request.signed_current_head;
        let head = owner.current_registry_view(OWNER_TIME)?;
        assert_current(files, &head, floor)?;
        assert_eq!(
            publication.receipt().registry_head_digest,
            head.receipt().head_digest
        );
        let manifest = head
            .registry()
            .manifest(&artifact.artifact_id)
            .ok_or("no current manifest")?;
        let pin = TabularPayloadPinV1 {
            payload_digest: manifest.content_digest,
            artifact_digest: artifact.artifact_digest,
            objective_digest: artifact.objective_digest,
            dataset_digest: artifact.dataset_digest,
            sensor_core_digest: artifact.sensor_core_digest,
            training_profile_digest: artifact.training_profile_digest,
            generation: artifact.generation,
        };
        let mut ticket = selection_fields(fresh, &head, trust, trusted)?;
        ticket.signature = test_key.sign(&ticket.signing_bytes()).to_bytes();
        let verified = policy.verify(&ticket, &head, OWNER_TIME)?;
        assert_eq!(verified.authority(), AuthorityPosture::DENY_ALL);
        let selection_digest = verified.selection_digest();
        persist_ticket(root, fresh, &ticket)?;
        let (snapshot, payload) = files.files(owner, artifact);
        let mut selected = art::load_selected_candidate(snapshot, payload, verified)?;
        let (snapshot, payload) = files.files(owner, artifact);
        let mut model = self
            .host
            .load_published(publication, ledger, snapshot, payload, owner, OWNER_TIME)
            .await?;
        let sensor = id("b04-state");
        let action = id("read");
        let prediction = self
            .host
            .predict_published(&mut model, ledger, owner, &sensor, &action, OWNER_TIME)
            .await?;
        let independent =
            selected.with_current(owner.current_registry_view(OWNER_TIME)?, |bytes| {
                LoadedTabularOperatorV1::from_pinned_payload(bytes, &pin)?.predict(&sensor, &action)
            })??;
        assert_eq!(prediction, independent);
        assert!(prediction.learned && prediction.synthetic);
        assert_eq!(prediction.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(prediction.artifact_id, ticket.artifact_id);
        assert_eq!(
            prediction.value,
            if fresh { FixedQ32::ZERO } else { FixedQ32::ONE }
        );
        let probe = reopen::Probe {
            fresh,
            ticket_witness: head.witness_digest().into_array(),
            root: root.to_path_buf(),
            owner: files.config.root.clone(),
            workspace: workspace.to_path_buf(),
            consumer: agent.to_string(),
            policy: replay.policy_id().clone(),
            revision: replay.policy_revision(),
            support: support.into_array(),
            selection: selection_digest.into_array(),
            selector_key: trusted.verifying_key,
            owner_key: trust
                .head_signers
                .first()
                .ok_or("no head key")?
                .verifying_key,
            scope: trust.withdrawal_scope_digest.into_array(),
            binding: files.config.storage_binding.into_array(),
            floor: floor.witness.head_digest.into_array(),
            predecessor: floor.witness.predecessor_head_digest.into_array(),
            floor_signature: floor.signature.to_vec(),
            payload: pin.payload_digest.into_array(),
            artifact: pin.artifact_digest.into_array(),
            objective: pin.objective_digest.into_array(),
            dataset: pin.dataset_digest.into_array(),
            sensor: pin.sensor_core_digest.into_array(),
            profile: pin.training_profile_digest.into_array(),
        };
        let observed = probe.launch(head.receipt().head_digest)?;
        assert_eq!(observed.value, Some(prediction.value.raw()));
        Ok(Live {
            ticket,
            model,
            selected,
            probe,
        })
    }
}

struct Live {
    ticket: art::SignedArtifactSelectionV1,
    model: PublishedSharedTerminalModelV1,
    selected: art::RevalidatingCandidate,
    probe: reopen::Probe,
}

// The test authority signs precisely the projected next registration. The
// actual owner independently computes and persists the registry and witness.
fn next_registration(
    owner: &art::LearningArtifactOwnerService,
    request: &mut art::LearningArtifactPublishRequestV1,
    issuer: &SigningKey,
) -> TestResult<()> {
    request.operation_id = id("publish-b04-clean");
    let tx = art::ArtifactPublicationTransactionV1::begin(
        request.operation_id.clone(),
        request.admission.clone(),
        owner.withdrawal_registry(),
        owner.registry(),
        request.expected_registry_predecessor_head,
        OWNER_TIME,
    )?;
    let value = &request.admission.validated_manifest.manifest;
    let mut staged = owner.registry().clone();
    assert!(value.predecessor_ids.is_empty());
    staged.append(art::ArtifactEvent::Register {
        event_id: id(&format!(
            "artifact-publication:{}",
            tx.intent().intent_digest
        )),
        manifest: art::ArtifactManifest {
            artifact_id: value.artifact_id.clone(),
            kind: value.kind,
            generation: value.generation,
            predecessor_id: None,
            content_digest: value.bytes_digest,
            objective_digest: value.objective_class_digest,
            support_digest: request.admission.validated_manifest.manifest_digest,
            producer_id: value.producer_id.clone(),
            compatibility_digest: value.compatibility_digest,
            encoded_size_bytes: value.encoded_size_bytes,
        },
    })?;
    let signed = &mut request.signed_current_head;
    signed.witness.head_digest = staged.snapshot().head_digest;
    signed.witness.generation = Generation::new(3)?;
    signed.signature = issuer.sign(&signed.signing_bytes()).to_bytes();
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn dataset_withdrawal_reopens_and_only_clean_reselection_restores_read() -> TestResult<()> {
    let root = tempfile::tempdir()?;
    let source_id = AgentId::parse("00000000-0000-4000-8000-000000000031")
        .map_err(|error| error.to_string())?;
    let layout = codex_hepta_paths::HeptaFleetRoot::parse(root.path().join("source-fleet"))?
        .layout()
        .agent(&source_id);
    let access = memory::CognitiveAccess::agent_private(source_id);
    let source = Arc::new(memory::CognitiveStore::open(&layout).await?);
    let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")
        .map_err(|error| error.to_string())?;
    let workspace = root.path().join("fixture-consumer");
    std::fs::create_dir(&workspace)?;
    let consumer = memory::FederationConsumerAccess::new(
        agent.clone(),
        memory::workspace_binding_digest(&workspace),
    );
    let host = AgentdSharedReplayHostV1::new(
        Arc::clone(&source),
        consumer.clone(),
        SCOPE.into(),
        agent.clone(),
    )?;
    let fixture = Fixture {
        source: &source,
        access: &access,
        agent: &agent,
        consumer: &consumer,
        host: &host,
        root: root.path(),
        workspace: &workspace,
    };
    let old_files = cell::Fixture::new();
    let mut ledger = old_files.writer();
    let (replay, candidate) = fixture.train(&mut ledger, None).await?;
    let artifact = candidate.artifact();
    let files = publication::PublicationFixture::new(artifact.producer_id.clone());
    let mut owner = art::LearningArtifactOwnerService::open(files.config.clone())?;
    let publish = files.request(&owner, artifact, candidate.source_use_digest());
    let first = host
        .publish(candidate.clone(), &ledger, &mut owner, publish.clone())
        .await?;
    let test_key = SigningKey::from_bytes(&[67; 32]);
    let trusted = art::TrustedArtifactSelectorV1 {
        selector_id: id("b04.selector"),
        verifying_key: test_key.verifying_key().to_bytes(),
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 1,
        valid_from: 1,
        expires_at: 100,
        revoked_at: None,
    };
    let trust = &files.config.trust;
    let policy = art::ArtifactSelectionVerifierV1::new(
        art::ArtifactSelectionTrustV1 {
            registry_id: trust.registry_id.clone(),
            withdrawal_scope_digest: trust.withdrawal_scope_digest,
            minimum_authority_epoch: 1,
            selectors: vec![trusted.clone()],
        },
        trust,
    )?;
    let selector = (&policy, &trusted, &test_key);
    let mut live = fixture
        .consume(PublicationSelection {
            files: &files,
            owner: &owner,
            request: &publish,
            publication: first,
            candidate: &candidate,
            replay: &replay,
            ledger: &ledger,
            selector,
            fresh: false,
        })
        .await?;

    // The source-host input is a controlled same-scope notice, not an
    // authenticated external source outbox or production withdrawal.
    let mut withdrawals = owner.withdrawal_registry().clone();
    let notice = withdrawals.append(art::DatasetWithdrawalNoticeV1 {
        notice_id: id("b04.dataset.withdrawal"),
        dataset_digest: artifact.dataset_digest,
        source_tombstone_digest: digest("b04.synthetic-tombstone"),
        authority_id: id("source-owner"),
        credential_chain_digest: digest("source-credential"),
        signing_key_digest: digest("source-key"),
        authority_epoch: 1,
        issued_at: OWNER_TIME,
    })?;
    let durable = art::write_dataset_withdrawal_snapshot_beneath(
        root.path(),
        "withdrawals.snapshot",
        &withdrawals,
        files.config.storage_binding,
    )?;
    assert_eq!(durable.records, 1);
    assert_eq!(durable.head_digest, withdrawals.head_digest());
    let restore = || -> TestResult<art::DatasetWithdrawalRegistry> {
        Ok(art::read_dataset_withdrawal_snapshot(
            File::open(root.path().join("withdrawals.snapshot"))?,
            durable,
        )?)
    };
    owner.install_withdrawal_frontier(withdrawals)?;
    let request = art::DatasetRevocationRequest {
        operation_id: id("b04.revoke.dataset"),
        dataset_digest: artifact.dataset_digest,
        source_revocation_digest: notice.event_digest,
        evaluator_id: id("owner-authority"),
    };
    let before = &publish.signed_current_head;
    let prepared = owner.prepare_dataset_revocation(&request, OWNER_TIME)?;
    let preview = prepared.summary();
    assert_eq!(preview.before_head, before.witness.head_digest);
    assert_ne!(preview.after_head, preview.before_head);
    assert_eq!(preview.direct_artifacts, vec![artifact.artifact_id.clone()]);
    assert_eq!(
        (preview.appended, preview.already_revoked, preview.replayed),
        (1, 0, 0)
    );
    assert_eq!(preview.authority, AuthorityPosture::DENY_ALL);
    assert_current(&files, &owner.current_registry_view(OWNER_TIME)?, before)?;
    let issuer = SigningKey::from_bytes(&[9; 32]);
    let mut after = before.clone();
    after.witness.generation = Generation::new(2)?;
    after.witness.predecessor_head_digest = preview.before_head;
    after.witness.head_digest = preview.after_head;
    after.signature = issuer.sign(&after.signing_bytes()).to_bytes();
    let ack = owner.publish_dataset_revocation(request.clone(), after.clone(), OWNER_TIME)?;
    let revoked = owner.current_registry_view(OWNER_TIME)?;
    assert_current(&files, &revoked, &after)?;
    assert_eq!(revoked.receipt(), ack.registry_receipt);
    assert_eq!(
        revoked.registry().state(&artifact.artifact_id),
        Some(art::ArtifactState::Revoked)
    );
    source.revalidate_shared_experience(&replay).await?;
    let mut consumed = false;
    let refused = live.selected.with_current(revoked, |_| consumed = true);
    assert!(matches!(
        refused,
        Err(art::PinnedCandidateLoadError::Ineligible)
    ));
    assert!(!consumed);
    let refused = host
        .predict_published(
            &mut live.model,
            &ledger,
            &owner,
            &id("b04-state"),
            &id("read"),
            OWNER_TIME,
        )
        .await;
    assert!(matches!(
        refused,
        Err(SharedTerminalCellError::Publication(
            SharedTerminalPublicationErrorV1::Pin(art::PinnedCandidateLoadError::Ineligible)
        ))
    ));
    drop(owner);

    // No in-memory registry or withdrawal file handle crosses the reopen.
    let mut config = files.config.clone();
    config.required_current_head = Some(after.clone());
    config.withdrawal_registry = restore()?;
    let mut owner = art::LearningArtifactOwnerService::open(config)?;
    assert!(
        owner
            .withdrawal_registry()
            .is_withdrawn(artifact.dataset_digest)
    );
    let reopened = owner.current_registry_view(OWNER_TIME)?;
    assert_current(&files, &reopened, &after)?;
    assert_eq!(reopened.receipt(), ack.registry_receipt);
    assert_eq!(live.probe.launch(after.witness.head_digest)?.value, None);
    let retry = owner.publish_dataset_revocation(request, after.clone(), OWNER_TIME)?;
    assert_eq!(ack, retry);
    assert_eq!(
        owner.current_registry_view(OWNER_TIME)?.receipt(),
        reopened.receipt()
    );
    assert!(matches!(
        policy.verify(&live.ticket, &reopened, OWNER_TIME),
        Err(art::ArtifactSelectionError::CurrentHeadMismatch)
    ));
    let mut reselect = selection_fields(false, &reopened, trust, &trusted)?;
    reselect.selection_id = id("b04.reselect.old");
    reselect.signature = test_key.sign(&reselect.signing_bytes()).to_bytes();
    assert!(matches!(
        policy.verify(&reselect, &reopened, OWNER_TIME),
        Err(art::ArtifactSelectionError::ArtifactUnavailable)
    ));
    assert!(matches!(
        art::admit_manifest_at_withdrawal_head_v3(
            owner.withdrawal_registry(),
            durable.head_digest,
            publish.admission.validated_manifest.manifest.clone(),
            OWNER_TIME,
        ),
        Err(art::ArtifactAdmissionError::Manifest(
            art::ArtifactClosureError::WithdrawnDataset
        ))
    ));
    let blocked = live.selected.with_current(reopened, |_| consumed = true);
    assert!(matches!(
        blocked,
        Err(art::PinnedCandidateLoadError::Unavailable)
    ));
    assert!(!consumed);

    // New source, grant, frozen data, registration and selection. The same
    // writer, selector and consumer remain within the isolated fixture policy.
    let clean_files = cell::Fixture::new();
    let mut clean_ledger = clean_files.writer();
    let (new_replay, clean) = fixture.train(&mut clean_ledger, Some(&replay)).await?;
    let artifact_b = clean.artifact();
    assert_ne!(artifact_b.dataset_digest, artifact.dataset_digest);
    assert_ne!(clean.source_use_digest(), candidate.source_use_digest());
    assert!(
        !owner
            .withdrawal_registry()
            .is_withdrawn(artifact_b.dataset_digest)
    );
    let mut replacement = files.request(&owner, artifact_b, clean.source_use_digest());
    assert_eq!(
        replacement.expected_registry_predecessor_head,
        after.witness.head_digest
    );
    assert_eq!(
        replacement.admission.withdrawal_head_digest,
        durable.head_digest
    );
    next_registration(&owner, &mut replacement, &issuer)?;
    let output = host
        .publish(
            clean.clone(),
            &clean_ledger,
            &mut owner,
            replacement.clone(),
        )
        .await?;
    drop(owner);

    let mut final_config = files.config.clone();
    final_config.required_current_head = Some(replacement.signed_current_head.clone());
    final_config.withdrawal_registry = restore()?;
    let final_owner = art::LearningArtifactOwnerService::open(final_config)?;
    let latest = final_owner.current_registry_view(OWNER_TIME)?;
    assert_current(&files, &latest, &replacement.signed_current_head)?;
    assert_eq!(
        latest.registry().state(&artifact.artifact_id),
        Some(art::ArtifactState::Revoked)
    );
    assert!(latest.registry().is_eligible(&artifact_b.artifact_id));
    assert!(matches!(
        policy.verify(&live.ticket, &latest, OWNER_TIME),
        Err(art::ArtifactSelectionError::CurrentHeadMismatch)
    ));
    let fresh = fixture
        .consume(PublicationSelection {
            files: &files,
            owner: &final_owner,
            request: &replacement,
            publication: output,
            candidate: &clean,
            replay: &new_replay,
            ledger: &clean_ledger,
            selector,
            fresh: true,
        })
        .await?;
    assert_ne!(live.ticket.selection_id, fresh.ticket.selection_id);
    assert_ne!(live.ticket.artifact_id, fresh.ticket.artifact_id);
    assert_eq!(live.probe.launch(latest.receipt().head_digest)?.value, None);
    source.revalidate_shared_experience(&replay).await?;
    source.revalidate_shared_experience(&new_replay).await?;
    Ok(())
}

#[path = "support/b04_adoption.rs"]
mod adoption;
