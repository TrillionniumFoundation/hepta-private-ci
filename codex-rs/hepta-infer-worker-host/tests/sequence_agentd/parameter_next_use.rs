//! Real ordinary Reader computation under durable fixture owners and keys.
//! No retained MEM candidate, deployed issuer, V3 qualification or RSI claim.
//! Both parameter and target owner reopen are in this same test process.
use super::*;
use codex_hepta_infer_worker_host::AgentdSequenceParameterStageOwnersV1;
use codex_hepta_infer_worker_host::PreparedSequenceParameterCellV1;

#[path = "parameter_owners.rs"]
mod owned;

#[derive(Clone, Debug, Eq, PartialEq)]
struct Observation {
    selection_digest: Digest32,
    feature_snapshot_digest: Digest32,
    checkpoint: CellWitnessedCheckpointV1,
}

struct Observer {
    inner: support::Scorer,
    target: CellScopeV1,
    bundle: Digest32,
    definition: Digest32,
    selection: Digest32,
    observed: Arc<Mutex<Vec<Observation>>>,
}

impl AgentdCellScoringPortV1 for Observer {
    fn score_committed(
        &mut self,
        features: &AgentdCommittedCellFeaturesV1,
        request: CalibratedDecisionRequestV1,
    ) -> Result<AgentdCellScoredPolicyV1, CanonicalPortFailureV1> {
        // The managed adapter constructs this opaque token only after exact
        // replay and independent witness readback from this same run owner.
        let checkpoint = features.checkpoint();
        assert_eq!(checkpoint.receipt.scope, self.target);
        assert_eq!(checkpoint.receipt.bundle_digest, self.bundle);
        assert_eq!(
            checkpoint.partition_snapshot.definition_digest,
            self.definition
        );
        assert!(!checkpoint.journal_header_digest.is_zero());
        assert!(!self.selection.is_zero());
        let scored = self.inner.score_committed(features, request)?;
        self.observed
            .lock()
            .expect("fixture observer")
            .push(Observation {
                selection_digest: self.selection,
                feature_snapshot_digest: features.feature_snapshot_digest(),
                checkpoint: checkpoint.clone(),
            });
        Ok(scored)
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn selected_durable_parameter_next_use_commits_and_replays_once() -> issuer::Result<()> {
    let directory = tempfile::tempdir()?;
    let expiry = wall_clock_ms().expect("actual wall clock") + 60_000;
    let (template, _) = signed::signed_fixture();
    let parameter_path = directory.path().join("parameter-artifacts");
    let parameter_owner_path = directory.path().join("parameter-owner");
    let mut parameters =
        owned::OwnedParameters::new(&parameter_path, &parameter_owner_path, &template, expiry)?;
    let mut target = parameters.origin_scope.clone();
    target.run_id = template.request.run_id.clone();
    assert_ne!(target.run_id, parameters.origin_scope.run_id);
    // Sign once for this target; cold replay retains these exact selection bytes.
    let selection = parameters.select(&parameter_path, target.clone())?;
    let (original_parameter_head, parameter_anchor) = {
        let mut owner = parameters
            .parameters
            .lock()
            .expect("original durable parameter owner");
        let head = owner.owner().expect("original current core").head_digest();
        let anchor = owner
            .current_anchor()
            .expect("original witness")
            .expect("acknowledged seed");
        (head, anchor)
    };
    let parameter_files = parameter_bytes(&parameter_owner_path)?;
    let captured = Arc::new(Mutex::new(Vec::new()));
    let observed = Arc::new(Mutex::new(Vec::new()));
    let mut previous_context = None;
    let mut previous_files = None;
    let mut previous_policy = None;
    let record = live_record(&fixture());
    for attempt in 0..2 {
        if attempt == 1 {
            // Prior stages/readers were dropped at the loop boundary. Reopen
            // the same parameter journal/witness using the original retained
            // anchor; preserve the receipt, source bytes and signed selection.
            parameters = parameters.reopen_parameters(&parameter_owner_path, parameter_anchor)?;
            assert_eq!(parameter_bytes(&parameter_owner_path)?, parameter_files);
        }
        let (value, trust) = signed::signed_fixture();
        let authority = directory.path().join("authority.json");
        write_authority_file(
            &authority,
            &value.owners,
            value.request.snapshot.revocation_frontier_digest(),
        );
        let runner = AgentdIntelligenceProductRunnerV1::new(authority, authority_verifier())
            .expect("ordinary runner")
            .with_evaluation_trust(trust)
            .expect("independent evaluator fixture");
        if attempt == 1 {
            std::fs::remove_file(directory.path().join("feature.sock"))?;
        }
        let (_, listener) = issuer::endpoint(directory.path()).await?;
        let next = parameters.next_use(&selection)?;
        let selection_digest = next.selection_digest();
        assert_eq!(next.target_use_scope(), &target);
        assert_eq!(next.origin().bundle(), &parameters.bundle);
        let (ordinary, context) = reader::owners_with_provider(
            directory.path(),
            &value,
            expiry,
            previous_context.as_ref(),
            Arc::clone(&captured),
            parameters.provider()?,
            parameters.definition.clone(),
        );
        assert_eq!(ordinary.step.scope, target);
        let expected_source = ordinary.provider.source_binding().into_array();
        assert_eq!(
            ordinary.run.version_vector(),
            &[(
                parameters.definition.cell_id.clone(),
                parameters
                    .definition
                    .semantic_digest()
                    .expect("actual composed definition"),
            )]
        );
        let prepared = PreparedSequenceParameterCellV1::bind_next_use(
            next,
            Arc::clone(&parameters.material.sequence),
            parameters.material.runtime.clone(),
            parameters.material.config.clone(),
            /*drive_index*/ 0,
        )
        .expect("actual original-owner Reader composition");
        let stage = prepared
            .into_stage(AgentdSequenceParameterStageOwnersV1 {
                run: ordinary.run,
                host: ordinary.host,
                control: ordinary.control,
                context: ordinary.context,
                attempt_file: ordinary.attempt_file,
                resources: ordinary.resources,
                step: ordinary.step,
                clock_micros: ordinary.clock_micros,
                scorer: Observer {
                    inner: ordinary.scorer,
                    target: target.clone(),
                    bundle: parameters.definition.bundle_digest,
                    definition: parameters
                        .definition
                        .semantic_digest()
                        .expect("selected full definition"),
                    selection: selection_digest,
                    observed: Arc::clone(&observed),
                },
            })
            .expect("actual target population and parameter stage");
        let mut cold_listener = Some(listener);
        let server = if attempt == 0 {
            let expected_scope = target.digest().into_array();
            let expected_runtime = parameters.definition.runtime.clone();
            let expected_request = context.request_id.to_string();
            let expected_ndu = context.ndu_snapshot_digest.into_array();
            Some(tokio::spawn(issuer::serve_once(
                cold_listener.take().expect("original issuer listener"),
                move |request| {
                    assert_eq!(request.proposal.scope_digest, expected_scope);
                    assert_eq!(request.proposal.request_id, expected_request);
                    assert_eq!(request.proposal.ndu_snapshot_digest, expected_ndu);
                    assert_eq!(request.proposal.source_digest, expected_source);
                    assert_eq!(
                        request.proposal.head_digest,
                        expected_runtime.head_digest.into_array()
                    );
                    assert_eq!(
                        request.proposal.model_manifest_digest,
                        expected_runtime.model_manifest_digest.into_array()
                    );
                    assert_eq!(
                        request.proposal.weights_digest,
                        expected_runtime.weights_digest.into_array()
                    );
                    Ok(serde_json::to_value(issuer::response(request)?)?)
                },
            )))
        } else {
            None
        };
        let completed = runner
            .prepare_cell_for_run_start(
                &record,
                value.request,
                value.inputs,
                stage.scope().clone(),
                Box::new(stage),
                /*selected_evaluation*/ None,
            )
            .await
            .expect("managed RunStart preparation with actual Reader commit");
        assert!(matches!(
            completed.outcome(),
            AgentdIntelligenceProductOutcomeV1::Ready(_)
        ));
        let observation = observed
            .lock()
            .expect("observer")
            .last()
            .expect("witnessed use")
            .clone();
        assert_eq!(observation.selection_digest, selection_digest);
        assert_eq!(
            observation
                .checkpoint
                .activation_q24()
                .expect("actual activation"),
            &[10_485_760, 0, 0, 0, 0]
        );
        assert_eq!(
            completed
                .policy()
                .request
                .candidates
                .iter()
                .find(|row| row.candidate_id == id("action.read"))
                .expect("actual post-commit policy")
                .calibrated_confidence
                .raw(),
            10_485_760_u64 << 8
        );
        assert_eq!(
            completed.policy().request.state_digest,
            observation.checkpoint.receipt.checkpoint_after
        );
        assert_eq!(
            completed.policy().product.scoring.feature_snapshot_digest,
            observation.feature_snapshot_digest
        );
        let policy = completed.policy().request.clone();
        if let Some(previous) = previous_policy {
            assert_eq!(policy, previous);
            assert_eq!(
                original_bytes(directory.path()),
                previous_files.expect("committed files")
            );
        }
        if let Some(server) = server {
            timeout(Duration::from_secs(5), server)
                .await
                .expect("issuer deadline")
                .expect("issuer task")?;
        }
        if let Some(listener) = cold_listener {
            assert!(
                timeout(Duration::from_millis(50), listener.accept())
                    .await
                    .is_err()
            );
        }
        assert_eq!(
            reader::metrics_for_generation(
                directory.path(),
                &context,
                parameters.definition.runtime.generation,
            )
            .completed_execution_count(),
            1
        );
        let mut journal = parameters
            .parameters
            .lock()
            .expect("original durable parameter owner");
        let owner = journal.owner().expect("same current recovered core");
        assert_eq!(owner.head_digest(), original_parameter_head);
        assert_eq!(owner.current(), Some(&parameters.bundle));
        assert_eq!(owner.records().len(), 1);
        assert_eq!(
            journal.current_anchor().expect("same witness"),
            Some(parameter_anchor)
        );
        drop(journal);
        assert_eq!(parameter_bytes(&parameter_owner_path)?, parameter_files);
        previous_files = Some(original_bytes(directory.path()));
        previous_context = Some(context);
        previous_policy = Some(policy);
    }
    let observations = observed.lock().expect("observer");
    assert_eq!(observations.len(), 2);
    assert_eq!(observations[0], observations[1]);
    let captures = captured.lock().expect("same-owner captures");
    assert_eq!(
        captures.as_slice(),
        &[
            observations[0].checkpoint.clone(),
            observations[1].checkpoint.clone(),
        ]
    );
    Ok(())
}

fn parameter_bytes(path: &std::path::Path) -> issuer::Result<[Vec<u8>; 2]> {
    Ok([
        std::fs::read(path.join("journal"))?,
        std::fs::read(path.join("witness"))?,
    ])
}
