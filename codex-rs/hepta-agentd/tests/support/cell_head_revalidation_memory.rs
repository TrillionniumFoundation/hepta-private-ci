//! Actual protected host clock/frontiers, Registry authority and CurrentCut Memory.
//! This synthetic same-operator scope is not independent usefulness evidence.
use super::TestResult;
use super::d;
use super::id;
use super::new_file;
use super::numeric::AGENT;
use super::numeric::FROZEN;
use super::numeric::Numerical;
use super::private_dir;
use super::save;
use codex_hepta_agentd::*;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::FileAuthorityFrontierStoreV1;
use codex_hepta_contracts::HostAnchoredAuthorityClockV1;
use codex_hepta_contracts::HostAuthorityClockPolicyV1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_contracts::authority_lease::*;
use codex_hepta_memory::*;
use codex_hepta_neuron::*;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;
use std::fs::File;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;

pub const ADMIN: &str = "dense-qualification-actual-admin";
pub const MEMORY_LEASE: &str = "dense-original-memory-owner";
pub const MODEL_LEASE: &str = "dense-one-real-model-update";
pub const PRODUCER: &str = "dense-original-training-owner";
pub fn replay_budget() -> SharedReplayConsumerBudgetV1 {
    SharedReplayConsumerBudgetV1 {
        maximum_content_bytes: 4 * 1_048_576,
        maximum_elapsed_micros: 10_000_000,
    }
}
pub struct Memory {
    pub root: PathBuf,
    pub memory: HostCurrentCutMemoryV1,
    pub clock: Arc<dyn AuthorityClock>,
    pub admin: AuthorityLeaseRegistry,
    pub consumer: FederationConsumerAccess,
    pub target: CellHeadMemoryReplayTargetV1,
    pub rows: CellHeadSourceRowsViewV1,
    pub uses: Vec<SharedExperienceUseV1>,
    pub expires_at: i64,
}
pub struct Training {
    pub journal: CellHeadSourceSetTrainingJournalV1<FileAnchorWitnessStore>,
    pub request: CellUpdateRequestV1,
}
impl Memory {
    pub async fn new(root: &Path, n: &Numerical) -> TestResult<Self> {
        let target = CellHeadMemoryReplayTargetV1::new(&n.parent, &n.binding, &n.data.scope)?;
        let rows = n.learner()?.source_rows_view(&n.binding)?;
        Self::from_rows(root, target, rows, FROZEN).await
    }

    pub async fn from_rows(
        root: &Path,
        target: CellHeadMemoryReplayTargetV1,
        rows: CellHeadSourceRowsViewV1,
        source_bytes: &[u8],
    ) -> TestResult<Self> {
        Self::from_rows_with_window(
            root,
            target,
            rows,
            source_bytes,
            /*source_window_seconds*/ 60,
        )
        .await
    }

    /// Test-only original source window; production operator TTL is unchanged.
    pub async fn from_rows_with_window(
        root: &Path,
        target: CellHeadMemoryReplayTargetV1,
        rows: CellHeadSourceRowsViewV1,
        source_bytes: &[u8],
        source_window_seconds: i64,
    ) -> TestResult<Self> {
        if !(5..=60).contains(&source_window_seconds) {
            return Err("bounded authored test source window".into());
        }
        let agent = AgentId::parse(AGENT)?;
        let fleet = root.join("memory-domain");
        private_dir(&fleet)?;
        let layout = HeptaFleetRoot::parse(fleet)?.layout().agent(&agent);
        private_dir(layout.agent_root())?;
        let control = root.join("independent-control-domain");
        for part in ["clock-floor", "registry-floor", "memory-cut"] {
            private_dir(&control.join(part))?;
        }
        let directory = File::open(control.join("clock-floor"))?;
        let frontier = match super::probe::REVALIDATION
            .get()
            .ok_or("clock profile absent")?
        {
            super::probe::ClockRevalidation::FullRecords => FileAuthorityFrontierStoreV1::create(
                directory,
                "dense-clock".into(),
                /*initial*/ 0_u64,
            )?,
            super::probe::ClockRevalidation::ClockBytes => {
                FileAuthorityFrontierStoreV1::create_clock(
                    directory,
                    "dense-clock".into(),
                    /*initial*/ 0_u64,
                )?
            }
        };
        let floor = Arc::new(frontier);
        let clock: Arc<dyn AuthorityClock> = Arc::new(HostAnchoredAuthorityClockV1::from_host(
            "dense-clock".into(),
            HostAuthorityClockPolicyV1 {
                maximum_anchor_age: Duration::from_secs(/*secs*/ 900),
                maximum_wall_clock_skew: Duration::from_secs(/*secs*/ 2),
            },
            floor,
        )?);
        // Observation only; original backend and Result are retained exactly.
        let clock: Arc<dyn AuthorityClock> =
            Arc::new(super::probe::ObservedClock::new(root, clock));
        let registry_floor = Arc::new(FileAuthorityFrontierStoreV1::create(
            File::open(control.join("registry-floor"))?,
            ADMIN.into(),
            AuthorityLeaseFrontier::for_empty_epoch(/*authority_epoch*/ 1)?,
        )?);
        let admin = AuthorityLeaseRegistry::open_state_dir_with_trust(
            &control.join("registry-state"),
            ADMIN.into(),
            clock.clone(),
            registry_floor,
        )?;
        let consumer = FederationConsumerAccess::new(
            agent.clone(),
            Sha256Digest::for_bytes(b"fixed-six-synthetic-publication-workspace"),
        );
        let SharedExperiencePurposeV1::Replay {
            parameter_scope, ..
        } = target.purpose(&consumer)?
        else {
            return Err("expected exact Replay purpose".into());
        };
        let scope = HostMemoryRecoveryScopeV1 {
            principal_id: "explicit-synthetic-single-controller".into(),
            registry_owner_id: ADMIN.into(),
            owner_epoch: 1,
            cut_owner_id: "dense-memory-cut".into(),
            independent_custody_digest: Sha256Digest::for_bytes(
                control.as_os_str().as_encoded_bytes(),
            ),
            consumer_workspace_sha256: consumer.workspace_sha256().clone(),
            replay_parameter_scope: parameter_scope,
        };
        let now = clock.now_unix_ms()?;
        admin.put_lease(
            AuthorityLease {
                schema_version: 1,
                lease_id: MEMORY_LEASE.into(),
                authority_epoch: 1,
                revision: 1,
                binding: host_memory_recovery_binding_v1(&layout, &scope)?,
                issued_at_unix_ms: now,
                expires_at_unix_ms: now + 600_000,
            },
            /*expected_revision*/ 0,
        )?;
        let authority = Arc::new(RegistryMemoryAuthorityV1::from_registry(
            &layout,
            scope.clone(),
            admin.verifier(),
            clock.clone(),
            MEMORY_LEASE,
            /*revision*/ 1,
        )?);
        let cut = Arc::new(FileAuthorityFrontierStoreV1::create(
            File::open(control.join("memory-cut"))?,
            scope.cut_owner_id.clone(),
            MemoryCurrentCutFrontierV1::uninitialized(&layout, &scope)?,
        )?);
        let memory = HostCurrentCutMemoryV1::initialize_absent(&layout, authority, cut).await?;
        let access = CognitiveAccess::agent_private(agent);
        let observed_at = i64::try_from(clock.now_unix_ms()? / 1000)?;
        // Fixed before the one fit. The final negative waits for this real expiry.
        let expires_at = observed_at + source_window_seconds;
        let citation = memory
            .append_source(
                &access,
                &SourceDraft {
                    scope: CognitiveScope::AgentPrivate,
                    kind: LedgerSourceKind::ExplicitMemoryDirective,
                    event_key: "fixed-six-authored-qualification-source".into(),
                    content: source_bytes.to_vec(),
                    observed_at_unix_seconds: observed_at,
                },
            )
            .await?;
        let mut uses = Vec::new();
        for (index, content) in rows
            .to_memory_shards(/*maximum_payload_bytes*/ 1_048_576)?
            .into_iter()
            .enumerate()
        {
            let record = memory
                .create_memory(
                    &access,
                    &MemoryDraft {
                        stable_key: format!("fixed-six-shard-{index}"),
                        revision: MemoryRevisionDraft {
                            scope: CognitiveScope::AgentPrivate,
                            content,
                            verification: MemoryVerification::Verified,
                            lifecycle: MemoryLifecycleState::Active,
                            valid_from_unix_seconds: observed_at,
                            valid_to_unix_seconds: Some(expires_at),
                            citations: vec![citation.clone()],
                        },
                    },
                )
                .await?;
            uses.push(
                memory
                    .grant_shared_experience(
                        &access,
                        &SharedExperienceGrantV1 {
                            memory_id: record.id.memory_id,
                            memory_revision: record.id.revision,
                            consumer: consumer.clone(),
                            purpose: target.purpose(&consumer)?,
                            expires_at_unix_seconds: expires_at,
                        },
                        /*expected_revision*/ 0,
                    )
                    .await?,
            );
        }
        save(
            root,
            "source-window.json",
            &serde_json::json!({
                "observed_at":observed_at, "expires_at":expires_at,
                "actual_grants":uses.len(), "authority":"same synthetic operator"
            }),
        )?;
        Ok(Self {
            root: root.to_path_buf(),
            memory,
            clock,
            admin,
            consumer,
            target,
            rows,
            uses,
            expires_at,
        })
    }

    pub async fn fit_once(&self, n: &Numerical) -> TestResult<Training> {
        let mut learner = n.learner()?;
        let request = n.request(&learner)?;
        let witness = FileAnchorWitnessStore::open(
            new_file(&self.root.join("independent-control-domain/fit.witness"))?,
            JournalScope {
                scope_digest: d("new-single-fit-original-journal"),
                objective_digest: n.frozen.objective_class_digest.parse()?,
            },
            Generation::new(/*value*/ 1)?,
            /*max_records*/ 2,
        )?;
        let first = self
            .memory
            .with_replay(
                &self.consumer,
                &self.target,
                &self.rows,
                &self.uses,
                replay_budget(),
                |entry| {
                    let mut journal = CellHeadSourceSetTrainingJournalV1::open(
                        new_file(&self.root.join("fit.journal"))
                            .map_err(|_| CellHeadTrainingErrorV1::InvalidInput)?,
                        witness,
                        CellHeadSourceSetTrainingOwnerBindingV1 {
                            budget: CellHeadSourceSetTrainingBudgetV1 {
                                maximum_material_bytes: 1_048_576,
                                maximum_frame_payload_bytes: 4 * 1_048_576,
                            },
                            training_owner_id: id(PRODUCER),
                            attempt_id: request.proposal_id.clone(),
                            update_owner_id: id(ADMIN),
                            update_authorization_id: id(MODEL_LEASE),
                            sources: entry.source_grants().to_vec(),
                        },
                    )?;
                    let preview = journal.preview(&learner, &request, &n.binding)?;
                    Ok((journal, preview))
                },
            )
            .await;
        let first = match first {
            Ok(value) => value,
            Err(error) => {
                save(
                    &self.root,
                    "preview-entry-refusal.json",
                    &serde_json::json!({
                        "outer_memory_error":format!("{error:?}"),"fit_entered":false
                    }),
                )?;
                return Err(error.into());
            }
        };
        save(
            &self.root,
            "preview-boundary.json",
            &serde_json::json!({
                "callback_error":first.outcome.as_ref().err().map(ToString::to_string),
                "source_postcheck":format!("{:?}",first.source_postcheck)
            }),
        )?;
        let (mut journal, preview) = first.outcome?;
        let route = CellHeadSourceSetTrainingColdRouteV1::from_preview(&preview).to_bytes()?;
        super::write_new(&self.root.join("original-route.json"), &route)?;
        first.source_postcheck?;
        let now = self.clock.now_unix_ms()?;
        self.admin.put_lease(
            AuthorityLease {
                schema_version: 1,
                lease_id: MODEL_LEASE.into(),
                authority_epoch: 1,
                revision: 1,
                binding: cell_head_source_set_model_update_binding_v1(&preview)?,
                issued_at_unix_ms: now,
                expires_at_unix_ms: now + 30_000,
            },
            /*expected_revision*/ 0,
        )?;
        let model = CellHeadSourceSetModelUpdateLeaseV1::new(
            self.admin.verifier(),
            id(MODEL_LEASE),
            /*revision*/ 1,
        )?;
        save(
            &self.root,
            "one-fit-intent.json",
            &serde_json::json!({
                "new_synthetic_fit_attempts":1,"expected_candidate":super::numeric::CANDIDATE_SHA,
                "teacher_calls":0,"automatic_retry":false
            }),
        )?;
        let result = self
            .memory
            .with_replay(
                &self.consumer,
                &self.target,
                &self.rows,
                &self.uses,
                replay_budget(),
                |entry| {
                    let mut authorization = entry.authorization(&model);
                    journal
                        .admit(&mut learner, &request, &n.binding, &mut authorization)?
                        .run()
                },
            )
            .await;
        let result = match result {
            Ok(value) => value,
            Err(error) => {
                save(
                    &self.root,
                    "fit-entry-refusal.json",
                    &serde_json::json!({
                        "outer_memory_error":format!("{error:?}"),
                        "learner_attempt":format!("{:?}",learner.attempt_receipt())
                    }),
                )?;
                return Err(error.into());
            }
        };
        save(
            &self.root,
            "fit-boundary.json",
            &serde_json::json!({
                "actual_callback":format!("{:?}",result.outcome),
                "source_postcheck":format!("{:?}",result.source_postcheck),
                "learner_attempt":format!("{:?}",learner.attempt_receipt())
            }),
        )?;
        let completion = result.outcome?;
        let candidate = completion
            .artifact
            .ok_or("one fit did not produce candidate")?
            .to_bytes()?;
        // Preserve mismatches; never change inputs or run another fit to match.
        super::write_new(&self.root.join("actual-candidate.json"), &candidate)?;
        result.source_postcheck?;
        assert_eq!(candidate, super::numeric::EXPECTED);
        Ok(Training { journal, request })
    }

    pub async fn replay<T>(
        &self,
        training: &mut Training,
        label: &str,
        consume: impl FnOnce(
            &mut CellHeadPublicationSourceV1<'_, '_, FileAnchorWitnessStore>,
        ) -> Result<T, CellHeadPublicationErrorV1>,
    ) -> TestResult<T> {
        let result = self
            .memory
            .with_replay(
                &self.consumer,
                &self.target,
                &self.rows,
                &self.uses,
                replay_budget(),
                |entry| {
                    Ok(consume(&mut CellHeadPublicationSourceV1 {
                        journal: &mut training.journal,
                        request: &training.request,
                        replay: entry,
                    }))
                },
            )
            .await;
        let result = match result {
            Ok(value) => value,
            Err(error) => {
                save(
                    &self.root,
                    &format!("{label}-entry-refusal.json"),
                    &serde_json::json!({
                        "outer_memory_error":format!("{error:?}")
                    }),
                )?;
                return Err(error.into());
            }
        };
        let inner_error = result
            .outcome
            .as_ref()
            .ok()
            .and_then(|inner| inner.as_ref().err())
            .map(|e| format!("{e:?}"));
        save(
            &self.root,
            &format!("{label}-source-boundary.json"),
            &serde_json::json!({
                "entry_error":result.outcome.as_ref().err().map(ToString::to_string),
                "actual_inner_error":inner_error,
                "source_postcheck":format!("{:?}",result.source_postcheck)
            }),
        )?;
        let inner = result.outcome?;
        if result.source_postcheck.is_err() {
            return Err(format!(
                "retained {label} callback; source postcheck {:?}",
                result.source_postcheck
            )
            .into());
        }
        Ok(inner?)
    }
}
