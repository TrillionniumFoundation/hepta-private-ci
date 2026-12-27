use super::*;
use crate::LocalLeaseState;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use std::cell::Cell;
use tempfile::TempDir;

#[path = "production_lease_head_reference.rs"]
mod reference;

const LEASE: &str = "production:lease-head:完整-reference";

struct Allow;
impl ProductionAuthorityVerifier for Allow {
    fn verify(&self, _: &ProductionAuthorityLease, _: &AgentId) -> Result<(), String> {
        Ok(())
    }
}

struct Deny;
impl ProductionAuthorityVerifier for Deny {
    fn verify(&self, _: &ProductionAuthorityLease, _: &AgentId) -> Result<(), String> {
        Err("fixed verifier refusal".to_string())
    }
}

async fn store(temp: &TempDir) -> CognitiveStore {
    let root = temp.path().join("fleet");
    std::fs::create_dir_all(&root).unwrap();
    let fleet = HeptaFleetRoot::parse(root.canonicalize().unwrap()).unwrap();
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2cde").unwrap();
    CognitiveStore::open(&fleet.layout().agent(&owner))
        .await
        .unwrap()
}

fn authority(owner: AgentId, owner_epoch: u64, expiry: u64) -> ProductionAuthorityLease {
    let grant = format!("independent complete grant/{owner_epoch}");
    ProductionAuthorityLease::from_verified_parts(
        owner,
        Sha256Digest::for_bytes(grant.as_bytes()),
        /*authority_epoch*/ 9,
        owner_epoch,
        expiry,
        ProductionAuthorityToken::from_verified_bytes(b"opaque independent token".to_vec())
            .unwrap(),
    )
    .unwrap()
}

#[tokio::test]
async fn production_factory_original_validation_and_stale_before_lock_order_remain() {
    let temp = TempDir::new().unwrap();
    let store = store(&temp).await;
    let auth = authority(
        store.owner_agent_id().clone(),
        /*owner_epoch*/ 4,
        now_unix_seconds().unwrap() + 3600,
    );
    let calls = Cell::new(/*value*/ 0);
    let before = store.inspect_local_lease_head(LEASE).await.unwrap();
    let mut denied = auth.clone();
    denied.agent_id = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2cff").unwrap();
    denied.lease_expires_at_unix_seconds = 0;
    denied.token = None;
    for (lease_id, authority) in [("", denied.clone()), (LEASE, denied)] {
        let actual = open_with(
            store.clone(),
            authority.clone(),
            &Deny,
            lease_id,
            /*generation*/ 1,
            |_, _, _| {
                calls.set(calls.get() + 1);
                Err(NativeAbiError::InvalidRequest)
            },
        )
        .await;
        let expected = ProductionDurableWriter::open_original(
            store.clone(),
            authority,
            &Deny,
            lease_id,
            /*generation*/ 1,
        )
        .await;
        assert_eq!(result(actual).unwrap_err(), result(expected).unwrap_err());
        assert_eq!(calls.get(), 0);
        assert_eq!(store.inspect_local_lease_head(LEASE).await.unwrap(), before);
    }
    let mut no_token = auth.clone();
    no_token.token = None;
    let mut expired = no_token.clone();
    expired.lease_expires_at_unix_seconds = 0;
    let mut different_owner = expired.clone();
    different_owner.agent_id = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2cff").unwrap();
    for authority in [different_owner, expired, no_token] {
        let actual = open_with(
            store.clone(),
            authority.clone(),
            &Allow,
            LEASE,
            /*generation*/ 1,
            |_, _, _| {
                calls.set(calls.get() + 1);
                Err(NativeAbiError::InvalidRequest)
            },
        )
        .await;
        let expected = ProductionDurableWriter::open_original(
            store.clone(),
            authority,
            &Allow,
            LEASE,
            /*generation*/ 1,
        )
        .await;
        assert_eq!(result(actual).unwrap_err(), result(expected).unwrap_err());
        assert_eq!(calls.get(), 0);
        assert_eq!(store.inspect_local_lease_head(LEASE).await.unwrap(), before);
    }
    let live = ProductionDurableWriter::open(
        store.clone(),
        auth.clone(),
        &Allow,
        LEASE,
        /*generation*/ 1,
    )
    .await
    .unwrap();
    let before = store.inspect_local_lease_head(LEASE).await.unwrap();
    let mut different_grant = auth.clone();
    different_grant.grant_digest = Sha256Digest::for_bytes(b"different full signed grant");
    for candidate in [different_grant, auth] {
        let actual = ProductionDurableWriter::open(
            store.clone(),
            candidate.clone(),
            &Allow,
            LEASE,
            /*generation*/ 1,
        )
        .await;
        let expected = ProductionDurableWriter::open_original(
            store.clone(),
            candidate,
            &Allow,
            LEASE,
            /*generation*/ 1,
        )
        .await;
        assert_eq!(result(actual).unwrap_err(), result(expected).unwrap_err());
        assert_eq!(store.inspect_local_lease_head(LEASE).await.unwrap(), before);
    }
    drop(live);
}

#[tokio::test]
async fn production_factory_late_native_rejection_keeps_original_head_and_releases_lock() {
    let temp = TempDir::new().unwrap();
    let store = store(&temp).await;
    let auth = authority(
        store.owner_agent_id().clone(),
        /*owner_epoch*/ 4,
        now_unix_seconds().unwrap() + 3600,
    );
    let before = store.inspect_local_lease_head(LEASE).await.unwrap();
    for fault in 0..6 {
        let calls = Cell::new(/*value*/ 0);
        let observed = open_with(
            store.clone(),
            auth.clone(),
            &Allow,
            LEASE,
            /*generation*/ 1,
            |source, output, workspace| {
                calls.set(calls.get() + 1);
                let status =
                    codex_utils_hia_native::production_lease_head(source, output, workspace)?;
                if calls.get() == 1 {
                    return Ok(status);
                }
                match fault {
                    0 => return Err(NativeAbiError::InvalidRequest),
                    1 => return Ok(status - 1),
                    2 => output[32] ^= 1,
                    3 => output[256..264].copy_from_slice(&1_u64.to_le_bytes()),
                    4 => output[256..264].copy_from_slice(&4_u64.to_le_bytes()),
                    5 => output[256..264].copy_from_slice(&16_u64.to_le_bytes()),
                    _ => unreachable!(),
                }
                Ok(status)
            },
        )
        .await;
        assert!(matches!(
            observed,
            Err(ProductionWriterError::Local(LocalLeaseOutboxError::Store(
                CognitiveStoreError::NativeBoundary(_)
            )))
        ));
        assert_eq!(calls.get(), 2);
        assert_eq!(store.inspect_local_lease_head(LEASE).await.unwrap(), before);
    }
    let opened = ProductionDurableWriter::open(store, auth, &Allow, LEASE, /*generation*/ 1)
        .await
        .unwrap();
    assert_eq!(opened.lease.head_witness().await.unwrap().lease_sequence, 1);
}

fn result<T>(value: Result<T, ProductionWriterError>) -> Result<T, String> {
    value.map_err(|error| format!("{error:?}"))
}

fn fixed_decision(
    phase: Phase,
    inspection: &LocalLeaseHeadInspection,
    generation: u64,
    fencing_token: &str,
    binding: (u64, u64, u64),
) -> Result<Action, ProductionWriterError> {
    // Original active predicate and locked arm order. No native code or wire
    // words participate in this expected result. The complete original async
    // factory is independently compiled in `reference` for the database tests.
    if phase == Phase::Preflight {
        if let (LocalLeaseHeadDisposition::Active, Some(head)) =
            (inspection.disposition, inspection.head.as_ref())
            && (head.generation != generation
                || head.fencing_token != fencing_token
                || head.authority_epoch != Some(binding.0)
                || head.owner_epoch != Some(binding.1)
                || head.lease_expires_at_unix_seconds != Some(binding.2))
        {
            return Err(ProductionWriterError::StaleReceipt);
        }
        return Ok(Action::Proceed);
    }
    match (inspection.disposition, inspection.head.as_ref()) {
        (LocalLeaseHeadDisposition::Missing, None) => Ok(Action::Acquire),
        (LocalLeaseHeadDisposition::Active, Some(head)) => {
            if head.generation != generation
                || head.fencing_token != fencing_token
                || head.authority_epoch != Some(binding.0)
                || head.owner_epoch != Some(binding.1)
                || head.lease_expires_at_unix_seconds != Some(binding.2)
            {
                return Err(ProductionWriterError::StaleReceipt);
            }
            Ok(Action::Reopen)
        }
        (LocalLeaseHeadDisposition::ExpiredActive, Some(head)) => {
            let _ = head
                .authority_epoch
                .ok_or(ProductionWriterError::StaleReceipt)?;
            let _ = head
                .owner_epoch
                .ok_or(ProductionWriterError::StaleReceipt)?;
            let _ = head
                .lease_expires_at_unix_seconds
                .ok_or(ProductionWriterError::StaleReceipt)?;
            Ok(Action::ExpireThenAcquire)
        }
        (LocalLeaseHeadDisposition::Released | LocalLeaseHeadDisposition::RolledBack, Some(_)) => {
            Ok(Action::AcquireAfter)
        }
        _ => Err(ProductionWriterError::StaleReceipt),
    }
}

#[test]
fn production_lease_head_wide_fields_and_complete_witness_match_original() {
    let expected_fence = Sha256Digest::for_bytes(b"fixed full fence")
        .as_str()
        .to_string();
    let mut differing_last = expected_fence.clone();
    differing_last.pop();
    differing_last.push('x');
    let fences = [
        String::new(),
        expected_fence[..63].to_string(),
        expected_fence.clone(),
        differing_last,
        format!("{expected_fence}x"),
        "完整".repeat(/*n*/ 100),
        format!(
            "{expected_fence}{}",
            "long unchanged suffix".repeat(/*n*/ 1024)
        ),
    ];
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2cde").unwrap();
    for phase in [Phase::Preflight, Phase::Locked] {
        for disposition in [
            LocalLeaseHeadDisposition::Missing,
            LocalLeaseHeadDisposition::Active,
            LocalLeaseHeadDisposition::ExpiredActive,
            LocalLeaseHeadDisposition::Released,
            LocalLeaseHeadDisposition::RolledBack,
        ] {
            for generation in [0, 1, i64::MAX as u64, u64::MAX] {
                for flags in 0_u8..8 {
                    for fence in &fences {
                        let head = LocalLease {
                            lease_id: LEASE.to_string(),
                            lease_sequence: u64::MAX,
                            owner_agent_id: owner.clone(),
                            generation,
                            fencing_token: fence.clone(),
                            state: LocalLeaseState::Active,
                            authority_epoch: (flags & 1 != 0).then_some(u64::MAX),
                            owner_epoch: (flags & 2 != 0).then_some(u64::MAX - 1),
                            lease_expires_at_unix_seconds: (flags & 4 != 0).then_some(u64::MAX - 2),
                            previous_sha256: Sha256Digest::for_bytes(b"complete previous"),
                            lease_sha256: Sha256Digest::for_bytes(b"complete head"),
                        };
                        for head in [None, Some(head)] {
                            let inspection = LocalLeaseHeadInspection {
                                lease_id: LEASE.to_string(),
                                head,
                                disposition,
                            };
                            let before = inspection.clone();
                            let binding = (u64::MAX, u64::MAX - 1, u64::MAX - 2);
                            let high_bit = 1_u64 << 63;
                            for (desired_generation, desired_binding) in [
                                (generation, binding),
                                (generation ^ high_bit, binding),
                                (generation, (binding.0 ^ high_bit, binding.1, binding.2)),
                                (generation, (binding.0, binding.1 ^ high_bit, binding.2)),
                                (generation, (binding.0, binding.1, binding.2 ^ high_bit)),
                            ] {
                                let expected = result(fixed_decision(
                                    phase,
                                    &inspection,
                                    desired_generation,
                                    &expected_fence,
                                    desired_binding,
                                ));
                                let actual = result(decide(
                                    phase,
                                    &inspection,
                                    desired_generation,
                                    &expected_fence,
                                    desired_binding,
                                    &mut codex_utils_hia_native::production_lease_head,
                                ));
                                assert_eq!(actual, expected);
                            }
                            assert_eq!(inspection, before);
                        }
                    }
                }
            }
        }
    }
    // Mutate only the action of a complete real HIA reply. These are concrete
    // return edges absent from the frozen Core CFG, including business-error
    // substitution on unconditional-success arms and Option-less success.
    for (phase, disposition, present, missing_option, forged_code) in [
        (
            Phase::Preflight,
            LocalLeaseHeadDisposition::Missing,
            false,
            0,
            16_u64,
        ),
        (
            Phase::Preflight,
            LocalLeaseHeadDisposition::Missing,
            true,
            0,
            16,
        ),
        (
            Phase::Preflight,
            LocalLeaseHeadDisposition::Active,
            false,
            0,
            16,
        ),
        (
            Phase::Preflight,
            LocalLeaseHeadDisposition::ExpiredActive,
            true,
            0,
            16,
        ),
        (
            Phase::Preflight,
            LocalLeaseHeadDisposition::Released,
            true,
            0,
            16,
        ),
        (
            Phase::Preflight,
            LocalLeaseHeadDisposition::RolledBack,
            true,
            0,
            16,
        ),
        (
            Phase::Locked,
            LocalLeaseHeadDisposition::Missing,
            false,
            0,
            16,
        ),
        (
            Phase::Locked,
            LocalLeaseHeadDisposition::Released,
            true,
            0,
            16,
        ),
        (
            Phase::Locked,
            LocalLeaseHeadDisposition::RolledBack,
            true,
            0,
            16,
        ),
        (
            Phase::Locked,
            LocalLeaseHeadDisposition::ExpiredActive,
            true,
            0,
            16,
        ),
        (
            Phase::Preflight,
            LocalLeaseHeadDisposition::Active,
            true,
            1,
            1,
        ),
        (
            Phase::Preflight,
            LocalLeaseHeadDisposition::Active,
            true,
            2,
            1,
        ),
        (
            Phase::Preflight,
            LocalLeaseHeadDisposition::Active,
            true,
            3,
            1,
        ),
        (Phase::Locked, LocalLeaseHeadDisposition::Active, true, 1, 3),
        (Phase::Locked, LocalLeaseHeadDisposition::Active, true, 2, 3),
        (Phase::Locked, LocalLeaseHeadDisposition::Active, true, 3, 3),
        (
            Phase::Locked,
            LocalLeaseHeadDisposition::ExpiredActive,
            true,
            1,
            4,
        ),
        (
            Phase::Locked,
            LocalLeaseHeadDisposition::ExpiredActive,
            true,
            2,
            4,
        ),
        (
            Phase::Locked,
            LocalLeaseHeadDisposition::ExpiredActive,
            true,
            3,
            4,
        ),
    ] {
        let mut head = LocalLease {
            lease_id: LEASE.to_string(),
            lease_sequence: 1,
            owner_agent_id: owner.clone(),
            generation: 1,
            fencing_token: expected_fence.clone(),
            state: LocalLeaseState::Active,
            authority_epoch: Some(9),
            owner_epoch: Some(4),
            lease_expires_at_unix_seconds: Some(100),
            previous_sha256: Sha256Digest::for_bytes(b"reply edge previous"),
            lease_sha256: Sha256Digest::for_bytes(b"reply edge head"),
        };
        match missing_option {
            0 => {}
            1 => head.authority_epoch = None,
            2 => head.owner_epoch = None,
            3 => head.lease_expires_at_unix_seconds = None,
            _ => unreachable!(),
        }
        let inspection = LocalLeaseHeadInspection {
            lease_id: LEASE.to_string(),
            head: present.then_some(head),
            disposition,
        };
        let before = inspection.clone();
        let observed = decide(
            phase,
            &inspection,
            /*generation*/ 1,
            &expected_fence,
            (9, 4, 100),
            &mut |source, output, workspace| {
                let status =
                    codex_utils_hia_native::production_lease_head(source, output, workspace)?;
                output[256..264].copy_from_slice(&forged_code.to_le_bytes());
                Ok(status)
            },
        );
        assert!(matches!(
            observed,
            Err(ProductionWriterError::Local(LocalLeaseOutboxError::Store(
                CognitiveStoreError::NativeBoundary(_)
            )))
        ));
        assert_eq!(inspection, before);
    }
}

#[tokio::test]
async fn production_factory_hia_matches_original_reopen_and_expired_takeover() {
    let native_root = TempDir::new().unwrap();
    let original_root = TempDir::new().unwrap();
    let native_store = store(&native_root).await;
    let original_store = store(&original_root).await;
    let now = now_unix_seconds().unwrap();
    crate::cognitive_test_support::with_lease_test_unix_seconds(now, async {
        let auth = authority(
            native_store.owner_agent_id().clone(),
            /*owner_epoch*/ 4,
            now + 20,
        );
        let native = ProductionDurableWriter::open(
            native_store.clone(),
            auth.clone(),
            &Allow,
            LEASE,
            /*generation*/ 1,
        )
        .await
        .unwrap();
        let original = ProductionDurableWriter::open_original(
            original_store.clone(),
            auth.clone(),
            &Allow,
            LEASE,
            /*generation*/ 1,
        )
        .await
        .unwrap();
        assert_eq!(
            native.lease.head_witness().await.unwrap(),
            original.lease.head_witness().await.unwrap()
        );
        assert_eq!(
            native
                .admit("occurrence:完整", "memory.write", "{\"payload\":\"完整\"}")
                .await
                .unwrap(),
            original
                .admit("occurrence:完整", "memory.write", "{\"payload\":\"完整\"}")
                .await
                .unwrap()
        );
        drop(native);
        drop(original);
        let native = ProductionDurableWriter::open(
            native_store.clone(),
            auth.clone(),
            &Allow,
            LEASE,
            /*generation*/ 1,
        )
        .await
        .unwrap();
        let original = ProductionDurableWriter::open_original(
            original_store.clone(),
            auth,
            &Allow,
            LEASE,
            /*generation*/ 1,
        )
        .await
        .unwrap();
        assert_eq!(
            native
                .admit("occurrence:完整", "memory.write", "{\"payload\":\"完整\"}")
                .await
                .unwrap(),
            original
                .admit("occurrence:完整", "memory.write", "{\"payload\":\"完整\"}")
                .await
                .unwrap()
        );
        assert_eq!(
            native
                .mark_indeterminate("occurrence:完整", "ack-lost")
                .await
                .unwrap(),
            original
                .mark_indeterminate("occurrence:完整", "ack-lost")
                .await
                .unwrap()
        );
        drop(native);
        drop(original);
        crate::cognitive_test_support::advance_lease_test_unix_seconds_to(now + 20);
        let successor = authority(
            native_store.owner_agent_id().clone(),
            /*owner_epoch*/ 5,
            now + 3600,
        );
        let native = ProductionDurableWriter::open(
            native_store.clone(),
            successor.clone(),
            &Allow,
            LEASE,
            /*generation*/ 2,
        )
        .await
        .unwrap();
        let original = ProductionDurableWriter::open_original(
            original_store.clone(),
            successor,
            &Allow,
            LEASE,
            /*generation*/ 2,
        )
        .await
        .unwrap();
        assert_eq!(
            native.lease.head_witness().await.unwrap(),
            original.lease.head_witness().await.unwrap()
        );
        assert_eq!(
            native.lease.snapshot_counts().await.unwrap(),
            original.lease.snapshot_counts().await.unwrap()
        );
        assert_eq!(
            native_store.inspect_local_lease_head(LEASE).await.unwrap(),
            original_store
                .inspect_local_lease_head(LEASE)
                .await
                .unwrap()
        );
        assert_eq!(
            native
                .reconcile("occurrence:完整", LocalReconcileOutcome::StillIndeterminate)
                .await
                .unwrap(),
            original
                .reconcile("occurrence:完整", LocalReconcileOutcome::StillIndeterminate)
                .await
                .unwrap()
        );
    })
    .await;
}
