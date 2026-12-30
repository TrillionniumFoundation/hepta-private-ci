//! Real private files and explicit trusted checkpoints for authority regressions.

use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use crate::AgentdIntelligenceProductRunnerV1;
use crate::IntelligenceAuthorityRollbackGuardV1;
use crate::IntelligenceAuthorityVerifierV1;
use codex_hepta_types::Digest32;

/// Retain the temporary root while the private child is used by a test.
pub(crate) struct AuthorityDirectory {
    _temporary: tempfile::TempDir,
    path: PathBuf,
}

impl AuthorityDirectory {
    pub(crate) fn path(&self) -> &Path {
        &self.path
    }
}

pub(crate) fn authority_test_directory() -> std::io::Result<AuthorityDirectory> {
    let temporary = tempfile::tempdir()?;
    let root = temporary.path().canonicalize()?;
    let path = root.join("private-authority");
    private_directory(&path)?;
    Ok(AuthorityDirectory {
        _temporary: temporary,
        path,
    })
}

pub(crate) fn private_directory(path: &Path) -> std::io::Result<()> {
    #[cfg(unix)]
    {
        use std::os::unix::fs::DirBuilderExt;
        std::fs::DirBuilder::new().mode(0o700).create(path)?;
    }
    #[cfg(windows)]
    {
        drop(codex_utils_path::create_private_state_directory(path)?);
    }
    #[cfg(not(any(unix, windows)))]
    {
        return Err(std::io::Error::new(
            std::io::ErrorKind::Unsupported,
            "private authority fixture unavailable",
        ));
    }
    Ok(())
}

pub(crate) fn fixture_floor(
    root: &Path,
) -> anyhow::Result<Arc<IntelligenceAuthorityRollbackGuardV1>> {
    static NEXT_FLOOR: AtomicU64 = AtomicU64::new(/*v*/ 0);
    let sequence = NEXT_FLOOR
        .fetch_update(Ordering::Relaxed, Ordering::Relaxed, |value| {
            value.checked_add(1)
        })
        .map_err(|_| anyhow::anyhow!("fixture floor sequence exhausted"))?;
    let root = root.canonicalize()?;
    let directory = root.join(format!("trusted-authority-floor-{sequence}"));
    private_directory(&directory)?;
    // This test checkpoint is supplied independently. Never seed it by reading
    // the candidate JSON, including in unsigned-substitution regressions.
    Ok(Arc::new(IntelligenceAuthorityRollbackGuardV1::provision(
        &directory.join("floor.json"),
        /*initial_authority_epoch*/ 1,
        Digest32::of_bytes(b"test.host-provisioned-authority-floor.v1"),
    )?))
}

pub(crate) fn fixture_runner(
    authority: PathBuf,
    verifier: IntelligenceAuthorityVerifierV1,
) -> anyhow::Result<AgentdIntelligenceProductRunnerV1> {
    let parent = authority
        .parent()
        .ok_or_else(|| anyhow::anyhow!("authority fixture parent"))?;
    let floor = fixture_floor(parent)?;
    Ok(AgentdIntelligenceProductRunnerV1::new(
        authority, verifier, floor,
    )?)
}
