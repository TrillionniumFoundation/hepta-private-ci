use super::super::CognitiveStore;
use super::super::CognitiveStoreError;
use super::super::LocalLeaseOutboxError;
use super::super::ProductionAuthorityToken;
use super::super::ProductionAuthorityVerifier;
use super::super::ProductionDurableWriter;
use super::super::Sha256Digest;
use super::*;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use std::cell::Cell;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use tempfile::TempDir;

fn owner() -> AgentId {
    AgentId::parse("00000000-0000-4000-8000-000000000000").unwrap()
}

fn authority() -> ProductionAuthorityLease {
    ProductionAuthorityLease::from_verified_parts(
        owner(),
        Sha256Digest::for_bytes(b"complete original grant bytes\0tail"),
        /*authority_epoch*/ 1,
        /*owner_epoch*/ 2,
        /*lease_expires_at_unix_seconds*/ u64::MAX,
        ProductionAuthorityToken::from_verified_bytes(b"original opaque token\xfftail".to_vec())
            .unwrap(),
    )
    .unwrap()
}

fn result(value: Result<(), ProductionWriterError>) -> Result<(), String> {
    value.map_err(|error| format!("{error:?}"))
}

fn different_agents() -> Vec<AgentId> {
    let original = owner();
    (0..36)
        .filter(|index| ![8, 13, 18, 23].contains(index))
        .map(|index| {
            let mut text = original.as_str().as_bytes().to_vec();
            text[index] = match index {
                14 => b'5',
                19 => b'b',
                _ => b'1',
            };
            AgentId::parse(String::from_utf8(text).unwrap()).unwrap()
        })
        .collect()
}

#[tokio::test]
async fn authority_native_matches_full_original_for_every_identity_position_and_u64_boundary() {
    let mut identities = vec![owner()];
    identities.extend(different_agents());
    let times = [
        0,
        1,
        2,
        (1_u64 << 63) - 1,
        1_u64 << 63,
        u64::MAX - 1,
        u64::MAX,
    ];
    for agent_id in identities {
        for now in times {
            for expiry in times {
                for token_present in [false, true] {
                    let mut lease = authority();
                    lease.lease_expires_at_unix_seconds = expiry;
                    // This method originally does not revalidate constructor epochs.
                    lease.authority_epoch = 0;
                    lease.owner_epoch = 0;
                    if !token_present {
                        lease.token = None;
                    }
                    let before = lease.clone();
                    crate::cognitive_test_support::with_lease_test_unix_seconds(now, async {
                        assert_eq!(
                            result(lease.validate_for_agent(&agent_id)),
                            result(lease.validate_for_agent_original(&agent_id)),
                        );
                    })
                    .await;
                    assert_eq!(lease, before);
                }
            }
        }
    }
}

#[test]
fn authority_native_keeps_clock_once_and_original_error_precedence() {
    let other = different_agents().remove(/*index*/ 0);
    for owner_matches in [false, true] {
        for clock_fails in [false, true] {
            for expired in [false, true] {
                for token_present in [false, true] {
                    let mut lease = authority();
                    lease.lease_expires_at_unix_seconds = if expired { 100 } else { 101 };
                    if !token_present {
                        lease.token = None;
                    }
                    let expected_agent = if owner_matches {
                        &lease.agent_id
                    } else {
                        &other
                    };
                    let clock_calls = Cell::new(/*value*/ 0);
                    let native_calls = Cell::new(/*value*/ 0);
                    let clock = || {
                        clock_calls.set(clock_calls.get() + 1);
                        if clock_fails {
                            Err(ProductionWriterError::Invalid(
                                "fixed original clock failure".to_string(),
                            ))
                        } else {
                            Ok(100)
                        }
                    };
                    let actual =
                        validate_with(&lease, expected_agent, clock, |source, output, work| {
                            native_calls.set(native_calls.get() + 1);
                            codex_utils_hia_native::production_authority_validation(
                                source, output, work,
                            )
                        });
                    let actual_clock_calls = clock_calls.get();
                    clock_calls.set(/*val*/ 0);
                    let expected =
                        lease.validate_for_agent_with_clock_original(expected_agent, clock);
                    assert_eq!(result(actual), result(expected));
                    assert_eq!(actual_clock_calls, clock_calls.get());
                    assert_eq!(actual_clock_calls, usize::from(owner_matches));
                    assert_eq!(
                        native_calls.get(),
                        1 + usize::from(owner_matches && !clock_fails)
                    );
                }
            }
        }
    }
    let lease = authority();
    let message = "original clock error object must not be rebuilt".to_string();
    let original_pointer = message.as_ptr();
    let actual = validate_with(
        &lease,
        &lease.agent_id,
        || Err(ProductionWriterError::Invalid(message)),
        codex_utils_hia_native::production_authority_validation,
    );
    let Err(ProductionWriterError::Invalid(message)) = actual else {
        panic!("original clock error variant must pass through");
    };
    assert_eq!(message.as_ptr(), original_pointer);
}

#[test]
fn authority_native_rejects_reply_faults_before_the_next_original_effect() {
    let mut lease = authority();
    // Missing token distinguishes a second-phase boundary error from an
    // incorrectly continued original token error.
    lease.token = None;
    for failed_phase in 1..=2 {
        for fault in 0..6 {
            let clock_calls = Cell::new(/*value*/ 0);
            let native_calls = Cell::new(/*value*/ 0);
            let before = lease.clone();
            let actual = validate_with(
                &lease,
                &lease.agent_id,
                || {
                    clock_calls.set(clock_calls.get() + 1);
                    Ok(100)
                },
                |source, output, work| {
                    native_calls.set(native_calls.get() + 1);
                    if native_calls.get() == failed_phase && fault == 0 {
                        return Err(NativeAbiError::InvalidRequest);
                    }
                    let length = codex_utils_hia_native::production_authority_validation(
                        source, output, work,
                    )?;
                    if native_calls.get() == failed_phase {
                        match fault {
                            1 => return Ok(length - 1),
                            2 => output[103] ^= 1,
                            3 => output[104..112].copy_from_slice(&u64::MAX.to_le_bytes()),
                            4 => {
                                let wrong_phase_success =
                                    if failed_phase == 1 { 2_u64 } else { 1_u64 };
                                output[104..112]
                                    .copy_from_slice(&wrong_phase_success.to_le_bytes());
                            }
                            5 => {
                                let wrong_phase_error =
                                    if failed_phase == 1 { 17_u64 } else { 16_u64 };
                                output[104..112].copy_from_slice(&wrong_phase_error.to_le_bytes());
                            }
                            _ => unreachable!(),
                        }
                    }
                    Ok(length)
                },
            );
            assert!(matches!(
                actual,
                Err(ProductionWriterError::Local(LocalLeaseOutboxError::Store(
                    CognitiveStoreError::NativeBoundary(_)
                )))
            ));
            assert_eq!(clock_calls.get(), failed_phase - 1);
            assert_eq!(native_calls.get(), failed_phase);
            assert_eq!(lease, before);
        }
    }
}

struct Verifier {
    calls: AtomicUsize,
    reject: AtomicBool,
}

impl ProductionAuthorityVerifier for Verifier {
    fn verify(&self, _: &ProductionAuthorityLease, _: &AgentId) -> Result<(), String> {
        self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
        if self.reject.load(Ordering::SeqCst) {
            Err("independent external verifier refusal".to_string())
        } else {
            Ok(())
        }
    }
}

#[tokio::test]
async fn authority_native_real_factory_and_live_writer_keep_opposite_verifier_order() {
    crate::cognitive_test_support::with_lease_test_unix_seconds(/*seconds*/ 100, async {
        let temp = TempDir::new().unwrap();
        let fleet_path = temp.path().join("fleet");
        std::fs::create_dir_all(&fleet_path).unwrap();
        let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize().unwrap()).unwrap();
        let store = CognitiveStore::open(&fleet.layout().agent(&owner()))
            .await
            .unwrap();
        let lease_id = "production:authority-validation:actual-writer";
        let before = store.inspect_local_lease_head(lease_id).await.unwrap();
        let verifier = Arc::new(Verifier {
            calls: AtomicUsize::new(/*v*/ 0),
            reject: AtomicBool::new(/*v*/ true),
        });
        let mut bad = authority();
        bad.agent_id = different_agents().remove(/*index*/ 0);
        bad.lease_expires_at_unix_seconds = 0;
        bad.token = None;
        let refused = ProductionDurableWriter::open(
            store.clone(),
            bad.clone(),
            verifier.as_ref(),
            lease_id,
            /*generation*/ 1,
        )
        .await;
        assert!(
            matches!(refused, Err(ProductionWriterError::AuthorityRejected(message))
            if message == "independent external verifier refusal")
        );
        assert_eq!(verifier.calls.load(Ordering::SeqCst), 1);
        assert_eq!(
            store.inspect_local_lease_head(lease_id).await.unwrap(),
            before
        );
        verifier.reject.store(/*val*/ false, Ordering::SeqCst);
        let mismatched = ProductionDurableWriter::open(
            store.clone(),
            bad,
            verifier.as_ref(),
            lease_id,
            /*generation*/ 1,
        )
        .await;
        assert!(
            matches!(mismatched, Err(ProductionWriterError::AuthorityAgentMismatch(agent))
            if agent == owner())
        );
        assert_eq!(verifier.calls.load(Ordering::SeqCst), 2);
        assert_eq!(
            store.inspect_local_lease_head(lease_id).await.unwrap(),
            before
        );

        let retained: Arc<dyn ProductionAuthorityVerifier> = verifier.clone();
        let mut persisted_authority = authority();
        // The live store persists this setup deadline as a SQLite INTEGER.
        persisted_authority.lease_expires_at_unix_seconds = i64::MAX as u64;
        let mut writer = ProductionDurableWriter::open_with_live_verifier(
            store.clone(),
            persisted_authority,
            retained,
            lease_id,
            /*generation*/ 1,
        )
        .await
        .unwrap();
        let acquired = store.inspect_local_lease_head(lease_id).await.unwrap();
        let valid = writer.authority.clone();
        let calls = verifier.calls.load(Ordering::SeqCst);
        verifier.reject.store(/*val*/ true, Ordering::SeqCst);
        writer.authority.agent_id = different_agents().remove(/*index*/ 0);
        writer.authority.lease_expires_at_unix_seconds = 0;
        writer.authority.token = None;
        assert!(matches!(writer.verify_current_authority().await,
            Err(ProductionWriterError::AuthorityAgentMismatch(agent)) if agent == owner()));
        writer.authority.agent_id = owner();
        assert!(matches!(
            writer.verify_current_authority().await,
            Err(ProductionWriterError::AuthorityExpired { deadline: 0 })
        ));
        writer.authority.lease_expires_at_unix_seconds = u64::MAX;
        assert!(matches!(writer.verify_current_authority().await,
            Err(ProductionWriterError::AuthorityRejected(message))
                if message == "deserialized authority lease has no opaque token"));
        assert_eq!(verifier.calls.load(Ordering::SeqCst), calls);
        writer.authority = valid;
        assert!(matches!(writer.verify_current_authority().await,
            Err(ProductionWriterError::AuthorityRejected(message))
                if message == "independent external verifier refusal"));
        assert_eq!(verifier.calls.load(Ordering::SeqCst), calls + 1);
        assert_eq!(
            store.inspect_local_lease_head(lease_id).await.unwrap(),
            acquired
        );
        verifier.reject.store(/*val*/ false, Ordering::SeqCst);
        writer.verify_current_authority().await.unwrap();
        assert_eq!(
            store.inspect_local_lease_head(lease_id).await.unwrap(),
            acquired
        );
    })
    .await;
}
