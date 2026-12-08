use std::collections::BTreeSet;
use std::sync::Arc;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseError;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use pretty_assertions::assert_eq;

use super::final_use_forward::with_final_use_forward;
use super::*;

struct Clock(AtomicU64);
impl AuthorityClock for Clock {
    fn now_unix_ms(&self) -> std::result::Result<u64, AuthorityTrustError> {
        Ok(self.0.load(Ordering::SeqCst))
    }
}

fn initial() -> FinalUseRevocations {
    FinalUseRevocations {
        authority_epoch: 1,
        revision: 1,
        revoked_grant_ids: BTreeSet::new(),
    }
}

struct Fixture {
    root: tempfile::TempDir,
    key: SigningKey,
    clock: Arc<Clock>,
    signed: SignedFinalUseGrant,
}

impl Fixture {
    fn new() -> Result<Self> {
        let root = tempfile::tempdir()?;
        let mut bytes = [0_u8; 32];
        File::open("/dev/urandom")?.read_exact(&mut bytes)?;
        let key = SigningKey::from_bytes(&bytes);
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "test:issuer".to_string(),
            authority_epoch: 1,
            grant_id: "test:one".to_string(),
            nonce: [1; 32],
            binding: FinalUseBinding {
                subject_id: "test:cell".to_string(),
                destination_id: "test:forward".to_string(),
                request_sha256: [2; 32],
                scope_sha256: [3; 32],
                payload_sha256: [4; 32],
            },
            not_before_unix_ms: 10,
            expires_at_unix_ms: 30,
        };
        let signature = key.sign(&grant.signing_bytes()?).to_bytes().to_vec();
        Ok(Self {
            root,
            key,
            clock: Arc::new(Clock(AtomicU64::new(20))),
            signed: SignedFinalUseGrant { grant, signature },
        })
    }

    fn open(&self) -> Result<FinalUseAuthority> {
        Ok(FinalUseAuthority::open_state_dir_with_clock(
            &self.root.path().join("authority"),
            "test:issuer".to_string(),
            self.key.verifying_key().to_bytes(),
            initial(),
            self.clock.clone(),
        )?)
    }
}

#[test]
fn guard_covers_actual_cell_forward_and_all_output_checks() -> Result<()> {
    let fixture = Fixture::new()?;
    let authority = fixture.open()?;
    let q = 1_i64 << 24;
    let expected = HeadLearningContractV1 {
        encoder_digest: digest("test:encoder"),
        feature_schema_digest: digest("features"),
        normalization_digest: digest("normalization"),
        target_units_digest: digest("units"),
        objective_digest: digest("objective"),
        prior_digest: digest("prior"),
        generation: Generation::new(1)?,
        feature_width: 1,
        action_ids: vec![id("left")?, id("right")?],
    };
    let cell = id("test:cell")?;
    let head = numerical_head(&json!({"cell_id":cell.as_str(),"generation":1,
        "encoder_digest":expected.encoder_digest.to_string(),"input_width":1,"action_width":2,
        "weights_q24":[q,-q,0,0],"bias_q24":[0,0,0,q],"abstain_threshold_q24":2*q}))?;
    let cases = vec![
        json!({"features_q24":[q/2],"expected_action_logits_q24":[q/2,-q/2],
        "expected_value_q24":0,"expected_uncertainty_q24":q,"expected_abstain":false}),
    ];
    let mut next = initial();
    next.revision = 2;
    next.revoked_grant_ids
        .insert(fixture.signed.grant.grant_id.clone());
    let outputs = with_final_use_forward(
        &authority,
        &fixture.signed,
        &fixture.signed.grant.binding,
        || {
            let clone = authority.clone();
            let update = next.clone();
            let result = std::thread::spawn(move || clone.update_revocations(update)).join();
            assert_eq!(
                result.expect("revocation thread"),
                Err(FinalUseError::DispatchInProgress)
            );
            let output = evaluate_cases(&expected, &head, &cell, &cases);
            assert_eq!(
                authority.update_revocations(next.clone()),
                Err(FinalUseError::DispatchInProgress)
            );
            output
        },
    )??;
    assert_eq!(
        outputs,
        vec![json!({"case":0,"action_logits_q24":[q/2,-q/2],
        "value_q24":0,"uncertainty_q24":q,"abstain":false})]
    );
    assert_eq!(authority.update_revocations(next), Ok(()));
    Ok(())
}

#[test]
fn expired_revoked_and_changed_request_never_enter_consumer() -> Result<()> {
    let fixture = Fixture::new()?;
    let authority = fixture.open()?;
    let mut calls = 0;
    let mut wrong = fixture.signed.grant.binding.clone();
    wrong.request_sha256[0] ^= 1;
    assert_eq!(
        with_final_use_forward(&authority, &fixture.signed, &wrong, || calls += 1),
        Err(FinalUseError::BindingMismatch)
    );
    fixture.clock.0.store(30, Ordering::SeqCst);
    assert_eq!(
        with_final_use_forward(
            &authority,
            &fixture.signed,
            &fixture.signed.grant.binding,
            || calls += 1
        ),
        Err(FinalUseError::Expired)
    );
    fixture.clock.0.store(20, Ordering::SeqCst);
    let mut next = initial();
    next.revision = 2;
    next.revoked_grant_ids
        .insert(fixture.signed.grant.grant_id.clone());
    authority.update_revocations(next)?;
    assert_eq!(
        with_final_use_forward(
            &authority,
            &fixture.signed,
            &fixture.signed.grant.binding,
            || calls += 1
        ),
        Err(FinalUseError::Revoked)
    );
    assert_eq!(calls, 0);
    Ok(())
}

#[test]
fn unwind_releases_fence_and_keeps_nonce_consumed() -> Result<()> {
    let fixture = Fixture::new()?;
    let authority = fixture.open()?;
    let panic = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        let _ = with_final_use_forward(
            &authority,
            &fixture.signed,
            &fixture.signed.grant.binding,
            || panic!("qualification failure during forward"),
        );
    }));
    assert!(panic.is_err());
    let mut next = initial();
    next.revision = 2;
    assert_eq!(authority.update_revocations(next), Ok(()));
    assert_eq!(
        with_final_use_forward(
            &authority,
            &fixture.signed,
            &fixture.signed.grant.binding,
            || panic!("replayed after unwind")
        ),
        Err(FinalUseError::AlreadyClaimed)
    );
    Ok(())
}

#[test]
fn reopen_does_not_replay_successful_forward() -> Result<()> {
    let fixture = Fixture::new()?;
    let authority = fixture.open()?;
    assert_eq!(
        with_final_use_forward(
            &authority,
            &fixture.signed,
            &fixture.signed.grant.binding,
            || 17
        ),
        Ok(17)
    );
    drop(authority);
    let reopened = fixture.open()?;
    assert_eq!(
        with_final_use_forward(
            &reopened,
            &fixture.signed,
            &fixture.signed.grant.binding,
            || 18
        ),
        Err(FinalUseError::AlreadyClaimed)
    );
    Ok(())
}
