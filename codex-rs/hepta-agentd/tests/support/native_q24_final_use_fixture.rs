//! Independent test issuer, real durable FinalUse state and real metrics WAL.
use std::collections::BTreeSet;
use std::fs::{File, OpenOptions};
use codex_hepta_contracts::{FinalUseAuthority, FinalUseGrant, FinalUseRevocations, SignedFinalUseGrant};
use codex_hepta_infer_worker_host::native_app_server::{NativeQ24EncoderPlanContextV1, NativeQ24EncoderRuntimeV1};
use codex_hepta_infer_worker_host::neuron_microbatch::{NeuronMicrobatchPlanV1, NeuronMicrobatchWorkerV1};
use codex_hepta_neuron::NeuronMetricsGroupCommitWriterV1;
use codex_hepta_types::{Digest32, Generation};
use ed25519_dalek::{Signer, SigningKey};
use crate::TestResult;
use crate::cell_support::{digest, id};
use crate::q24_publication::milliseconds;

pub struct Issuer {
    pub root: tempfile::TempDir,
    pub authority: FinalUseAuthority,
    pub worker: NeuronMicrobatchWorkerV1,
    pub generation: Generation,
    key: SigningKey,
}
impl Issuer {
    pub fn new(generation: Generation, authorized: bool) -> TestResult<Self> {
        let root = tempfile::tempdir()?;
        let key = SigningKey::from_bytes(&[91; 32]);
        let authority = FinalUseAuthority::open_state_dir(&root.path().join("authority"),
            "fixture.q24.issuer".into(), key.verifying_key().to_bytes(), FinalUseRevocations {
                authority_epoch: 1, revision: 1, revoked_grant_ids: BTreeSet::new(),
            })?;
        let file = OpenOptions::new().read(true).write(true).create_new(true)
            .open(root.path().join("metrics"))?;
        let metrics = NeuronMetricsGroupCommitWriterV1::open(file, digest("fixture:q24-physical-scope"), generation)?;
        let worker = if authorized {
            NeuronMicrobatchWorkerV1::new_authorized(id("worker:q24"), generation,
                digest("fixture:q24-physical-scope"), metrics, authority.clone())?
        } else {
            NeuronMicrobatchWorkerV1::new(id("worker:q24"), generation,
                digest("fixture:q24-physical-scope"), metrics)?
        };
        Ok(Self { root, authority, worker, generation, key })
    }

    pub fn signed(&self, plan: &NeuronMicrobatchPlanV1, expiry: u64) -> TestResult<SignedFinalUseGrant> {
        let grant = FinalUseGrant {
            schema_version: 1, signer_id: "fixture.q24.issuer".into(), authority_epoch: 1,
            grant_id: "fixture.q24.grant".into(), nonce: [92; 32], binding: plan.final_use_binding(),
            not_before_unix_ms: milliseconds()?.saturating_sub(/*rhs*/ 1000), expires_at_unix_ms: expiry,
        };
        let signature = self.key.sign(&grant.signing_bytes()?).to_bytes().to_vec();
        Ok(SignedFinalUseGrant { grant, signature })
    }

    pub fn resign(&self, signed: &mut SignedFinalUseGrant) -> TestResult<()> {
        signed.signature = self.key.sign(&signed.grant.signing_bytes()?).to_bytes().to_vec();
        Ok(())
    }

    pub fn readback(self, plan: Digest32, expected_sequence: u64) -> TestResult<()> {
        let Self { root, worker, generation, .. } = self;
        drop(worker);
        let file = OpenOptions::new().read(true).write(true).open(root.path().join("metrics"))?;
        let recovered = NeuronMetricsGroupCommitWriterV1::open(file, digest("fixture:q24-physical-scope"), generation)?;
        std::assert_eq!(recovered.recorded_sequence(), expected_sequence);
        std::assert_eq!(recovered.contains_recorded_plan(plan), expected_sequence > 0);
        Ok(())
    }
}

pub fn context(deadline: u64) -> NativeQ24EncoderPlanContextV1 {
    NativeQ24EncoderPlanContextV1 { worker_id: id("worker:q24"), reservation_id: id("reservation:q24"),
        scope_digest: digest("fixture:q24-physical-scope"), ndu_snapshot_digest: digest("fixture:q24-actual-ndu"),
        authority_epoch: 1, deadline_unix_ms: deadline }
}

pub fn runtime() -> TestResult<NativeQ24EncoderRuntimeV1> {
    // A test-only selected host pin computed independently from the actual
    // process image. Production must configure its protected expected image.
    let mut file = File::open("/proc/self/exe")?;
    let selected = Digest32::of_reader(&mut file, /*maximum_bytes*/ 2 * 1024 * 1024 * 1024)?;
    let actual = NativeQ24EncoderRuntimeV1::bootstrap(selected)?;
    std::assert_eq!(actual.executable_digest(), selected);
    assert!(NativeQ24EncoderRuntimeV1::bootstrap(Digest32::of_bytes(b"wrong image")).is_err());
    Ok(actual)
}
