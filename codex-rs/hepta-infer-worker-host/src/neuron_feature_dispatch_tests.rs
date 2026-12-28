//! Ordinary source-only integration fixture. Real local NDU/feed signatures,
//! FinalUse nonce ownership and the private WAL surround one declared-count
//! Driver. The Driver is a fixture, not a production model or physical meter.
//! No missing measurement is converted to zero or settled into quota credit.

use std::collections::BTreeSet;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocationFeedVerifier;
use codex_hepta_contracts::FinalUseRevocationUpdate;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_contracts::SignedFinalUseRevocationUpdate;
use codex_hepta_contracts::VerifiedUseBoundaryV1;
use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::build_neuron_feature_receipt_v1;
use codex_hepta_infer_core::durable_control::neuron::NeuronFeatureBindingV1;
use codex_hepta_infer_core::durable_control::neuron::NeuronFeatureOwnerContextV1;
use codex_hepta_infer_core::durable_control::neuron::NeuronFeatureStateV1;
use codex_hepta_ndu::AggregationOperator;
use codex_hepta_ndu::AxisAggregationRule;
use codex_hepta_ndu::AxisDirection;
use codex_hepta_ndu::AxisLimit;
use codex_hepta_ndu::AxisValue;
use codex_hepta_ndu::EvaluationPolicyV1;
use codex_hepta_ndu::NduOwnerContextV1;
use codex_hepta_ndu::NduOwnerMutationV1;
use codex_hepta_ndu::NduProductionPolicyV1;
use codex_hepta_ndu::NduProjectionKindV1;
use codex_hepta_ndu::NduProjectionReadRequestV1;
use codex_hepta_ndu::RequiredOrganSet;
use codex_hepta_ndu::UtilityProfile;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use super::*;
use crate::model_worker::DriverMeteredNeuronFeatureObservation;
use crate::model_worker::DriverModelHandle;
use crate::model_worker::DriverNeuronFeatureObservation;
use crate::model_worker::DriverRunObservation;
use crate::model_worker::ModelManifest;
use crate::model_worker::NeuronFeatureDriver;
use crate::model_worker::NeuronFeatureRequest;
use crate::model_worker::ResourceGrant;
use crate::model_worker::WorkerRequest;

const NOW: u64 = 1_000;

type FixtureResult<T> = Result<T, Box<dyn std::error::Error>>;

struct FixedClock;
impl AuthorityClock for FixedClock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(NOW)
    }
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn id(value: &str) -> FixtureResult<StableId> {
    Ok(StableId::new(value)?)
}

fn signed(
    signer: &SigningKey,
    binding: FinalUseBinding,
    label: &str,
    nonce: u8,
) -> FixtureResult<SignedFinalUseGrant> {
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "feature.fixture.issuer".into(),
        authority_epoch: 7,
        grant_id: label.into(),
        nonce: [nonce; 32],
        binding,
        not_before_unix_ms: 900,
        expires_at_unix_ms: 4_000,
    };
    let signature = signer.sign(&grant.signing_bytes()?).to_bytes().to_vec();
    Ok(SignedFinalUseGrant { grant, signature })
}

fn policy() -> FixtureResult<NduProductionPolicyV1> {
    let utility_profile = UtilityProfile {
        profile_id: id("production-utility-v1")?,
        axis_registry_digest: digest("production-utility-axis-registry"),
        normalization_manifest_digest: digest("production-utility-normalization"),
        dimensions: vec![(id("success")?, AxisDirection::Maximize)],
        risk_ceilings: vec![AxisLimit {
            axis: id("privacy-risk")?,
            maximum: FixedQ32::ZERO,
        }],
        resource_ceilings: vec![AxisLimit {
            axis: id("compute")?,
            maximum: FixedQ32::ONE,
        }],
        required_organs: RequiredOrganSet {
            organ_ids: vec![id("planner")?],
        },
    };
    Ok(NduProductionPolicyV1 {
        evaluation_policy: EvaluationPolicyV1 {
            policy_id: id("production-policy-v1")?,
            utility_rules: vec![AxisAggregationRule {
                axis: id("success")?,
                operator: AggregationOperator::Sum,
            }],
            risk_rules: vec![AxisAggregationRule {
                axis: id("privacy-risk")?,
                operator: AggregationOperator::Maximum,
            }],
            resource_rules: vec![AxisAggregationRule {
                axis: id("compute")?,
                operator: AggregationOperator::Sum,
            }],
            uncertainty_rules: vec![AxisAggregationRule {
                axis: id("success")?,
                operator: AggregationOperator::Maximum,
            }],
            pareto_absolute_tolerances: vec![AxisValue {
                axis: id("success")?,
                value: FixedQ32::ZERO,
            }],
        },
        utility_profile,
        scalarization: None,
    })
}

// NDU deliberately rejects group-writable owner directories. Set the mode
// when this new fixture root is created, regardless of the ambient umask.
fn private_ndu_directory() -> std::io::Result<tempfile::TempDir> {
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        tempfile::Builder::new()
            .permissions(std::fs::Permissions::from_mode(/*mode*/ 0o700))
            .tempdir()
    }
    #[cfg(not(unix))]
    {
        tempfile::tempdir()
    }
}

fn current_ndu(
    root: &std::path::Path,
    authority: &FinalUseAuthority,
    signer: &SigningKey,
) -> FixtureResult<(NduAuthenticatedOwnerV1, NduCurrentProjectionV1)> {
    let mut owner = NduAuthenticatedOwnerV1::open(
        root,
        authority.clone(),
        NduOwnerContextV1 {
            principal_id: id("feature.principal")?,
            owner_id: id("feature.ndu")?,
            host_generation: 5,
            principal_scope_digest: digest("feature scope"),
            fence_digest: digest("NDU fixture fence"),
            revocation_frontier_digest: Digest32::from_array(authority.revocation_head_sha256()?),
        },
        policy()?,
    )?;
    let append = NduOwnerMutationV1::AppendProjection {
        kind: NduProjectionKindV1::Preference,
        identity_digest: digest("append projection"),
        objective_digest: digest("objective"),
        subject_digest: digest("subject"),
        projection_digest: digest("projection"),
    };
    let binding = owner.final_use_binding(&append)?;
    let grant = signed(signer, binding, "append.grant", /*nonce*/ 1)?;
    owner.apply_mutation(&grant, append)?;
    let select = NduOwnerMutationV1::SelectProjection {
        identity_digest: digest("select projection"),
        objective_digest: digest("objective"),
        subject_digest: digest("subject"),
        projection_digest: digest("projection"),
    };
    let binding = owner.final_use_binding(&select)?;
    let grant = signed(signer, binding, "select.grant", /*nonce*/ 2)?;
    owner.apply_mutation(&grant, select)?;

    let feed_signer = SigningKey::from_bytes(&[52; 32]);
    let verifier = FinalUseRevocationFeedVerifier::new(
        "feature.fixture.feed".into(),
        feed_signer.verifying_key().to_bytes(),
    )?;
    owner = owner.with_current_reads(verifier, Arc::new(FixedClock));
    let update = FinalUseRevocationUpdate::new(
        "feature.fixture.feed".into(),
        FinalUseRevocations {
            authority_epoch: 7,
            revision: 2,
            revoked_grant_ids: BTreeSet::new(),
        },
        /*issued_at_unix_ms*/ 900,
        /*expires_at_unix_ms*/ 5_000,
    );
    let signature = feed_signer
        .sign(&update.signing_bytes()?)
        .to_bytes()
        .to_vec();
    owner.apply_read_revocation_update(&SignedFinalUseRevocationUpdate { update, signature })?;
    let read = NduProjectionReadRequestV1 {
        request_id: digest("read projection"),
        objective_digest: digest("objective"),
        subject_digest: digest("subject"),
    };
    let binding = owner.current_projection_binding(&read)?;
    let grant = signed(signer, binding, "read.grant", /*nonce*/ 3)?;
    let proof = owner.read_current_projection(&read, &grant)?;
    Ok((owner, proof))
}

struct ObservedDriver {
    calls: Arc<AtomicUsize>,
}
impl ModelDriver for ObservedDriver {
    fn load(&mut self, _manifest: &ModelManifest) -> Result<DriverModelHandle, WorkerError> {
        Ok(DriverModelHandle {
            opaque_id: "feature.fixture.handle".into(),
            observed_memory_bytes: 4_096,
        })
    }
    fn run(
        &mut self,
        _handle: &DriverModelHandle,
        _request: &WorkerRequest,
    ) -> Result<DriverRunObservation, WorkerError> {
        Err(WorkerError::FeatureContract)
    }
    fn unload(&mut self, _handle: DriverModelHandle) -> Result<(), WorkerError> {
        Ok(())
    }
}
impl NeuronFeatureDriver for ObservedDriver {
    fn run_neuron_features(
        &mut self,
        _handle: &DriverModelHandle,
        request: &NeuronFeatureRequest,
    ) -> Result<DriverNeuronFeatureObservation, WorkerError> {
        self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
        Ok(DriverNeuronFeatureObservation {
            terminal_observed: true,
            succeeded: true,
            encoder_digest: request.encoder_digest.clone(),
            head_digest: request.head_digest.clone(),
            drive_q24: vec![1 << 24; request.expected_output_width],
            prediction_q24: vec![0; request.expected_output_width],
            observed_memory_bytes: 4_096,
            transient_allocation_bytes: 2_048,
            queue_age_micros: 1,
            latency_micros: 2,
        })
    }
}
impl MeteredNeuronFeatureDriver for ObservedDriver {
    fn run_neuron_features_metered(
        &mut self,
        handle: &DriverModelHandle,
        request: &NeuronFeatureRequest,
    ) -> Result<DriverMeteredNeuronFeatureObservation, WorkerError> {
        let feature = self.run_neuron_features(handle, request)?;
        Ok(DriverMeteredNeuronFeatureObservation {
            feature,
            consumed_tokens: 4,
        })
    }
}

#[test]
fn signed_current_neuron_dispatch_preserves_full_terminal_and_unknown_quota_on_reopen()
-> FixtureResult<()> {
    let root = tempfile::tempdir().expect("private fixture root");
    let signer = SigningKey::from_bytes(&[51; 32]);
    let authority = FinalUseAuthority::open_state_dir_with_clock(
        &root.path().join("authority"),
        "feature.fixture.issuer".into(),
        signer.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 7,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
        Arc::new(FixedClock),
    )
    .expect("qualification-only local authority");
    let ndu_root = private_ndu_directory().expect("private NDU fixture directory");
    let (ndu, projection) = current_ndu(ndu_root.path(), &authority, &signer)?;
    let calls = Arc::new(AtomicUsize::new(/*v*/ 0));
    let mut worker = InferenceWorker::new(
        NOW,
        "feature.worker".into(),
        /*generation*/ 9,
        ResourceGrant {
            grant_id: "fixture.worker.grant".into(),
            authority_epoch: 7,
            generation: 9,
            expires_at_ms: 4_000,
            revoked: false,
            maximum_models: 1,
            maximum_active_requests: 1,
            maximum_memory_bytes: 8_192,
            semantic_digest: digest("fixture worker grant").to_string(),
        },
        ObservedDriver {
            calls: Arc::clone(&calls),
        },
    )
    .expect("actual Worker owner");
    let request = NeuronFeatureRequestV1 {
        request_id: id("feature.request")?,
        generation: Generation::new(/*value*/ 2).expect("logical generation"),
        model_id: id("feature.model")?,
        encoder_digest: digest("encoder"),
        head_digest: digest("head"),
        weights_digest: digest("weights"),
        input_digest: digest("full input"),
        feature_vector_q24: vec![1 << 24, 2 << 24],
        expected_output_width: 2,
    };
    let runtime = NeuronModelRuntimeTupleV1 {
        model_id: request.model_id.clone(),
        model_manifest_digest: digest("manifest"),
        weights_digest: request.weights_digest,
        tokenizer_digest: digest("tokenizer"),
        preprocessor_digest: digest("preprocessor"),
        quantization_digest: digest("quantization"),
        runtime_digest: digest("runtime"),
        device_digest: digest("device"),
    };
    worker
        .load_model(
            NOW,
            ModelManifest {
                model_id: request.model_id.to_string(),
                model_digest: runtime.model_manifest_digest.to_string(),
                weights_digest: runtime.weights_digest.to_string(),
                tokenizer_digest: runtime.tokenizer_digest.to_string(),
                preprocessor_digest: runtime.preprocessor_digest.to_string(),
                quantization_digest: runtime.quantization_digest.to_string(),
                runtime_digest: runtime.runtime_digest.to_string(),
                device_digest: runtime.device_digest.to_string(),
                maximum_tokens: 16,
            },
        )
        .expect("actual loaded model handle");
    let binding = NeuronFeatureBindingV1::new(
        &request,
        &runtime,
        NeuronFeatureOwnerContextV1 {
            reservation_id: "feature.reservation".into(),
            principal_id: ndu.context().principal_id.to_string(),
            owner_revision: 4,
            worker_id: worker.worker_id().into(),
            worker_generation: 9,
            scope_digest: ndu.context().principal_scope_digest.to_string(),
            ndu_snapshot_digest: projection.digest().to_string(),
            authority_epoch: 7,
            maximum_tokens: 8,
            quota_units: 10,
            deadline_ms: 3_000,
            reservation_valid_until_ms: 3_500,
        },
    )
    .expect("complete NDU/Worker/request binding");
    let journal_path = root.path().join("control.wal");
    let mut owner =
        DurableInferenceControl::open(&journal_path, /*capacity*/ 8).expect("actual durable owner");
    owner
        .reserve_neuron_feature(NOW, binding.clone())
        .expect("exact retained assignment");
    let assignment = CurrentNeuronFeatureAssignmentV1::read(
        &owner,
        &worker,
        &ndu,
        &projection,
        &authority,
        request.request_id.as_str(),
    )
    .expect("actual current owner checks");
    let grant = signed(
        &signer,
        assignment.final_use_binding().clone(),
        "feature.effect.grant",
        /*nonce*/ 4,
    )?;
    let token = authority
        .claim(&grant, assignment.final_use_binding())
        .expect("one actual final-use claim");
    let capacity_after_claim = authority.capacity().expect("nonce capacity");
    let result = dispatch_neuron_feature_with_current_owners(
        &mut owner,
        &mut worker,
        &ndu,
        &projection,
        &authority,
        &assignment,
        token,
    )
    .expect("single observed feature call");

    let expected = build_neuron_feature_receipt_v1(
        &request,
        runtime,
        NeuronFeatureObservationV1 {
            encoder_digest: request.encoder_digest,
            head_digest: request.head_digest,
            drive_q24: vec![1 << 24; 2],
            prediction_q24: vec![0; 2],
            observed_memory_bytes: 4_096,
            transient_allocation_bytes: 2_048,
            queue_age_micros: 1,
            latency_micros: 2,
            status: NeuronFeatureTerminalStatusV1::Succeeded,
        },
    )
    .expect("exact logical-generation receipt");
    assert_eq!(result.observation.receipt, expected);
    assert_eq!(
        (
            result.observation.observed_tokens,
            result.observation.observed_usage_units
        ),
        (Some(4), None),
    );
    assert_eq!(result.record.binding(), &binding);
    assert_eq!(result.record.state(), NeuronFeatureStateV1::Completed);
    assert_eq!(
        result.record.terminal_receipt().expect("retained receipt"),
        Some(expected.clone())
    );
    assert_eq!(
        (
            result.record.observed_tokens(),
            result.record.observed_usage_units()
        ),
        (Some(4), None)
    );
    assert_eq!(
        result.witness.boundary,
        VerifiedUseBoundaryV1::DispatchEntry
    );
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    assert_eq!(
        authority.capacity().expect("no extra claim"),
        capacity_after_claim
    );
    ndu.revalidate_current_projection(&projection)
        .expect("same exact authenticated snapshot");

    let bytes = std::fs::read(&journal_path).expect("complete WAL");
    let retry = owner
        .finish_neuron_feature(
            request.request_id.as_str(),
            result.record.revision(),
            &request,
            &expected,
            /*observed_tokens*/ Some(4),
            /*observed_usage_units*/ None,
        )
        .expect("exact retained terminal retry");
    assert_eq!(retry, result.record);
    assert_eq!(std::fs::read(&journal_path).expect("retry WAL"), bytes);
    drop(owner);
    let reopened =
        DurableInferenceControl::open(&journal_path, /*capacity*/ 8).expect("real file reopen");
    assert_eq!(
        reopened
            .neuron_feature_record(request.request_id.as_str())
            .expect("retained record"),
        Some(&result.record)
    );
    assert_eq!(std::fs::read(&journal_path).expect("reopened WAL"), bytes);
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    assert_eq!(
        authority.capacity().expect("retained original nonce"),
        capacity_after_claim
    );
    let next_head = FinalUseRevocations {
        authority_epoch: 7,
        revision: 3,
        revoked_grant_ids: BTreeSet::new(),
    };
    authority
        .update_revocations(next_head.clone())
        .expect("normal update after the original active-effect guard has released");
    assert_eq!(
        authority.revocation_head().expect("retained next head"),
        next_head
    );
    assert_eq!(
        authority
            .capacity()
            .expect("same consumed nonces")
            .used_nonces,
        capacity_after_claim.used_nonces
    );
    Ok(())
}

#[path = "neuron_worker_control_positive_tests.rs"]
mod typed_port;

#[path = "neuron_worker_control_meter_tests.rs"]
mod observed_meter;

// Original 7b3980e2/f57e95f9 retained-port deadline controls, adapted to the
// current opaque-token/current-owner route. The private monotonic anchor is
// aged without sleeping while the owner clock stays fixed. No caller-provided
// WorkerRequest or claim-time timestamp is used.
struct RetainedPortClock(Arc<std::sync::atomic::AtomicU64>);

impl AuthorityClock for RetainedPortClock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(self.0.load(Ordering::SeqCst))
    }
}

struct RetainedPortFixture {
    owner: DurableInferenceControl,
    worker: InferenceWorker<ObservedDriver>,
    ndu: NduAuthenticatedOwnerV1,
    projection: NduCurrentProjectionV1,
    authority: FinalUseAuthority,
    signer: SigningKey,
    request: NeuronFeatureRequestV1,
    clock: Arc<std::sync::atomic::AtomicU64>,
    calls: Arc<AtomicUsize>,
    // Keep both private namespaces alive until all their owners are dropped.
    _root: tempfile::TempDir,
    _ndu_root: tempfile::TempDir,
}

impl RetainedPortFixture {
    fn new(worker_expires_at_ms: u64, generation: Generation) -> FixtureResult<Self> {
        let root = tempfile::tempdir()?;
        let signer = SigningKey::from_bytes(&[51; 32]);
        let clock = Arc::new(std::sync::atomic::AtomicU64::new(NOW));
        let authority = FinalUseAuthority::open_state_dir_with_clock(
            &root.path().join("authority"),
            "feature.fixture.issuer".into(),
            signer.verifying_key().to_bytes(),
            FinalUseRevocations {
                authority_epoch: 7,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            },
            Arc::new(RetainedPortClock(Arc::clone(&clock))),
        )?;
        let ndu_root = private_ndu_directory()?;
        let (ndu, projection) = current_ndu(ndu_root.path(), &authority, &signer)?;
        let calls = Arc::new(AtomicUsize::new(0));
        let mut worker = InferenceWorker::new(
            NOW,
            "feature.worker".into(),
            9,
            ResourceGrant {
                grant_id: "fixture.worker.grant".into(),
                authority_epoch: 7,
                generation: 9,
                expires_at_ms: worker_expires_at_ms,
                revoked: false,
                maximum_models: 1,
                maximum_active_requests: 1,
                maximum_memory_bytes: 8_192,
                semantic_digest: digest("fixture worker grant").to_string(),
            },
            ObservedDriver {
                calls: Arc::clone(&calls),
            },
        )?;
        let request = NeuronFeatureRequestV1 {
            request_id: id("feature.request")?,
            generation,
            model_id: id("feature.model")?,
            encoder_digest: digest("encoder"),
            head_digest: digest("head"),
            weights_digest: digest("weights"),
            input_digest: digest("full input"),
            feature_vector_q24: vec![1 << 24, 2 << 24],
            expected_output_width: 2,
        };
        let runtime = NeuronModelRuntimeTupleV1 {
            model_id: request.model_id.clone(),
            model_manifest_digest: digest("manifest"),
            weights_digest: request.weights_digest,
            tokenizer_digest: digest("tokenizer"),
            preprocessor_digest: digest("preprocessor"),
            quantization_digest: digest("quantization"),
            runtime_digest: digest("runtime"),
            device_digest: digest("device"),
        };
        worker.load_model(
            NOW,
            ModelManifest {
                model_id: request.model_id.to_string(),
                model_digest: runtime.model_manifest_digest.to_string(),
                weights_digest: runtime.weights_digest.to_string(),
                tokenizer_digest: runtime.tokenizer_digest.to_string(),
                preprocessor_digest: runtime.preprocessor_digest.to_string(),
                quantization_digest: runtime.quantization_digest.to_string(),
                runtime_digest: runtime.runtime_digest.to_string(),
                device_digest: runtime.device_digest.to_string(),
                maximum_tokens: 16,
            },
        )?;
        let binding = NeuronFeatureBindingV1::new(
            &request,
            &runtime,
            NeuronFeatureOwnerContextV1 {
                reservation_id: "feature.reservation".into(),
                principal_id: ndu.context().principal_id.to_string(),
                owner_revision: 4,
                worker_id: worker.worker_id().into(),
                worker_generation: 9,
                scope_digest: ndu.context().principal_scope_digest.to_string(),
                ndu_snapshot_digest: projection.digest().to_string(),
                authority_epoch: 7,
                maximum_tokens: 8,
                quota_units: 10,
                deadline_ms: 3_000,
                reservation_valid_until_ms: 3_500,
            },
        )?;
        let mut owner = DurableInferenceControl::open(root.path().join("control.wal"), 8)?;
        owner.reserve_neuron_feature(NOW, binding)?;
        Ok(Self {
            owner,
            worker,
            ndu,
            projection,
            authority,
            signer,
            request,
            clock,
            calls,
            _root: root,
            _ndu_root: ndu_root,
        })
    }

    fn port(
        &mut self,
        retained_elapsed: std::time::Duration,
    ) -> FixtureResult<crate::neuron_worker_control::WorkerNeuronControlPort<'_, ObservedDriver>>
    {
        let mut assignment = CurrentNeuronFeatureAssignmentV1::read(
            &self.owner,
            &self.worker,
            &self.ndu,
            &self.projection,
            &self.authority,
            self.request.request_id.as_str(),
        )?;
        // This child module may adjust the private process-local timestamp to
        // model a previously retained assignment; production has no such API.
        let anchor = assignment
            .time_anchor
            .as_mut()
            .ok_or("missing actual owner-time anchor")?;
        anchor.sampled_at = anchor
            .sampled_at
            .checked_sub(retained_elapsed)
            .ok_or("retained interval exceeds the monotonic clock range")?;
        let grant = signed(
            &self.signer,
            assignment.final_use_binding().clone(),
            "feature.effect.grant",
            4,
        )?;
        let token = self
            .authority
            .claim(&grant, assignment.final_use_binding())?;
        Ok(
            crate::neuron_worker_control::WorkerNeuronControlPort::from_current_assignment(
                &mut self.owner,
                &mut self.worker,
                &self.ndu,
                &self.projection,
                &self.authority,
                assignment,
                token,
            )?,
        )
    }
}

#[test]
fn retained_model_port_expires_with_monotonic_time_without_invoking_driver() -> FixtureResult<()> {
    use codex_hepta_neuron::NeuronInferenceControlPort;
    use codex_hepta_neuron::NeuronModelError;

    let mut fixture =
        RetainedPortFixture::new(4_000, Generation::new(2).expect("logical generation"))?;
    let clock = Arc::clone(&fixture.clock);
    let calls = Arc::clone(&fixture.calls);
    let authority = fixture.authority.clone();
    let request = fixture.request.clone();
    let mut port = fixture.port(std::time::Duration::from_millis(2_000))?;
    let capacity_after_claim = authority.capacity()?;

    // Only the retained monotonic interval reaches the request deadline;
    // the external owner clock has not advanced.
    assert_eq!(clock.load(Ordering::SeqCst), NOW);
    assert_eq!(
        port.execute_feature(&request),
        Err(NeuronModelError::Rejected)
    );
    assert!(!port.reservation_unconsumed());
    assert_eq!(calls.load(Ordering::SeqCst), 0);
    assert!(matches!(
        port.consumed_dispatch_outcome_v1(),
        Some(Err(NeuronFeatureDispatchErrorV1 {
            cause: NeuronFeatureDispatchCauseV1::Worker(WorkerError::DeadlineExpired),
            effect: NeuronFeatureEffectCertaintyV1::NotStarted,
            journal: NeuronFeatureJournalOutcomeV1::Persisted(record),
            observation: None,
            witness: None,
        })) if record.state() == NeuronFeatureStateV1::CancelledBeforeDispatch
    ));
    assert!(port.metered_result_v1().is_none());
    assert_eq!(
        port.execute_feature(&request),
        Err(NeuronModelError::Rejected)
    );
    assert_eq!(calls.load(Ordering::SeqCst), 0);
    drop(port);

    // Current durable cancellation replaces the old Worker-local tombstone.
    // Reconstructing an assignment fails before any new grant can be claimed.
    assert!(matches!(
        CurrentNeuronFeatureAssignmentV1::read(
            &fixture.owner,
            &fixture.worker,
            &fixture.ndu,
            &fixture.projection,
            &authority,
            request.request_id.as_str(),
        ),
        Err(NeuronFeatureDispatchErrorV1 {
            cause: NeuronFeatureDispatchCauseV1::Intent(NeuronFeatureIntentError::Control(
                ControlError::InvalidTransition
            )),
            ..
        })
    ));
    assert_eq!(calls.load(Ordering::SeqCst), 0);
    assert_eq!(authority.capacity()?, capacity_after_claim);
    Ok(())
}

#[test]
fn retained_model_port_propagates_monotonic_elapsed_to_worker_grant_gate() -> FixtureResult<()> {
    use codex_hepta_neuron::NeuronInferenceControlPort;
    use codex_hepta_neuron::NeuronModelError;

    let mut fixture =
        RetainedPortFixture::new(2_000, Generation::new(2).expect("logical generation"))?;
    let clock = Arc::clone(&fixture.clock);
    let calls = Arc::clone(&fixture.calls);
    let authority = fixture.authority.clone();
    let request = fixture.request.clone();
    let mut port = fixture.port(std::time::Duration::from_millis(1_000))?;
    let capacity_after_claim = authority.capacity()?;

    // The retained monotonic interval expires only the Worker grant while
    // the owner clock stays fixed. Proven pre-Driver refusal remains Rejected.
    assert_eq!(clock.load(Ordering::SeqCst), NOW);
    assert_eq!(
        port.execute_feature(&request),
        Err(NeuronModelError::Rejected)
    );
    assert_eq!(calls.load(Ordering::SeqCst), 0);
    assert!(!port.reservation_unconsumed());
    assert!(matches!(
        port.consumed_dispatch_outcome_v1(),
        Some(Err(NeuronFeatureDispatchErrorV1 {
            cause: NeuronFeatureDispatchCauseV1::Worker(WorkerError::GrantExpired),
            effect: NeuronFeatureEffectCertaintyV1::NotStarted,
            journal: NeuronFeatureJournalOutcomeV1::Persisted(record),
            observation: None,
            witness: None,
        })) if record.state() == NeuronFeatureStateV1::CancelledBeforeDispatch
    ));
    assert!(port.metered_result_v1().is_none());
    assert_eq!(
        port.execute_feature(&request),
        Err(NeuronModelError::Rejected)
    );
    assert_eq!(calls.load(Ordering::SeqCst), 0);
    drop(port);
    assert_eq!(authority.capacity()?, capacity_after_claim);
    Ok(())
}
