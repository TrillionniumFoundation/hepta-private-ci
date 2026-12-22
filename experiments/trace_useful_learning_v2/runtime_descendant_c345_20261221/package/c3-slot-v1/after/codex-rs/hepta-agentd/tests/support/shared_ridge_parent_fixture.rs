//! Real-owner fixtures for the published-parent input compiler.
use super::*;
use codex_hepta_agentd::CurrentPublishedRidgeParent;
use codex_hepta_agentd::SharedRidgeRestorePinV1;
use codex_hepta_agentd::SharedRidgeSourceBatchV2;

pub(super) struct Ready {
    pub(super) _root: tempfile::TempDir,
    pub(super) store: Arc<CognitiveStore>,
    pub(super) memory_owner: CognitiveAccess,
    pub(super) current: SharedExperienceUseV1,
    pub(super) experiment: Experiment,
    pub(super) host: AgentdSharedReplayHostV1,
    pub(super) publication: publication::PublicationFixture,
    pub(super) owner: LearningArtifactOwnerService,
    pub(super) request: LearningArtifactPublishRequestV1,
    pub(super) pin: SharedRidgeRestorePinV1,
}

impl Ready {
    pub(super) async fn new(parent_expires_at: u64) -> Self {
        Self::new_with_content(parent_expires_at, &fixture::content()).await
    }

    pub(super) async fn new_with_content(
        parent_expires_at: u64,
        content: &serde_json::Value,
    ) -> Self {
        let Source {
            _root,
            store,
            owner: memory_owner,
            current,
            ..
        } = ridge_source(content).await;
        let experiment = Experiment::new_with_actions(&current, ["read", "abstain"]);
        let store = Arc::new(store);
        let host = host(store.clone(), &current);
        let prepared = prepare(&host, &experiment, &current).await;
        let (state, mut plan) = fixture::plan(&prepared, &fixture::profile(), &current);
        plan.parent_manifest.manifest.expires_at = parent_expires_at;
        plan.parent_manifest =
            validate_artifact_manifest_v2(plan.parent_manifest.manifest, /*now*/ 50).unwrap();
        let candidate = host
            .fit_ridge(prepared, &experiment.owner, &state, plan, /*now*/ 50)
            .await
            .unwrap();
        let pin = candidate.restore_pin();
        let publication = publication::PublicationFixture::new(id("ridge-trainer"));
        let mut owner = LearningArtifactOwnerService::open(publication.config.clone()).unwrap();
        let request = publication.parameter_request(
            &owner,
            candidate.pin().numerical.parent_manifest.manifest.clone(),
            encode_cell_head_payload_v1(&fixture::profile().prior_head().unwrap()),
            /*sequence*/ 1,
        );
        owner.publish(request).unwrap();
        let mut manifest = fixture::child_manifest(&candidate);
        manifest.expires_at = 500;
        let request = publication.parameter_request(
            &owner,
            manifest,
            candidate.payload().to_vec(),
            /*sequence*/ 2,
        );
        host.publish_ridge(&candidate, &experiment.owner, &mut owner, request.clone())
            .await
            .unwrap();
        // Reopen all three actual owners; retained claims cannot supply their bytes.
        drop(owner);
        drop(host);
        drop(store);
        let store = reopen(&_root, &current).await;
        let host = super::host(store.clone(), &current);
        let owner = LearningArtifactOwnerService::open(publication.config.clone()).unwrap();
        let Experiment {
            _files,
            owner: ledger,
            dataset,
            records,
            signed,
        } = experiment;
        let frontier = ledger.witness_frontier().unwrap();
        drop(ledger);
        let experiment = Experiment {
            owner: _files.recover_writer(/*limit*/ 64, frontier),
            _files,
            dataset,
            records,
            signed,
        };
        Self {
            _root,
            store,
            memory_owner,
            current,
            experiment,
            host,
            publication,
            owner,
            request,
            pin,
        }
    }

    pub(super) async fn parent(&self) -> CurrentPublishedRidgeParent {
        let (snapshot, payload) = self.publication.parameter_files(&self.owner, &self.request);
        self.host
            .read_current_published_ridge_parent(
                &self.pin,
                &self.experiment.owner,
                &self.owner,
                &self.request,
                snapshot,
                payload,
                /*now*/ 50,
            )
            .await
            .unwrap()
    }

    pub(super) async fn wrapper(
        &self,
        tag: &str,
        body: &serde_json::Value,
    ) -> (SharedExperienceUseV1, SharedExperienceGrantV1) {
        let content = body.to_string();
        let citation = self
            .store
            .append_source(
                &self.memory_owner,
                &SourceDraft {
                    scope: CognitiveScope::AgentPrivate,
                    kind: LedgerSourceKind::PersistedToolResult,
                    event_key: format!("{tag}.source"),
                    content: content.as_bytes().to_vec(),
                    observed_at_unix_seconds: 100,
                },
            )
            .await
            .unwrap();
        let memory = self
            .store
            .remember_memory(
                &self.memory_owner,
                &MemoryDraft {
                    stable_key: format!("{tag}.memory"),
                    revision: MemoryRevisionDraft {
                        scope: CognitiveScope::AgentPrivate,
                        content,
                        verification: MemoryVerification::Verified,
                        lifecycle: MemoryLifecycleState::Active,
                        valid_from_unix_seconds: 100,
                        valid_to_unix_seconds: None,
                        citations: vec![citation],
                    },
                },
            )
            .await
            .unwrap();
        let now = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_secs() as i64;
        let grant = SharedExperienceGrantV1 {
            memory_id: memory.id.memory_id,
            memory_revision: memory.id.revision,
            consumer: self.current.consumer().clone(),
            purpose: self.current.purpose().clone(),
            expires_at_unix_seconds: now + 3600,
        };
        let initial_revision = 0;
        let source = self
            .store
            .grant_shared_experience(&self.memory_owner, &grant, initial_revision)
            .await
            .unwrap();
        (source, grant)
    }

    pub(super) fn batch(
        &self,
        source: &SharedExperienceUseV1,
        dataset: DatasetSnapshotReceiptV3,
    ) -> SharedRidgeSourceBatchV2 {
        let records = self
            .experiment
            .owner
            .read_dataset_records(&dataset, /*now*/ 50)
            .unwrap();
        let relations = records
            .into_iter()
            .filter(|record| matches!(record.event, LedgerEvent::AuthenticatedDecisionV2(_)))
            .map(|record| {
                let binding = DecisionReplayBindingV1::for_decision(
                    source,
                    dataset.snapshot.dataset_digest,
                    record,
                )
                .unwrap();
                let evidence = sign(
                    self.experiment.owner.verifier(),
                    "generator",
                    LearningEvidenceRoleV1::Generator,
                    &decision_replay_binding_payload_v1(&binding).unwrap(),
                );
                SignedDecisionReplayBindingV1 { binding, evidence }
            })
            .collect();
        SharedRidgeSourceBatchV2 {
            policy_id: source.policy_id().clone(),
            dataset,
            relations,
        }
    }

    pub(super) fn append_equal_decision(&mut self, tag: &str, body: &mut serde_json::Value) {
        let owner = &mut self.experiment.owner;
        let mut request = decision();
        request.record_id = id(&format!("{tag}.decision"));
        request.episode_id = id(&format!("{tag}.episode"));
        let evidence = sign(
            owner.verifier(),
            "generator",
            LearningEvidenceRoleV1::Generator,
            &decision_signing_payload_v2(&request).unwrap(),
        );
        let head = owner.witness_frontier().unwrap().anchor.chain_digest;
        let receipt = owner
            .append_decision(head, request, &evidence, /*now*/ 50)
            .unwrap();
        let no_predecessor = None;
        let mut result = outcome(
            &format!("{tag}.result"),
            &format!("{tag}.outcome"),
            no_predecessor,
            /*value*/ 0,
        );
        result.episode_id = id(&format!("{tag}.episode"));
        let evidence = sign(
            owner.verifier(),
            "observer",
            LearningEvidenceRoleV1::Observer,
            &outcome_signing_payload_v2(&result),
        );
        owner
            .append_outcome(receipt.chain_digest, result, &evidence, /*now*/ 50)
            .unwrap();
        body["observations"]
            .as_array_mut()
            .unwrap()
            .push(serde_json::json!({
                "decision_record_id": format!("{tag}.decision"),
                "features_q24": [-fixture::Q, 0, 0],
            }));
    }
}
