//! Actual host loader/provider -> existing FinalUse worker -> both real WALs.
//! Signing/lease context is a verifier fixture, not deployed Cell/Circuit authority.

#[path = "sequence_reader_host_v2_tests.rs"]
mod async_host;

use super::*;
use crate::neuron_microbatch::recover_neuron_feature_v2;
use crate::tests::FixtureError as _;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseError;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_infer_core::durable_control::Assignment;
use codex_hepta_infer_core::durable_control::InferenceRequest;
use codex_hepta_infer_core::durable_control::Reservation;
use codex_hepta_infer_core::neuron_feature_request_digest_v1;
use codex_hepta_neuron::NeuronMetricsGroupCommitWriterV1;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::collections::BTreeSet;
use std::fs;
use std::fs::OpenOptions;

struct Host {
    root: tempfile::TempDir,
    key: SigningKey,
    now: u64,
    context: SequenceReaderPlanContextV1,
}

impl Host {
    fn new(expiry: u64) -> Self {
        Self {
            root: tempfile::tempdir().fixture_value("host files"),
            key: SigningKey::from_bytes(&[37; 32]),
            now: unix_ms().fixture_value("clock"),
            context: context(expiry),
        }
    }

    fn authority(&self) -> FinalUseAuthority {
        FinalUseAuthority::open_state_dir(
            &self.root.path().join("authority"),
            "fixture.issuer".into(),
            self.key.verifying_key().to_bytes(),
            FinalUseRevocations {
                authority_epoch: 1,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            },
        )
        .fixture_value("existing verifier")
    }

    fn worker(&self, authority: &FinalUseAuthority) -> NeuronMicrobatchWorkerV1 {
        let file = OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(self.root.path().join("metrics"))
            .fixture_value("metrics");
        let generation = Generation::new(/*value*/ 1).fixture_value("generation");
        NeuronMicrobatchWorkerV1::new_authorized(
            self.context.worker_id.clone(),
            generation,
            self.context.scope_digest,
            NeuronMetricsGroupCommitWriterV1::open(file, self.context.scope_digest, generation)
                .fixture_value("metrics owner"),
            authority.clone(),
        )
        .fixture_value("worker")
    }

    fn control(&self) -> DurableInferenceControl {
        DurableInferenceControl::open(self.root.path().join("control"), /*capacity*/ 8)
            .fixture_value("control")
    }

    fn assign(&self, control: &mut DurableInferenceControl, plan: &NeuronFeaturePlanV2) {
        let submitted = control
            .submit(
                self.now,
                InferenceRequest {
                    request_id: self.context.request_id.to_string(),
                    principal_id: "subject".into(),
                    model_digest: plan.runtime().model_manifest_digest.to_string(),
                    payload_digest: neuron_feature_request_digest_v1(plan.request())
                        .fixture_value("request digest")
                        .to_string(),
                    maximum_tokens: 1,
                    deadline_ms: self.context.deadline_unix_ms,
                    semantic_digest: plan.digest().to_string(),
                },
            )
            .fixture_value("submit");
        let reserved = control
            .reserve(
                self.now,
                self.context.request_id.as_str(),
                submitted.revision,
                Reservation {
                    reservation_id: self.context.reservation_id.to_string(),
                    quota_units: 1,
                    maximum_tokens: 1,
                    authority_epoch: 1,
                    valid_until_ms: self.context.deadline_unix_ms,
                },
            )
            .fixture_value("reserve");
        control
            .assign(
                self.context.request_id.as_str(),
                reserved.revision,
                Assignment {
                    worker_id: self.context.worker_id.to_string(),
                    worker_generation: 1,
                    assignment_digest: d("fixture assignment").to_string(),
                },
            )
            .fixture_value("assign");
    }

    fn signed(&self, plan: &NeuronFeaturePlanV2) -> SignedFinalUseGrant {
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "fixture.issuer".into(),
            authority_epoch: 1,
            grant_id: "one-feature-use".into(),
            nonce: [41; 32],
            binding: plan.final_use_binding(),
            not_before_unix_ms: self.now.saturating_sub(1000),
            expires_at_unix_ms: self.now + 30_000,
        };
        SignedFinalUseGrant {
            signature: self
                .key
                .sign(&grant.signing_bytes().fixture_value("signing bytes"))
                .to_bytes()
                .to_vec(),
            grant,
        }
    }
}

#[test]
fn canonical_artifact_runs_existing_authorized_provider_and_recovers_committed_observation() {
    let expiry = unix_ms().expect("clock") + 60_000;
    let source = sequence(
        identity(FeatureModalityV3::Text),
        vec![Q, 0, 0, Q],
        vec![1, 1],
        vec![FeatureCoordinatesV3::default(); 2],
        expiry,
    );
    let host = Host::new(expiry);
    let original = loaded(&artifact_bytes(source.identity(), /*width*/ 2));
    let delta = codex_hepta_types::FixedQ32::from_raw(Q);
    let baseline_norm = original
        .head()
        .whole_head_squared_l2_raw_q64_v1()
        .expect("real whole-head norm");
    assert_eq!(baseline_norm, 4_u128 << 64);
    // This numeric edit fits the original single-layer global norm limit;
    // the arithmetic check does not replace proposal admission or acceptance.
    assert!(
        (delta.raw() as u128).pow(2) * 1_000_000_u128.pow(2) <= baseline_norm * 2_500_u128.pow(2)
    );
    let changed = original
        .head()
        .materialize_bias_delta_q32_v1(delta)
        .expect("exact bias parameter edit");
    let bytes = changed.to_canonical_bytes_v1();
    let selected = Digest32::of_bytes(&bytes);
    assert_ne!(selected, original.head().digest());
    let path = host.root.path().join("selected-canonical-head.bin");
    fs::write(&path, &bytes).expect("new canonical parameter bytes");
    let reader = SequenceReaderProviderV1::bind(
        LoadedSequenceHeadV1::load_canonical(File::open(&path).expect("selected file"), selected)
            .expect("explicit canonical selection"),
        source,
        runtime_profile(),
        SequenceReaderHostConfigV1 {
            model_id: id("canonical-reader"),
            maximum_attention_pairs: 3,
        },
    )
    .expect("original provider");
    let plan = reader.freeze_plan(&host.context).expect("full plan");
    let authority = host.authority();
    let mut worker = host.worker(&authority);
    let mut control = host.control();
    host.assign(&mut control, &plan);
    let signed = host.signed(&plan);
    let receipt = reader
        .run_authorized(SequenceReaderDispatchV1 {
            worker: &mut worker,
            control: &mut control,
            context: &host.context,
            signed: &signed,
            resources: NeuronHostResourceSampleV1::default(),
        })
        .expect("original FinalUse and inference.control owners");
    assert_eq!(
        (
            reader.artifact_digest(),
            reader.runtime().weights_digest,
            receipt.head_digest
        ),
        (selected, selected, selected),
    );
    assert_eq!(receipt.drive_q24, vec![10_551_296]);
    drop(worker);
    drop(control);
    drop(authority);
    let authority = host.authority();
    let worker = host.worker(&authority);
    let control = host.control();
    assert_eq!(
        recover_neuron_feature_v2(&control, &worker, &plan).expect("both original WALs reopened"),
        Some(receipt),
    );
}

#[test]
fn actual_loaded_artifact_and_executable_run_numerical_reader_and_recover_both_wals() {
    let runtime = runtime_profile();
    for (values, expected) in [
        (vec![Q, 0, 0, Q], 10_485_760),
        (vec![0, Q, Q, 0], 5_592_405),
    ] {
        let expiry = unix_ms().fixture_value("clock") + 60_000;
        let source = sequence(
            identity(FeatureModalityV3::Text),
            values,
            vec![1, 1],
            vec![FeatureCoordinatesV3::default(); 2],
            expiry,
        );
        let host = Host::new(expiry);
        let bytes = artifact_bytes(source.identity(), /*width*/ 2);
        let path = host.root.path().join("selected-head.json");
        fs::write(&path, &bytes).fixture_value("host artifact");
        let selected = Digest32::of_bytes(&bytes);
        let config = SequenceReaderHostConfigV1 {
            model_id: id("loaded-reader"),
            maximum_attention_pairs: 3,
        };
        let reader = SequenceReaderProviderV1::bind(
            LoadedSequenceHeadV1::load(File::open(&path).fixture_value("selected file"), selected)
                .fixture_value("verified artifact"),
            Arc::clone(&source),
            runtime.clone(),
            config.clone(),
        )
        .fixture_value("bound provider");
        let plan = reader.freeze_plan(&host.context).fixture_value("full plan");
        // A later path change cannot change the already loaded parameter object.
        fs::write(&path, b"replaced after immutable load").fixture_value("replace fixture path");
        let authority = host.authority();
        let mut worker = host.worker(&authority);
        let mut control = host.control();
        host.assign(&mut control, &plan);
        let original_owner = control.get("request").cloned();
        let signed = host.signed(&plan);
        let receipt = reader
            .run_authorized(SequenceReaderDispatchV1 {
                worker: &mut worker,
                control: &mut control,
                context: &host.context,
                signed: &signed,
                resources: NeuronHostResourceSampleV1::default(),
            })
            .fixture_value("actual provider under existing FinalUse");
        assert_eq!(receipt.drive_q24, vec![expected]);
        assert_eq!(receipt.runtime_tuple, reader.runtime().clone());
        assert!(receipt.observed_memory_bytes > 0);
        assert_eq!(control.get("request").cloned(), original_owner);
        assert_eq!(
            authority
                .claim(&signed, &plan.final_use_binding())
                .fixture_error("called `Result::unwrap_err()` on an `Ok` value"),
            FinalUseError::AlreadyClaimed
        );
        println!(
            "HEPTA_SEQUENCE_PROVIDER_EVIDENCE {}",
            serde_json::json!({
                "executable_sha256":runtime.executable_digest().to_string(), "source_fingerprint":runtime.source_fingerprint().to_string(),
                "artifact_sha256":reader.artifact_digest().to_string(), "head_digest":receipt.head_digest.to_string(),
                "runtime_digest":receipt.runtime_tuple.runtime_digest.to_string(), "source_binding":reader.source_binding().to_string(),
                "drive_q24":receipt.drive_q24, "sampled_process_rss_bytes":receipt.observed_memory_bytes,
                "scratch_logical_bytes":receipt.transient_allocation_bytes,
            })
        );
        drop(reader);
        drop(worker);
        drop(control);
        drop(authority);
        fs::write(&path, &bytes).fixture_value("restore separately retained selected artifact");
        let reloaded = SequenceReaderProviderV1::bind(
            LoadedSequenceHeadV1::load(
                File::open(&path).fixture_value("original artifact"),
                selected,
            )
            .fixture_value("cold load"),
            source,
            runtime.clone(),
            config,
        )
        .fixture_value("same provider material");
        let rebuilt = reloaded
            .freeze_plan(&host.context)
            .fixture_value("same plan");
        assert_eq!(rebuilt.digest(), plan.digest());
        let authority = host.authority();
        let mut worker = host.worker(&authority);
        let mut control = host.control();
        let before = fs::read(host.root.path().join("control")).fixture_value("control bytes");
        let metric_before =
            fs::read(host.root.path().join("metrics")).fixture_value("metrics bytes");
        assert_eq!(
            recover_neuron_feature_v2(&control, &worker, &rebuilt).fixture_value("joint readback"),
            Some(receipt)
        );
        assert!(matches!(
            reloaded.run_authorized(SequenceReaderDispatchV1 {
                worker: &mut worker,
                control: &mut control,
                context: &host.context,
                signed: &signed,
                resources: NeuronHostResourceSampleV1::default(),
            }),
            Err(SequenceProviderErrorV1::Control(
                NeuronFeatureControlErrorV2::ReconcileOnly
            ))
        ));
        assert_eq!(
            fs::read(host.root.path().join("control")).fixture_value("control bytes"),
            before
        );
        assert_eq!(
            fs::read(host.root.path().join("metrics")).fixture_value("metrics bytes"),
            metric_before
        );
    }
}

#[test]
fn changed_host_scope_or_ndu_cannot_reuse_the_original_selection_or_consume_its_grant() {
    let _runtime = runtime_profile();
    let expiry = unix_ms().fixture_value("clock") + 60_000;
    let reader = provider(
        sequence(
            identity(FeatureModalityV3::Text),
            vec![Q, 0, 0, Q],
            vec![1, 1],
            vec![FeatureCoordinatesV3::default(); 2],
            expiry,
        ),
        3,
    );
    let host = Host::new(expiry);
    let plan = reader
        .freeze_plan(&host.context)
        .fixture_value("selected plan");
    let authority = host.authority();
    let mut worker = host.worker(&authority);
    let mut control = host.control();
    host.assign(&mut control, &plan);
    let signed = host.signed(&plan);
    let mut changed_scope = host.context.clone();
    changed_scope.scope_digest = d("different scope");
    let mut changed_ndu = host.context.clone();
    changed_ndu.ndu_snapshot_digest = d("different NDU");
    for context in [changed_scope, changed_ndu] {
        assert!(matches!(
            reader.run_authorized(SequenceReaderDispatchV1 {
                worker: &mut worker,
                control: &mut control,
                context: &context,
                signed: &signed,
                resources: NeuronHostResourceSampleV1::default(),
            }),
            Err(SequenceProviderErrorV1::Control(
                NeuronFeatureControlErrorV2::BindingMismatch
            ))
        ));
        assert_eq!(
            control
                .neuron_feature_record(plan.request())
                .fixture_value("record"),
            None
        );
    }
    // Success now establishes that the rejected compositions did not claim it.
    reader
        .run_authorized(SequenceReaderDispatchV1 {
            worker: &mut worker,
            control: &mut control,
            context: &host.context,
            signed: &signed,
            resources: NeuronHostResourceSampleV1::default(),
        })
        .fixture_value("original one-shot grant");
}

impl Host {
    fn worker_turn(
        &self,
        authority: &FinalUseAuthority,
        generation: Generation,
    ) -> NeuronMicrobatchWorkerV1 {
        let file = OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(
                self.root
                    .path()
                    .join(format!("metrics-{}", generation.get())),
            )
            .fixture_value("metrics");
        NeuronMicrobatchWorkerV1::new_authorized(
            self.context.worker_id.clone(),
            generation,
            self.context.scope_digest,
            NeuronMetricsGroupCommitWriterV1::open(file, self.context.scope_digest, generation)
                .fixture_value("metrics owner"),
            authority.clone(),
        )
        .fixture_value("worker")
    }

    fn assign_turn(
        &self,
        control: &mut DurableInferenceControl,
        plan: &NeuronFeaturePlanV2,
        generation: Generation,
    ) {
        let submitted = control
            .submit(
                self.now,
                InferenceRequest {
                    request_id: self.context.request_id.to_string(),
                    principal_id: "subject".into(),
                    model_digest: plan.runtime().model_manifest_digest.to_string(),
                    payload_digest: neuron_feature_request_digest_v1(plan.request())
                        .fixture_value("request digest")
                        .to_string(),
                    maximum_tokens: 1,
                    deadline_ms: self.context.deadline_unix_ms,
                    semantic_digest: plan.digest().to_string(),
                },
            )
            .fixture_value("submit");
        let reserved = control
            .reserve(
                self.now,
                self.context.request_id.as_str(),
                submitted.revision,
                Reservation {
                    reservation_id: self.context.reservation_id.to_string(),
                    quota_units: 1,
                    maximum_tokens: 1,
                    authority_epoch: 1,
                    valid_until_ms: self.context.deadline_unix_ms,
                },
            )
            .fixture_value("reserve");
        control
            .assign(
                self.context.request_id.as_str(),
                reserved.revision,
                Assignment {
                    worker_id: self.context.worker_id.to_string(),
                    worker_generation: generation.get(),
                    assignment_digest: d("fixture assignment").to_string(),
                },
            )
            .fixture_value("assign");
    }

    fn signed_turn(&self, plan: &NeuronFeaturePlanV2, serial: u8) -> SignedFinalUseGrant {
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "fixture.issuer".into(),
            authority_epoch: 1,
            grant_id: format!("one-feature-use-{serial}"),
            nonce: [41 + serial; 32],
            binding: plan.final_use_binding(),
            not_before_unix_ms: self.now.saturating_sub(1000),
            expires_at_unix_ms: self.now + 30_000,
        };
        SignedFinalUseGrant {
            signature: self
                .key
                .sign(&grant.signing_bytes().fixture_value("signing bytes"))
                .to_bytes()
                .to_vec(),
            grant,
        }
    }
}

// Normal, local fixture only. A held reader keeps its old bytes while the next
// request's catalog entry changes. The test does not grant production admission.
#[track_caller]
fn turn_value<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("local sequence turn: {error:?}"),
    }
}

#[test]
fn three_reads_and_two_catalog_changes_share_control_and_metrics() {
    run_local_sequence_turns(false);
}

#[test]
fn three_generations_recover_their_own_metrics_under_one_control() {
    run_local_sequence_turns(true);
}

fn run_local_sequence_turns(rotate_generation: bool) {
    let profile = runtime_profile();
    let expiry = turn_value(unix_ms()) + 60_000;
    let mut owner = Host::new(expiry);
    let root = owner.root.path().to_path_buf();
    let control_path = root.join("control");
    let current = root.join("selected.json");
    let versions = [root.join("a.json"), root.join("b.json")];
    let order = [0, 1, 0];
    let biases = [0, Q / 8];
    let steps = [
        ("read-first", "reserve-first"),
        ("read-second", "reserve-second"),
        ("read-third", "reserve-third"),
    ];
    let generation_at = |i: usize| {
        let value = if rotate_generation { i + 1 } else { 1 };
        turn_value(Generation::new(turn_value(u64::try_from(value))))
    };
    let journal = |generation: Generation| root.join(format!("metrics-{}", generation.get()));
    let mut ids = Vec::new();
    let mut sizes = Vec::new();
    for (index, path) in versions.iter().enumerate() {
        let raw = artifact_bytes(&identity(FeatureModalityV3::Text), 2);
        let mut object: serde_json::Value = turn_value(serde_json::from_slice(&raw));
        object["bias_q24"] = serde_json::json!(biases[index]);
        let bytes = turn_value(serde_json::to_vec(&object));
        ids.push(Digest32::of_bytes(&bytes));
        sizes.push(bytes.len());
        turn_value(fs::write(path, &bytes));
    }
    assert_ne!(ids[0], ids[1]);
    let open_reader = |slot: usize, path: &std::path::Path| {
        let mut identity_at = identity(FeatureModalityV3::Text);
        identity_at.base.generation = generation_at(slot);
        let source = sequence(
            identity_at,
            vec![Q, 0, 0, Q],
            vec![1, 1],
            vec![FeatureCoordinatesV3::default(); 2],
            expiry,
        );
        let artifact = turn_value(LoadedSequenceHeadV1::load(
            turn_value(File::open(path)),
            ids[order[slot]],
        ));
        turn_value(SequenceReaderProviderV1::bind(
            artifact,
            Arc::clone(&source),
            profile.clone(),
            SequenceReaderHostConfigV1 {
                model_id: id("loaded-reader"),
                maximum_attention_pairs: 3,
            },
        ))
    };
    let select = |slot: usize| {
        let staged = root.join("stage.json");
        turn_value(fs::copy(&versions[order[slot]], &staged));
        turn_value(fs::rename(&staged, &current));
        open_reader(slot, &current)
    };
    let closed_files = |slot: usize| {
        let last = if rotate_generation { slot } else { 0 };
        let metrics: Vec<_> = (0..=last)
            .map(|i| turn_value(fs::read(journal(generation_at(i)))))
            .collect();
        (turn_value(fs::read(&control_path)), metrics)
    };
    let mut control_before: Vec<u8> = Vec::new();
    let mut metrics_before: Vec<Vec<u8>> = Vec::new();
    let mut previous = Vec::new();
    let mut held = Some(select(0));
    let mut sweeps = 0;
    for (slot, (request, reservation)) in steps.into_iter().enumerate() {
        let active = match held.take() {
            Some(reader) => reader,
            None => panic!("missing reader"),
        };
        let generation = generation_at(slot);
        let version = order[slot];
        owner.context.request_id = id(request);
        owner.context.reservation_id = id(reservation);
        let context = owner.context.clone();
        let plan = turn_value(active.freeze_plan(&context));
        assert_eq!(plan.request().generation, generation);
        let authority = owner.authority();
        let mut control = owner.control();
        assert_eq!(control.journal_path(), control_path.as_path());
        owner.assign_turn(&mut control, &plan, generation);
        let assigned = control.get(request).cloned();
        let status = assigned
            .as_ref()
            .and_then(|value| value.assignment.as_ref());
        assert_eq!(
            status.map(|value| value.worker_generation),
            Some(generation.get())
        );
        assert_eq!(
            assigned
                .as_ref()
                .map(|value| (value.usage_units, value.consumed_tokens)),
            Some((0, 0))
        );
        let signed = owner.signed_turn(&plan, turn_value(u8::try_from(slot)));
        if slot + 1 < steps.len() {
            let next = select(slot + 1);
            assert_ne!(next.artifact_digest(), active.artifact_digest());
            held = Some(next);
        }
        // The plan and reservation predate this process-local catalog change.
        // The next read uses the newly opened file, never a mutable latest tag.
        assert_eq!(active.artifact_digest(), ids[version]);
        assert_eq!(
            turn_value(active.freeze_plan(&context)).digest(),
            plan.digest()
        );
        let mut worker = owner.worker_turn(&authority, generation);
        let receipt = turn_value(active.run_authorized(SequenceReaderDispatchV1 {
            worker: &mut worker,
            control: &mut control,
            context: &context,
            signed: &signed,
            resources: NeuronHostResourceSampleV1::default(),
        }));
        assert_eq!(receipt.drive_q24, vec![10_485_760 + biases[version]]);
        assert_eq!(&receipt.runtime_tuple, active.runtime());
        assert_eq!(control.get(request).cloned(), assigned);
        assert!(!receipt.authority.grants_any());
        let head = receipt.head_digest;
        let drive = receipt.drive_q24[0];
        previous.push((context, plan.digest(), receipt, assigned));
        drop(worker);
        drop(control);
        drop(active);
        let (committed, metrics) = closed_files(slot);
        assert!(committed.starts_with(&control_before) && committed.len() > control_before.len());
        if rotate_generation {
            assert!(metrics.starts_with(&metrics_before));
        } else if let Some(before) = metrics_before.first() {
            assert!(metrics[0].starts_with(before) && metrics[0].len() > before.len());
        }
        let sequence_no;
        {
            let file = turn_value(
                OpenOptions::new()
                    .read(true)
                    .write(true)
                    .open(journal(generation)),
            );
            let writer = turn_value(NeuronMetricsGroupCommitWriterV1::open(
                file,
                owner.context.scope_digest,
                generation,
            ));
            sequence_no = writer.recorded_sequence();
            assert_eq!(writer.generation(), generation);
            let completions = if rotate_generation { 1 } else { slot + 1 };
            assert_eq!(writer.completed_execution_count(), completions);
            assert_eq!(sequence_no, turn_value(u64::try_from(completions * 2)));
            assert!(writer.contains_committed_plan(plan.digest()));
        }
        for _ in 0..2 {
            let control = owner.control();
            assert_eq!(control.journal_path(), control_path.as_path());
            for (i, (prior, digest, expected, state)) in previous.iter().enumerate() {
                let source = open_reader(i, &versions[order[i]]);
                let rebuilt = turn_value(source.freeze_plan(prior));
                assert_eq!(rebuilt.digest(), *digest);
                assert_eq!(control.get(prior.request_id.as_str()), state.as_ref());
                let worker = owner.worker_turn(&authority, generation_at(i));
                let actual = turn_value(recover_neuron_feature_v2(&control, &worker, &rebuilt));
                assert_eq!(actual.as_ref(), Some(expected));
                sweeps += 1;
            }
            drop(control);
            let again = closed_files(slot);
            assert_eq!(again.0, committed);
            assert_eq!(again.1, metrics);
        }
        let total: usize = metrics.iter().map(Vec::len).sum();
        println!(
            "P138 {} {} {} {} {} {} {} {} {} {} {} {}",
            u8::from(rotate_generation),
            slot + 1,
            generation.get(),
            drive,
            sizes[version],
            ids[version],
            head,
            committed.len(),
            metrics.len(),
            total,
            sequence_no,
            sweeps
        );
        control_before = committed;
        metrics_before = metrics;
    }
    assert!(held.is_none());
    assert_eq!(sweeps, 12);
    assert_eq!(previous[0].2.head_digest, previous[2].2.head_digest);
    assert_ne!(previous[0].2.head_digest, previous[1].2.head_digest);
    assert_ne!(previous[0].1, previous[1].1);
    assert_ne!(previous[0].1, previous[2].1);
    assert_ne!(previous[1].1, previous[2].1);
}

// Separate research fixture. One test process supervises five ordinary child
// processes using only this test binary and a fresh private directory.
const LOCAL_SLOT_CASE: &str = "sequence_reader_provider_v1::tests::host_tests::integration::three_writer_exits_then_two_independent_history_readers";
const LOCAL_SLOT_ROLE: &str = "P148_ORDINARY_TURN_ROLE";

#[test]
fn three_writer_exits_then_two_independent_history_readers() {
    if let Some(value) = std::env::var_os(LOCAL_SLOT_ROLE) {
        let role = turn_value(value.to_string_lossy().parse::<usize>());
        assert!((1..=5).contains(&role));
        replay_local_generation(role);
        return;
    }
    let scratch = turn_value(tempfile::tempdir());
    let root = scratch.path().join("ordinary-local-turn");
    turn_value(fs::create_dir(&root));
    let mut known = Vec::<Vec<String>>::new();
    let mut previous = Vec::<Vec<u8>>::new();
    let parent = std::process::id();
    let mut processes = BTreeSet::new();
    for role in 1..=5 {
        let child = turn_value(
            std::process::Command::new(turn_value(std::env::current_exe()))
                .arg("--exact")
                .arg(LOCAL_SLOT_CASE)
                .arg("--nocapture")
                .arg("--test-threads=1")
                .current_dir(&root)
                .env(LOCAL_SLOT_ROLE, role.to_string())
                .stdout(std::process::Stdio::piped())
                .stderr(std::process::Stdio::piped())
                .spawn(),
        );
        let os_id = child.id();
        let result = turn_value(child.wait_with_output());
        assert!(
            result.status.success(),
            "child stage {role} exited {:?}",
            result.status.code()
        );
        let output = turn_value(String::from_utf8(result.stdout));
        let mut observed = 0;
        let mut pid = None;
        for line in output.lines().filter_map(|s| s.strip_prefix("P148_CHILD ")) {
            let fields: Vec<_> = line.split_whitespace().map(str::to_owned).collect();
            assert_eq!(fields.len(), 11);
            let n = turn_value(fields[0].parse::<u32>());
            assert_ne!(n, parent);
            assert_eq!(n, os_id);
            assert_eq!(*pid.get_or_insert(n), n);
            observed += 1;
            assert_eq!(turn_value(fields[1].parse::<usize>()), role);
            assert_eq!(turn_value(fields[2].parse::<usize>()), observed);
            if observed > known.len() {
                assert_eq!(role, observed);
                assert_eq!(fields[3], "1");
                known.push(fields[4..].to_vec());
            } else {
                assert_eq!(fields[3], "0");
                assert_eq!(fields[4..], known[observed - 1]);
            }
            println!("P148_EVENT {}", fields[1..].join(" "));
        }
        let active = role.min(3);
        assert_eq!(observed, active);
        assert!(processes.insert(pid));
        let mut files = vec![turn_value(fs::read(root.join("control")))];
        for generation in 1..=active {
            files.push(turn_value(fs::read(
                root.join(format!("metrics-{generation}")),
            )));
        }
        if role <= 3 {
            assert!(!files[0].is_empty());
            if !previous.is_empty() {
                assert!(files[0].starts_with(&previous[0]));
                assert!(files[0].len() > previous[0].len());
                assert_eq!(files[1..role], previous[1..]);
            }
        } else {
            assert_eq!(files, previous);
        }
        let total: usize = files.iter().skip(1).map(Vec::len).sum();
        println!("P148_CLOSE {role} {active} {} {total}", files[0].len());
        previous = files;
    }
    assert_eq!(processes.len(), 5);
    assert_eq!(known.len(), 3);
}

fn replay_local_generation(role: usize) {
    let root = turn_value(std::env::current_dir());
    assert_eq!(
        root.file_name().and_then(|s| s.to_str()),
        Some("ordinary-local-turn")
    );
    let profile = runtime_profile();
    let current_deadline = turn_value(unix_ms()) + 60_000;
    let mut owner = Host::new(current_deadline);
    let control_path = root.join("control");
    if role > 1 {
        assert!(control_path.is_file());
    }
    let mut control = turn_value(DurableInferenceControl::open(&control_path, 8));
    assert_eq!(control.journal_path(), control_path.as_path());
    let names = [
        ("read-first", "reserve-first"),
        ("read-second", "reserve-second"),
        ("read-third", "reserve-third"),
    ];
    for (i, (request, reservation)) in names.into_iter().take(role.min(3)).enumerate() {
        let slot = i + 1;
        let append = role == slot;
        let generation = turn_value(Generation::new(turn_value(u64::try_from(slot))));
        let expiry_path = root.join(format!("cut-{slot}"));
        let expiry = if append {
            let deadline = current_deadline;
            turn_value(fs::write(&expiry_path, deadline.to_string()));
            deadline
        } else {
            turn_value(turn_value(fs::read_to_string(&expiry_path)).parse::<u64>())
        };
        let mut identity_at = identity(FeatureModalityV3::Text);
        identity_at.base.generation = generation;
        let source = sequence(
            identity_at,
            vec![Q, 0, 0, Q],
            vec![1, 1],
            vec![FeatureCoordinatesV3::default(); 2],
            expiry,
        );
        let mut object: serde_json::Value = turn_value(serde_json::from_slice(&artifact_bytes(
            source.identity(),
            2,
        )));
        let bias = if slot == 2 { Q / 8 } else { 0 };
        object["bias_q24"] = serde_json::json!(bias);
        let material = turn_value(serde_json::to_vec(&object));
        let id_expected = Digest32::of_bytes(&material);
        let file = root.join(if slot == 2 { "b.json" } else { "a.json" });
        if append && slot <= 2 {
            turn_value(fs::write(&file, &material));
        }
        let reader = turn_value(SequenceReaderProviderV1::bind(
            turn_value(LoadedSequenceHeadV1::load(
                turn_value(File::open(&file)),
                id_expected,
            )),
            Arc::clone(&source),
            profile.clone(),
            SequenceReaderHostConfigV1 {
                model_id: id("loaded-reader"),
                maximum_attention_pairs: 3,
            },
        ));
        owner.context = context(expiry);
        owner.context.request_id = id(request);
        owner.context.reservation_id = id(reservation);
        let plan = turn_value(reader.freeze_plan(&owner.context));
        let path = root.join(format!("metrics-{slot}"));
        if !append {
            assert!(path.is_file());
        }
        let input = turn_value(
            OpenOptions::new()
                .read(true)
                .write(true)
                .create(append)
                .truncate(false)
                .open(&path),
        );
        let writer = turn_value(NeuronMetricsGroupCommitWriterV1::open(
            input,
            owner.context.scope_digest,
            generation,
        ));
        let mut worker = turn_value(NeuronMicrobatchWorkerV1::new_authorized(
            owner.context.worker_id.clone(),
            generation,
            owner.context.scope_digest,
            writer,
            owner.authority(),
        ));
        if append {
            owner.assign_turn(&mut control, &plan, generation);
        }
        let before = control.get(request).cloned();
        let assigned = before.as_ref().and_then(|x| x.assignment.as_ref());
        assert_eq!(
            assigned.map(|x| x.worker_generation),
            Some(generation.get())
        );
        let receipt = if append {
            let signed = owner.signed_turn(&plan, turn_value(u8::try_from(i)));
            turn_value(reader.run_authorized(SequenceReaderDispatchV1 {
                worker: &mut worker,
                control: &mut control,
                context: &owner.context,
                signed: &signed,
                resources: NeuronHostResourceSampleV1::default(),
            }))
        } else {
            match turn_value(recover_neuron_feature_v2(&control, &worker, &plan)) {
                Some(receipt) => receipt,
                None => panic!("no historical receipt"),
            }
        };
        assert_eq!(control.get(request).cloned(), before);
        assert!(!receipt.authority.grants_any());
        assert_eq!(&receipt.runtime_tuple, reader.runtime());
        assert_eq!(receipt.drive_q24, vec![10_485_760 + bias]);
        turn_value(codex_hepta_infer_core::verify_neuron_feature_receipt_v1(
            plan.request(),
            &receipt,
        ));
        drop(worker);
        let closed = turn_value(OpenOptions::new().read(true).write(true).open(&path));
        let metrics = turn_value(NeuronMetricsGroupCommitWriterV1::open(
            closed,
            owner.context.scope_digest,
            generation,
        ));
        assert_eq!(metrics.generation(), generation);
        assert_eq!(metrics.recorded_sequence(), 2);
        assert_eq!(metrics.completed_execution_count(), 1);
        assert!(metrics.contains_committed_plan(plan.digest()));
        println!(
            "\nP148_CHILD {} {role} {slot} {} {} {} {} {} {} {} {}",
            std::process::id(),
            u8::from(append),
            receipt.drive_q24[0],
            reader.artifact_digest(),
            receipt.head_digest,
            plan.digest(),
            receipt.receipt_digest,
            metrics.recorded_sequence(),
            metrics.completed_execution_count()
        );
    }
}
