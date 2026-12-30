//! Actual host loader/provider -> existing FinalUse worker -> both real WALs.
//! Signing/lease context is a verifier fixture, not deployed Cell/Circuit authority.

#[path = "sequence_reader_host_v2_tests.rs"]
mod async_host;

use super::*;
use crate::neuron_microbatch::recover_neuron_feature_v2;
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

enum HostRoot {
    Temporary(tempfile::TempDir),
    Retained(std::path::PathBuf),
}

impl HostRoot {
    fn path(&self) -> &std::path::Path {
        match self {
            Self::Temporary(root) => root.path(),
            Self::Retained(root) => root,
        }
    }
}

struct Host {
    root: HostRoot,
    key: SigningKey,
    now: u64,
    context: SequenceReaderPlanContextV1,
}

impl Host {
    fn new(expiry: u64) -> Self {
        Self {
            root: HostRoot::Temporary(tempfile::tempdir().expect("host files")),
            key: SigningKey::from_bytes(&[37; 32]),
            now: unix_ms().expect("clock"),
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
        .expect("existing verifier")
    }

    fn worker(&self, authority: &FinalUseAuthority) -> NeuronMicrobatchWorkerV1 {
        let file = OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(self.root.path().join("metrics"))
            .expect("metrics");
        let generation = Generation::new(/*value*/ 1).expect("generation");
        NeuronMicrobatchWorkerV1::new_authorized(
            self.context.worker_id.clone(),
            generation,
            self.context.scope_digest,
            NeuronMetricsGroupCommitWriterV1::open(file, self.context.scope_digest, generation)
                .expect("metrics owner"),
            authority.clone(),
        )
        .expect("worker")
    }

    fn control(&self) -> DurableInferenceControl {
        DurableInferenceControl::open(self.root.path().join("control"), /*capacity*/ 8)
            .expect("control")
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
                        .expect("request digest")
                        .to_string(),
                    maximum_tokens: 1,
                    deadline_ms: self.context.deadline_unix_ms,
                    semantic_digest: plan.digest().to_string(),
                },
            )
            .expect("submit");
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
            .expect("reserve");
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
            .expect("assign");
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
                .sign(&grant.signing_bytes().expect("signing bytes"))
                .to_bytes()
                .to_vec(),
            grant,
        }
    }
}

#[test]
fn actual_loaded_artifact_and_executable_run_numerical_reader_and_recover_both_wals() {
    let runtime = runtime_profile();
    for (values, expected) in [
        (vec![Q, 0, 0, Q], 10_485_760),
        (vec![0, Q, Q, 0], 5_592_405),
    ] {
        let expiry = unix_ms().expect("clock") + 60_000;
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
        fs::write(&path, &bytes).expect("host artifact");
        let selected = Digest32::of_bytes(&bytes);
        let config = SequenceReaderHostConfigV1 {
            model_id: id("loaded-reader"),
            maximum_attention_pairs: 3,
        };
        let reader = SequenceReaderProviderV1::bind(
            LoadedSequenceHeadV1::load(File::open(&path).expect("selected file"), selected)
                .expect("verified artifact"),
            Arc::clone(&source),
            runtime.clone(),
            config.clone(),
        )
        .expect("bound provider");
        let plan = reader.freeze_plan(&host.context).expect("full plan");
        // A later path change cannot change the already loaded parameter object.
        fs::write(&path, b"replaced after immutable load").expect("replace fixture path");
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
            .expect("actual provider under existing FinalUse");
        assert_eq!(receipt.drive_q24, vec![expected]);
        assert_eq!(receipt.runtime_tuple, reader.runtime().clone());
        assert!(receipt.observed_memory_bytes > 0);
        assert_eq!(control.get("request").cloned(), original_owner);
        assert_eq!(
            authority
                .claim(&signed, &plan.final_use_binding())
                .unwrap_err(),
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
        fs::write(&path, &bytes).expect("restore separately retained selected artifact");
        let reloaded = SequenceReaderProviderV1::bind(
            LoadedSequenceHeadV1::load(File::open(&path).expect("original artifact"), selected)
                .expect("cold load"),
            source,
            runtime.clone(),
            config,
        )
        .expect("same provider material");
        let rebuilt = reloaded.freeze_plan(&host.context).expect("same plan");
        assert_eq!(rebuilt.digest(), plan.digest());
        let authority = host.authority();
        let mut worker = host.worker(&authority);
        let mut control = host.control();
        let before = fs::read(host.root.path().join("control")).expect("control bytes");
        let metric_before = fs::read(host.root.path().join("metrics")).expect("metrics bytes");
        assert_eq!(
            recover_neuron_feature_v2(&control, &worker, &rebuilt).expect("joint readback"),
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
            fs::read(host.root.path().join("control")).expect("control bytes"),
            before
        );
        assert_eq!(
            fs::read(host.root.path().join("metrics")).expect("metrics bytes"),
            metric_before
        );
    }
}

#[test]
fn changed_host_scope_or_ndu_cannot_reuse_the_original_selection_or_consume_its_grant() {
    let _runtime = runtime_profile();
    let expiry = unix_ms().expect("clock") + 60_000;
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
    let plan = reader.freeze_plan(&host.context).expect("selected plan");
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
                .expect("record"),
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
        .expect("original one-shot grant");
}
