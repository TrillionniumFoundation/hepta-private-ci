//! State-machine controls use explicit unit inputs, not simulated OS peer credentials.

use pretty_assertions::assert_eq;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::PermissionsExt;
use std::path::PathBuf;

use ed25519_dalek::Signature;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use super::dev_memory_owner_protocol::*;
use super::dev_memory_owner_store::OpenMode;
use super::dev_memory_owner_store::Store;
use super::dev_memory_owner_store::now;
use super::dev_memory_owner_store::random_nonce;

type Result<T> = anyhow::Result<T>;

struct Fixture {
    _directory: tempfile::TempDir,
    root: PathBuf,
}

impl Fixture {
    fn new() -> Result<Self> {
        #[cfg(target_os = "linux")]
        let directory = match std::env::var_os("CODEX_BAZEL_LINUX_SOCKET_TMPDIR") {
            Some(parent) => tempfile::Builder::new()
                .permissions(std::fs::Permissions::from_mode(0o700))
                .tempdir_in(parent)?,
            None => tempfile::Builder::new()
                .permissions(std::fs::Permissions::from_mode(/*mode*/ 0o700))
                .tempdir()?,
        };
        #[cfg(not(target_os = "linux"))]
        let directory = tempfile::Builder::new()
            .permissions(std::fs::Permissions::from_mode(/*mode*/ 0o700))
            .tempdir()?;
        let parent = directory.path().canonicalize()?;
        let root = parent.join("owner");
        let endpoint = parent.join("port");
        std::fs::create_dir(&root)?;
        std::fs::create_dir(&endpoint)?;
        std::fs::set_permissions(&root, std::fs::Permissions::from_mode(0o700))?;
        // Darwin can inherit an endpoint group that the fixture owner cannot set SGID for.
        let endpoint_gid = rustix::process::getegid().as_raw();
        std::os::unix::fs::chown(&endpoint, None, Some(endpoint_gid))?;
        std::fs::set_permissions(&endpoint, std::fs::Permissions::from_mode(0o2710))?;
        let endpoint_metadata = std::fs::metadata(&endpoint)?;
        assert_eq!(
            (
                endpoint_metadata.uid(),
                endpoint_metadata.gid(),
                endpoint_metadata.mode() & 0o7777,
            ),
            (rustix::process::geteuid().as_raw(), endpoint_gid, 0o2710),
            "owned endpoint fixture identity",
        );
        let owner = std::fs::metadata(&root)?.uid();
        let agent = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c14";
        let config = serde_json::json!({
            "domain": DOMAIN, "owner_uid": owner,
            "client_uid": owner.checked_add(1).ok_or_else(|| anyhow::anyhow!("fixture UID"))?,
            "socket_gid": std::fs::metadata(&endpoint)?.gid(), "socket": endpoint.join("owner.sock"),
            "verifying_key": SigningKey::from_bytes(&[71; 32]).verifying_key().to_bytes(),
            "lease": {"agent_id": agent, "authority_epoch": 1, "owner_epoch": 1,
                "lease_id": "rpc-state-fixture", "generation": 1, "expires_at_unix_seconds": now()? + 3600},
            "initial_cut": {"profile": "hepta:cognitive:exact-current-cut:v1", "owner_agent_id": agent,
                "schema_digest": "11".repeat(32), "state_digest": "22".repeat(32)}
        });
        for (name, raw) in [
            ("owner.json", serde_json::to_vec(&config)?),
            ("signing.key", vec![71; 32]),
        ] {
            let path = root.join(name);
            std::fs::write(&path, raw)?;
            std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o600))?;
        }
        Ok(Self {
            _directory: directory,
            root,
        })
    }
}

fn request(owner: &Store, action: Action) -> Result<Request> {
    let expected = if matches!(&action, Action::Current) {
        None
    } else {
        Some(owner.state.head.clone())
    };
    Ok(Request {
        domain: DOMAIN.to_string(),
        config_sha256: owner.state.config_sha256.clone(),
        lease: owner.config.lease.clone(),
        nonce: random_nonce()?,
        expected,
        action,
    })
}

fn pending(owner: &Store) -> Result<Pending> {
    match &owner.state.head.phase {
        Phase::Pending(value) => Ok(value.clone()),
        Phase::Ready | Phase::Revoked { .. } => anyhow::bail!("fixture did not enter Pending"),
    }
}

#[test]
fn dev_owner_ack_reply_loss_retains_exact_signed_ack_across_restart() -> Result<()> {
    let fixture = Fixture::new()?;
    let mut owner = Store::open(&fixture.root, OpenMode::Initialize)?;
    let client = owner.config.client_uid;
    let begin = request(
        &owner,
        Action::Begin {
            kind: Mutation::Bootstrap,
            operation_digest: codex_hepta_contracts::Sha256Digest::for_bytes(b"bootstrap intent"),
        },
    )?;
    let begin_reply = owner.respond(client, begin)?;
    owner.key.verifying_key().verify_strict(
        &signing_bytes("reply", &begin_reply.body)?,
        &Signature::from_slice(&begin_reply.signature)?,
    )?;
    let grant = begin_reply
        .body
        .grant
        .ok_or_else(|| anyhow::anyhow!("grant absent"))?;
    owner.key.verifying_key().verify_strict(
        &signing_bytes("grant", &grant.statement.body)?,
        &Signature::from_slice(&grant.statement.signature)?,
    )?;
    assert_eq!(
        grant.statement.body.token_sha256,
        codex_hepta_contracts::Sha256Digest::for_bytes(grant.token.as_bytes()),
    );
    let acknowledged = pending(&owner)?;
    let ack = request(
        &owner,
        Action::Ack {
            pending: acknowledged.clone(),
            cut: owner.state.head.cut.clone(),
            mutation_receipt_digest: None,
        },
    )?;
    let expected = AckReceipt {
        pending: acknowledged,
        request_nonce: ack.nonce,
        request_digest: codex_hepta_contracts::Sha256Digest::for_bytes(&signing_bytes(
            "request", &ack,
        )?),
        cut: owner.state.head.cut.clone(),
        mutation_receipt_digest: None,
    };
    // Discard the response after the real durable transition, modeling reply loss.
    drop(owner.respond(client, ack)?);
    assert_eq!(owner.state.head.phase, Phase::Ready);
    drop(owner);
    let mut reopened = Store::open(&fixture.root, OpenMode::Reopen)?;
    assert!(!reopened.interrupted);
    assert_eq!(reopened.state.head.last_ack, Some(expected.clone()));
    let current = request(&reopened, Action::Current)?;
    let readback = reopened.respond(client, current)?;
    assert!(readback.body.grant.is_none());
    assert_eq!(readback.body.head.last_ack, Some(expected));
    assert_eq!(reopened.state.token, grant.token);
    Ok(())
}

#[test]
fn dev_owner_interrupted_pending_and_revoke_never_reopen_a_write() -> Result<()> {
    let fixture = Fixture::new()?;
    let mut owner = Store::open(&fixture.root, OpenMode::Initialize)?;
    let client = owner.config.client_uid;
    let begin = request(
        &owner,
        Action::Begin {
            kind: Mutation::RememberNativeRecord,
            operation_digest: codex_hepta_contracts::Sha256Digest::for_bytes(b"one exact record"),
        },
    )?;
    drop(owner.respond(client, begin)?);
    let admitted = pending(&owner)?;
    drop(owner);
    let mut reopened = Store::open(&fixture.root, OpenMode::Reopen)?;
    assert!(reopened.interrupted);
    let before = std::fs::read(fixture.root.join("current.json"))?;
    let check = request(
        &reopened,
        Action::Check {
            pending: admitted.clone(),
        },
    )?;
    assert!(reopened.respond(client, check).is_err());
    let ack = request(
        &reopened,
        Action::Ack {
            pending: admitted.clone(),
            cut: reopened.state.head.cut.clone(),
            mutation_receipt_digest: Some(codex_hepta_contracts::Sha256Digest::for_bytes(
                b"receipt",
            )),
        },
    )?;
    assert!(reopened.respond(client, ack).is_err());
    assert_eq!(std::fs::read(fixture.root.join("current.json"))?, before);
    let revoke = request(&reopened, Action::Revoke)?;
    let operator = reopened.config.owner_uid;
    drop(reopened.respond(operator, revoke)?);
    let revoked = Phase::Revoked {
        interrupted: Some(admitted.clone()),
    };
    assert_eq!(reopened.state.head.phase, revoked);
    let after_revoke = std::fs::read(fixture.root.join("current.json"))?;
    let stale_ack = request(
        &reopened,
        Action::Ack {
            pending: admitted,
            cut: reopened.state.head.cut.clone(),
            mutation_receipt_digest: Some(codex_hepta_contracts::Sha256Digest::for_bytes(
                b"receipt",
            )),
        },
    )?;
    assert!(reopened.respond(client, stale_ack).is_err());
    assert_eq!(
        std::fs::read(fixture.root.join("current.json"))?,
        after_revoke
    );
    drop(reopened);
    assert_eq!(
        Store::open(&fixture.root, OpenMode::Reopen)?
            .state
            .head
            .phase,
        revoked
    );
    Ok(())
}

#[test]
fn dev_owner_rejects_wrong_nonce_lease_cut_role_and_operation_without_publication() -> Result<()> {
    let fixture = Fixture::new()?;
    let mut owner = Store::open(&fixture.root, OpenMode::Initialize)?;
    let client = owner.config.client_uid;
    let initial = std::fs::read(fixture.root.join("current.json"))?;
    let mut wrong = request(&owner, Action::Current)?;
    wrong.nonce = [0; 32];
    assert!(owner.respond(client, wrong).is_err());
    let mut wrong = request(&owner, Action::Current)?;
    wrong.lease.generation += 1;
    assert!(owner.respond(client, wrong).is_err());
    let wrong = request(
        &owner,
        Action::Begin {
            kind: Mutation::Bootstrap,
            operation_digest: codex_hepta_contracts::Sha256Digest::for_bytes(b"intent"),
        },
    )?;
    let operator = owner.config.owner_uid;
    assert!(owner.respond(operator, wrong).is_err());
    let mut wrong = request(
        &owner,
        Action::Begin {
            kind: Mutation::Bootstrap,
            operation_digest: codex_hepta_contracts::Sha256Digest::for_bytes(b"intent"),
        },
    )?;
    wrong
        .expected
        .as_mut()
        .ok_or_else(|| anyhow::anyhow!("expected missing"))?
        .cut
        .state_digest = codex_hepta_contracts::Sha256Digest::for_bytes(b"different current cut");
    assert!(owner.respond(client, wrong).is_err());
    let mut wrong = request(
        &owner,
        Action::Begin {
            kind: Mutation::Bootstrap,
            operation_digest: codex_hepta_contracts::Sha256Digest::for_bytes(b"intent"),
        },
    )?;
    let mut raw = serde_json::to_value(&wrong)?;
    raw["action"]["operation_digest"] = serde_json::json!("not a canonical digest");
    wrong = serde_json::from_value(raw)?;
    assert!(owner.respond(client, wrong).is_err());
    assert_eq!(std::fs::read(fixture.root.join("current.json"))?, initial);
    Ok(())
}

#[test]
fn dev_owner_reopens_original_state_schema_without_rewriting_its_signature() -> Result<()> {
    #[derive(serde::Serialize)]
    struct LegacyHead<'a> {
        revision: u64,
        cut: &'a codex_hepta_memory::CognitiveRecoveryAnchor,
        phase: &'a Phase,
    }
    #[derive(serde::Serialize)]
    struct LegacyState<'a> {
        config_sha256: &'a codex_hepta_contracts::Sha256Digest,
        token: &'a str,
        head: LegacyHead<'a>,
    }
    let fixture = Fixture::new()?;
    let owner = Store::open(&fixture.root, OpenMode::Initialize)?;
    let legacy = LegacyState {
        config_sha256: &owner.state.config_sha256,
        token: &owner.state.token,
        head: LegacyHead {
            revision: owner.state.head.revision,
            cut: &owner.state.head.cut,
            phase: &owner.state.head.phase,
        },
    };
    let signature = owner
        .key
        .sign(&signing_bytes("state", &legacy)?)
        .to_bytes()
        .to_vec();
    let raw = serde_json::to_vec(&Signed {
        body: legacy,
        signature,
    })?;
    drop(owner);
    std::fs::write(fixture.root.join("current.json"), &raw)?;
    let reopened = Store::open(&fixture.root, OpenMode::Reopen)?;
    assert!(reopened.state.head.last_ack.is_none());
    assert_eq!(std::fs::read(fixture.root.join("current.json"))?, raw);
    Ok(())
}
