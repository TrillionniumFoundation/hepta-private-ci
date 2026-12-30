//! Actual Memory, two durable ledgers, and the original artifact owner.
//! Test grants and credentials are explicit; this is not external-user evidence.
use super::super::CrossOwnerTerminalRecipientPolicyV1;
use super::super::CrossOwnerTerminalReuseBindingV1;
use super::super::CrossOwnerTerminalReuseRequestV1;
use super::super::SignedCrossOwnerTerminalReuseV1;
use super::super::cross_owner_terminal_reuse_payload_v1;
use super::evaluation;
use super::owners::Signing;
use super::owners::digest;
use super::owners::id;
use super::owners::{self};
use crate::AgentdSharedReplayHostV1;
use crate::DecisionReplayBindingV1;
use crate::IntuitionPolicyLearningSink;
use crate::SignedDecisionReplayBindingV1;
use crate::decision_replay_binding_payload_v1;
use crate::shared_terminal_clock::SharedTerminalClockV1;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_ledger::*;
use codex_hepta_memory::*;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::collections::BTreeMap;
use std::fs::File;
use std::sync::Arc;

pub(super) fn now_ms() -> u64 {
    crate::authbus_ingress::now_ms().expect("native time")
}

pub(super) struct Fixture {
    pub root: tempfile::TempDir,
    pub source: Arc<CognitiveStore>,
    pub access: CognitiveAccess,
    pub a: Arc<IntuitionPolicyLearningSink>,
    pub b: Arc<IntuitionPolicyLearningSink>,
    pub sign_a: Signing,
    pub sign_b: Signing,
    pub host_a: Arc<AgentdSharedReplayHostV1>,
    pub host_b: Arc<AgentdSharedReplayHostV1>,
    pub grant_a: SharedExperienceUseV1,
    pub grant_b: SharedExperienceUseV1,
    pub policy: CrossOwnerTerminalRecipientPolicyV1,
    pub owner: LearningArtifactOwnerService,
    pub request: CrossOwnerTerminalReuseRequestV1,
    pub publication: ArtifactPublicationReceiptV1,
    pub ledger_bytes_before: BTreeMap<String, Vec<u8>>,
}

fn populate(
    sink: &Arc<IntuitionPolicyLearningSink>,
    signing: &Signing,
    label: &str,
    unit: u64,
    action_ids: &[StableId],
) -> DatasetSnapshotReceiptV3 {
    sink.with_writer(|writer| {
        let mut predecessor = Digest32::ZERO;
        for (index, selected) in action_ids.iter().enumerate() {
            let action = if selected.as_str() == "abstain" {
                "abstain"
            } else if index == 0 {
                "read"
            } else {
                "alternate"
            };
            let value = if index == 0 {
                FixedQ32::ONE
            } else {
                FixedQ32::ZERO
            };
            let name = format!("{label}-{action}");
            let mut decision = owners::decision(&name);
            decision.candidate_ids = action_ids.to_vec();
            decision.selected_candidate_id = selected.clone();
            decision.completeness.candidates_digest = candidate_ids_digest_v2(action_ids);
            decision.completeness.canonical_order_digest = candidate_order_digest_v2(action_ids);
            decision.completeness.candidate_count = action_ids
                .len()
                .try_into()
                .expect("bounded complete candidate set");
            let evidence = signing.sign(
                LearningEvidenceRoleV1::Generator,
                &decision_signing_payload_v2(&decision).expect("Decision payload"),
            );
            let appended = writer
                .append_decision(predecessor, decision.clone(), &evidence, signing.now)
                .expect("real Decision append");
            let outcome = AuthenticatedOutcomeV1 {
                record_id: id(&format!("{name}.outcome-record")),
                outcome_id: id(&format!("{name}.outcome")),
                episode_id: decision.episode_id,
                observer: signing.principals[1].clone(),
                observed_at: Some(signing.now - 20 * unit),
                value: Some(value),
                unit_profile_digest: digest("native-reward-units"),
                support_digest: digest("native-observation-support"),
                watermark: OutcomeWatermarkV1 {
                    latest_observable_at: signing.now - 10 * unit,
                    expected_delay_profile_digest: digest("native-delay-profile"),
                    terminality: OutcomeTerminalityV1::Terminal,
                    censoring_reason: None,
                    correction_predecessor: None,
                    finalized_at: Some(signing.now - 5 * unit),
                },
            };
            let evidence = signing.sign(
                LearningEvidenceRoleV1::Observer,
                &outcome_signing_payload_v2(&outcome),
            );
            predecessor = writer
                .append_outcome(appended.chain_digest, outcome, &evidence, signing.now)
                .expect("real Outcome append")
                .chain_digest;
        }
        let plan = DatasetFreezePlanV2 {
            snapshot_id: id(&format!("{label}-dataset")),
            objective_digest: digest("native-objective"),
            inclusion_policy_digest: digest("qualified-terminal-episodes"),
        };
        let payload =
            dataset_freeze_signing_payload_v2(&writer.snapshot().expect("owner snapshot"), &plan)
                .expect("freeze payload");
        let evidence = signing.sign(LearningEvidenceRoleV1::Evaluator, &payload);
        writer
            .freeze_dataset(plan, &evidence, signing.now)
            .expect("owner freeze")
    })
    .expect("sole owner")
}

impl Fixture {
    pub async fn new() -> Self {
        Self::with_training_ids(id("native-qualified-state"), [id("read"), id("abstain")]).await
    }

    pub async fn with_training_ids(sensor_id: StableId, action_ids: [StableId; 2]) -> Self {
        // Production Decision requires an explicit abstain candidate. Custom
        // ranking actions add to that contract, and all actions get real rows.
        let mut action_ids = action_ids.to_vec();
        if !action_ids.contains(&id("abstain")) {
            action_ids.push(id("abstain"));
        }
        let temp_root = std::env::temp_dir()
            .canonicalize()
            .expect("canonical temporary root");
        let root = tempfile::tempdir_in(temp_root).expect("qualification root");
        let fleet = HeptaFleetRoot::parse(root.path().join("fleet")).expect("fleet root");
        let registry = FleetRegistry::initialize(fleet.clone()).expect("Fleet store");
        let source_id = AgentId::parse("00000000-0000-4000-8000-000000000031").expect("source");
        let a_id = AgentId::parse("00000000-0000-4000-8000-000000000032").expect("A");
        let b_id = AgentId::parse("00000000-0000-4000-8000-000000000033").expect("B");
        // The native consumer opens the full Fleet. Register the source owner
        // before creating its CognitiveStore, preserving normal registry checks.
        let source_workspace = root.path().join("source-workspace");
        std::fs::create_dir(&source_workspace).expect("source workspace");
        registry
            .register(
                AgentManifest::new(
                    source_id.clone(),
                    WorkspaceBinding::new(&source_workspace, &fleet)
                        .expect("source workspace binding"),
                    ResourceBudget::local_default(),
                )
                .expect("source manifest"),
            )
            .expect("register actual source owner");
        let source = Arc::new(
            CognitiveStore::open(&fleet.layout().agent(&source_id))
                .await
                .expect("actual Memory"),
        );
        let access = CognitiveAccess::agent_private(source_id);
        let now = now_ms();
        let seconds = i64::try_from(now / 1_000).expect("Unix seconds");
        let citation = source
            .append_source(
                &access,
                &SourceDraft {
                    scope: CognitiveScope::AgentPrivate,
                    kind: LedgerSourceKind::PersistedToolResult,
                    event_key: "cross-owner.qualification".into(),
                    content: b"qualification observations".to_vec(),
                    observed_at_unix_seconds: seconds,
                },
            )
            .await
            .expect("source");
        let memory = source
            .remember_memory(
                &access,
                &MemoryDraft {
                    stable_key: "cross-owner.qualification".into(),
                    revision: MemoryRevisionDraft {
                        scope: CognitiveScope::AgentPrivate,
                        content: "qualification observations".into(),
                        verification: MemoryVerification::Verified,
                        lifecycle: MemoryLifecycleState::Active,
                        valid_from_unix_seconds: seconds,
                        valid_to_unix_seconds: None,
                        citations: vec![citation],
                    },
                },
            )
            .await
            .expect("Memory revision");
        let a_workspace = root.path().join("a-workspace");
        let b_workspace = root.path().join("b-workspace");
        std::fs::create_dir(&a_workspace).expect("A workspace");
        std::fs::create_dir(&b_workspace).expect("B workspace");
        let consumer_a =
            FederationConsumerAccess::new(a_id.clone(), workspace_binding_digest(&a_workspace));
        let consumer_b =
            FederationConsumerAccess::new(b_id.clone(), workspace_binding_digest(&b_workspace));
        let make_grant = |consumer: FederationConsumerAccess, artifact_consumer: AgentId| {
            SharedExperienceGrantV1 {
                memory_id: memory.id.memory_id.clone(),
                memory_revision: memory.id.revision,
                consumer,
                purpose: SharedExperiencePurposeV1::Replay {
                    parameter_scope: "native.terminal".into(),
                    artifact_consumer,
                },
                expires_at_unix_seconds: seconds + 3_600,
            }
        };
        let grant_a = source
            .grant_shared_experience(&access, &make_grant(consumer_a.clone(), a_id.clone()), 0)
            .await
            .expect("explicit test A grant");
        let grant_b = source
            .grant_shared_experience(&access, &make_grant(consumer_b.clone(), b_id.clone()), 0)
            .await
            .expect("independent explicit test B grant");
        let host_a = Arc::new(
            AgentdSharedReplayHostV1::new(
                Arc::clone(&source),
                consumer_a,
                "native.terminal".into(),
                a_id,
            )
            .expect("A host"),
        );
        let host_b = Arc::new(
            AgentdSharedReplayHostV1::new(
                Arc::clone(&source),
                consumer_b.clone(),
                "native.terminal".into(),
                b_id.clone(),
            )
            .expect("B host"),
        );
        let (a, sign_a) = owners::learning(&root.path().join("a-ledger"), now, 1);
        let (b, sign_b) = owners::learning(
            &root.path().join("b-evaluation-ledger"),
            super::super::now_pair()
                .expect("actual B microsecond clock")
                .1,
            1_000,
        );
        let dataset_a = populate(&a, &sign_a, "training-a", 1, &action_ids);
        let dataset_b = populate(&b, &sign_b, "evaluation-b", 1_000, &action_ids);
        assert_ne!(
            dataset_a.snapshot.dataset_digest,
            dataset_b.snapshot.dataset_digest
        );
        assert_ne!(
            sign_a.verifier.trust_digest(),
            sign_b.verifier.trust_digest()
        );
        // No prepared object or policy Arc exists yet. Close each real writer,
        // read all bytes while unlocked, and recover before pinning owner identity.
        let (a, [a_ledger, a_witness]) =
            owners::close_read_recover(a, &root.path().join("a-ledger"), &sign_a);
        let (b, [b_ledger, b_witness]) =
            owners::close_read_recover(b, &root.path().join("b-evaluation-ledger"), &sign_b);
        let ledger_bytes_before = BTreeMap::from([
            ("a-ledger/ledger".into(), a_ledger),
            ("a-ledger/witness".into(), a_witness),
            ("b-evaluation-ledger/ledger".into(), b_ledger),
            ("b-evaluation-ledger/witness".into(), b_witness),
        ]);
        let bindings = a
            .with_writer(|writer| {
                writer
                    .read_dataset_records(&dataset_a, now_ms())
                    .expect("current A records")
                    .into_iter()
                    .filter(|record| {
                        matches!(record.event, LedgerEvent::AuthenticatedDecisionV2(_))
                    })
                    .map(|record| {
                        let binding = DecisionReplayBindingV1::for_decision(
                            &grant_a,
                            dataset_a.snapshot.dataset_digest,
                            record,
                        )
                        .expect("original Decision relation");
                        let evidence = sign_a.sign(
                            LearningEvidenceRoleV1::Generator,
                            &decision_replay_binding_payload_v1(&binding)
                                .expect("relation payload"),
                        );
                        SignedDecisionReplayBindingV1 { binding, evidence }
                    })
                    .collect::<Vec<_>>()
            })
            .expect("A owner");
        let profile = TerminalCellProfileV1 {
            artifact_id: id("cross-owner-terminal"),
            producer_id: id("generator"),
            generation: Generation::new(2).expect("candidate generation"),
            sensor_id,
            objective_digest: digest("native-objective"),
            run_snapshot_digest: digest("native-run-snapshot"),
            unit_profile_digest: digest("native-reward-units"),
            action_ids: action_ids.to_vec(),
            minimum_samples_per_action: 1,
        };
        let candidate = a
            .with_writer(|writer| {
                AgentdSharedReplayHostV1::fit_bound_from_source(
                    grant_a.clone(),
                    writer,
                    &dataset_a,
                    profile,
                    bindings.clone(),
                    now_ms(),
                )
            })
            .expect("A owner")
            .expect("actual fit from frozen records");
        let mut owner = owners::artifact_owner(&root.path().join("artifacts"), now_ms());
        let original_publication = owners::publication_request(&candidate, now_ms());
        let published = host_a
            .publish_with_ledger_check(
                candidate.clone(),
                &mut owner,
                original_publication.clone(),
                SharedTerminalClockV1::NativeMilliseconds,
                |candidate, _| {
                    a.with_writer(|writer| candidate.revalidate_ledger(writer, now_ms()))
                        .expect("short A lock")
                },
            )
            .await
            .expect("original real owner publication");
        let publication = published.receipt().clone();
        let registry_before = owner.registry().records().to_vec();
        assert!(
            host_b
                .publish_with_ledger_check(
                    candidate.clone(),
                    &mut owner,
                    original_publication.clone(),
                    SharedTerminalClockV1::NativeMilliseconds,
                    |candidate, _| a
                        .with_writer(|writer| candidate.revalidate_ledger(writer, now_ms()))
                        .expect("short A lock"),
                )
                .await
                .is_err(),
            "old v1 does not transfer A's candidate to B"
        );
        assert_eq!(owner.registry().records(), registry_before.as_slice());
        let snapshot_b = b
            .with_writer(|writer| writer.snapshot().expect("B snapshot"))
            .expect("B owner");
        let (qualification, selection) =
            evaluation::qualify(root.path(), &candidate, &dataset_b, &snapshot_b, &sign_b);
        let policy =
            CrossOwnerTerminalRecipientPolicyV1::new(consumer_b, id("selector"), Arc::clone(&b));
        let final_use_binding = FinalUseBinding {
            subject_id: b_id.as_str().into(),
            destination_id: "qualified-preview-consumer".into(),
            request_sha256: *digest("expected-effect-request").as_array(),
            scope_sha256: *digest("expected-effect-scope").as_array(),
            payload_sha256: *digest("expected-effect-payload").as_array(),
        };
        let binding = CrossOwnerTerminalReuseBindingV1::for_candidate(
            id("explicit-a-to-b-reuse"),
            &candidate,
            &grant_b,
            &original_publication,
            &publication,
            owner.trust_digest(),
            sign_b.verifier.trust_digest(),
            &qualification,
            &selection,
            final_use_binding,
        )
        .expect("non-authorizing signing material");
        let payload = cross_owner_terminal_reuse_payload_v1(&binding).expect("relation payload");
        let relation = SignedCrossOwnerTerminalReuseV1 {
            binding,
            producer: sign_a.sign(LearningEvidenceRoleV1::Generator, &payload),
            recipient_producer: sign_b.sign(LearningEvidenceRoleV1::Generator, &payload),
            evaluator: sign_b.sign(LearningEvidenceRoleV1::Evaluator, &payload),
            selector: sign_b.sign(LearningEvidenceRoleV1::Selector, &payload),
        };
        let request = CrossOwnerTerminalReuseRequestV1 {
            candidate,
            training_source: grant_a.clone(),
            training_dataset: dataset_a,
            evaluation_dataset: dataset_b,
            training_source_bindings: bindings,
            original_publication,
            qualification,
            selection,
            relation,
        };
        Self {
            root,
            source,
            access,
            a,
            b,
            sign_a,
            sign_b,
            host_a,
            host_b,
            grant_a,
            grant_b,
            policy,
            owner,
            request,
            publication,
            ledger_bytes_before,
        }
    }

    /// Consume the fixture only after every preview/prepared object is dropped.
    /// Strong-count assertions make a retained owner an explicit test failure.
    pub fn into_ledger_bytes(self) -> BTreeMap<String, Vec<u8>> {
        let Self {
            root, a, b, policy, ..
        } = self;
        drop(policy);
        assert_eq!(Arc::strong_count(&a), 1, "all A owner references released");
        assert_eq!(Arc::strong_count(&b), 1, "all B owner references released");
        drop(a);
        drop(b);
        [
            "a-ledger/ledger",
            "a-ledger/witness",
            "b-evaluation-ledger/ledger",
            "b-evaluation-ledger/witness",
        ]
        .into_iter()
        .map(|path| {
            (
                path.to_owned(),
                std::fs::read(root.path().join(path)).expect("closed owner bytes"),
            )
        })
        .collect()
    }

    pub fn files(&self) -> (File, File) {
        let root = self.root.path().join("artifacts");
        let snapshot = std::fs::read_dir(root.join("registries"))
            .expect("registry directory")
            .map(|entry| entry.expect("entry").path())
            .find(|path| {
                path.file_name()
                    .expect("file")
                    .to_string_lossy()
                    .starts_with(&format!("{}-", self.publication.registry_head_digest))
            })
            .expect("published snapshot");
        let artifact = self.request.candidate.artifact();
        let payload = root.join("payloads").join(format!(
            "{}-{}.bin",
            artifact.artifact_id,
            Digest32::of_bytes(&encode_tabular_payload_v1(artifact).expect("payload"))
        ));
        (
            File::open(snapshot).expect("snapshot"),
            File::open(payload).expect("payload"),
        )
    }

    pub async fn prepare(
        &self,
        request: CrossOwnerTerminalReuseRequestV1,
    ) -> Result<
        super::super::PreparedCrossOwnerTerminalReuseV1,
        super::super::CrossOwnerTerminalReuseErrorV1,
    > {
        self.host_b
            .prepare_cross_owner_terminal_reuse(
                self.grant_b.policy_id(),
                &self.policy,
                &self.a,
                &self.owner,
                request,
            )
            .await
    }
}
