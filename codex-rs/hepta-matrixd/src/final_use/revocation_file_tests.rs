use std::cell::Cell;
use std::error::Error;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;

use codex_hepta_contracts::FinalUseRevocationUpdate;
use codex_hepta_contracts::FinalUseRevocations;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::*;

type TestResult<T = ()> = Result<T, Box<dyn Error>>;
const ISSUED_AT: u64 = 1_000;
const EXPIRES_AT: u64 = 2_000;

fn head(epoch: u64, revision: u64, revoked: &[&str]) -> FinalUseRevocations {
    FinalUseRevocations {
        authority_epoch: epoch,
        revision,
        revoked_grant_ids: revoked.iter().map(|value| (*value).to_string()).collect(),
    }
}

fn private_directory() -> TestResult<TempDir> {
    let directory = TempDir::new()?;
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))?;
    Ok(directory)
}

fn write_private_json(path: &Path, value: &FinalUseRevocations) -> TestResult {
    let update = FinalUseRevocationUpdate::new(
        "fixture-distributor".to_string(),
        value.clone(),
        ISSUED_AT,
        EXPIRES_AT,
    );
    let signature = SigningKey::from_bytes(&[29; 32])
        .sign(&update.signing_bytes()?)
        .to_bytes()
        .to_vec();
    let signed = SignedFinalUseRevocationUpdate { update, signature };
    std::fs::write(path, serde_json::to_vec(&signed)?)?;
    std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o600))?;
    Ok(())
}

fn open_feed(path: PathBuf) -> TestResult<(RevocationFeed, FinalUseRevocations)> {
    Ok(RevocationFeed::open(
        path,
        /*maximum*/ 4096,
        ISSUED_AT,
        |snapshot| {
            Ok((
                snapshot.update.head.clone(),
                snapshot.update.expires_at_unix_ms,
            ))
        },
    )?)
}

fn replace_private_json(path: &Path, value: &FinalUseRevocations) -> TestResult {
    let replacement = path.with_extension("replacement");
    write_private_json(&replacement, value)?;
    std::fs::rename(replacement, path)?;
    Ok(())
}

#[test]
fn unchanged_feed_skips_semantic_revalidation() -> TestResult {
    let directory = private_directory()?;
    let path = directory.path().canonicalize()?.join("revocations.json");
    let expected = head(/*epoch*/ 17, /*revision*/ 1, &[]);
    write_private_json(&path, &expected)?;

    let (feed, observed) = open_feed(path)?;
    assert_eq!(observed, expected);
    let called = Cell::new(false);
    feed.refresh(ISSUED_AT, |_| {
        called.set(true);
        Ok(EXPIRES_AT)
    })?;
    assert!(!called.get());
    Ok(())
}

#[test]
fn changed_feed_is_applied_once_then_returns_to_fast_path() -> TestResult {
    let directory = private_directory()?;
    let path = directory.path().canonicalize()?.join("revocations.json");
    let initial = head(/*epoch*/ 17, /*revision*/ 1, &[]);
    let expected = head(/*epoch*/ 17, /*revision*/ 2, &["revoked-a"]);
    write_private_json(&path, &initial)?;
    let (feed, observed) = open_feed(path.clone())?;
    assert_eq!(observed, initial);

    replace_private_json(&path, &expected)?;
    let calls = Cell::new(0_u64);
    feed.refresh(ISSUED_AT, |observed| {
        calls.set(calls.get() + 1);
        assert_eq!(observed.update.head, expected);
        Ok(EXPIRES_AT)
    })?;
    feed.refresh(ISSUED_AT, |_| {
        calls.set(calls.get() + 1);
        Ok(EXPIRES_AT)
    })?;
    assert_eq!(calls.get(), 1);
    Ok(())
}

#[test]
fn in_place_rewrite_fails_closed() -> TestResult {
    let directory = private_directory()?;
    let path = directory.path().canonicalize()?.join("revocations.json");
    let initial = head(/*epoch*/ 17, /*revision*/ 1, &[]);
    let rewritten = head(
        /*epoch*/ 17,
        /*revision*/ 2,
        &["revoked-with-a-longer-identity"],
    );
    write_private_json(&path, &initial)?;
    let (feed, observed) = open_feed(path.clone())?;
    assert_eq!(observed, initial);

    write_private_json(&path, &rewritten)?;
    let called = Cell::new(false);
    assert_eq!(
        feed.refresh(ISSUED_AT, |_| {
            called.set(true);
            Ok(EXPIRES_AT)
        }),
        Err(MatrixAuthorityError::Unavailable),
    );
    assert!(!called.get());
    Ok(())
}

#[test]
fn rejected_feed_identity_is_not_cached() -> TestResult {
    let directory = private_directory()?;
    let path = directory.path().canonicalize()?.join("revocations.json");
    let initial = head(/*epoch*/ 17, /*revision*/ 3, &["revoked-a"]);
    let rejected = head(/*epoch*/ 17, /*revision*/ 2, &[]);
    write_private_json(&path, &initial)?;
    let (feed, observed) = open_feed(path.clone())?;
    assert_eq!(observed, initial);

    replace_private_json(&path, &rejected)?;
    let calls = Cell::new(0_u64);
    for _ in 0..2 {
        assert_eq!(
            feed.refresh(ISSUED_AT, |observed| {
                calls.set(calls.get() + 1);
                assert_eq!(observed.update.head, rejected);
                Err(MatrixAuthorityError::Rejected)
            }),
            Err(MatrixAuthorityError::Rejected),
        );
    }
    assert_eq!(calls.get(), 2);
    Ok(())
}

#[test]
fn unchanged_feed_expires_and_clock_rollback_cannot_revive_it() -> TestResult {
    let directory = private_directory()?;
    let path = directory.path().canonicalize()?.join("revocations.json");
    write_private_json(&path, &head(/*epoch*/ 17, /*revision*/ 1, &[]))?;
    let (feed, _) = open_feed(path)?;
    let invoked = Cell::new(false);
    let unexpected_reparse = |_: &SignedFinalUseRevocationUpdate| {
        invoked.set(true);
        Ok(EXPIRES_AT)
    };
    feed.refresh(EXPIRES_AT - 1, unexpected_reparse)?;
    assert_eq!(
        feed.refresh(EXPIRES_AT, unexpected_reparse),
        Err(MatrixAuthorityError::Rejected)
    );
    assert_eq!(
        feed.refresh(EXPIRES_AT - 1, unexpected_reparse),
        Err(MatrixAuthorityError::Unavailable),
    );
    assert!(!invoked.get());
    Ok(())
}
