//! One actual Current owner and two independently required original policies.
use super::context::*;
use super::numeric::*;
use super::witness::*;
use codex_hepta_agentd::*;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_memory::*;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use serde::Serialize;
use sqlx::SqlitePool;
use std::fs::OpenOptions;
use std::os::unix::fs::MetadataExt;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
pub type Journal = CellHeadDualTrainingJournalV1<WatchedWitness>;
#[derive(Clone, Copy)]
pub enum Documents {
    Actual,
    Relabelled,
}
#[derive(Clone, Copy)]
pub enum Window {
    Stable,
    FirstExpiresSoon,
}

fn documents(rows: &CellHeadDualSourceRowsViewV1, mode: Documents) -> TestResult<Vec<String>> {
    #[derive(Serialize)]
    struct Shard<'a> {
        profile: &'a str,
        payload_digest: [u8; 32],
        payload_bytes: usize,
        part_index: usize,
        part_count: usize,
        fragment: &'a str,
    }
    let mut text = String::from_utf8(rows.to_payload_bytes(/*maximum_bytes*/ 1_048_576)?)?;
    if matches!(mode, Documents::Relabelled) {
        let from = "\"targets_q24\":[16777216,0,0,0,0,0]";
        let to = "\"targets_q24\":[0,16777216,0,0,0,0]";
        if !text.contains(from) {
            return Err("missing exact authored target".into());
        }
        text = text.replacen(from, to, 1);
    }
    let mut middle = text.len() / 2;
    while !text.is_char_boundary(middle) {
        middle -= 1;
    }
    let mut result = Vec::new();
    for (part, fragment) in [&text[..middle], &text[middle..]].into_iter().enumerate() {
        let value = serde_json::to_string(&Shard {
            profile: "hepta.cell.dual-action-only.source-rows.memory-shard.v1",
            payload_digest: Digest32::of_bytes(text.as_bytes()).into_array(),
            payload_bytes: text.len(),
            part_index: part,
            part_count: 2,
            fragment,
        })?;
        if value.len() > 65_536 {
            return Err("authored fixture exceeds original Memory record bound".into());
        }
        result.push(value);
    }
    let refs: Vec<_> = result.iter().map(String::as_str).collect();
    // Even the negative document is a fully canonical plausible row payload.
    DecodedCellHeadDualSourceRowsV1::from_memory_shards(
        &refs, /*maximum_payload_bytes*/ 1_048_576,
    )?;
    Ok(result)
}
pub fn budget() -> SharedReplayConsumerBudgetV1 {
    SharedReplayConsumerBudgetV1 {
        maximum_content_bytes: 1_048_576,
        maximum_elapsed_micros: 10_000_000,
    }
}
pub struct Native {
    pub context: Context,
    pub owner: HostCurrentCutMemoryV1,
    pub consumer: FederationConsumerAccess,
    pub target: CellHeadDualMemoryReplayTargetV1,
    pub rows: CellHeadDualSourceRowsViewV1,
    pub expected: Vec<SharedExperienceUseV1>,
    pub groups: Vec<CellHeadMemoryPayloadGroupV1>,
    pub probe: SqlitePool,
    pub checks: Arc<AtomicUsize>,
}
impl Native {
    pub async fn new(
        name: &str,
        n: &Numerical,
        mode: Documents,
        window: Window,
    ) -> TestResult<Self> {
        let rows = n.learner()?.source_rows_view()?;
        let target = CellHeadDualMemoryReplayTargetV1::new(&n.parent, &n.binding, &n.data.scope)?;
        let context = Context::new(name, &target)?;
        let owner = context.initialize().await?;
        let consumer = consumer()?;
        let before = std::fs::symlink_metadata(owner.database_path())?;
        if !before.file_type().is_file() {
            return Err("original Memory database is not a regular file".into());
        }
        let sqlite =
            SqliteConfig::new_for_testing(AbsolutePathBuf::try_from(context.root.as_path())?);
        let probe = sqlite
            .open_durable_evidence_pool(owner.database_path())
            .await?;
        let after = std::fs::symlink_metadata(owner.database_path())?;
        if !after.file_type().is_file()
            || (before.dev(), before.ino()) != (after.dev(), after.ino())
        {
            return Err("original Memory database replaced while opening observation pool".into());
        }
        let mut expected = Vec::new();
        for (part, content) in documents(&rows, mode)?.into_iter().enumerate() {
            let now = (context.clock.now_unix_ms()? / 1000) as i64;
            let key = format!("authored-dual-complete-payload-part-{part}");
            let citation = owner
                .append_source(
                    &context.access(),
                    &SourceDraft {
                        scope: CognitiveScope::AgentPrivate,
                        kind: LedgerSourceKind::ExplicitMemoryDirective,
                        event_key: key.clone(),
                        content: content.as_bytes().to_vec(),
                        observed_at_unix_seconds: now,
                    },
                )
                .await?;
            let record = owner
                .create_memory(
                    &context.access(),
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
                .await?;
            let now = (context.clock.now_unix_ms()? / 1000) as i64;
            let lifetime = if part == 0 && matches!(window, Window::FirstExpiresSoon) {
                8
            } else {
                600
            };
            expected.push(
                owner
                    .grant_shared_experience(
                        &context.access(),
                        &SharedExperienceGrantV1 {
                            memory_id: record.id.memory_id,
                            memory_revision: record.id.revision,
                            consumer: consumer.clone(),
                            purpose: target.purpose(&consumer)?,
                            expires_at_unix_seconds: now + lifetime,
                        },
                        /*expected_revision*/ 0,
                    )
                    .await?,
            );
        }
        let groups = vec![CellHeadMemoryPayloadGroupV1 {
            owner_id: consumer.agent_id().clone(),
            policy_ids: expected.iter().map(|u| u.policy_id().clone()).collect(),
        }];
        context.record("SOURCE_CONTRACT.json",&serde_json::json!({"actual_current_owners":1,"original_policies":expected.len(),
            "declared_source_contexts":n.groups.len(),"feature_width":n.parent.head().input_width(),"action_width":6,
            "training_rows":n.data.training.len(),"retention_rows":n.data.retention.len(),"actual_qwen_generation":false,"teacher_quality_claim":false,
            "complete_rows_sha256":Digest32::of_bytes(&rows.to_payload_bytes(1_048_576)?).to_string(),
            "first_policy":expected[0].policy_id().as_str(),"first_expires":expected[0].expires_at_unix_seconds(),
            "second_policy":expected[1].policy_id().as_str(),"second_expires":expected[1].expires_at_unix_seconds(),
            "entry_budget_micros":budget().maximum_elapsed_micros}))?;
        Ok(Self {
            context,
            owner,
            consumer,
            target,
            rows,
            expected,
            groups,
            probe,
            checks: Arc::new(AtomicUsize::new(0)),
        })
    }
    pub fn replay_request(&self) -> CellHeadDualCurrentReplayRequestV1<'_> {
        CellHeadDualCurrentReplayRequestV1 {
            consumer: &self.consumer,
            target: &self.target,
            rows: &self.rows,
            expected: &self.expected,
            groups: &self.groups,
            budget: budget(),
        }
    }
    pub fn journal(
        &self,
        owners: CellHeadDualTrainingOwnerBindingV1,
        hook: Hook,
    ) -> TestResult<Journal> {
        let open = |name: &str| {
            OpenOptions::new()
                .read(true)
                .write(true)
                .create(true)
                .truncate(false)
                .open(self.context.root.join(name))
        };
        let grants: Vec<_> = owners
            .sources
            .iter()
            .map(|g| {
                (
                    g.owner_id.as_str(),
                    g.authorization_id.as_str(),
                    g.frozen_frontier.into_array(),
                    g.rows
                        .iter()
                        .map(|r| {
                            (
                                format!("{:?}", r.kind),
                                r.row_id.into_array(),
                                r.context_digest.into_array(),
                            )
                        })
                        .collect::<Vec<_>>(),
                )
            })
            .collect();
        let scope = serde_json::to_vec(&(
            "authored-dual-original-witness-scope-v1",
            owners.training_owner_id.as_str(),
            owners.attempt_id.as_str(),
            owners.update_owner_id.as_str(),
            owners.update_authorization_id.as_str(),
            [
                owners.budget.maximum_material_bytes,
                owners.budget.maximum_frame_payload_bytes,
            ],
            grants,
        ))?;
        let witness = FileAnchorWitnessStore::open(
            open("original-witness")?,
            JournalScope {
                scope_digest: Digest32::of_bytes(&scope),
                objective_digest: digest("authored-original-dual-training-objective"),
            },
            Generation::new(1)?,
            /*max_records*/ 2,
        )?;
        Ok(CellHeadDualTrainingJournalV1::open(
            open("original-training")?,
            WatchedWitness {
                original: witness,
                pool: self.probe.clone(),
                checks: self.checks.clone(),
                admin: self.context.admin.clone(),
                hook,
            },
            owners,
        )?)
    }
    pub async fn preview(
        &self,
        learner: &CellHeadDualUpdateLearnerV1<'_>,
        request: &CellHeadDualUpdateRequestV1,
        hook: Hook,
    ) -> TestResult<(Journal, CellHeadDualTrainingPreviewV1)> {
        let output = self
            .owner
            .with_dual_replay(self.replay_request(), |entry| {
                let owners = CellHeadDualTrainingOwnerBindingV1 {
                    budget: CellHeadDualTrainingBudgetV1 {
                        maximum_material_bytes: 1_048_576,
                        maximum_frame_payload_bytes: 16 * 1_048_576,
                    },
                    training_owner_id: id("actual-native-dual-training-owner")
                        .map_err(|_| CellHeadTrainingErrorV1::InvalidInput)?,
                    attempt_id: request.proposal_id().clone(),
                    sources: entry.source_grants().to_vec(),
                    update_owner_id: id(ADMIN)
                        .map_err(|_| CellHeadTrainingErrorV1::InvalidInput)?,
                    update_authorization_id: id(MODEL_LEASE)
                        .map_err(|_| CellHeadTrainingErrorV1::InvalidInput)?,
                };
                let mut journal = self
                    .journal(owners, hook)
                    .map_err(|_| CellHeadTrainingErrorV1::OwnerUnavailable)?;
                let preview = journal.preview(learner, request)?;
                entry.require_training_preview(&preview)?;
                Ok((journal, preview))
            })
            .await?;
        output.memory_postcheck?;
        output
            .current_postcheck
            .ok_or("preview Current postcheck missing")??;
        Ok(output.outcome?)
    }
    pub async fn close(self) -> TestResult {
        self.probe.close().await;
        self.owner.close().await;
        Ok(())
    }
}
