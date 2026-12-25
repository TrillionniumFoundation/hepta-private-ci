use super::*;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::SignedFinalUseGrant;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use std::error::Error;
use std::fs;
use std::io::Write;
use std::path::Path;

type TestResult = Result<(), Box<dyn Error>>;

#[derive(Debug)]
struct FixedClock;

impl AuthorityClock for FixedClock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(1_000)
    }
}

pub(super) struct Fixture {
    _root: tempfile::TempDir,
    pub(super) path: PathBuf,
    pub(super) authority: FinalUseAuthority,
    issuer: SigningKey,
}

impl Fixture {
    pub(super) fn new() -> Result<Self, Box<dyn Error>> {
        let root = tempfile::tempdir()?;
        let root_path = root.path().canonicalize()?;
        let feed_root = root_path.join("feed");
        #[cfg(unix)]
        {
            use std::os::unix::fs::DirBuilderExt;
            fs::DirBuilder::new()
                .mode(/*mode*/ 0o700)
                .create(&feed_root)?;
        }
        #[cfg(windows)]
        {
            drop(codex_utils_path::create_private_state_directory(
                &feed_root,
            )?);
        }
        let issuer = SigningKey::from_bytes(&[47; 32]);
        let authority = FinalUseAuthority::open_state_dir_with_clock(
            &root_path.join("authority"),
            "browser-feed-test".into(),
            issuer.verifying_key().to_bytes(),
            head(/*epoch*/ 7, /*revision*/ 1, &[]),
            Arc::new(FixedClock),
        )?;
        let fixture = Self {
            _root: root,
            path: feed_root.join("head.json"),
            authority,
            issuer,
        };
        fixture.publish(&head(/*epoch*/ 7, /*revision*/ 1, &[]))?;
        Ok(fixture)
    }

    pub(super) fn publish(&self, head: &FinalUseRevocations) -> TestResult {
        self.publish_bytes(&serde_json::to_vec(&serde_json::json!({
            "schema": FEED_SCHEMA,
            "version": FEED_VERSION,
            "authority_epoch": head.authority_epoch,
            "revision": head.revision,
            "revoked_grant_ids": head.revoked_grant_ids,
        }))?)
    }

    pub(super) fn publish_bytes(&self, bytes: &[u8]) -> TestResult {
        let parent = self.path.parent().ok_or("feed parent missing")?;
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            let stage = parent.join("head.stage");
            let mut file = fs::OpenOptions::new()
                .write(true)
                .create_new(true)
                .mode(/*mode*/ 0o600)
                .open(&stage)?;
            file.write_all(bytes)?;
            file.sync_all()?;
            drop(file);
            fs::rename(stage, &self.path)?;
        }
        #[cfg(windows)]
        {
            let directory = codex_utils_path::open_existing_private_state_directory(parent)?;
            let mut file = codex_utils_path::create_private_state_child(&directory, "head.stage")?;
            file.write_all(bytes)?;
            file.sync_all()?;
            drop(file);
            codex_utils_path::replace_private_state_child(&directory, "head.stage", "head.json")?;
        }
        Ok(())
    }

    fn reader(&self) -> Result<SharedState, BrowserRevocationFeedError> {
        SharedState::open(self.authority.clone(), self.path.clone())
    }

    fn grant(&self) -> Result<SignedFinalUseGrant, Box<dyn Error>> {
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "browser-feed-test".into(),
            authority_epoch: 7,
            grant_id: "browser-effect".into(),
            nonce: [8; 32],
            binding: FinalUseBinding {
                subject_id: "browser-subject".into(),
                destination_id: "browser-instance".into(),
                request_sha256: [1; 32],
                scope_sha256: [2; 32],
                payload_sha256: [3; 32],
            },
            not_before_unix_ms: 500,
            expires_at_unix_ms: 5_000,
        };
        let signature = self
            .issuer
            .sign(&grant.signing_bytes()?)
            .to_bytes()
            .to_vec();
        Ok(SignedFinalUseGrant { grant, signature })
    }
}

fn head(epoch: u64, revision: u64, revoked: &[&str]) -> FinalUseRevocations {
    FinalUseRevocations {
        authority_epoch: epoch,
        revision,
        revoked_grant_ids: revoked.iter().map(|id| (*id).to_owned()).collect(),
    }
}

#[test]
fn refresh_revokes_a_real_previously_claimed_token() -> TestResult {
    let fixture = Fixture::new()?;
    let reader = fixture.reader()?;
    let initial = head(/*epoch*/ 7, /*revision*/ 1, &[]);
    assert_eq!(reader.refresh()?, initial);
    let signed = fixture.grant()?;
    let token = fixture.authority.claim(&signed, &signed.grant.binding)?;
    let next = head(/*epoch*/ 7, /*revision*/ 2, &["browser-effect"]);
    fixture.publish(&next)?;
    assert_eq!(reader.refresh()?, next);
    assert_eq!(fixture.authority.revocation_head()?, next);
    assert!(matches!(
        fixture
            .authority
            .enter_verified_use(token, &signed.grant.binding),
        Err(FinalUseError::Revoked)
    ));
    Ok(())
}

#[test]
fn unchanged_file_cannot_hide_a_newer_external_authority_head() -> TestResult {
    let fixture = Fixture::new()?;
    let reader = fixture.reader()?;
    let initial = fixture.authority.revocation_head()?;
    assert_eq!(reader.refresh()?, initial);
    let next = head(
        /*epoch*/ 7,
        /*revision*/ 2,
        &["externally-revoked"],
    );
    fixture.authority.update_revocations(next.clone())?;
    assert!(matches!(
        reader.refresh(),
        Err(BrowserRevocationFeedError::Authority(
            FinalUseError::StaleRevocationHead
        ))
    ));
    assert_eq!(fixture.authority.revocation_head()?, next);
    assert!(
        reader
            .last_error
            .lock()
            .map_err(|_| "status poisoned")?
            .is_some()
    );
    fixture.publish(&next)?;
    assert_eq!(reader.refresh()?, next);
    assert_eq!(
        *reader.last_error.lock().map_err(|_| "status poisoned")?,
        None
    );
    Ok(())
}

#[test]
fn rollback_equal_revision_mutation_and_revocation_removal_are_rejected() -> TestResult {
    let fixture = Fixture::new()?;
    let reader = fixture.reader()?;
    let current = head(/*epoch*/ 7, /*revision*/ 5, &["kept"]);
    fixture.publish(&current)?;
    assert_eq!(reader.refresh()?, current);
    for candidate in [
        head(/*epoch*/ 6, /*revision*/ 6, &["kept"]),
        head(/*epoch*/ 7, /*revision*/ 4, &["kept"]),
        head(/*epoch*/ 7, /*revision*/ 5, &["kept", "extra"]),
        head(/*epoch*/ 7, /*revision*/ 6, &[]),
        head(/*epoch*/ 8, /*revision*/ 5, &[]),
    ] {
        fixture.publish(&candidate)?;
        assert!(matches!(
            reader.refresh(),
            Err(BrowserRevocationFeedError::Authority(
                FinalUseError::StaleRevocationHead
            ))
        ));
        assert_eq!(fixture.authority.revocation_head()?, current);
    }
    Ok(())
}

#[test]
fn advancing_epoch_uses_the_existing_authority_fence() -> TestResult {
    let fixture = Fixture::new()?;
    let reader = fixture.reader()?;
    let signed = fixture.grant()?;
    let token = fixture.authority.claim(&signed, &signed.grant.binding)?;
    let next = head(/*epoch*/ 8, /*revision*/ 2, &[]);
    fixture.publish(&next)?;
    assert_eq!(reader.refresh()?, next);
    assert!(matches!(
        fixture
            .authority
            .enter_verified_use(token, &signed.grant.binding),
        Err(FinalUseError::EpochMismatch)
    ));
    Ok(())
}

#[test]
fn invalid_json_schema_and_ids_leave_the_authority_unchanged() -> TestResult {
    let fixture = Fixture::new()?;
    let reader = fixture.reader()?;
    let before = fixture.authority.revocation_head()?;
    let mut cases = vec![b"{".to_vec(), vec![0xff]];
    let valid = serde_json::json!({
        "schema": FEED_SCHEMA,
        "version": FEED_VERSION,
        "authority_epoch": 7,
        "revision": 2,
        "revoked_grant_ids": [],
    });
    for (field, value) in [
        ("schema", serde_json::json!("other-schema")),
        ("version", serde_json::json!(2)),
        ("authority_epoch", serde_json::json!(0)),
        ("revision", serde_json::json!(0)),
        ("unexpected", serde_json::json!(true)),
        ("revoked_grant_ids", serde_json::json!(["not a valid id"])),
    ] {
        let mut candidate = valid.clone();
        candidate[field] = value;
        cases.push(serde_json::to_vec(&candidate)?);
    }
    for bytes in cases {
        fixture.publish_bytes(&bytes)?;
        assert!(reader.refresh().is_err());
        assert_eq!(fixture.authority.revocation_head()?, before);
    }
    Ok(())
}

#[test]
fn the_existing_authority_capacity_remains_enforced() -> TestResult {
    let fixture = Fixture::new()?;
    let reader = fixture.reader()?;
    let before = fixture.authority.revocation_head()?;
    let capacity = fixture.authority.capacity()?.max_revocations;
    let mut next = head(/*epoch*/ 7, /*revision*/ 2, &[]);
    next.revoked_grant_ids = (0..=capacity)
        .map(|index| format!("grant-{index}"))
        .collect();
    fixture.publish(&next)?;
    assert!(reader.refresh().is_err());
    assert_eq!(fixture.authority.revocation_head()?, before);
    Ok(())
}

#[test]
fn empty_and_oversized_files_cannot_change_the_authority() -> TestResult {
    let fixture = Fixture::new()?;
    let reader = fixture.reader()?;
    let before = fixture.authority.revocation_head()?;
    for bytes in [Vec::new(), vec![b' '; usize::try_from(MAX_FEED_BYTES + 1)?]] {
        fixture.publish_bytes(&bytes)?;
        assert!(reader.refresh().is_err());
        assert_eq!(fixture.authority.revocation_head()?, before);
    }
    Ok(())
}

#[test]
fn a_hard_link_is_rejected_without_changing_the_head() -> TestResult {
    let fixture = Fixture::new()?;
    let reader = fixture.reader()?;
    let before = fixture.authority.revocation_head()?;
    fs::hard_link(
        &fixture.path,
        fixture.path.with_file_name("second-name.json"),
    )?;
    assert!(reader.refresh().is_err());
    assert_eq!(fixture.authority.revocation_head()?, before);
    Ok(())
}

#[test]
fn startup_requires_an_absolute_valid_snapshot() -> TestResult {
    let fixture = Fixture::new()?;
    let before = fixture.authority.revocation_head()?;
    assert!(
        BrowserRevocationFeed::start(
            fixture.authority.clone(),
            Path::new("relative-head.json").to_path_buf(),
        )
        .is_err()
    );
    fixture.publish_bytes(b"{")?;
    assert!(BrowserRevocationFeed::start(fixture.authority.clone(), fixture.path.clone()).is_err());
    assert_eq!(fixture.authority.revocation_head()?, before);
    Ok(())
}

#[cfg(unix)]
#[test]
fn the_retained_worker_applies_a_live_update_and_reports_failures() -> TestResult {
    use std::time::Instant;
    let fixture = Fixture::new()?;
    let feed = BrowserRevocationFeed::start(fixture.authority.clone(), fixture.path.clone())?;
    let next = head(/*epoch*/ 7, /*revision*/ 2, &["browser-effect"]);
    fixture.publish(&next)?;
    let deadline = Instant::now() + Duration::from_secs(/*secs*/ 3);
    while fixture.authority.revocation_head()? != next {
        if Instant::now() >= deadline {
            return Err("poller did not apply the live update".into());
        }
        thread::sleep(Duration::from_millis(/*millis*/ 5));
    }
    fixture.publish_bytes(b"{")?;
    assert!(feed.refresh_now().is_err());
    assert!(feed.last_error()?.is_some());
    assert_eq!(fixture.authority.revocation_head()?, next);
    let recovered = head(
        /*epoch*/ 7,
        /*revision*/ 3,
        &["browser-effect", "second"],
    );
    fixture.publish(&recovered)?;
    assert_eq!(feed.refresh_now()?, recovered);
    assert_eq!(feed.last_error()?, None);
    drop(feed);
    assert_eq!(fixture.authority.revocation_head()?, recovered);
    Ok(())
}

#[cfg(windows)]
#[test]
fn an_existing_write_handle_prevents_a_frozen_feed_read() -> TestResult {
    let fixture = Fixture::new()?;
    let reader = fixture.reader()?;
    let before = fixture.authority.revocation_head()?;
    let writer = fs::OpenOptions::new().write(true).open(&fixture.path)?;
    assert!(reader.refresh().is_err());
    assert_eq!(fixture.authority.revocation_head()?, before);
    drop(writer);
    assert_eq!(reader.refresh()?, before);
    Ok(())
}
