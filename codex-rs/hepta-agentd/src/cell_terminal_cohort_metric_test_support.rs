//! Synthetic labels/credentials, actual independent Ledger owners and Cell/Memory history.
use super::cohort_support::Case;
use super::cohort_support::SecondRow;
use super::cohort_support::commit;
use super::head_support::CommitTiming;
use super::head_support::GrantScope;
use super::head_support::Q;
use super::head_support::Target;
use super::publication_support::Prepared;
use super::publication_support::publication_request;
use super::*;
use codex_hepta_learning_ledger::*;
use codex_hepta_memory::*;
use codex_hepta_neuron::*;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use std::collections::BTreeMap;
use std::sync::Arc;

#[derive(Clone, Copy, Eq, PartialEq)]
pub(super) enum Kind {
    Disjoint,
    Reordered,
    SameCommit,
    SameEpisode,
    SameDecision,
    NumericalRange,
    ShortRelation,
}

pub(super) struct Heldout {
    pub learning: Arc<IntuitionPolicyLearningSink>,
    pub signing: runtime::Signing,
    pub sources: BTreeMap<StableId, SharedExperienceUseV1>,
    pub outcomes: Vec<AuthenticatedOutcomeV1>,
    pub dataset: DatasetSnapshotReceiptV3,
    pub relations: Vec<SignedDecisionReplayBindingV1>,
    pub frozen: FrozenCellTerminalCohortV1,
}
impl Heldout {
    pub async fn new(p: &mut Prepared, kind: Kind, prefix: &str, start_micros: u64) -> Self {
        let relation_end = p
            .relations
            .iter()
            .map(|r| r.evidence.expires_at)
            .min()
            .expect("training relations")
            - 1;
        let bound = &mut p.case.bound;
        let (learning, signing) = runtime::learning(
            &bound.fixture.root.path().join(prefix),
            runtime::WitnessMode::Writable,
            now_ms().expect("actual host clock"),
        );
        let mut sources = BTreeMap::new();
        let mut outcomes = Vec::new();
        for index in 0..2 {
            let name = format!("{prefix}-{index}");
            let (source, selected) = if index == 0 && kind == Kind::SameCommit {
                (
                    bound.source.clone(),
                    bound.decision.selected_candidate_id.clone(),
                )
            } else {
                let features = if index == 0 {
                    if kind == Kind::NumericalRange {
                        vec![-8 * Q, 8 * Q]
                    } else {
                        vec![Q, Q / 2]
                    }
                } else {
                    vec![0, 0]
                };
                let (query, request, receipt) =
                    commit(bound, &name, features, start_micros + index * 200);
                let content = cell_decision_source_manifest_v1(
                    &mut bound.cell,
                    query,
                    &definition(),
                    &request,
                )
                .expect("actual historical commit manifest");
                let now = (now_ms().expect("clock") / 1000) as i64;
                let key = format!("metric.{}", Digest32::of_bytes(content.as_bytes()));
                let citation = bound
                    .fixture
                    .source
                    .append_source(
                        &bound.access,
                        &SourceDraft {
                            scope: CognitiveScope::AgentPrivate,
                            kind: LedgerSourceKind::PersistedToolResult,
                            event_key: key.clone(),
                            content: content.as_bytes().to_vec(),
                            observed_at_unix_seconds: now,
                        },
                    )
                    .await
                    .expect("actual source owner");
                let memory = bound
                    .fixture
                    .source
                    .remember_memory(
                        &bound.access,
                        &MemoryDraft {
                            stable_key: key,
                            revision: MemoryRevisionDraft {
                                scope: CognitiveScope::AgentPrivate,
                                content,
                                verification: MemoryVerification::Verified,
                                lifecycle: MemoryLifecycleState::Active,
                                valid_from_unix_seconds: now,
                                valid_to_unix_seconds: None,
                                citations: vec![citation],
                            },
                        },
                    )
                    .await
                    .expect("real persisted source");
                let source = bound
                    .fixture
                    .source
                    .grant_shared_experience(
                        &bound.access,
                        &SharedExperienceGrantV1 {
                            memory_id: memory.id.memory_id,
                            memory_revision: memory.id.revision,
                            consumer: bound.source.consumer().clone(),
                            purpose: bound.source.purpose().clone(),
                            expires_at_unix_seconds: bound.source.expires_at_unix_seconds(),
                        },
                        0,
                    )
                    .await
                    .expect("explicit original owner approval");
                (source, receipt.selected_candidate)
            };
            let mut decision = runtime::decision(&name);
            decision.selected_candidate_id = selected;
            decision.selected_propensity =
                ProbabilityQ32::from_raw(1 << 31).expect("declared half propensity");
            if index == 0 && kind == Kind::SameEpisode {
                decision.episode_id = bound.decision.episode_id.clone();
            }
            if index == 0 && kind == Kind::SameDecision {
                decision.record_id = bound.decision.record_id.clone();
            }
            decision.support_digest = source
                .source_support_digest()
                .as_str()
                .parse()
                .expect("original support");
            let prepared = bound
                .host
                .prepare_cell_decision_v1(
                    source.policy_id(),
                    &mut bound.cell,
                    &definition(),
                    decision,
                )
                .await
                .expect("original Cell/Memory preparation");
            let decision = prepared.decision().clone();
            let evidence = signing.sign(
                LearningEvidenceRoleV1::Generator,
                &prepared.signing_payload().expect("real signing bytes"),
            );
            let head = learning
                .with_writer(|writer| writer.snapshot())
                .expect("lock")
                .expect("snapshot")
                .head_digest;
            bound
                .host
                .append_cell_decision_v1(
                    prepared,
                    &mut bound.cell,
                    &definition(),
                    &learning,
                    head,
                    &evidence,
                )
                .await
                .expect("actual separately signed heldout Decision");
            let value = if index == 0 {
                FixedQ32::from_raw(3 << 31)
            } else {
                FixedQ32::from_raw(1 << 31)
            };
            let mut outcome = bound.outcome(&name, Target::Terminal(value), None);
            outcome.episode_id = decision.episode_id;
            outcome.observer = signing.principals[1].clone();
            append_outcome(&learning, &signing, outcome.clone())
                .expect("actual independent Observer");
            outcomes.push(outcome);
            sources.insert(decision.record_id, source);
        }
        let (dataset, relations) =
            dataset(&learning, &signing, &sources, prefix, kind, relation_end);
        let frozen = bound
            .host
            .freeze_cell_terminal_cohort_v1(
                &mut bound.cell,
                &definition(),
                &learning,
                &dataset,
                &relations,
                bound.profile.clone(),
            )
            .await
            .expect("complete original heldout cohort");
        Self {
            learning,
            signing,
            sources,
            outcomes,
            dataset,
            relations,
            frozen,
        }
    }
}

pub(super) fn append_outcome(
    learning: &IntuitionPolicyLearningSink,
    signing: &runtime::Signing,
    outcome: AuthenticatedOutcomeV1,
) -> Result<AppendReceipt, ProductionLedgerError> {
    let evidence = signing.sign(
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&outcome),
    );
    learning
        .with_writer(|writer| {
            let head = writer.snapshot()?.head_digest;
            writer.append_outcome(head, outcome, &evidence, now_ms().expect("clock"))
        })
        .expect("real sole writer")
}

fn dataset(
    learning: &IntuitionPolicyLearningSink,
    signing: &runtime::Signing,
    sources: &BTreeMap<StableId, SharedExperienceUseV1>,
    name: &str,
    kind: Kind,
    relation_end: u64,
) -> (DatasetSnapshotReceiptV3, Vec<SignedDecisionReplayBindingV1>) {
    learning
        .with_writer(|writer| {
            let now = now_ms().expect("clock");
            let plan = DatasetFreezePlanV2 {
                snapshot_id: id(name),
                objective_digest: d("native-objective"),
                inclusion_policy_digest: d("complete-heldout-cohort"),
            };
            let snapshot = writer.snapshot().expect("original heldout owner");
            let evidence = signing.sign(
                LearningEvidenceRoleV1::Evaluator,
                &dataset_freeze_signing_payload_v2(&snapshot, &plan)
                    .expect("whole owner freeze payload"),
            );
            let dataset = writer
                .freeze_dataset(plan, &evidence, now)
                .expect("uncropped heldout Dataset");
            let relations = writer
                .read_dataset_records(&dataset, now)
                .expect("all original heldout records")
                .into_iter()
                .filter(|record| matches!(record.event, LedgerEvent::AuthenticatedDecisionV2(_)))
                .map(|record| {
                    let binding = DecisionReplayBindingV1::for_decision(
                        &sources[record.event.record_id()],
                        dataset.snapshot.dataset_digest,
                        record,
                    )
                    .expect("original per-Decision source");
                    let payload = decision_replay_binding_payload_v1(&binding)
                        .expect("original Generator relation");
                    let evidence = if kind == Kind::ShortRelation {
                        signing.sign_until(
                            LearningEvidenceRoleV1::Generator,
                            &payload,
                            relation_end,
                        )
                    } else {
                        signing.sign(LearningEvidenceRoleV1::Generator, &payload)
                    };
                    SignedDecisionReplayBindingV1 { binding, evidence }
                })
                .collect();
            (dataset, relations)
        })
        .expect("separate original owner lock")
}

pub(super) struct MetricFixture {
    pub p: Prepared,
    pub loaded: LoadedCellTerminalCohortHeadV1,
    pub heldout: Heldout,
    pub receipt: artifacts::ArtifactPublicationReceiptV1,
}
impl MetricFixture {
    pub async fn new(kind: Kind) -> Self {
        let actions = if kind == Kind::Reordered {
            vec![id("abstain"), id("read")]
        } else {
            vec![id("read"), id("abstain")]
        };
        let mut case = Case::new(
            CommitTiming::Timely,
            actions,
            SecondRow::Terminal(FixedQ32::from_raw(2 << 32)),
            GrantScope::ExactProfile,
        )
        .await;
        let (dataset, relations) = case.dataset("metric-training-dataset");
        let frozen = case
            .freeze(&dataset, &relations)
            .await
            .expect("complete training sources");
        let lambda_q24 = if kind == Kind::NumericalRange {
            Q / 16
        } else {
            Q
        };
        let attempt = case
            .bound
            .host
            .fit_cell_terminal_cohort_v1(
                &frozen,
                &mut case.bound.cell,
                &definition(),
                &case.bound.fixture.learning,
                &case.bound.base,
                MaskedHeadRidgeConfigV1 {
                    lambda_q24,
                    maximum_parameter_error_q24: 64,
                },
            )
            .await
            .expect("one original fixture numeric attempt");
        let descriptor = CellTerminalCohortPublicationDescriptorV1::from_attempt(&attempt)
            .expect("original K fit");
        let root = case.bound.fixture.root.path().join("metric-artifacts");
        let owner = runtime::artifact_owner(&root, case.bound.fixture.signing.now);
        let request = publication_request(&descriptor, &owner);
        let mut p = Prepared {
            case,
            dataset,
            relations,
            attempt,
            request,
            owner,
            root,
        };
        let published = p.publish().await.expect("actual durable publication ACK");
        let heldout = Heldout::new(&mut p, kind, "heldout", 400).await;
        let Prepared {
            case,
            dataset,
            relations,
            attempt,
            request,
            owner,
            root,
        } = p;
        drop(owner);
        let owner = runtime::reopen_artifact_owner(&root, case.bound.fixture.signing.now);
        let mut p = Prepared {
            case,
            dataset,
            relations,
            attempt,
            request,
            owner,
            root,
        };
        let loaded = p
            .load(published.load_spec)
            .await
            .expect("actual snapshot and payload File cold load");
        Self {
            p,
            loaded,
            heldout,
            receipt: published.receipt,
        }
    }

    pub async fn evaluate(&mut self) -> Result<CellTerminalHeldoutMetricV1, MetricError> {
        let bound = &mut self.p.case.bound;
        bound
            .host
            .evaluate_cell_terminal_cohort_holdout_v1(
                &mut self.loaded,
                &bound.base,
                &self.heldout.frozen,
                &mut bound.cell,
                &definition(),
                &bound.fixture.learning,
                &self.heldout.learning,
                &self.p.owner,
            )
            .await
    }
}
