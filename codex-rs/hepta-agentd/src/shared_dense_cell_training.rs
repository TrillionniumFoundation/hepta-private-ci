//! One immutable native admission with instance-local exact success/failure replay.
//! Durable admission/retry ownership remains with the enclosing product host.

use super::*;

pub struct SharedDenseTrainingSessionV1 {
    host: AgentdSharedDenseReplayHostV1,
    source: FrozenSharedDenseSourceV1,
    admission: SharedDenseUpdateAdmissionV1,
    data: CellHeadUpdateDatasetV1,
    anchors: Vec<CellHeadRetentionAnchorV1>,
    request: CellUpdateRequestV1,
    owner_snapshot: CellOwnerSnapshotV1,
    parent_manifest: ArtifactManifest,
    started: Instant,
    encoder_forwards: u64,
    decision: Option<Result<Option<SharedDenseCandidateV1>, SharedDenseCellError>>,
}

impl AgentdSharedDenseReplayHostV1 {
    // Independent owners and both encoder generations are explicit admission
    // boundaries; no ambient lookup substitutes for one of these bindings.
    #[allow(clippy::too_many_arguments)]
    pub async fn admit<D: SharedEncoderDriver, N: SharedEncoderDriver>(
        &self,
        policy_id: &Sha256Digest,
        ledger: &LedgerWriter,
        dataset: &DatasetSnapshotReceiptV3,
        registry: &ArtifactRegistry,
        owner: &impl CellStateOwnerV1,
        encoders: (&mut SharedEncoderOwnerV1<D>, &mut SharedEncoderOwnerV1<N>),
        admission: SharedDenseUpdateAdmissionV1,
        now: u64,
    ) -> Result<SharedDenseTrainingSessionV1, SharedDenseCellError> {
        use SharedDenseCellError::Binding;
        let started = Instant::now();
        if admission.maximum_host_elapsed_micros == 0
            || admission.maximum_encoder_forwards == 0
            || admission.candidate_id == admission.parent_artifact_id
            || admission.scope.agent_id.as_str() != self.consumer.agent_id().as_str()
            || admission.scope.cell_id != self.cell_id
            || admission.definition.cell_id != self.cell_id
        {
            return Err(Binding("consumer or host budget"));
        }
        let source = freeze_shared_dense_source_v1(
            &self.source,
            &self.consumer,
            policy_id,
            &self.purpose,
            ledger,
            dataset,
            now,
        )
        .await?;
        check_elapsed(started, admission.maximum_host_elapsed_micros)?;
        let head = admission.parent.head();
        let next = head
            .generation()
            .next()
            .map_err(|_| Binding("candidate generation"))?;
        let before = owner.snapshot(&admission.scope)?;
        if before.scope != admission.scope
            || before.definition_digest != admission.definition.semantic_digest()?
            || source.cell_id != self.cell_id
            || source.cell_id != *head.cell_id()
            || source.encoder_digest != head.encoder_digest()
            || source.action_ids.len() != head.action_width()
            || source.action_ids.iter().ne(admission
                .definition
                .candidates
                .iter()
                .map(|candidate| &candidate.candidate_id))
            || encoders.0.encoder_digest() != head.encoder_digest()
            || encoders.0.generation() != head.generation()
            || encoders.1.encoder_digest() != head.encoder_digest()
            || encoders.1.generation() != next
        {
            return Err(Binding("parent/definition/encoder/action coordinates"));
        }
        let bytes = admission
            .parent
            .to_bytes()
            .map_err(|_| Binding("parent codec"))?;
        let parent_manifest = registry
            .manifest(&admission.parent_artifact_id)
            .ok_or(Binding("parent registry"))?
            .clone();
        if !registry.is_eligible(&admission.parent_artifact_id)
            || parent_manifest.kind != ArtifactKind::Policy
            || parent_manifest.content_digest != Digest32::of_bytes(&bytes)
            || parent_manifest.encoded_size_bytes != bytes.len() as u64
            || parent_manifest.generation != head.generation()
            || parent_manifest.objective_digest != dataset.snapshot.objective_digest
            || admission.definition.runtime.weights_digest != parent_manifest.content_digest
            || admission.definition.runtime.head_digest != head.head_digest()
            || canonical_shared_encoder_space_digest_v1(&admission.definition.runtime)
                .map_err(|_| Binding("runtime feature space"))?
                != head.encoder_digest()
            || admission.definition.runtime.generation != head.generation()
            || admission.definition.runtime.input_feature_dimension != head.input_width()
        {
            return Err(Binding("parent registry"));
        }
        let forwards = source.rows.len()
            + source
                .rows
                .iter()
                .filter(|row| row.role == SharedDenseRowRoleV1::Retention)
                .count();
        if forwards as u64 > admission.maximum_encoder_forwards {
            return Err(CellExecutionError::CapacityExceeded.into());
        }
        let mut anchors = Vec::new();
        let mut data = CellHeadUpdateDatasetV1 {
            scope: admission.scope.clone(),
            source_frontier: before.source_frontier,
            source_receipt_digest: source.projection_digest,
            credit_profile_digest: Digest32::of_bytes(
                crate::SHARED_DENSE_PROJECTION_PROFILE_V1.as_bytes(),
            ),
            training: Vec::new(),
            retention: Vec::new(),
        };
        for row in &source.rows {
            check_elapsed(started, admission.maximum_host_elapsed_micros)?;
            let mut request = SharedEncoderRequestV1 {
                request_id: row.episode_id.clone(),
                generation: head.generation(),
                encoder_digest: head.encoder_digest(),
                input_digest: canonical_shared_encoder_input_digest_v1(&row.input_features_q24),
                input_features_q24: row.input_features_q24.clone(),
            };
            let parent_features = encoders
                .0
                .encode_for_cells(&request, std::slice::from_ref(head.cell_id()))
                .map_err(|_| Binding("parent encoder features"))?;
            if parent_features.feature_vector_q24().len() != head.input_width() {
                return Err(Binding("feature width"));
            }
            match row.role {
                SharedDenseRowRoleV1::Training => data.training.push(CellHeadFitSampleV1 {
                    row_id: row.row_id,
                    source_digest: row.source_digest,
                    features: parent_features,
                    targets_q24: row.targets_q24.clone(),
                }),
                SharedDenseRowRoleV1::ParentAnchor => anchors.push(CellHeadRetentionAnchorV1 {
                    row_id: row.row_id,
                    source_digest: row.source_digest,
                    features: parent_features,
                }),
                SharedDenseRowRoleV1::Retention => {
                    check_elapsed(started, admission.maximum_host_elapsed_micros)?;
                    request.generation = next;
                    let candidate_features = encoders
                        .1
                        .encode_for_cells(&request, std::slice::from_ref(head.cell_id()))
                        .map_err(|_| Binding("candidate encoder features"))?;
                    data.retention.push(CellHeadRetentionSampleV1 {
                        row_id: row.row_id,
                        source_digest: row.source_digest,
                        parent_features,
                        candidate_features,
                        targets_q24: row.targets_q24.clone(),
                    });
                }
            }
        }
        check_elapsed(started, admission.maximum_host_elapsed_micros)?;
        let learner = CellHeadUpdateLearnerV1::new_with_objective(
            &admission.definition,
            &admission.parent,
            &data,
            &admission.optimizer,
            admission.objective,
            &anchors,
        )?;
        let mut mask = b"hepta.cell.trainable-mask.v1".to_vec();
        for parameter in learner.trainable_parameters() {
            mask.extend_from_slice(&(parameter.as_str().len() as u32).to_be_bytes());
            mask.extend_from_slice(parameter.as_str().as_bytes());
        }
        let request = CellUpdateRequestV1 {
            proposal_id: admission.proposal_id.clone(),
            scope: admission.scope.clone(),
            base_bundle_digest: admission.definition.bundle_digest,
            source_frontier: data.source_frontier,
            dataset_digest: learner.dataset_digest(),
            dataset_bytes: learner.dataset_bytes(),
            credit_profile_digest: data.credit_profile_digest,
            trainable_mask_digest: Digest32::of_bytes(&mask),
            trainable_parameters: learner.trainable_parameters().to_vec(),
            from_generation: head.generation(),
            candidate_generation: next,
            budget: admission.update_budget.clone(),
        };
        source
            .revalidate(&self.source, &self.consumer, &self.purpose, ledger, now)
            .await?;
        check_elapsed(started, admission.maximum_host_elapsed_micros)?;
        Ok(SharedDenseTrainingSessionV1 {
            host: self.clone(),
            source,
            admission,
            data,
            anchors,
            request,
            owner_snapshot: before,
            started,
            parent_manifest,
            encoder_forwards: forwards as u64,
            decision: None,
        })
    }
}

impl SharedDenseTrainingSessionV1 {
    pub async fn propose(
        &mut self,
        ledger: &LedgerWriter,
        owner: &impl CellStateOwnerV1,
        registry: &ArtifactRegistry,
        now: u64,
    ) -> Result<Option<SharedDenseCandidateV1>, SharedDenseCellError> {
        self.source
            .revalidate(
                &self.host.source,
                &self.host.consumer,
                &self.host.purpose,
                ledger,
                now,
            )
            .await?;
        self.validate_owner(owner, registry)?;
        if let Some(decision) = &self.decision {
            return decision.clone();
        }
        let attempt = self.fit(owner);
        let result = match attempt {
            Ok(mut candidate) => {
                let checked = self
                    .source
                    .revalidate(
                        &self.host.source,
                        &self.host.consumer,
                        &self.host.purpose,
                        ledger,
                        now,
                    )
                    .await
                    .map_err(SharedDenseCellError::from)
                    .and_then(|()| self.validate_owner(owner, registry))
                    .and_then(|()| {
                        check_elapsed(self.started, self.admission.maximum_host_elapsed_micros)
                    });
                checked.and_then(|()| {
                    if let Some(value) = &mut candidate {
                        value.host_elapsed_micros =
                            u64::try_from(self.started.elapsed().as_micros())
                                .map_err(|_| SharedDenseCellError::Binding("host elapsed"))?;
                    }
                    Ok(candidate)
                })
            }
            Err(error) => Err(error),
        };
        self.decision = Some(result.clone());
        result
    }

    fn validate_owner(
        &self,
        owner: &impl CellStateOwnerV1,
        registry: &ArtifactRegistry,
    ) -> Result<(), SharedDenseCellError> {
        if owner.snapshot(&self.admission.scope)? != self.owner_snapshot
            || !registry.is_eligible(&self.admission.parent_artifact_id)
            || registry.manifest(&self.admission.parent_artifact_id) != Some(&self.parent_manifest)
        {
            return Err(CellExecutionError::CommitConflict.into());
        }
        Ok(())
    }

    fn fit(
        &self,
        owner: &impl CellStateOwnerV1,
    ) -> Result<Option<SharedDenseCandidateV1>, SharedDenseCellError> {
        use SharedDenseCellError::Binding;
        check_elapsed(self.started, self.admission.maximum_host_elapsed_micros)?;
        let mut learner = CellHeadUpdateLearnerV1::new_with_objective(
            &self.admission.definition,
            &self.admission.parent,
            &self.data,
            &self.admission.optimizer,
            self.admission.objective,
            &self.anchors,
        )?;
        let outcome = propose_cell_update(
            &self.admission.definition,
            owner,
            &mut learner,
            &self.request,
        )?;
        let CellUpdateOutcomeV1::Candidate(proposal) = outcome else {
            return Ok(None);
        };
        let artifact = learner
            .candidate_artifact()
            .ok_or(Binding("missing native candidate"))?
            .clone();
        let payload = artifact
            .to_bytes()
            .map_err(|_| Binding("candidate codec"))?;
        if proposal.candidate_artifact_digest != Digest32::of_bytes(&payload) {
            return Err(Binding("native proposal payload"));
        }
        let manifest = ArtifactManifest {
            artifact_id: self.admission.candidate_id.clone(),
            kind: ArtifactKind::Policy,
            generation: artifact.head().generation(),
            predecessor_id: Some(self.admission.parent_artifact_id.clone()),
            content_digest: proposal.candidate_artifact_digest,
            objective_digest: self.source.dataset.snapshot.objective_digest,
            support_digest: self.source.dataset.snapshot.dataset_digest,
            producer_id: StableId::new(self.host.consumer.agent_id().as_str())
                .map_err(|_| Binding("consumer identity"))?,
            compatibility_digest: self.request.dataset_digest,
            encoded_size_bytes: payload.len() as u64,
        };
        Ok(Some(SharedDenseCandidateV1 {
            source: self.source.clone(),
            artifact,
            manifest,
            proposal: *proposal,
            encoder_forwards: self.encoder_forwards,
            host_elapsed_micros: 0,
        }))
    }
}
