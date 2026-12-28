//! Bounds-parser regressions; these do not replace real Windows ACL tests.

use super::ACL;
use super::ACL_REVISION;
use super::SqliteRecoveryError;
use super::bounded_ace;
use pretty_assertions::assert_eq;

fn entry(ace_type: u8) -> Vec<u8> {
    let mut bytes = vec![ace_type, 0x03];
    bytes.extend_from_slice(&20_u16.to_ne_bytes());
    bytes.extend_from_slice(&0x1234_5678_u32.to_ne_bytes());
    // A complete one-subauthority SID, including its revision and authority.
    bytes.extend_from_slice(&[1, 1, 0, 0, 0, 0, 0, 5, 21, 0, 0, 0]);
    bytes
}

fn acl_with_entries(entries: &[&[u8]]) -> Vec<u8> {
    let mut bytes = vec![0_u8; std::mem::size_of::<ACL>()];
    bytes[0] = ACL_REVISION as u8;
    for entry in entries {
        bytes.extend_from_slice(entry);
    }
    let Ok(size) = u16::try_from(bytes.len()) else {
        panic!("ACL fixture length exceeds its SDK field");
    };
    let Ok(count) = u16::try_from(entries.len()) else {
        panic!("ACL fixture entry count exceeds its SDK field");
    };
    bytes[2..4].copy_from_slice(&size.to_ne_bytes());
    bytes[4..6].copy_from_slice(&count.to_ne_bytes());
    bytes
}

fn assert_indeterminate(bytes: &[u8], offset: usize) {
    assert!(
        matches!(
            bounded_ace(bytes, offset),
            Err(SqliteRecoveryError::Indeterminate)
        ),
        "expected Indeterminate for offset {offset} in {} bytes",
        bytes.len()
    );
}

#[test]
fn bounded_ace_rejects_offsets_before_acl_entries() {
    let allow = entry(/*ace_type*/ 0);
    // Both offsets are aligned and otherwise hold a complete valid ACE. The
    // fixed ACL-header lower bound must reject them on its own.
    for offset in [0, 4] {
        let mut bytes = vec![0_u8; offset];
        bytes.extend_from_slice(&allow);
        assert_indeterminate(&bytes, offset);
    }
}

#[test]
fn bounded_ace_rejects_unaligned_offsets() {
    let allow = entry(/*ace_type*/ 0);
    for displacement in 1..4 {
        let offset = std::mem::size_of::<ACL>() + displacement;
        let mut bytes = vec![0_u8; offset];
        bytes.extend_from_slice(&allow);
        assert_indeterminate(&bytes, offset);
    }
}

#[test]
fn bounded_ace_rejects_truncated_headers() {
    let allow = entry(/*ace_type*/ 0);
    for available in 0..4 {
        let mut bytes = acl_with_entries(&[]);
        bytes.extend_from_slice(&allow[..available]);
        assert_indeterminate(&bytes, std::mem::size_of::<ACL>());
    }
}

#[test]
fn bounded_ace_rejects_declared_lengths_past_available_bytes() {
    let allow = entry(/*ace_type*/ 0);
    let mut truncated = acl_with_entries(&[&allow]);
    truncated.truncate(truncated.len() - 1);
    assert_indeterminate(&truncated, std::mem::size_of::<ACL>());

    let mut oversized = allow;
    oversized[2..4].copy_from_slice(&u16::MAX.to_ne_bytes());
    let bytes = acl_with_entries(&[&oversized]);
    assert_indeterminate(&bytes, std::mem::size_of::<ACL>());
}

#[test]
fn bounded_ace_keeps_type_and_minimum_size_rejections() {
    for ace_type in [2, 5, 9] {
        let unsupported = entry(ace_type);
        let bytes = acl_with_entries(&[&unsupported]);
        assert_indeterminate(&bytes, std::mem::size_of::<ACL>());
    }
    for declared in [0_u16, 4, 15] {
        let mut short = entry(/*ace_type*/ 0);
        short[2..4].copy_from_slice(&declared.to_ne_bytes());
        let bytes = acl_with_entries(&[&short]);
        assert_indeterminate(&bytes, std::mem::size_of::<ACL>());
    }
}

#[test]
fn bounded_ace_returns_complete_allow_and_deny_entries() {
    let allow = entry(/*ace_type*/ 0);
    let deny = entry(/*ace_type*/ 1);
    let bytes = acl_with_entries(&[&allow, &deny]);
    let first = std::mem::size_of::<ACL>();
    let second = first + allow.len();
    assert_eq!(bounded_ace(&bytes, first).ok(), Some(allow.as_slice()));
    assert_eq!(bounded_ace(&bytes, second).ok(), Some(deny.as_slice()));

    let mut minimum = entry(/*ace_type*/ 0);
    minimum.truncate(16);
    minimum[2..4].copy_from_slice(&16_u16.to_ne_bytes());
    minimum[9] = 0; // The minimum SID has no subauthority words.
    let bytes = acl_with_entries(&[&minimum]);
    assert_eq!(bounded_ace(&bytes, first).ok(), Some(minimum.as_slice()));
}

#[test]
fn bounded_ace_rejects_nonexistent_entries_in_empty_or_exhausted_acls() {
    let empty = acl_with_entries(&[]);
    // An empty DACL remains valid for the outer zero-entry loop; there is no
    // ACE for the parser to return. This test does not reject that DACL itself.
    assert_indeterminate(&empty, std::mem::size_of::<ACL>());
    assert_indeterminate(&[], std::mem::size_of::<ACL>());

    let allow = entry(/*ace_type*/ 0);
    let bytes = acl_with_entries(&[&allow]);
    assert_indeterminate(&bytes, bytes.len());
    assert_indeterminate(&bytes, bytes.len() + 4);
    assert_indeterminate(&bytes, usize::MAX - 3);
}
