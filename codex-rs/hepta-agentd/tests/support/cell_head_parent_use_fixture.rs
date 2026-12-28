//! Fresh actual owners; only the original source window is short in this test.
use super::*;

pub struct Fixture {
    pub root: PathBuf,
    pub memory: memory::Memory,
    pub publisher: publisher::Publisher,
    pub owner: LearningArtifactOwnerService,
    pub shadow: CellHeadPublishedShadowV1,
    pub publication: LearningArtifactPublishRequestV1,
    pub baseline_publication: LearningArtifactPublishRequestV1,
    pub preview: CellHeadParentUseOriginPreviewV1,
    pub origin: CellHeadParentUseOriginV1,
    pub request: CellHeadParentUseRequestV1,
    pub read: CellHeadParentReadRequestV1,
    pub journal_before: Vec<u8>,
    pub witness_before: Vec<u8>,
}

impl Fixture {
    pub async fn new(case: &str) -> TestResult<Self> {
        let root = root(case)?;
        let n = numeric::Numerical::new()?;
        let target = CellHeadMemoryReplayTargetV1::new(&n.parent, &n.binding, &n.data.scope)?;
        let rows = n.learner()?.source_rows_view(&n.binding)?;
        let memory =
            memory::Memory::from_rows_with_window(&root, target, rows, numeric::FROZEN, 15).await?;
        let publisher = publisher::Publisher::new(&root, &n, memory.clock.now_unix_ms()? / 1000)?;
        let mut owner = LearningArtifactOwnerService::open(publisher.config.clone())?;
        let baseline_publication = publisher.request(
            &owner,
            "publish-frozen-genesis",
            publisher.parent.manifest.clone(),
            numeric::PARENT.to_vec(),
            memory.clock.now_unix_ms()? / 1000,
        )?;
        owner.publish(baseline_publication.clone())?;
        let mut training = memory.fit_once(&n).await?;
        let candidate = memory
            .replay(&mut training, "read-completed", |source| {
                CompletedCellHeadPublicationV1::read_completed(source, publisher.pins()?)
            })
            .await?;
        let publication =
            publisher.candidate_request(&owner, &candidate, memory.clock.now_unix_ms()? / 1000)?;
        let published = memory
            .replay(&mut training, "publish-gen2", |source| {
                candidate.publish(
                    source,
                    &mut owner,
                    publication.clone(),
                    memory.clock.as_ref(),
                )
            })
            .await?;
        let (snapshot, payload) = publisher.files(&owner, memory.clock.now_unix_ms()? / 1000)?;
        let mut shadow = memory
            .replay(&mut training, "load-warm", |source| {
                published.load_shadow(source, &owner, snapshot, payload, memory.clock.as_ref())
            })
            .await?;
        let current = owner
            .current_registry_view(memory.clock.now_unix_ms()? / 1000)?
            .receipt()
            .head_digest;
        let mut actual_publication_error = None;
        let preview = memory
            .memory
            .preview_parent_use_origin(
                &memory.consumer,
                &memory.target,
                &memory.rows,
                &memory.uses,
                memory::replay_budget(),
                |entry| {
                    let mut source = CellHeadPublicationSourceV1 {
                        journal: &mut training.journal,
                        request: &training.request,
                        replay: entry,
                    };
                    shadow
                        .observe_parent_use_origin(
                            &mut source,
                            &owner,
                            memory.clock.as_ref(),
                            current,
                        )
                        .map_err(|error| {
                            actual_publication_error = Some(format!("{error:?}"));
                            CellHeadTrainingErrorV1::SourceUseDenied
                        })
                },
            )
            .await?;
        save(
            &root,
            "origin-preview-boundary.json",
            &json!({
                "source_postcheck":format!("{:?}",preview.source_postcheck),
                "callback_error":preview.outcome.as_ref().err().map(ToString::to_string),
                "actual_publication_error":actual_publication_error,
            }),
        )?;
        preview.source_postcheck?;
        let preview = preview.outcome?;
        let encoded = serde_json::to_vec(preview.origin())?;
        write_new(&root.join("origin-description.json"), &encoded)?;
        let origin: CellHeadParentUseOriginV1 = serde_json::from_slice(&encoded)?;
        assert_eq!(&origin, preview.origin());
        let request = CellHeadParentUseRequestV1 {
            consumer_agent: memory.consumer.agent_id().clone(),
            consumer_workspace: memory.consumer.workspace_sha256().clone(),
            successor_work_digest: d("fixed-derived-parent-next-work-no-fit"),
            required_current_head: current,
        };
        let read = CellHeadParentReadRequestV1 {
            artifact_digest: shadow.binding().spec.artifact_digest,
            binding_digest: shadow.binding().binding_digest,
            successor_work_digest: request.successor_work_digest,
        };
        let journal_before = std::fs::read(root.join("fit.journal"))?;
        let witness_before = std::fs::read(root.join("independent-control-domain/fit.witness"))?;
        drop(training);
        Ok(Self {
            root,
            memory,
            publisher,
            owner,
            shadow,
            publication,
            baseline_publication,
            preview,
            origin,
            request,
            read,
            journal_before,
            witness_before,
        })
    }

    pub async fn expire_original(&self) -> TestResult {
        let now = self.memory.clock.now_unix_ms()?;
        let end = u64::try_from(self.memory.expires_at)? * 1000;
        let mut explicit_wait_nanos = 0_u128;
        let requested_sleep_ms = if now < end { end - now + 20 } else { 0 };
        if now < end {
            let began = std::time::Instant::now();
            tokio::time::sleep(std::time::Duration::from_millis(requested_sleep_ms)).await;
            explicit_wait_nanos = began.elapsed().as_nanos();
        }
        let now = self.memory.clock.now_unix_ms()?;
        assert!(now >= end);
        assert!(self.memory.uses.iter().all(|u| {
            u.memory()
                .valid_to_unix_seconds
                .is_some_and(|at| at <= (now / 1000) as i64)
        }));
        let old = self
            .memory
            .memory
            .with_replay::<()>(
                &self.memory.consumer,
                &self.memory.target,
                &self.memory.rows,
                &self.memory.uses,
                memory::replay_budget(),
                |_| panic!("expired original Replay must not enter"),
            )
            .await;
        assert!(matches!(
            old,
            Err(HostCurrentCutMemoryErrorV1::Memory(
                codex_hepta_memory::CognitiveStoreError::AccessDenied(_)
            ))
        ));
        save(
            &self.root,
            "old-replay-expired.json",
            &json!({
                "observed_at_ms":now,"original_expires_at_ms":end,
                "actual_error":format!("{:?}",old.err()),"callback_entered":false,
                "original_memory_window_also_expired":true,
                "explicit_wait_elapsed_nanos":explicit_wait_nanos.to_string(),
                "requested_sleep_ms":requested_sleep_ms,"wait_is_test_control_not_protocol_work":true,
            }),
        )?;
        Ok(())
    }

    pub fn issue(&self, name: &str, lifetime_ms: u64) -> TestResult<CellHeadParentUseLeaseV1> {
        let now = self.memory.clock.now_unix_ms()?;
        let lease = AuthorityLease {
            schema_version: 1,
            lease_id: name.into(),
            authority_epoch: self.memory.admin.frontier()?.authority_epoch,
            revision: 1,
            binding: cell_head_parent_use_binding_v1(&self.preview, &self.request)?,
            issued_at_unix_ms: now,
            expires_at_unix_ms: now + lifetime_ms,
        };
        let observed = self.memory.admin.put_lease(lease, 0)?;
        save(
            &self.root,
            &format!("{name}-actual-grant.json"),
            &json!(observed),
        )?;
        Ok(CellHeadParentUseLeaseV1::new(id(name), 1)?)
    }

    pub async fn read(&mut self, lease: &CellHeadParentUseLeaseV1, name: &str) -> TestResult {
        let before = self.memory.memory.current_anchor().await?;
        let result = self.memory.memory.with_parent_use(
            &self.origin, &self.request, lease, memory::replay_budget(), |entry| {
                self.shadow.with_derived_parent(entry, &self.owner,
                    self.memory.clock.as_ref(), &self.read,
                    |admission| {
                        save(&self.root, &format!("{name}-admission.json"),
                            &json!({"actual":format!("{admission:?}"),"fsync_before_callback":true}))?;
                        Ok(())
                    }, |parent| parent.artifact().to_bytes())
            }).await?;
        save(
            &self.root,
            &format!("{name}-boundary.json"),
            &json!({
                "actual_callback":format!("{:?}",result.outcome),
                "authority_postcheck":format!("{:?}",result.authority_postcheck),
                "current_postcheck":format!("{:?}",result.current_postcheck),
                "metadata_postcheck":format!("{:?}",result.metadata_postcheck),
            }),
        )?;
        result.authority_postcheck?;
        result.current_postcheck?;
        result.metadata_postcheck?;
        let attempt = result.outcome?;
        attempt.source_postcheck?;
        attempt.artifact_postcheck?;
        assert_eq!(attempt.outcome?, numeric::EXPECTED);
        assert_eq!(attempt.authority, AuthorityPosture::DENY_ALL);
        assert!(!attempt.candidate_adopted);
        assert_eq!(before, self.memory.memory.current_anchor().await?);
        Ok(())
    }

    pub fn unchanged_training(&self) -> TestResult {
        assert_eq!(
            std::fs::read(self.root.join("fit.journal"))?,
            self.journal_before
        );
        assert_eq!(
            std::fs::read(self.root.join("independent-control-domain/fit.witness"))?,
            self.witness_before
        );
        Ok(())
    }
}
