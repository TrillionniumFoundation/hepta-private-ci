use std::process::Command;

use codex_hepta_contracts::Sha256Digest;
use codex_utils_hia_native::NativeAbiError;
use codex_utils_hia_native::NativeBuffer;
use pretty_assertions::assert_eq;

use super::Action;
use super::CHUNK_BYTES;
use super::Domain;
use super::HEADER_BYTES;
use super::MAX_SOURCE_BYTES;
use super::Session;
use super::WORKSPACE_BYTES;
use super::memo;
use crate::CognitiveStoreError;
use crate::cognitive_kg_store::input_heads_digest as original_input;

const MEMO_BYTES: usize = 100_664_480;
const CHILD_ENV: &str = "HIA_MEMORY_PROJECTION_MEMO_CONTROL_CHILD";

fn begin(lease: memo::Lease, rows: usize) -> Session {
    Session::start_with_owner(Domain::Heads, rows, 0, CHUNK_BYTES, || Ok(Some(lease)))
        .expect("original typed session on exclusive HIA state")
}

fn complete(mut session: Session) -> (memo::Lease, Sha256Digest, [u64; 8]) {
    if session.packet.len() != HEADER_BYTES {
        session
            .exchange(Action::Chunk)
            .expect("complete typed chunk");
    }
    session
        .exchange(Action::Finish)
        .expect("complete HIA frame");
    let bytes: [u8; 32] = session.reply[112..144].try_into().expect("full digest");
    let mut lease = session.memo.take().expect("actual memo lease");
    let stats = lease.statistics().expect("HIA-owned exact statistics");
    lease.release().expect("HIA clears only the active session");
    lease.rearm().expect("released state admits a new session");
    (lease, Sha256Digest::from_sha256_output(bytes.into()), stats)
}

fn empty(lease: memo::Lease, scope: &str) -> (memo::Lease, [u64; 8]) {
    let mut session = begin(lease, 0);
    session.text(scope).expect("complete scope");
    let (lease, digest, stats) = complete(session);
    assert_eq!(digest, original_input(scope, &[]));
    (lease, stats)
}

fn child(mode: &str) {
    let module = module_path!()
        .split_once("::")
        .expect("crate-qualified module")
        .1;
    let name = format!("{module}::fresh_processes_are_cold_and_release_failure_stays_failed");
    let output = Command::new(std::env::current_exe().expect("current original test binary"))
        .args(["--exact", &name, "--test-threads", "1"])
        .env(CHILD_ENV, mode)
        .output()
        .expect("same test binary child");
    assert!(output.status.success(), "{output:?}");
    let stdout = String::from_utf8(output.stdout).expect("test harness UTF-8");
    assert!(stdout.contains("1 passed; 0 failed"), "{stdout}");
}

#[test]
fn full_frame_keys_and_warm_values_match_the_original_rust_digest() {
    let mut lease = memo::Lease::acquire_exclusive(true).expect("exclusive HIA owner");
    let scope = format!("{}汉\0tail", "x".repeat(MAX_SOURCE_BYTES + 257));
    let (next, cold) = empty(lease, &scope);
    lease = next;
    let (next, warm) = empty(lease, &scope);
    lease = next;
    assert_eq!((cold[4], cold[5], warm[4], warm[5]), (0, 1, 1, 1));
    for position in [0, scope.len() / 2, scope.len() - 1] {
        let mut bytes = scope.as_bytes().to_vec();
        bytes[position] = if bytes[position] == b'x' { b'z' } else { b'q' };
        let changed = String::from_utf8(bytes).expect("ASCII mutation remains complete UTF-8");
        let (next, before) = empty(lease, &changed);
        lease = next;
        let (next, after) = empty(lease, &changed);
        lease = next;
        assert_eq!(after[4], before[4] + 1);
        assert_eq!(after[5], before[5]);
    }
    let (lifecycle, extent) = lease.lifecycle();
    assert_eq!(extent, MEMO_BYTES);
    assert_eq!(lifecycle[0], 1);
    assert!(lifecycle[1] >= 2 && lifecycle[2] >= 1 && lifecycle[3] >= 8);
}

#[test]
fn fifo_eviction_and_live_byte_accounting_are_hia_owned() {
    let mut lease = memo::Lease::acquire_exclusive(true).expect("exclusive HIA owner");
    for index in 0..9 {
        let (next, stats) = empty(lease, &format!("fifo:{index}"));
        lease = next;
        assert_eq!(stats[3], (index + 1).min(8));
        assert_eq!(stats[5], index + 1);
        assert_eq!(stats[4], 0);
        assert!(stats[7] <= 48 * 1024 * 1024);
    }
    let (next, miss) = empty(lease, "fifo:0");
    lease = next;
    let (_lease, hit) = empty(lease, "fifo:0");
    assert_eq!((miss[5], hit[5], hit[4]), (10, 10, 1));
}

#[test]
fn abandoned_sessions_preserve_finalized_keys_and_release_the_mutex() {
    child("abandon");
}

#[test]
fn cached_reply_and_progress_corruption_fail_at_the_native_boundary() {
    let lease = memo::Lease::acquire_exclusive(true).expect("exclusive HIA owner");
    let mut session = begin(lease, 0);
    for index in 0..session.reply.len() {
        session.reply[index] ^= 1;
        assert!(matches!(
            session.admit(Action::Begin, 160, 1, 0),
            Err(CognitiveStoreError::NativeBoundary(_))
        ));
        session.reply[index] ^= 1;
    }
    session.text("complete").expect("typed scope");
    session.workspace[0] ^= 1;
    assert!(matches!(
        session.exchange(Action::Chunk),
        Err(CognitiveStoreError::NativeBoundary(_))
    ));
    session.workspace[0] ^= 1;
    let (_lease, digest, _) = complete(session);
    assert_eq!(digest, original_input("complete", &[]));
}

#[test]
fn memo_extent_is_bounded_and_the_original_stateless_cap_is_unchanged() {
    let mut output = [0_u8; 160];
    let mut oversized = vec![0_u8; MEMO_BYTES + 1];
    assert!(matches!(
        codex_utils_hia_native::memory_projection_digest_memo(&[0; 64], &mut output, &mut oversized),
        Err(NativeAbiError::BufferTooLarge {
            buffer: NativeBuffer::Workspace,
            actual,
        }) if actual == MEMO_BYTES + 1
    ));
    oversized.truncate(MEMO_BYTES);
    assert!(matches!(
        codex_utils_hia_native::memory_projection_digest(&[0; 64], &mut output, &mut oversized),
        Err(NativeAbiError::BufferTooLarge {
            buffer: NativeBuffer::Workspace,
            ..
        })
    ));
    assert!(matches!(
        codex_utils_hia_native::memory_projection_digest_memo(
            &[0; 64],
            &mut output,
            &mut oversized
        ),
        Err(NativeAbiError::InvalidRequest)
    ));
    assert!(oversized.iter().all(|byte| *byte == 0));
}

#[test]
fn staging_overflow_preserves_every_byte_in_the_original_complete_digest() {
    let mut lease = memo::Lease::acquire_exclusive(true).expect("exclusive HIA owner");
    let scope = "x".repeat(48 * 1024 * 1024 + 17);
    for position in [0, scope.len() / 2, scope.len() - 1] {
        let mut bytes = scope.as_bytes().to_vec();
        bytes[position] = b'z';
        let changed = String::from_utf8(bytes).expect("ASCII scope");
        let before = lease.statistics().expect("prior native counters");
        let (next, after) = empty(lease, &changed);
        lease = next;
        assert_eq!(after[6], before[6] + 1);
        assert_eq!((after[3], after[4], after[5]), (0, 0, 0));
    }
}

#[test]
fn contention_uses_the_unchanged_stateless_hia_path() {
    let mut lease = memo::Lease::acquire_exclusive(true).expect("exclusive HIA owner");
    let before = lease.statistics().expect("prior native counters");
    std::thread::scope(|threads| {
        let workers = (0..2)
            .map(|index| {
                threads.spawn(move || {
                    let scope = format!("independent:{index}:汉");
                    let mut session = Session::start_cached(Domain::Heads, 0, 0, 7)
                        .expect("stateless HIA under occupied carrier");
                    assert!(session.memo.is_none());
                    session.text(&scope).expect("complete scope");
                    assert_eq!(
                        session.finish().expect("native result"),
                        original_input(&scope, &[])
                    );
                })
            })
            .collect::<Vec<_>>();
        for worker in workers {
            worker.join().expect("independent HIA caller");
        }
    });
    assert_eq!(
        lease.statistics().expect("unchanged retained state"),
        before
    );
}

#[test]
fn fresh_processes_are_cold_and_release_failure_stays_failed() {
    if let Ok(mode) = std::env::var(CHILD_ENV) {
        let mut lease = memo::Lease::acquire_exclusive(false).expect("fresh process HIA state");
        assert_eq!(lease.statistics().expect("cold state")[3..], [0; 5]);
        assert_eq!(lease.lifecycle(), ([1, 1, 0, 0], MEMO_BYTES));
        if mode == "release-failure" {
            lease
                .corrupt_private_byte(WORKSPACE_BYTES)
                .expect("precise private mutation");
            assert!(matches!(
                lease.release(),
                Err(CognitiveStoreError::NativeBoundary(_))
            ));
            drop(lease);
            assert!(matches!(
                memo::Lease::acquire(),
                Err(CognitiveStoreError::NativeBoundary(_))
            ));
            return;
        }
        let (next, cold) = empty(lease, "same retained bytes");
        lease = next;
        if mode == "abandon" {
            let mut session = begin(lease, 1);
            session
                .text("unfinished")
                .expect("complete scope before incomplete row");
            session.feed(&[7]).expect("incomplete next text length");
            session
                .exchange(Action::Chunk)
                .expect("actual partial HIA state");
            drop(session);
            lease = memo::Lease::acquire_exclusive(false).expect("Drop released HIA session");
        } else {
            assert_eq!(mode, "cold");
        }
        let (_lease, warm) = empty(lease, "same retained bytes");
        assert_eq!((cold[4], cold[5], warm[4], warm[5]), (0, 1, 1, 1));
        return;
    }
    child("cold");
    child("release-failure");
    child("cold");
}
