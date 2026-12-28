//! Signed public-entry regressions over the current inference-control fixture,
//! actual sparse journal and a separate durable effect-intent file.

use super::*;

use crate::DurableNeuronEffectIntentV1;
use crate::NeuronDurableTickAdmissionV1;
use crate::NeuronEffectIntentErrorV1;
use crate::NeuronEffectIntentStatusV1;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_types::NduSnapshotRefV1;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use std::collections::BTreeSet;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::PermissionsExt;

#[derive(Debug)]
struct FixedClock;

impl AuthorityClock for FixedClock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(2_000)
    }
}

struct AdmissionFixture {
    issuer: SigningKey,
    authority: FinalUseAuthority,
    owner: StableId,
    snapshot: NduSnapshotRefV1,
    read: Digest32,
}

impl AdmissionFixture {
    fn new(fixture: &Fixture) -> Self {
        checked(fs::set_permissions(
            &fixture.0,
            fs::Permissions::from_mode(/*mode*/ 0o700),
        ));
        let directory = fixture.0.join("authority");
        checked(fs::create_dir(&directory));
        checked(fs::set_permissions(
            &directory,
            fs::Permissions::from_mode(/*mode*/ 0o700),
        ));
        let issuer = SigningKey::from_bytes(&[47; 32]);
        let authority = checked(FinalUseAuthority::open_state_dir_with_clock(
            &directory,
            "neuron-test-owner".into(),
            issuer.verifying_key().to_bytes(),
            FinalUseRevocations {
                authority_epoch: 9,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            },
            Arc::new(FixedClock),
        ));
        Self {
            issuer,
            authority,
            owner: checked(StableId::new("neuron-owner")),
            snapshot: NduSnapshotRefV1 {
                scope_id: subject(),
                owner_id: checked(StableId::new("ndu-owner")),
                generation: checked(Generation::new(/*value*/ 1)),
                route_fence: 5,
                revocation_epoch: 9,
                policy_digest: Digest32::of_bytes(b"policy"),
                snapshot_digest: Digest32::of_bytes(b"ndu"),
                projection_head_digest: Digest32::of_bytes(b"head"),
            },
            read: Digest32::of_bytes(b"admitted read"),
        }
    }

    fn sign(&self, input: &NeuronTickInputV1, nonce: u8) -> SignedFinalUseGrant {
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "neuron-test-owner".into(),
            authority_epoch: self.snapshot.revocation_epoch,
            grant_id: format!("grant-{nonce}"),
            nonce: [nonce; 32],
            binding: checked(neuron_tick_final_use_binding_v1(
                &self.owner,
                input,
                &self.snapshot,
                self.read,
            )),
            not_before_unix_ms: 1_000,
            expires_at_unix_ms: 3_000,
        };
        let signature = self
            .issuer
            .sign(&checked(grant.signing_bytes()))
            .to_bytes()
            .to_vec();
        SignedFinalUseGrant { grant, signature }
    }

    fn admission<'a>(
        &'a self,
        input: NeuronTickInputV1,
        signed_grant: &'a SignedFinalUseGrant,
    ) -> NeuronDurableTickAdmissionV1<'a> {
        NeuronDurableTickAdmissionV1 {
            input,
            snapshot: &self.snapshot,
            admitted_read_receipt_digest: self.read,
            neuron_owner_id: &self.owner,
            authority: &self.authority,
            signed_grant,
        }
    }
}

fn open_effect(fixture: &Fixture) -> DurableNeuronEffectIntentV1 {
    let path = fixture.0.join("effect");
    let file = checked(
        OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .mode(0o600)
            .open(&path),
    );
    let mut owner = checked(DurableNeuronEffectIntentV1::open(
        file,
        scope(),
        checked(Generation::new(/*value*/ 1)),
        /*max_records*/ 16,
    ));
    checked(owner.bind_owner_path(&path));
    owner
}

#[test]
fn stale_ndu_after_model_effect_fences_checkpoint_and_replay() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let mut runtime = start(&fixture, witness.clone());
    let admission = AdmissionFixture::new(&fixture);
    let mut effect = open_effect(&fixture);
    let first = input(/*sequence*/ 1, Digest32::ZERO);
    let signed = admission.sign(&first, /*nonce*/ 1);
    let mut model = FeatureControl::default();
    let mut phase = 0;
    let mut guard_calls = 0;
    let before = checked(runtime.journal.snapshot_bytes());
    let denied = runtime.tick_with_durable_ndu_snapshot(
        &mut InferenceControlModelPort::new(&mut model),
        &mut effect,
        admission.admission(first.clone(), &signed),
        || {
            phase += 1;
            if phase == 3 {
                guard_calls += 1;
                Err(NeuronRuntimeError::NduStaleAfterEffect)
            } else {
                Ok(admission.read)
            }
        },
        |_, _, _| panic!("stale NDU reached Control publication"),
    );
    assert!(matches!(
        denied,
        Err(NeuronRuntimeError::NduStaleAfterEffect)
    ));
    assert_eq!(guard_calls, 1);
    assert_eq!(model.calls, 1);
    assert_eq!(checked(runtime.current_anchor()), None);
    assert_eq!(checked(witness.current()), None);
    assert_eq!(checked(runtime.journal.snapshot_bytes()), before);
    let fresh = admission.sign(&first, /*nonce*/ 2);
    let repeated = runtime.tick_with_durable_ndu_snapshot(
        &mut InferenceControlModelPort::new(&mut model),
        &mut effect,
        admission.admission(first.clone(), &fresh),
        || Ok(admission.read),
        |_, _, _| panic!("pending tick reached Control publication"),
    );
    assert!(matches!(
        repeated,
        Err(NeuronRuntimeError::PendingReconciliation)
    ));
    assert_eq!(model.calls, 1);
    drop(effect);
    let mut effect = open_effect(&fixture);
    assert_eq!(
        effect.status().unresolved_tick,
        Some(checked(first.semantic_digest()))
    );
    assert_eq!(
        runtime.tick_with_durable_ndu_snapshot(
            &mut InferenceControlModelPort::new(&mut model),
            &mut effect,
            admission.admission(first, &fresh),
            || Ok(admission.read),
            |_, _, _| panic!("recovered pending tick reached Control")
        ),
        Err(NeuronRuntimeError::PendingReconciliation)
    );
    assert_eq!(model.calls, 1);
}

#[test]
fn live_ndu_guard_is_checked_before_real_sparse_commit() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let mut runtime = start(&fixture, witness.clone());
    let admission = AdmissionFixture::new(&fixture);
    let mut effect = open_effect(&fixture);
    let first = input(/*sequence*/ 1, Digest32::ZERO);
    let tick = checked(first.semantic_digest());
    let signed = admission.sign(&first, /*nonce*/ 1);
    let mut model = FeatureControl::default();
    let mut phase = 0;
    let mut checks = 0;
    let mut publications = 0;
    let output = checked(runtime.tick_with_durable_ndu_snapshot(
        &mut InferenceControlModelPort::new(&mut model),
        &mut effect,
        admission.admission(first, &signed),
        || {
            phase += 1;
            if phase == 3 {
                checks += 1;
            }
            Ok(admission.read)
        },
        |actual_tick, predecessor, committed| {
            publications += 1;
            assert_eq!((actual_tick, predecessor), (tick, Digest32::ZERO));
            assert_eq!(
                checked(witness.current()),
                Some(JournalAnchor {
                    sequence: 1,
                    checkpoint_digest: committed,
                })
            );
            Ok(())
        },
    ));
    assert_eq!(checks, 1);
    assert_eq!(model.calls, 1);
    assert_eq!(
        checked(runtime.current_anchor())
            .expect("guarded committed checkpoint")
            .checkpoint_digest,
        output.tick.checkpoint_after,
    );
    assert_eq!((phase, publications), (4, 1));
    assert_eq!(runtime.generation(), admission.snapshot.generation);
    assert_eq!(runtime.journal_scope(), scope());
    assert_eq!(
        effect.status(),
        NeuronEffectIntentStatusV1 {
            attempted_ticks: 1,
            durable_records: 2,
            unresolved_tick: None,
            poisoned: false,
        }
    );
    drop(effect);
    let effect = open_effect(&fixture);
    assert_eq!(
        effect.can_prepare(tick),
        Err(NeuronEffectIntentErrorV1::DuplicateTick)
    );
}

#[test]
fn control_cas_rejection_keeps_original_prepare_across_restart() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let mut runtime = start(&fixture, witness.clone());
    let admission = AdmissionFixture::new(&fixture);
    let mut effect = open_effect(&fixture);
    let first = input(/*sequence*/ 1, Digest32::ZERO);
    let tick = checked(first.semantic_digest());
    let signed = admission.sign(&first, /*nonce*/ 1);
    let mut model = FeatureControl::default();
    let mut publications = 0;
    assert_eq!(
        runtime.tick_with_durable_ndu_snapshot(
            &mut InferenceControlModelPort::new(&mut model),
            &mut effect,
            admission.admission(first.clone(), &signed),
            || Ok(admission.read),
            |_, _, _| {
                publications += 1;
                Err(NeuronRuntimeError::PendingReconciliation)
            }
        ),
        Err(NeuronRuntimeError::PendingReconciliation)
    );
    let committed = checked(runtime.current_anchor()).expect("local commit precedes Control");
    assert_eq!(checked(witness.current()), Some(committed));
    assert_eq!((model.calls, publications), (1, 1));
    assert_eq!(
        effect.status(),
        NeuronEffectIntentStatusV1 {
            attempted_ticks: 1,
            durable_records: 1,
            unresolved_tick: Some(tick),
            poisoned: false,
        }
    );
    drop(effect);
    let mut effect = open_effect(&fixture);
    assert_eq!(
        effect.resolve(tick, committed.checkpoint_digest),
        Err(NeuronEffectIntentErrorV1::PendingReconciliation)
    );
    let fresh = admission.sign(&first, /*nonce*/ 2);
    assert_eq!(
        runtime.tick_with_durable_ndu_snapshot(
            &mut InferenceControlModelPort::new(&mut model),
            &mut effect,
            admission.admission(first, &fresh),
            || Ok(admission.read),
            |_, _, _| panic!("Control-rejected tick was replayed")
        ),
        Err(NeuronRuntimeError::PendingReconciliation)
    );
    assert_eq!(model.calls, 1);
    assert_eq!(effect.status().durable_records, 1);
}

#[test]
fn each_post_prepare_failure_retains_fence_without_model_retry() {
    #[derive(Clone, Copy)]
    enum Phase {
        BeforeModel,
        ModelReceipt,
        Witness,
        AfterCommit,
    }
    for failure in [
        Phase::BeforeModel,
        Phase::ModelReceipt,
        Phase::Witness,
        Phase::AfterCommit,
    ] {
        let fixture = Fixture::new();
        let witness = MemoryWitness::default();
        let mut runtime = start(&fixture, witness.clone());
        let admission = AdmissionFixture::new(&fixture);
        let mut effect = open_effect(&fixture);
        let first = input(/*sequence*/ 1, Digest32::ZERO);
        let tick = checked(first.semantic_digest());
        let signed = admission.sign(&first, /*nonce*/ 1);
        let mut model = FeatureControl {
            calls: 0,
            corrupt: matches!(failure, Phase::ModelReceipt),
        };
        if matches!(failure, Phase::Witness) {
            witness.fail_next_compare_and_swap();
        }
        let mut read_number = 0;
        let denied = runtime.tick_with_durable_ndu_snapshot(
            &mut InferenceControlModelPort::new(&mut model),
            &mut effect,
            admission.admission(first.clone(), &signed),
            || {
                read_number += 1;
                if (matches!(failure, Phase::BeforeModel) && read_number == 2)
                    || (matches!(failure, Phase::AfterCommit) && read_number == 4)
                {
                    Ok(Digest32::of_bytes(b"changed read"))
                } else {
                    Ok(admission.read)
                }
            },
            |_, _, _| panic!("failed phase reached Control"),
        );
        assert!(match failure {
            Phase::BeforeModel | Phase::AfterCommit => {
                matches!(denied, Err(NeuronRuntimeError::NduStaleAfterEffect))
            }
            Phase::ModelReceipt => {
                matches!(
                    denied,
                    Err(NeuronRuntimeError::Model(NeuronModelError::Rejected))
                )
            }
            Phase::Witness => matches!(denied, Err(NeuronRuntimeError::WitnessAfterCommit { .. })),
        });
        let calls = usize::from(!matches!(failure, Phase::BeforeModel));
        assert_eq!(model.calls, calls);
        assert_eq!(effect.status().unresolved_tick, Some(tick));
        assert_eq!(effect.status().durable_records, 1);
        assert_eq!(
            checked(runtime.current_anchor()).is_some(),
            matches!(failure, Phase::Witness | Phase::AfterCommit)
        );
        let fresh = admission.sign(&first, /*nonce*/ 2);
        assert_eq!(
            runtime.tick_with_durable_ndu_snapshot(
                &mut InferenceControlModelPort::new(&mut model),
                &mut effect,
                admission.admission(first, &fresh),
                || Ok(admission.read),
                |_, _, _| panic!("uncertain tick reached Control")
            ),
            Err(NeuronRuntimeError::PendingReconciliation)
        );
        assert_eq!(model.calls, calls);
        assert_eq!(effect.status().durable_records, 1);
    }
}

#[test]
fn invalid_signed_admission_never_writes_wal_or_reaches_model() {
    let fixture = Fixture::new();
    let mut runtime = start(&fixture, MemoryWitness::default());
    let admission = AdmissionFixture::new(&fixture);
    let mut effect = open_effect(&fixture);
    let first = input(/*sequence*/ 1, Digest32::ZERO);
    let mut signed = admission.sign(&first, /*nonce*/ 1);
    signed.signature[0] ^= 1;
    let mut model = FeatureControl::default();
    assert_eq!(
        runtime.tick_with_durable_ndu_snapshot(
            &mut InferenceControlModelPort::new(&mut model),
            &mut effect,
            admission.admission(first, &signed),
            || panic!("invalid signature reached live admission"),
            |_, _, _| panic!("invalid signature reached Control")
        ),
        Err(NeuronRuntimeError::InvalidInput)
    );
    assert_eq!(model.calls, 0);
    assert_eq!(
        effect.status(),
        NeuronEffectIntentStatusV1 {
            attempted_ticks: 0,
            durable_records: 0,
            unresolved_tick: None,
            poisoned: false,
        }
    );
    assert_eq!(checked(runtime.current_anchor()), None);
}
