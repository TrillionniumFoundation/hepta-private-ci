use crate::cell_readout::Q;
use crate::cell_readout::rounded;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use crate::cell_test_support::definition;
use crate::cell_test_support::id;
use crate::cell_test_support::scope;
use crate::*;
use pretty_assertions::assert_eq;

struct Fixture {
    definition: CellDefinitionV1,
    base: CellReadoutArtifactV1,
    data: CellReadoutDatasetV1,
    profile: CellReadoutFitProfileV1,
}

fn fixture() -> Fixture {
    let mut definition = definition();
    definition.runtime.input_feature_dimension = 5;
    let base = checked(CellReadoutArtifactV1::new(
        checked(canonical_shared_encoder_space_digest_v1(
            &definition.runtime,
        ))
        .into_array(),
        vec!["readout.a", "readout.b", "frozen.c", "frozen.d", "frozen.e"]
            .into_iter()
            .map(str::to_owned)
            .collect(),
        vec![2 * Q, -2 * Q, 0, 0, 0],
    ));
    definition.runtime.weights_digest = checked(base.digest());
    definition.runtime.head_digest = checked(base.digest());
    definition.native.model_digest = checked(base.digest());
    definition.runtime.native_config_digest = checked(definition.native.digest());
    let profile = CellReadoutFitProfileV1 {
        ridge_q24: Q,
        maximum_weight_delta_q24: 8 * Q,
        maximum_retention_delta_q24: 0,
    };
    let data = CellReadoutDatasetV1 {
        scope_digest: scope("run1").digest().into_array(),
        source_frontier: d("frontier").into_array(),
        source_receipt_digest: d("source-consent-receipt").into_array(),
        credit_profile_digest: d("credit").into_array(),
        fit_profile_digest: checked(profile.digest()).into_array(),
        feature_schema: base.feature_schema,
        base_artifact: checked(base.digest()).into_array(),
        samples: vec![CellReadoutSampleV1 {
            sample_id: "training-row".to_owned(),
            features_q24: vec![Q, Q, 0, 0, 0],
            targets_q24: vec![4 * Q, -4 * Q, 0, 0, 0],
        }],
        retention_probes: vec![CellReadoutProbeV1 {
            sample_id: "retention-row".to_owned(),
            features_q24: vec![0, 0, 0, 0, 0],
        }],
    };
    Fixture {
        definition,
        base,
        data,
        profile,
    }
}

fn mask(parameters: &[codex_hepta_types::StableId]) -> Digest32 {
    let mut bytes = b"hepta.cell.trainable-mask.v1".to_vec();
    for parameter in parameters {
        bytes.extend_from_slice(&(parameter.as_str().len() as u32).to_be_bytes());
        bytes.extend_from_slice(parameter.as_str().as_bytes());
    }
    Digest32::of_bytes(&bytes)
}

impl Fixture {
    fn learner(&self) -> CellReadoutLearnerV1 {
        checked(CellReadoutLearnerV1::new(
            &self.definition,
            self.base.clone(),
            self.data.clone(),
            self.profile.clone(),
        ))
    }

    fn request(&self) -> CellUpdateRequestV1 {
        let parameters: Vec<_> = self.base.parameter_ids[..2]
            .iter()
            .map(|name| id(name))
            .collect();
        CellUpdateRequestV1 {
            proposal_id: id("proposal"),
            scope: scope("run1"),
            base_bundle_digest: self.definition.bundle_digest,
            source_frontier: d("frontier"),
            dataset_digest: checked(self.data.digest()),
            dataset_bytes: checked(self.data.to_bytes()).len() as u64,
            credit_profile_digest: Digest32::from_array(self.data.credit_profile_digest),
            trainable_mask_digest: mask(&parameters),
            trainable_parameters: parameters,
            from_generation: self.definition.runtime.generation,
            candidate_generation: checked(self.definition.runtime.generation.next()),
            budget: CellUpdateBudgetV1 {
                maximum_dataset_bytes: 1_048_576,
                maximum_steps: 1024,
                maximum_elapsed_micros: 10_000_000,
                maximum_working_bytes: 16_777_216,
            },
        }
    }
}

#[test]
fn real_ridge_proposal_changes_numbers_and_cold_load_without_adopting() {
    let f = fixture();
    let mut owner = checked(CellPartitionOwnerV1::new(
        /*max_partitions*/ 1, /*max_receipts_per_partition*/ 4,
    ));
    checked(owner.admit(
        scope("run1"),
        &f.definition,
        d("frontier"),
        /*writer_epoch*/ 1,
    ));
    let before = checked(owner.snapshot(&scope("run1")));
    let mut learner = f.learner();
    let request = f.request();
    let outcome = checked(propose_cell_update(
        &f.definition,
        &owner,
        &mut learner,
        &request,
    ));
    let CellUpdateOutcomeV1::Candidate(receipt) = outcome else {
        panic!("no actual candidate")
    };
    let artifact = checked(learner.candidate_artifact().ok_or("missing artifact"));
    // Independent solution: (4 + 2)/(1 + 1) = 3, with the negative mirror.
    assert_eq!(artifact.weights_q24, vec![3 * Q, -3 * Q, 0, 0, 0]);
    assert_eq!(
        checked(artifact.evaluate(&[Q / 2, -Q / 2, 0, 0, 0])),
        vec![3 * Q / 2, 3 * Q / 2, 0, 0, 0]
    );
    assert_eq!(
        checked(f.base.evaluate(&[Q / 2, -Q / 2, 0, 0, 0])),
        vec![Q, Q, 0, 0, 0]
    );
    assert_eq!(receipt.executed_steps, 14);
    assert_eq!(
        receipt.authority,
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    let cold = checked(CellReadoutArtifactV1::from_bytes(
        &checked(artifact.to_bytes()),
        receipt.candidate_artifact_digest,
    ));
    assert_eq!(&cold, artifact);
    assert_eq!(
        checked(cold.evaluate(&[Q, Q, 0, 0, 0])),
        vec![3 * Q, -3 * Q, 0, 0, 0]
    );
    assert_eq!(checked(owner.snapshot(&scope("run1"))), before);
}

#[test]
fn partial_mask_preserves_other_channel_and_counts_full_width_retention() {
    let f = fixture();
    let mut learner = f.learner();
    let mut request = f.request();
    request.trainable_parameters.pop();
    request.trainable_mask_digest = mask(&request.trainable_parameters);
    request.budget.maximum_steps = 11;
    assert!(learner.propose(&request).is_err());
    assert_eq!(learner.candidate_artifact(), None);
    request.budget.maximum_steps = 12; // one fit + two five-channel probes + one solve
    let CellUpdateOutcomeV1::Candidate(receipt) = checked(learner.propose(&request)) else {
        panic!("missing candidate")
    };
    assert_eq!(receipt.executed_steps, 12);
    assert_eq!(receipt.changed_parameters, vec![id("readout.a")]);
    assert_eq!(
        checked(learner.candidate_artifact().ok_or("missing artifact")).weights_q24,
        vec![3 * Q, -2 * Q, 0, 0, 0]
    );
}

#[test]
fn signed_half_ties_and_unsupported_features_have_explicit_results() {
    let mut f = fixture();
    f.base.weights_q24 = vec![0, 0, 0, 0, 0];
    f.definition.runtime.weights_digest = checked(f.base.digest());
    f.definition.runtime.head_digest = checked(f.base.digest());
    f.definition.native.model_digest = checked(f.base.digest());
    f.definition.runtime.native_config_digest = checked(f.definition.native.digest());
    f.data.base_artifact = checked(f.base.digest()).into_array();
    f.data.samples[0].targets_q24 = vec![1, -1, 0, 0, 0];
    let mut learner = f.learner();
    checked(learner.propose(&f.request()));
    assert_eq!(
        checked(learner.candidate_artifact().ok_or("missing artifact")).weights_q24,
        vec![1, -1, 0, 0, 0]
    );
    f.data.samples[0].features_q24 = vec![0, 0, 0, 0, 0];
    let mut unsupported = f.learner();
    let request = f.request();
    assert_eq!(
        checked(unsupported.propose(&request)),
        CellUpdateOutcomeV1::NoUpdate
    );
    assert_eq!(
        checked(unsupported.propose(&request)),
        CellUpdateOutcomeV1::NoUpdate
    );
    assert_eq!(unsupported.candidate_artifact(), None);
    assert!(rounded(i128::MIN, /*denominator*/ 1).is_err());
    assert!(rounded(i128::MAX, /*denominator*/ 2).is_err());
    assert!(rounded(/*numerator*/ 0, /*denominator*/ 0).is_err());
}

#[test]
fn request_binding_and_budgets_fail_before_retaining_any_decision() {
    let f = fixture();
    let edits: &[fn(&mut CellUpdateRequestV1)] = &[
        |r| r.scope.cell_id = id("another-cell"),
        |r| r.source_frontier = d("other-frontier"),
        |r| r.base_bundle_digest = d("other-bundle"),
        |r| r.dataset_digest = d("other-data"),
        |r| r.dataset_bytes += 1,
        |r| r.credit_profile_digest = d("other-credit"),
        |r| r.trainable_mask_digest = d("other-mask"),
        |r| {
            r.trainable_parameters.push(id("unknown"));
            r.trainable_mask_digest = mask(&r.trainable_parameters);
        },
        |r| {
            r.trainable_parameters
                .push(r.trainable_parameters[0].clone());
            r.trainable_mask_digest = mask(&r.trainable_parameters);
        },
        |r| r.candidate_generation = r.from_generation,
        |r| r.budget.maximum_dataset_bytes = 0,
        |r| r.budget.maximum_steps = 0,
        |r| r.budget.maximum_elapsed_micros = 0,
        |r| r.budget.maximum_working_bytes = 0,
    ];
    for edit in edits {
        let mut learner = f.learner();
        let mut request = f.request();
        edit(&mut request);
        assert!(learner.propose(&request).is_err());
        assert_eq!(learner.candidate_artifact(), None);
        assert!(matches!(
            checked(learner.propose(&f.request())),
            CellUpdateOutcomeV1::Candidate(_)
        ));
    }
    let mut scoped = fixture();
    let mut request = scoped.request();
    request.scope.cell_id = id("other-cell");
    scoped.data.scope_digest = request.scope.digest().into_array();
    request.dataset_digest = checked(scoped.data.digest());
    request.dataset_bytes = checked(scoped.data.to_bytes()).len() as u64;
    assert!(scoped.learner().propose(&request).is_err());
}

#[test]
fn successful_and_no_update_decisions_replay_only_the_exact_request() {
    for no_update in [false, true] {
        let mut f = fixture();
        if no_update {
            f.data.samples[0].features_q24 = vec![0, 0, 0, 0, 0];
        }
        let mut learner = f.learner();
        let request = f.request();
        let original = checked(learner.propose(&request));
        let artifact = learner.candidate_artifact().cloned();
        assert_eq!(checked(learner.propose(&request)), original);
        for edit in [
            (|r: &mut CellUpdateRequestV1| r.proposal_id = id("new-proposal"))
                as fn(&mut CellUpdateRequestV1),
            |r| r.scope.agent_id = id("new-agent"),
            |r| r.scope.cell_id = id("new-cell"),
            |r| r.scope.run_id = id("new-run"),
            |r| r.scope.principal_digest = d("new-principal"),
            |r| r.base_bundle_digest = d("new-bundle"),
            |r| r.source_frontier = d("new-frontier"),
            |r| r.dataset_digest = d("replacement"),
            |r| r.dataset_bytes += 1,
            |r| r.credit_profile_digest = d("new-credit"),
            |r| r.trainable_mask_digest = d("new-mask"),
            |r| r.trainable_parameters.swap(/*a*/ 0, /*b*/ 1),
            |r| r.from_generation = checked(r.from_generation.next()),
            |r| r.candidate_generation = checked(r.candidate_generation.next()),
            |r| r.budget.maximum_dataset_bytes += 1,
            |r| r.budget.maximum_steps += 1,
            |r| r.budget.maximum_elapsed_micros += 1,
            |r| r.budget.maximum_working_bytes += 1,
        ] {
            let mut changed = request.clone();
            edit(&mut changed);
            assert!(matches!(
                learner.propose(&changed),
                Err(CellExecutionError::CommitConflict)
            ));
            assert_eq!(learner.candidate_artifact(), artifact.as_ref());
        }
    }
}

#[test]
fn data_shape_extremes_and_train_probe_overlap_are_rejected() {
    let f = fixture();
    let edits: &[fn(&mut CellReadoutDatasetV1)] = &[
        |d| d.samples[0].features_q24[0] = i64::MIN,
        |d| d.samples[0].targets_q24[0] = i64::MAX,
        |d| {
            d.samples[0].features_q24.pop();
        },
        |d| d.retention_probes[0].sample_id = d.samples[0].sample_id.clone(),
        |d| d.samples.push(d.samples[0].clone()),
        |d| d.samples.clear(),
        |d| d.retention_probes.clear(),
        |d| d.source_receipt_digest = [0; 32],
        |d| d.credit_profile_digest = [0; 32],
        |d| d.fit_profile_digest = [0; 32],
        |d| d.feature_schema = [0; 32],
        |d| d.base_artifact = [0; 32],
    ];
    for edit in edits {
        let mut data = f.data.clone();
        edit(&mut data);
        assert!(
            CellReadoutLearnerV1::new(&f.definition, f.base.clone(), data, f.profile.clone())
                .is_err()
        );
    }
    assert!(f.base.evaluate(&[i64::MIN, 0, 0, 0, 0]).is_err());
    assert!(f.base.evaluate(&[Q]).is_err());
}

#[test]
fn retention_drift_weight_limits_and_out_of_range_solution_leave_no_artifact() {
    for variant in 0..3 {
        let mut f = fixture();
        match variant {
            0 => f.data.retention_probes[0].features_q24 = vec![Q, 0, 0, 0, 0],
            1 => f.profile.maximum_weight_delta_q24 = Q - 1,
            _ => {
                f.profile.ridge_q24 = 1;
                f.data.samples[0].features_q24[0] = Q / 16;
                f.data.samples[0].targets_q24[0] = 8 * Q;
            }
        }
        f.data.fit_profile_digest = checked(f.profile.digest()).into_array();
        let original = f.base.clone();
        let mut learner = f.learner();
        assert!(learner.propose(&f.request()).is_err());
        assert_eq!(learner.candidate_artifact(), None);
        assert_eq!(f.base, original);
    }
}

#[test]
fn cold_loader_rejects_rehashed_noncanonical_or_invalid_artifacts() {
    let f = fixture();
    let bytes = checked(f.base.to_bytes());
    assert!(CellReadoutArtifactV1::from_bytes(&bytes, d("wrong-pin")).is_err());
    let mut variants = vec![bytes.clone(), bytes.clone()];
    variants[0].push(b' ');
    variants[1][0] = b'!';
    let mut value: serde_json::Value = checked(serde_json::from_slice(&bytes));
    value["generation"] = 2.into(); // a successor must bind lineage
    variants.push(checked(serde_json::to_vec(&value)));
    for changed in variants {
        assert!(CellReadoutArtifactV1::from_bytes(&changed, Digest32::of_bytes(&changed)).is_err());
    }
}

#[test]
fn admitted_overreserved_buffers_do_not_escape_the_working_bound() {
    let mut f = fixture();
    let expected = f.learner().working_bytes_bound();
    let request = f.request();
    f.base.schema.reserve_exact(/*additional*/ 65_536);
    f.base.parameter_ids.reserve_exact(/*additional*/ 4096);
    f.base.weights_q24.reserve_exact(/*additional*/ 65_536);
    for name in &mut f.base.parameter_ids {
        name.reserve_exact(/*additional*/ 65_536);
    }
    f.data.samples.reserve_exact(/*additional*/ 4096);
    f.data.retention_probes.reserve_exact(/*additional*/ 4096);
    for row in &mut f.data.samples {
        row.sample_id.reserve_exact(/*additional*/ 65_536);
        row.features_q24.reserve_exact(/*additional*/ 65_536);
        row.targets_q24.reserve_exact(/*additional*/ 65_536);
    }
    for probe in &mut f.data.retention_probes {
        probe.sample_id.reserve_exact(/*additional*/ 65_536);
        probe.features_q24.reserve_exact(/*additional*/ 65_536);
    }
    let mut learner = checked(CellReadoutLearnerV1::new(
        &f.definition,
        f.base,
        f.data,
        f.profile,
    ));
    assert_eq!(learner.base.schema.capacity(), learner.base.schema.len());
    assert_eq!(
        learner.base.parameter_ids.capacity(),
        learner.base.parameter_ids.len()
    );
    assert_eq!(
        learner.base.weights_q24.capacity(),
        learner.base.weights_q24.len()
    );
    for name in &learner.base.parameter_ids {
        assert_eq!(name.capacity(), name.len());
    }
    assert_eq!(learner.data.samples.capacity(), learner.data.samples.len());
    assert_eq!(
        learner.data.retention_probes.capacity(),
        learner.data.retention_probes.len()
    );
    for row in &learner.data.samples {
        assert_eq!(row.sample_id.capacity(), row.sample_id.len());
        assert_eq!(row.features_q24.capacity(), row.features_q24.len());
        assert_eq!(row.targets_q24.capacity(), row.targets_q24.len());
    }
    for probe in &learner.data.retention_probes {
        assert_eq!(probe.sample_id.capacity(), probe.sample_id.len());
        assert_eq!(probe.features_q24.capacity(), probe.features_q24.len());
    }
    assert_eq!(learner.working_bytes_bound(), expected);
    let mut request = request;
    request.budget.maximum_working_bytes = expected - 1;
    assert!(learner.propose(&request).is_err());
    assert_eq!(learner.candidate_artifact(), None);
    request.budget.maximum_working_bytes = expected;
    assert!(matches!(
        checked(learner.propose(&request)),
        CellUpdateOutcomeV1::Candidate(_)
    ));
}

#[test]
fn request_fingerprint_frames_ids_and_never_owns_request_reservations() {
    let f = fixture();
    let mut learner = f.learner();
    let mut first = f.request();
    first.trainable_parameters = vec![id("ab"), id("c")];
    let mut second = first.clone();
    second.trainable_parameters = vec![id("a"), id("bc")];
    assert_ne!(
        checked(learner.request_fingerprint(&first)),
        checked(learner.request_fingerprint(&second))
    );
    let mut request = f.request();
    let expected = checked(learner.request_fingerprint(&request));
    let mut proposal = String::with_capacity(/*capacity*/ 65_536);
    proposal.push_str(request.proposal_id.as_str());
    request.proposal_id = checked(codex_hepta_types::StableId::new(proposal));
    request
        .trainable_parameters
        .reserve_exact(/*additional*/ 65_536);
    for name in &mut request.trainable_parameters {
        let mut reserved = String::with_capacity(/*capacity*/ 65_536);
        reserved.push_str(name.as_str());
        *name = checked(codex_hepta_types::StableId::new(reserved));
    }
    assert_eq!(checked(learner.request_fingerprint(&request)), expected);
    let outcome = checked(learner.propose(&request));
    // The retained key is a fixed digest, never a cloned caller request.
    assert_eq!(learner.decision, Some((expected, Ok(outcome.clone()))));
    assert_eq!(checked(learner.propose(&f.request())), outcome);
    request.trainable_parameters.resize(/*new_len*/ 65, id("a"));
    assert!(learner.propose(&request).is_err());
    assert_eq!(checked(learner.propose(&f.request())), outcome);
}

#[test]
fn admitted_weights_bind_the_full_runtime_feature_recipe() {
    let f = fixture();
    let mutations: [fn(&mut CellDefinitionV1); 4] = [
        |definition| definition.runtime.tokenizer_digest = d("new-tokenizer"),
        |definition| definition.runtime.preprocessor_digest = d("new-preprocessor"),
        |definition| {
            definition.runtime.normalization_digest = d("new-normalization");
            definition.native.normalization_digest = definition.runtime.normalization_digest;
            definition.runtime.native_config_digest = checked(definition.native.digest());
        },
        |definition| definition.runtime.quantization_digest = d("new-quantization"),
    ];
    for mutate in mutations {
        let mut changed = f.definition.clone();
        mutate(&mut changed);
        checked(changed.semantic_digest());
        assert!(matches!(
            CellReadoutLearnerV1::new(&changed, f.base.clone(), f.data.clone(), f.profile.clone(),),
            Err(CellExecutionError::IncompatibleBundle)
        ));
    }
    assert!(f.learner().propose(&f.request()).is_ok());
}

#[test]
fn numerical_rejections_replay_once_and_refuse_a_changed_request() {
    for variant in 0..3 {
        let mut f = fixture();
        match variant {
            0 => f.data.retention_probes[0].features_q24 = vec![Q, 0, 0, 0, 0],
            1 => f.profile.maximum_weight_delta_q24 = Q - 1,
            _ => {
                f.profile.ridge_q24 = 1;
                f.data.samples[0].features_q24[0] = Q / 16;
                f.data.samples[0].targets_q24[0] = 8 * Q;
            }
        }
        f.data.fit_profile_digest = checked(f.profile.digest()).into_array();
        let mut learner = f.learner();
        let request = f.request();
        assert_eq!(
            learner.propose(&request),
            Err(CellExecutionError::InvalidInput)
        );
        assert_eq!(
            learner.propose(&request),
            Err(CellExecutionError::InvalidInput)
        );
        assert_eq!(learner.candidate_artifact(), None);
        for mutate in [
            (|request: &mut CellUpdateRequestV1| request.proposal_id = id("retry"))
                as fn(&mut CellUpdateRequestV1),
            |request| request.budget.maximum_steps += 1,
            |request| request.budget.maximum_elapsed_micros += 1,
        ] {
            let mut changed = request.clone();
            mutate(&mut changed);
            assert_eq!(
                learner.propose(&changed),
                Err(CellExecutionError::CommitConflict)
            );
        }
        assert_eq!(learner.candidate_artifact(), None);
    }
}

#[test]
fn expired_numeric_attempt_retains_its_failure_without_a_clock_race() {
    let f = fixture();
    let mut learner = f.learner();
    let request = f.request();
    let expired = checked(
        std::time::Instant::now()
            .checked_sub(std::time::Duration::from_secs(/*secs*/ 20))
            .ok_or("clock"),
    );
    assert_eq!(
        learner.propose_started(&request, expired),
        Err(CellExecutionError::DeadlineExceeded)
    );
    assert_eq!(learner.candidate_artifact(), None);
    assert_eq!(
        learner.propose(&request),
        Err(CellExecutionError::DeadlineExceeded)
    );
    let mut changed = request;
    changed.budget.maximum_elapsed_micros += 1;
    assert_eq!(
        learner.propose(&changed),
        Err(CellExecutionError::CommitConflict)
    );
}
