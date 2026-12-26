#![allow(clippy::expect_used)]

use std::os::unix::fs::PermissionsExt;
use std::path::PathBuf;

use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::SigningKey;

use crate::AuthBusAuthorityOwner;
use crate::IssuerSpec;

pub(crate) const OWNER_ID: &str = "diagnostics-regression";

pub(crate) struct Fixture {
    pub(crate) root: tempfile::TempDir,
    pub(crate) database: PathBuf,
    pub(crate) checkpoint: PathBuf,
}

impl Fixture {
    pub(crate) fn new() -> Self {
        let root = tempfile::tempdir().expect("root");
        let canonical = root.path().canonicalize().expect("canonical root");
        for name in ["db", "witness"] {
            let path = canonical.join(name);
            std::fs::create_dir(&path).expect("directory");
            std::fs::set_permissions(&path, std::fs::Permissions::from_mode(/*mode*/ 0o700))
                .expect("mode");
        }
        Self {
            database: canonical.join("db/authority.sqlite"),
            checkpoint: canonical.join("witness/checkpoint.json"),
            root,
        }
    }

    pub(crate) async fn bootstrap(&self) -> AuthBusAuthorityOwner {
        AuthBusAuthorityOwner::bootstrap_new(&self.database, self.checkpoint.clone(), OWNER_ID)
            .await
            .expect("bootstrap")
    }

    pub(crate) async fn reopen(&self) -> AuthBusAuthorityOwner {
        AuthBusAuthorityOwner::open(&self.database, self.checkpoint.clone(), OWNER_ID)
            .await
            .expect("reopen after orderly close")
    }
}

pub(crate) fn epoch(value: u64) -> Generation {
    Generation::new(value).expect("epoch")
}

pub(crate) fn id(value: &str) -> StableId {
    StableId::new(value).expect("id")
}

pub(crate) fn issuer(name: &str, generation: u64) -> IssuerSpec {
    IssuerSpec {
        issuer_id: id(name),
        key_epoch: epoch(generation),
        verifying_key: SigningKey::from_bytes(&[17; 32]).verifying_key().into(),
    }
}
