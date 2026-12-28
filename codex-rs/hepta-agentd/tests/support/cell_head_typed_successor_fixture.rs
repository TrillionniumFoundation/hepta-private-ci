//! Actual original owners, signed genesis, strict fit and distinct publish lease.
use super::*;
use codex_hepta_contracts::authority_lease::AuthorityLease;
use pretty_assertions::assert_eq;
pub const PUBLISH_LEASE: &str = "dual-actual-publication-lease";

pub struct Programmed {
    pub native: Native,
    pub publisher: Publisher,
    pub owner: LearningArtifactOwnerService,
    pub journal: Journal,
    pub model: CellHeadDualModelUpdateLeaseV1,
    pub request: CellHeadDualUpdateRequestV1,
    pub artifact: CellHeadArtifactV1,
    pub completed:
        Option<Result<CompletedCellHeadDualPublicationV1, CellHeadDualPublicationErrorV1>>,
    pub journal_before: Vec<u8>,
    pub witness_before: Vec<u8>,
}
impl Programmed {
    pub async fn new(name: &str, n: &Numerical) -> TestResult<Self> {
        let native = Native::new(name, n, Documents::Actual, Window::Stable).await?;
        let publisher = Publisher::new(
            &native.context.root,
            n,
            native.context.clock.now_unix_ms()? / 1000,
        )?;
        let mut owner = LearningArtifactOwnerService::open(publisher.config.clone())?;
        let baseline = publisher.request(
            &owner,
            "signed-dual-original-genesis",
            publisher.parent.manifest.clone(),
            n.parent.to_bytes()?,
            native.context.clock.now_unix_ms()? / 1000,
        )?;
        let baseline_ack = owner.publish(baseline)?;
        native.context.record(
            "GENESIS_ACK.json",
            &json!({"receipt":format!("{baseline_ack:?}")}),
        )?;
        let mut learner = n.learner()?;
        let request = n.request(&learner)?;
        let (mut journal, preview) = native
            .preview(&learner, &request, Hook::ObserveOnly)
            .await?;
        let model = native.context.issue_model(
            cell_head_dual_model_update_binding_v1(&preview)?,
            Duration::from_secs(60),
        )?;
        let started = Instant::now();
        let result = native
            .owner
            .with_dual_replay(native.replay_request(), |source| {
                journal
                    .admit(&mut learner, &request, &mut source.authorization(&model))?
                    .run_with(|completed| {
                        CompletedCellHeadDualPublicationV1::from_completed(
                            &completed,
                            publisher.pins(),
                        )
                    })
            })
            .await?;
        result.memory_postcheck?;
        result
            .current_postcheck
            .ok_or("fit Current postcheck missing")??;
        let result = result.outcome?;
        native.context.record("ACTUAL_PROGRAM.json", &json!({
            "public_wall_nanos":started.elapsed().as_nanos(),
            "qualification":format!("{:?}",result.qualification),
            "storage":format!("{:?}",result.storage),
            "model_scope_exit":format!("{:?}",result.model_scope_exit),
            "actual_attempt":format!("{:?}",result.recorded_outcome.attempt),
            "actual_source_policies":2,"actual_current_owners":1,
            "training_rows":n.data.training.len(),"retention_rows":n.data.retention.len(),
            "program_observation":result.recorded_outcome.attempt.as_ref().and_then(|a|a.program.as_ref()),"teacher_or_qwen_claim":false,"authority":"DENY_ALL",
        }))?;
        result.storage?;
        result.qualification?;
        result.model_scope_exit?;
        let artifact = result
            .recorded_outcome
            .artifact
            .ok_or("missing actual candidate")?;
        std::fs::write(
            native.context.root.join("actual-candidate.bin"),
            artifact.to_bytes()?,
        )?;
        let journal_before = std::fs::read(native.context.root.join("original-training"))?;
        let witness_before = std::fs::read(native.context.root.join("original-witness"))?;
        Ok(Self {
            native,
            publisher,
            owner,
            journal,
            model,
            request,
            artifact,
            completed: result.consumer,
            journal_before,
            witness_before,
        })
    }
    pub fn unchanged_training(&self) -> TestResult {
        assert_eq!(
            std::fs::read(self.native.context.root.join("original-training"))?,
            self.journal_before
        );
        assert_eq!(
            std::fs::read(self.native.context.root.join("original-witness"))?,
            self.witness_before
        );
        Ok(())
    }
    pub async fn prepare(mut self, purpose: Purpose) -> TestResult<Prepared> {
        let candidate = self
            .completed
            .take()
            .ok_or("completion callback absent")??;
        let preview = self
            .native
            .owner
            .preview_dual_publication(
                self.native.replay_request(),
                candidate,
                &mut self.journal,
                &self.model,
            )
            .await?;
        self.unchanged_training()?;
        let now = self.native.context.clock.now_unix_ms()? / 1000;
        let operation = self.publisher.request(
            &self.owner,
            "actual-signed-dual-candidate",
            preview.manifest(now, now + 180)?,
            preview.payload().to_vec(),
            now,
        )?;
        let mut binding = cell_head_dual_publication_binding_v1(&preview, &operation)?;
        match purpose {
            Purpose::Publication => {}
            Purpose::OldModel => {
                binding.operation_class =
                    "cell.head.fit.budgeted-strict-dual-source.action-only.v1".into()
            }
            Purpose::OtherOperation => binding.scope_sha256 = [37; 32],
        }
        let now = self.native.context.clock.now_unix_ms()?;
        self.native.context.admin.put_lease(
            AuthorityLease {
                schema_version: 1,
                lease_id: PUBLISH_LEASE.into(),
                authority_epoch: 1,
                revision: 1,
                binding,
                issued_at_unix_ms: now,
                expires_at_unix_ms: now + 60_000,
            },
            /*expected_revision*/ 0,
        )?;
        let lease = CellHeadDualPublicationLeaseV1::new(id(PUBLISH_LEASE)?, /*revision*/ 1)?;
        self.native.context.record("PUBLICATION_REQUEST.json", &json!({
            "manifest":format!("{:?}",operation.admission.validated_manifest),
            "manifest_digest":operation.admission.validated_manifest.manifest_digest.to_string(),
            "payload_sha256":Digest32::of_bytes(&operation.payload).to_string(),
            "signed_head_bytes":operation.signed_current_head.signing_bytes(),
            "signed_head_signature":operation.signed_current_head.signature.to_vec(),
            "source_profile":preview.binding().spec.source_profile_digest.to_string(),
            "actual_encoder":preview.binding().feature_space_digest.to_string(),
            "purpose":format!("{purpose:?}"),"authority":"DENY_ALL",
        }))?;
        Ok(Prepared {
            programmed: self,
            preview,
            operation,
            lease,
        })
    }
}
#[derive(Clone, Copy, Debug)]
pub enum Purpose {
    Publication,
    OldModel,
    OtherOperation,
}
#[derive(Clone, Copy, Debug)]
pub enum AfterAck {
    Observe,
    RevokePublication,
    RevokeModel,
    RevokeCurrent,
    ClockUnavailable,
}
pub struct Prepared {
    pub programmed: Programmed,
    pub preview: CellHeadDualPublicationPreviewV1,
    pub operation: LearningArtifactPublishRequestV1,
    pub lease: CellHeadDualPublicationLeaseV1,
}
pub type Run = CellHeadDualCurrentReplayOutcomeV1<
    Result<
        CellHeadDualPublicationScopeOutcomeV1<
            Result<
                CellHeadDualTrainingRecordedUseOutcomeV1<
                    Result<PublishedCellHeadDualArtifactV1, CellHeadDualPublicationErrorV1>,
                >,
                CellHeadTrainingErrorV1,
            >,
        >,
        CellHeadDualPublicationErrorV1,
    >,
>;
struct ThirdReadUnavailable {
    actual: Arc<dyn AuthorityClock>,
    reads: AtomicUsize,
}
impl AuthorityClock for ThirdReadUnavailable {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        if self.reads.fetch_add(1, Ordering::SeqCst) == 2 {
            return Err(AuthorityTrustError::Unavailable);
        }
        self.actual.now_unix_ms()
    }
}
impl Prepared {
    pub async fn run(&mut self, after: AfterAck) -> TestResult<Run> {
        let native = &self.programmed.native;
        let journal = &mut self.programmed.journal;
        let model = &self.programmed.model;
        let owner = &mut self.programmed.owner;
        let clock = ThirdReadUnavailable {
            actual: native.context.clock.clone(),
            reads: AtomicUsize::new(0),
        };
        let artifact_clock: &dyn AuthorityClock = if matches!(after, AfterAck::ClockUnavailable) {
            &clock
        } else {
            native.context.clock.as_ref()
        };
        let result = native
            .owner
            .with_dual_publication(
                native.replay_request(),
                &self.preview,
                &self.lease,
                &self.operation,
                |entry| {
                    journal.with_recorded_completion(
                        self.preview.training_request(),
                        &mut entry.replay().authorization(model),
                        |completed| {
                            let result = entry.publish(
                                &completed,
                                model,
                                owner,
                                self.operation.clone(),
                                artifact_clock,
                            );
                            if result.is_ok() {
                                let revoke = match after {
                                    AfterAck::Observe | AfterAck::ClockUnavailable => None,
                                    AfterAck::RevokePublication => Some(PUBLISH_LEASE),
                                    AfterAck::RevokeModel => Some(MODEL_LEASE),
                                    AfterAck::RevokeCurrent => Some(CURRENT_LEASE),
                                };
                                if let Some(id) = revoke {
                                    let revoked = native
                                        .context
                                        .admin
                                        .revoke(id, /*expected_revision*/ 1, [93; 32]);
                                    assert!(
                                        revoked.is_ok(),
                                        "actual post-ACK original registry revocation: {revoked:?}"
                                    );
                                }
                            }
                            result
                        },
                    )
                },
            )
            .await?;
        self.programmed.unchanged_training()?;
        record_run(&self.programmed.native, "PUBLICATION_RUN.json", &result)?;
        Ok(result)
    }
    pub fn ack(&self) -> TestResult<Option<ArtifactPublicationReceiptV1>> {
        Ok(self
            .programmed
            .owner
            .acknowledged_publication_receipt(&self.operation)?)
    }
}
pub fn record_run(native: &Native, name: &str, result: &Run) -> TestResult {
    let mut value = json!({
        "memory_postcheck":format!("{:?}",result.memory_postcheck),
        "current_postcheck":format!("{:?}",result.current_postcheck),
        "outer_error":result.outcome.as_ref().err().map(ToString::to_string),
        "authority":"DENY_ALL",
    });
    if let Ok(enter) = &result.outcome {
        match enter {
            Err(e) => {
                value["purpose_error"] = json!(e.to_string());
            }
            Ok(scope) => {
                value["purpose_entered"] = json!(scope.consumer.is_some());
                value["purpose_scope_exit"] = json!(format!("{:?}", scope.scope_exit));
                value["purpose_postcheck"] = json!(format!("{:?}", scope.publication_postcheck));
                if let Some(read) = &scope.consumer {
                    match read {
                        Err(e) => {
                            value["original_journal_error"] = json!(format!("{e:?}"));
                        }
                        Ok(read) => {
                            value["strict_qualification"] =
                                json!(format!("{:?}", read.qualification));
                            value["strict_model_scope_exit"] =
                                json!(format!("{:?}", read.model_scope_exit));
                            value["strict_after_consumer"] =
                                json!(format!("{:?}", read.after_consumer));
                            if let Some(result) = &read.consumer {
                                match result {
                                    Ok(p) => {
                                        value["actual_receipt"] =
                                            json!(format!("{:?}", p.receipt()));
                                    }
                                    Err(e) => {
                                        value["publication_error"] = json!(format!("{e:?}"));
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    native.context.record(name, &value)
}
pub fn positive(result: Run) -> TestResult<PublishedCellHeadDualArtifactV1> {
    result.memory_postcheck?;
    result
        .current_postcheck
        .ok_or("publication Current postcheck missing")??;
    let scope = result.outcome??;
    scope.scope_exit?;
    scope.publication_postcheck?;
    let read = scope
        .consumer
        .ok_or("publication purpose did not enter")??;
    read.qualification?;
    read.model_scope_exit?;
    Ok(read.consumer.ok_or("strict completed callback missing")??)
}
