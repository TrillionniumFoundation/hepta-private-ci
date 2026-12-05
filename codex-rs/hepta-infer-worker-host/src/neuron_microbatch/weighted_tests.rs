use super::*;

use std::collections::BTreeSet;
use std::fs::OpenOptions;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_neuron::CompatibleModelIndexV1;
use codex_hepta_neuron::LightweightHeadV1;
use codex_hepta_neuron::NeuronMetricsGroupCommitWriterV1;
use codex_hepta_neuron::RetiredIdRegistryV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use crate::neuron_microbatch::NeuronHostResourceSampleV1;
use crate::neuron_microbatch::NeuronMicrobatchPlanV1;
use crate::neuron_microbatch::NeuronMicrobatchWorkerV1;
use crate::neuron_microbatch::NeuronSnapshotIdentityV1;

const Q24: i64 = 1 << 24;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("ID")
}

fn generation() -> Generation {
    Generation::new(1).expect("generation")
}

fn digest(value: &[u8]) -> Digest32 {
    Digest32::of_bytes(value)
}

fn drive_head() -> LightweightHeadV1 {
    LightweightHeadV1 {
        head_digest: digest(b"opaque.head.label"),
        feature_width: 2,
        output_width: 2,
        weights_q24: vec![vec![Q24 / 2, Q24], vec![Q24, -Q24 / 2]],
        bias_q24: vec![Q24 / 4, -Q24 / 8],
    }
}

fn selections() -> Vec<WeightedNeuronHeadModelsV1> {
    vec![
        WeightedNeuronHeadModelsV1 {
            drive_model: id("drive"),
            prediction_model: id("prediction"),
        },
        WeightedNeuronHeadModelsV1 {
            drive_model: id("prediction"),
            prediction_model: id("drive"),
        },
    ]
}

fn adapter(
    drive: LightweightHeadV1,
    selections: Vec<WeightedNeuronHeadModelsV1>,
) -> WeightedNeuronBatchBackendV1 {
    let prediction = LightweightHeadV1 {
        weights_q24: vec![vec![Q24, Q24], vec![0, -Q24]],
        bias_q24: vec![-Q24 / 8, Q24 / 16],
        ..drive_head()
    };
    let mut models = CompatibleModelIndexV1::new();
    models
        .register(
            id("drive"),
            generation(),
            digest(b"weighted.encoder"),
            drive,
        )
        .expect("drive");
    models
        .register(
            id("prediction"),
            generation(),
            digest(b"weighted.encoder"),
            prediction,
        )
        .expect("prediction");
    let backend =
        ReferenceBackendBatchV1::try_new(models, RetiredIdRegistryV1::new()).expect("backend");
    WeightedNeuronBatchBackendV1::new(backend, selections).expect("explicit weighted pairs")
}

struct Fixture {
    _root: tempfile::TempDir,
    metrics: PathBuf,
    authority: FinalUseAuthority,
    signing: SigningKey,
    now: u64,
}

impl Fixture {
    fn new() -> Self {
        let root = tempfile::tempdir().expect("fixture");
        let signing = SigningKey::from_bytes(&[37; 32]);
        let authority = FinalUseAuthority::open_state_dir(
            &root.path().join("authority"),
            "weighted.test.issuer".to_owned(),
            signing.verifying_key().to_bytes(),
            FinalUseRevocations {
                authority_epoch: 1,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            },
        )
        .expect("independent test verifier");
        let now = u64::try_from(
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .expect("clock")
                .as_millis(),
        )
        .expect("millis");
        Self {
            metrics: root.path().join("metrics.wal"),
            _root: root,
            authority,
            signing,
            now,
        }
    }

    fn metrics(&self) -> NeuronMetricsGroupCommitWriterV1 {
        let file = OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(&self.metrics)
            .expect("metrics file");
        NeuronMetricsGroupCommitWriterV1::open(file, digest(b"weighted.scope"), generation())
            .expect("durable metrics")
    }

    fn worker(&self) -> NeuronMicrobatchWorkerV1 {
        NeuronMicrobatchWorkerV1::new_authorized(
            id("weighted.worker"),
            generation(),
            digest(b"weighted.scope"),
            self.metrics(),
            self.authority.clone(),
        )
        .expect("authorized worker")
    }

    fn plan(
        &self,
        backend: &WeightedNeuronBatchBackendV1,
        requests: usize,
    ) -> NeuronMicrobatchPlanV1 {
        let snapshot = NeuronFrozenFeatureV1::freeze(
            NeuronSnapshotIdentityV1 {
                subject_id: id("weighted.subject"),
                scope_digest: digest(b"weighted.scope"),
                ndu_snapshot_digest: digest(b"weighted.ndu"),
                generation: generation(),
                authority_epoch: 1,
                encoder_digest: digest(b"weighted.encoder"),
                tokenizer_digest: digest(b"weighted.tokenizer"),
                normalizer_digest: digest(b"weighted.normalizer"),
                source_digest: digest(b"weighted.source"),
            },
            vec![Q24 / 2, -Q24 / 4],
        )
        .expect("exact current snapshot");
        let heads = (0..requests)
            .map(|index| {
                let binding = &backend.heads()[index % backend.heads().len()];
                NeuronBatchHeadV1 {
                    request_id: id(&format!("weighted.request.{index}")),
                    reservation_id: id(&format!("weighted.reservation.{index}")),
                    head_digest: binding.digest(),
                    expected_width: binding.expected_width(),
                }
            })
            .collect();
        NeuronMicrobatchPlanV1::freeze(
            id("weighted.worker"),
            Arc::new(snapshot),
            self.now + 60_000,
            heads,
        )
        .expect("bound current plan")
    }

    fn grant(&self, plan: &NeuronMicrobatchPlanV1) -> SignedFinalUseGrant {
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "weighted.test.issuer".to_owned(),
            authority_epoch: 1,
            grant_id: "weighted.test.grant".to_owned(),
            nonce: [41; 32],
            binding: plan.final_use_binding(),
            not_before_unix_ms: self.now.saturating_sub(1000),
            expires_at_unix_ms: self.now + 30_000,
        };
        SignedFinalUseGrant {
            signature: self
                .signing
                .sign(&grant.signing_bytes().expect("signing bytes"))
                .to_bytes()
                .to_vec(),
            grant,
        }
    }
}

#[test]
fn full_signed_batch_computes_256_real_output_pairs_and_rejects_cold_replay() {
    let fixture = Fixture::new();
    let mut backend = adapter(drive_head(), selections());
    let plan = fixture.plan(&backend, MAX_BATCH);
    let signed = fixture.grant(&plan);
    let mut worker = fixture.worker();
    let output = worker
        .run_authorized(
            fixture.now,
            &plan,
            &signed,
            &mut backend,
            NeuronHostResourceSampleV1::default(),
        )
        .expect("signed weighted arithmetic and durable Complete");
    let observed = output
        .results
        .into_iter()
        .map(|v| (v.request_id, v.head_digest, v.drive_q24, v.prediction_q24))
        .collect::<Vec<_>>();
    let expected = (0..MAX_BATCH)
        .map(|index| {
            let (drive, prediction) = if index % 2 == 0 {
                (vec![Q24 / 4, Q24 / 2], vec![Q24 / 8, 5 * Q24 / 16])
            } else {
                (vec![Q24 / 8, 5 * Q24 / 16], vec![Q24 / 4, Q24 / 2])
            };
            (
                id(&format!("weighted.request.{index}")),
                backend.heads()[index % 2].digest(),
                drive,
                prediction,
            )
        })
        .collect::<Vec<_>>();
    assert_eq!(observed, expected);
    assert_eq!(
        (output.metric_sequence, output.authority),
        (2, AuthorityPosture::DENY_ALL)
    );
    drop(worker);
    let mut recovered = fixture.worker();
    assert_eq!(
        recovered.run_authorized(
            fixture.now,
            &plan,
            &signed,
            &mut backend,
            NeuronHostResourceSampleV1::default()
        ),
        Err(NeuronMicrobatchErrorV1::PlanReplayed)
    );
    assert_eq!(recovered.metrics.recorded_sequence(), 2);
}

#[test]
fn rehashed_weights_and_swapped_roles_require_a_new_final_use_grant() {
    let fixture = Fixture::new();
    let mut original = adapter(drive_head(), selections());
    let plan = fixture.plan(&original, /*requests*/ 1);
    let signed = fixture.grant(&plan);
    let mut worker = fixture.worker();
    let mut changed = drive_head();
    changed.weights_q24[0][1] += Q24 / 8;
    let mut swapped = selections();
    swapped.reverse();
    for mut replacement in [
        adapter(changed, selections()),
        adapter(drive_head(), swapped),
    ] {
        assert_ne!(
            replacement.heads()[0].digest(),
            original.heads()[0].digest()
        );
        let rehashed = fixture.plan(&replacement, /*requests*/ 1);
        assert!(matches!(
            worker.run_authorized(
                fixture.now,
                &rehashed,
                &signed,
                &mut replacement,
                NeuronHostResourceSampleV1::default()
            ),
            Err(NeuronMicrobatchErrorV1::FinalUse(_))
        ));
        assert_eq!(worker.metrics.recorded_sequence(), 0);
    }
    let output = worker
        .run_authorized(
            fixture.now,
            &plan,
            &signed,
            &mut original,
            NeuronHostResourceSampleV1::default(),
        )
        .expect("rejected different bindings did not consume the original grant");
    assert_eq!(output.metric_sequence, 2);
}

#[test]
fn mismatched_weighted_catalog_after_intent_never_acknowledges_or_redispatches() {
    let fixture = Fixture::new();
    let mut original = adapter(drive_head(), selections());
    let plan = fixture.plan(&original, /*requests*/ 1);
    let signed = fixture.grant(&plan);
    let mut changed = drive_head();
    changed.bias_q24[0] += 1;
    let mut replacement = adapter(changed, selections());
    let mut worker = fixture.worker();
    assert_eq!(
        worker.run_authorized(
            fixture.now,
            &plan,
            &signed,
            &mut replacement,
            NeuronHostResourceSampleV1::default()
        ),
        Err(NeuronMicrobatchErrorV1::BackendRejected)
    );
    assert_eq!(worker.metrics.recorded_sequence(), 1);
    assert_eq!(
        worker.run_authorized(
            fixture.now,
            &plan,
            &signed,
            &mut original,
            NeuronHostResourceSampleV1::default()
        ),
        Err(NeuronMicrobatchErrorV1::Poisoned)
    );
    drop(worker);
    let mut recovered = fixture.worker();
    assert_eq!(
        recovered.run_authorized(
            fixture.now,
            &plan,
            &signed,
            &mut original,
            NeuronHostResourceSampleV1::default()
        ),
        Err(NeuronMicrobatchErrorV1::PlanReplayed)
    );
    assert_eq!(recovered.metrics.recorded_sequence(), 1);
}

#[test]
fn weighted_adapter_does_not_create_worker_authority() {
    let fixture = Fixture::new();
    let mut backend = adapter(drive_head(), selections());
    let plan = fixture.plan(&backend, /*requests*/ 1);
    let signed = fixture.grant(&plan);
    let mut unsigned = NeuronMicrobatchWorkerV1::new(
        id("weighted.worker"),
        generation(),
        digest(b"weighted.scope"),
        fixture.metrics(),
    )
    .expect("worker with no authority");
    assert_eq!(
        unsigned.run_authorized(
            fixture.now,
            &plan,
            &signed,
            &mut backend,
            NeuronHostResourceSampleV1::default()
        ),
        Err(NeuronMicrobatchErrorV1::MissingAuthority)
    );
    assert_eq!(unsigned.metrics.recorded_sequence(), 0);
}
