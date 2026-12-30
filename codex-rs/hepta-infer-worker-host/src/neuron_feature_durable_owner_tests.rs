//! Reservation-owner cases on the existing signed V2 dual-journal path.
//! This fixture performs Head math without tokenization and reports one observed
//! usage unit per distinct input feature. Production backends report their own actual usage.

use super::super::NeuronFrozenFeatureV1;
use super::super::NeuronSnapshotIdentityV1;
use super::*;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::durable_control::InferenceRequest;
use codex_hepta_infer_core::durable_control::Reservation;
use codex_hepta_neuron::NeuronMetricsGroupCommitWriterV1;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use std::collections::BTreeSet;
use std::fs;
use std::fs::OpenOptions;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::os::unix::fs::PermissionsExt;
use std::path::PathBuf;
use std::sync::Arc;

type FixtureResult<T> = Result<T, Box<dyn std::error::Error>>;

const Q: i64 = 1 << 24;
const WEIGHTS: [i64; 4] = [Q, Q / 2, -Q / 4, Q];

fn id(name: &str) -> FixtureResult<StableId> {
    StableId::new(name).map_err(|error| format!("fixture identity: {error}").into())
}

fn d(name: &str) -> Digest32 {
    Digest32::of_bytes(name.as_bytes())
}

fn generation() -> FixtureResult<Generation> {
    Generation::new(/*value*/ 1).map_err(|error| format!("fixture generation: {error}").into())
}

struct Fixture {
    root: tempfile::TempDir,
    key: SigningKey,
    now: u64,
    plan: NeuronFeaturePlanV2,
}

impl Fixture {
    fn new() -> FixtureResult<Self> {
        let root = tempfile::tempdir()?;
        fs::set_permissions(root.path(), fs::Permissions::from_mode(/*mode*/ 0o700))?;
        let now = system_unix_ms()?;
        let snapshot = Arc::new(NeuronFrozenFeatureV1::freeze(
            NeuronSnapshotIdentityV1 {
                subject_id: id("subject")?,
                scope_digest: d("scope"),
                ndu_snapshot_digest: d("ndu"),
                generation: generation()?,
                authority_epoch: 1,
                encoder_digest: d("encoder"),
                tokenizer_digest: d("tokenizer"),
                normalizer_digest: d("normalizer"),
                source_digest: d("source"),
            },
            vec![Q, -Q / 2],
        )?);
        let runtime = NeuronModelRuntimeTupleV1 {
            model_id: id("matrix")?,
            model_manifest_digest: d("matrix-manifest"),
            weights_digest: Digest32::of_bytes(
                &WEIGHTS
                    .iter()
                    .flat_map(|value| value.to_be_bytes())
                    .collect::<Vec<_>>(),
            ),
            tokenizer_digest: d("tokenizer"),
            preprocessor_digest: d("preprocessor"),
            quantization_digest: d("q24"),
            runtime_digest: d("matrix-runtime"),
            device_digest: d("cpu"),
        };
        let request = NeuronFeatureRequestV1 {
            request_id: id("request")?,
            generation: generation()?,
            model_id: id("matrix")?,
            encoder_digest: d("encoder"),
            head_digest: d("head"),
            weights_digest: runtime.weights_digest,
            input_digest: d("input"),
            feature_vector_q24: vec![Q, -Q / 2],
            expected_output_width: 2,
        };
        Ok(Self {
            root,
            key: SigningKey::from_bytes(&[23; 32]),
            now,
            plan: NeuronFeaturePlanV2::freeze(
                id("worker")?,
                snapshot,
                now + 60_000,
                id("reservation")?,
                request,
                runtime,
            )?,
        })
    }

    fn control(&self) -> FixtureResult<DurableInferenceControl> {
        Ok(DurableInferenceControl::open(
            self.root.path().join("control"),
            /*capacity*/ 8,
        )?)
    }

    fn authority(&self) -> FixtureResult<FinalUseAuthority> {
        Ok(FinalUseAuthority::open_state_dir(
            &self.root.path().join("authority"),
            "test.issuer".into(),
            self.key.verifying_key().to_bytes(),
            FinalUseRevocations {
                authority_epoch: 1,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            },
        )?)
    }

    fn metrics_file(&self) -> FixtureResult<fs::File> {
        Ok(OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(self.root.path().join("metrics"))?)
    }

    fn worker(&self, authority: &FinalUseAuthority) -> FixtureResult<NeuronMicrobatchWorkerV1> {
        self.worker_from_file(authority, self.metrics_file()?)
    }

    fn worker_from_file(
        &self,
        authority: &FinalUseAuthority,
        file: fs::File,
    ) -> FixtureResult<NeuronMicrobatchWorkerV1> {
        Ok(NeuronMicrobatchWorkerV1::new_authorized(
            id("worker")?,
            generation()?,
            d("scope"),
            NeuronMetricsGroupCommitWriterV1::open(file, d("scope"), generation()?)?,
            authority.clone(),
        )?)
    }

    fn reserve(
        &self,
        control: &mut DurableInferenceControl,
        semantic_digest: Digest32,
    ) -> FixtureResult<u64> {
        let submitted = control.submit(
            self.now,
            InferenceRequest {
                request_id: "request".into(),
                principal_id: "subject".into(),
                model_digest: self.plan.runtime().model_manifest_digest.to_string(),
                payload_digest: neuron_feature_request_digest_v1(self.plan.request())
                    .map_err(|error| format!("fixture request digest: {error}"))?
                    .to_string(),
                maximum_tokens: 4,
                deadline_ms: self.now + 60_000,
                semantic_digest: semantic_digest.to_string(),
            },
        )?;
        let reserved = control.reserve(
            self.now,
            "request",
            submitted.revision,
            Reservation {
                reservation_id: "reservation".into(),
                quota_units: 4,
                maximum_tokens: 4,
                authority_epoch: 1,
                valid_until_ms: self.now + 60_000,
            },
        )?;
        Ok(reserved.revision)
    }

    fn signed(&self, grant_id: &str) -> FixtureResult<SignedFinalUseGrant> {
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "test.issuer".into(),
            authority_epoch: 1,
            grant_id: grant_id.to_owned(),
            nonce: d(grant_id).into_array(),
            binding: self.plan.final_use_binding(),
            not_before_unix_ms: self.now.saturating_sub(/*rhs*/ 1000),
            expires_at_unix_ms: self.now + 30_000,
        };
        Ok(SignedFinalUseGrant {
            signature: self.key.sign(&grant.signing_bytes()?).to_bytes().to_vec(),
            grant,
        })
    }

    fn backend(&self) -> Backend {
        Backend {
            control_path: self.root.path().join("control"),
            calls: 0,
            saw_assignment_before_effect: false,
            fault: Fault::None,
        }
    }

    fn run(
        &self,
        control: &mut DurableInferenceControl,
        worker: &mut NeuronMicrobatchWorkerV1,
        revision: u64,
        backend: &mut Backend,
        signed: &SignedFinalUseGrant,
    ) -> Result<StemDurableReceiptV2, StemDurableErrorV2> {
        worker.dispatch_authorized_stem_durable_v2(
            StemDurableDispatchV2 {
                control,
                expected_reserved_revision: revision,
                plan: &self.plan,
                signed,
            },
            backend,
            NeuronHostResourceSampleV1::default(),
        )
    }
}

enum Fault {
    None,
    Tokens,
    Units,
    MetricsTail(fs::File),
}

struct Backend {
    control_path: PathBuf,
    calls: usize,
    saw_assignment_before_effect: bool,
    fault: Fault,
}

impl MeteredStemFeatureBackendV2 for Backend {
    fn execute_metered_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
        selected_runtime: &NeuronModelRuntimeTupleV1,
        limits: StemFeatureUsageLimitsV2,
    ) -> Result<MeteredStemFeatureObservedV2, NeuronMicrobatchErrorV1> {
        if limits.maximum_tokens != 4 || limits.quota_units != 4 {
            return Err(NeuronMicrobatchErrorV1::BackendRejected);
        }
        self.calls += 1;
        let journal = fs::read_to_string(&self.control_path)
            .map_err(|_| NeuronMicrobatchErrorV1::BackendRejected)?;
        self.saw_assignment_before_effect = journal
            .lines()
            .any(|line| line.starts_with("assign|request|"))
            && !journal
                .lines()
                .any(|line| line.starts_with("settle|request|"));
        if !self.saw_assignment_before_effect {
            return Err(NeuronMicrobatchErrorV1::BackendRejected);
        }
        let drive_q24 = WEIGHTS
            .chunks_exact(/*chunk_size*/ 2)
            .map(|row| {
                row.iter()
                    .zip(&request.feature_vector_q24)
                    .map(|(weight, feature)| i128::from(*weight) * i128::from(*feature))
                    .sum::<i128>()
                    / i128::from(Q)
            })
            .map(|value| {
                i64::try_from(value).map_err(|_| NeuronMicrobatchErrorV1::BackendOutputMismatch)
            })
            .collect::<Result<Vec<_>, _>>()?;
        let mut consumed_tokens = 0;
        let mut usage_units = u64::try_from(request.feature_vector_q24.len())
            .map_err(|_| NeuronMicrobatchErrorV1::BackendRejected)?;
        match &self.fault {
            Fault::None => {}
            Fault::Tokens => consumed_tokens = 5,
            Fault::Units => usage_units = 5,
            Fault::MetricsTail(file) => {
                let mut file = file;
                file.seek(SeekFrom::End(0))
                    .and_then(|_| file.write_all(&[0]))
                    .and_then(|()| file.sync_all())
                    .map_err(|_| NeuronMicrobatchErrorV1::BackendRejected)?;
            }
        }
        Ok(MeteredStemFeatureObservedV2 {
            feature: NeuronFeatureObservedV2 {
                runtime: selected_runtime.clone(),
                observation: NeuronFeatureObservationV1 {
                    encoder_digest: request.encoder_digest,
                    head_digest: request.head_digest,
                    drive_q24,
                    prediction_q24: vec![0; request.expected_output_width],
                    observed_memory_bytes: 32,
                    transient_allocation_bytes: 32,
                    queue_age_micros: 0,
                    latency_micros: 1,
                    status: NeuronFeatureTerminalStatusV1::Succeeded,
                },
            },
            consumed_tokens,
            usage_units,
        })
    }
}

#[test]
fn signed_stem_writes_a_real_control_wal_before_effect_and_reopen_never_replays()
-> FixtureResult<()> {
    let fixture = Fixture::new()?;
    let authority = fixture.authority()?;
    let mut control = fixture.control()?;
    let revision = fixture.reserve(&mut control, fixture.plan.digest())?;
    let mut worker = fixture.worker(&authority)?;
    let signed = fixture.signed("test.first")?;
    let mut backend = fixture.backend();
    let observed = fixture.run(&mut control, &mut worker, revision, &mut backend, &signed)?;
    assert_eq!(observed.control.state, RequestState::Completed);
    assert!(!observed.authority.grants_any());
    assert!(!observed.feature.authority.grants_any());
    assert_eq!(observed.plan_digest, fixture.plan.digest());
    assert_eq!(observed.feature.drive_q24, vec![3 * Q / 4, -3 * Q / 4]);
    assert_eq!((observed.consumed_tokens, observed.usage_units), (0, 2));
    assert_eq!(backend.calls, 1);
    assert!(backend.saw_assignment_before_effect);
    assert_eq!(worker.metrics.recorded_sequence(), 2);
    assert_eq!(
        recover_neuron_feature_v2(&control, &worker, &fixture.plan)?,
        Some(observed.feature.clone())
    );
    let committed = control
        .get("request")
        .cloned()
        .ok_or("missing committed owner")?;
    assert_eq!(committed.state, RequestState::Completed);
    assert!(committed.terminal_observation_digest.is_some());
    assert_eq!((committed.consumed_tokens, committed.usage_units), (0, 2));
    drop(worker);
    drop(control);
    let control_bytes = fs::read(fixture.root.path().join("control"))?;
    let metric_bytes = fs::read(fixture.root.path().join("metrics"))?;
    let mut reopened = fixture.control()?;
    let mut worker = fixture.worker(&authority)?;
    assert_eq!(reopened.get("request"), Some(&committed));
    assert_eq!(
        recover_neuron_feature_v2(&reopened, &worker, &fixture.plan)?,
        Some(observed.feature)
    );
    let fresh = fixture.signed("test.second")?;
    let mut after = fixture.backend();
    assert_eq!(
        fixture
            .run(&mut reopened, &mut worker, revision, &mut after, &fresh)
            .err(),
        Some(StemDurableErrorV2::ReconciliationOnly)
    );
    assert_eq!(after.calls, 0);
    assert_eq!(reopened.get("request"), Some(&committed));
    assert_eq!(worker.metrics.recorded_sequence(), 2);
    drop(worker);
    drop(reopened);
    assert_eq!(
        fs::read(fixture.root.path().join("control"))?,
        control_bytes
    );
    assert_eq!(fs::read(fixture.root.path().join("metrics"))?, metric_bytes);
    Ok(())
}

#[test]
fn durable_stem_wrong_semantic_digest_fails_before_assignment_and_effect() -> FixtureResult<()> {
    let fixture = Fixture::new()?;
    let authority = fixture.authority()?;
    let mut control = fixture.control()?;
    let revision = fixture.reserve(&mut control, d("wrong-semantic-binding"))?;
    let original = control.get("request").cloned();
    let mut worker = fixture.worker(&authority)?;
    let signed = fixture.signed("test.first")?;
    let mut backend = fixture.backend();
    assert_eq!(
        fixture
            .run(&mut control, &mut worker, revision, &mut backend, &signed)
            .err(),
        Some(StemDurableErrorV2::BindingMismatch)
    );
    assert_eq!(
        control.get("request").map(|record| record.state),
        Some(RequestState::Reserved)
    );
    assert_eq!(control.get("request").cloned(), original);
    assert_eq!(backend.calls, 0);
    assert_eq!(worker.metrics.recorded_sequence(), 0);
    drop(control);
    let bytes = fs::read(fixture.root.path().join("control"))?;
    let reopened = fixture.control()?;
    assert_eq!(
        reopened.get("request").map(|record| record.state),
        Some(RequestState::Reserved)
    );
    assert_eq!(reopened.get("request").cloned(), original);
    drop(reopened);
    assert_eq!(fs::read(fixture.root.path().join("control"))?, bytes);
    Ok(())
}

#[test]
fn revoked_signed_stem_stays_assigned_and_cannot_be_dispatched_again() -> FixtureResult<()> {
    let fixture = Fixture::new()?;
    let authority = fixture.authority()?;
    let mut control = fixture.control()?;
    let revision = fixture.reserve(&mut control, fixture.plan.digest())?;
    let mut worker = fixture.worker(&authority)?;
    let signed = fixture.signed("test.first")?;
    authority.update_revocations(FinalUseRevocations {
        authority_epoch: 1,
        revision: 2,
        revoked_grant_ids: BTreeSet::from([signed.grant.grant_id.clone()]),
    })?;
    let mut backend = fixture.backend();
    assert!(
        fixture
            .run(&mut control, &mut worker, revision, &mut backend, &signed)
            .is_err()
    );
    // No measured usage exists. Retain the current Assigned liability instead
    // of the old Head-only path's synthesized zero-usage Indeterminate settle.
    let assigned = control
        .get("request")
        .cloned()
        .ok_or("missing assigned owner")?;
    assert_eq!(assigned.state, RequestState::Assigned);
    assert!(assigned.terminal_observation_digest.is_none());
    assert_eq!(backend.calls, 0);
    assert_eq!(worker.metrics.recorded_sequence(), 0);
    drop(worker);
    drop(control);
    let bytes = fs::read(fixture.root.path().join("control"))?;
    let mut reopened = fixture.control()?;
    let mut worker = fixture.worker(&authority)?;
    assert_eq!(reopened.get("request"), Some(&assigned));
    let fresh = fixture.signed("test.second")?;
    assert_eq!(
        fixture
            .run(&mut reopened, &mut worker, revision, &mut backend, &fresh)
            .err(),
        Some(StemDurableErrorV2::ReconciliationOnly)
    );
    assert_eq!(backend.calls, 0);
    assert_eq!(reopened.get("request"), Some(&assigned));
    drop(worker);
    drop(reopened);
    assert_eq!(fs::read(fixture.root.path().join("control"))?, bytes);
    Ok(())
}

#[test]
fn assigned_signed_stem_after_owner_restart_is_reconciliation_only() -> FixtureResult<()> {
    let fixture = Fixture::new()?;
    let authority = fixture.authority()?;
    let mut control = fixture.control()?;
    let revision = fixture.reserve(&mut control, fixture.plan.digest())?;
    control.assign(
        "request",
        revision,
        Assignment {
            worker_id: "worker".into(),
            worker_generation: 1,
            assignment_digest: d("real-assigned-attempt").to_string(),
        },
    )?;
    let assigned = control
        .get("request")
        .cloned()
        .ok_or("missing assigned owner")?;
    drop(control);
    let bytes = fs::read(fixture.root.path().join("control"))?;
    let mut reopened = fixture.control()?;
    let mut worker = fixture.worker(&authority)?;
    assert_eq!(
        reopened.get("request").map(|record| record.state),
        Some(RequestState::Assigned)
    );
    let fresh = fixture.signed("test.fresh")?;
    let mut backend = fixture.backend();
    assert_eq!(
        fixture
            .run(&mut reopened, &mut worker, revision, &mut backend, &fresh)
            .err(),
        Some(StemDurableErrorV2::ReconciliationOnly)
    );
    assert_eq!(reopened.get("request"), Some(&assigned));
    assert_eq!(backend.calls, 0);
    assert_eq!(worker.metrics.recorded_sequence(), 0);
    assert!(
        authority
            .claim(&fresh, &fixture.plan.final_use_binding())
            .is_ok()
    );
    drop(worker);
    drop(reopened);
    assert_eq!(fs::read(fixture.root.path().join("control"))?, bytes);
    Ok(())
}

#[test]
fn complete_feature_fact_without_terminal_metric_never_settles_usage() -> FixtureResult<()> {
    let fixture = Fixture::new()?;
    let authority = fixture.authority()?;
    let mut control = fixture.control()?;
    let revision = fixture.reserve(&mut control, fixture.plan.digest())?;
    let file = fixture.metrics_file()?;
    let fault_file = file.try_clone()?;
    let mut worker = fixture.worker_from_file(&authority, file)?;
    let mut backend = fixture.backend();
    backend.fault = Fault::MetricsTail(fault_file);
    let signed = fixture.signed("test.first")?;
    assert!(matches!(
        fixture.run(&mut control, &mut worker, revision, &mut backend, &signed),
        Err(StemDurableErrorV2::Feature(
            NeuronFeatureControlErrorV2::Worker(NeuronMicrobatchErrorV1::Metrics(_))
        ))
    ));
    assert_eq!(backend.calls, 1);
    assert!(
        control
            .neuron_feature_record(fixture.plan.request())?
            .ok_or("missing feature intent")?
            .receipt
            .is_some()
    );
    let assigned = control
        .get("request")
        .cloned()
        .ok_or("missing owner liability")?;
    assert_eq!(assigned.state, RequestState::Assigned);
    assert!(assigned.terminal_observation_digest.is_none());
    assert_eq!((assigned.consumed_tokens, assigned.usage_units), (0, 0));
    drop(backend);
    drop(worker);
    drop(control);
    let control_bytes = fs::read(fixture.root.path().join("control"))?;
    let mut metric_bytes = fs::read(fixture.root.path().join("metrics"))?;
    assert_eq!(metric_bytes.pop(), Some(0));
    // The existing writer repairs only its incomplete tail while opening.
    let mut reopened = fixture.control()?;
    let mut worker = fixture.worker(&authority)?;
    assert_eq!(worker.metrics.recorded_sequence(), 1);
    assert_eq!(
        recover_neuron_feature_v2(&reopened, &worker, &fixture.plan)?,
        None
    );
    let mut after = fixture.backend();
    assert_eq!(
        fixture
            .run(&mut reopened, &mut worker, revision, &mut after, &signed)
            .err(),
        Some(StemDurableErrorV2::ReconciliationOnly)
    );
    assert_eq!(after.calls, 0);
    assert_eq!(reopened.get("request"), Some(&assigned));
    drop(worker);
    drop(reopened);
    assert_eq!(
        fs::read(fixture.root.path().join("control"))?,
        control_bytes
    );
    assert_eq!(fs::read(fixture.root.path().join("metrics"))?, metric_bytes);
    Ok(())
}

#[test]
fn observed_usage_above_either_reservation_bound_never_settles_or_replays() -> FixtureResult<()> {
    for fault in [Fault::Tokens, Fault::Units] {
        let fixture = Fixture::new()?;
        let authority = fixture.authority()?;
        let mut control = fixture.control()?;
        let revision = fixture.reserve(&mut control, fixture.plan.digest())?;
        let mut worker = fixture.worker(&authority)?;
        let signed = fixture.signed("test.first")?;
        let mut backend = fixture.backend();
        backend.fault = fault;
        assert!(
            fixture
                .run(&mut control, &mut worker, revision, &mut backend, &signed)
                .is_err()
        );
        assert_eq!(backend.calls, 1);
        let assigned = control
            .get("request")
            .cloned()
            .ok_or("missing owner liability")?;
        assert_eq!(assigned.state, RequestState::Assigned);
        assert!(assigned.terminal_observation_digest.is_none());
        assert_eq!((assigned.consumed_tokens, assigned.usage_units), (0, 0));
        drop(worker);
        drop(control);
        let mut reopened = fixture.control()?;
        let mut worker = fixture.worker(&authority)?;
        assert_eq!(
            recover_neuron_feature_v2(&reopened, &worker, &fixture.plan)?,
            None
        );
        let mut after = fixture.backend();
        assert_eq!(
            fixture
                .run(&mut reopened, &mut worker, revision, &mut after, &signed)
                .err(),
            Some(StemDurableErrorV2::ReconciliationOnly)
        );
        assert_eq!(after.calls, 0);
        assert_eq!(reopened.get("request"), Some(&assigned));
    }
    Ok(())
}

#[test]
fn durable_stem_worker_rejects_mismatched_assignment_before_wal_append() -> FixtureResult<()> {
    #[derive(Clone, Copy)]
    enum Rejection {
        Principal,
        StaleRevision,
    }
    for rejection in [Rejection::Principal, Rejection::StaleRevision] {
        let fixture = Fixture::new()?;
        let authority = fixture.authority()?;
        let mut control = fixture.control()?;
        let principal_id = match rejection {
            Rejection::Principal => "other-subject",
            Rejection::StaleRevision => "subject",
        };
        let submitted = control.submit(
            fixture.now,
            InferenceRequest {
                request_id: "request".into(),
                principal_id: principal_id.into(),
                model_digest: fixture.plan.runtime().model_manifest_digest.to_string(),
                payload_digest: neuron_feature_request_digest_v1(fixture.plan.request())
                    .map_err(|error| format!("fixture request digest: {error}"))?
                    .to_string(),
                maximum_tokens: 4,
                deadline_ms: fixture.now + 60_000,
                semantic_digest: fixture.plan.digest().to_string(),
            },
        )?;
        let reserved = control.reserve(
            fixture.now,
            "request",
            submitted.revision,
            Reservation {
                reservation_id: "reservation".into(),
                quota_units: 4,
                maximum_tokens: 4,
                authority_epoch: 1,
                valid_until_ms: fixture.now + 60_000,
            },
        )?;
        let (revision, expected) = match rejection {
            Rejection::Principal => (reserved.revision, StemDurableErrorV2::BindingMismatch),
            Rejection::StaleRevision => (
                reserved
                    .revision
                    .checked_add(/*rhs*/ 1)
                    .ok_or("fixture revision overflow")?,
                StemDurableErrorV2::StaleRevision,
            ),
        };
        let original = control.get("request").cloned();
        drop(control);
        let bytes = fs::read(fixture.root.path().join("control"))?;
        let mut control = fixture.control()?;
        let mut worker = fixture.worker(&authority)?;
        let signed = fixture.signed("test.rejected")?;
        let mut backend = fixture.backend();
        assert_eq!(
            fixture
                .run(&mut control, &mut worker, revision, &mut backend, &signed)
                .err(),
            Some(expected)
        );
        assert_eq!(control.get("request").cloned(), original);
        assert_eq!(control.neuron_feature_record(fixture.plan.request())?, None);
        assert_eq!(backend.calls, 0);
        assert!(!backend.saw_assignment_before_effect);
        assert_eq!(worker.metrics.recorded_sequence(), 0);
        drop(worker);
        drop(control);
        let reopened = fixture.control()?;
        assert_eq!(reopened.get("request").cloned(), original);
        assert_eq!(
            reopened.neuron_feature_record(fixture.plan.request())?,
            None
        );
        drop(reopened);
        assert_eq!(fs::read(fixture.root.path().join("control"))?, bytes);
    }
    Ok(())
}
