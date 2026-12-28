//! Actual fixed A+B gen3 -> fresh C fit -> signed gen4 -> three current owners.
//! Synthetic same-operator family; no Evaluation, adoption, gen5, or reward.
#![cfg(unix)]
use codex_hepta_agentd::*;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::authority_lease::*;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::Value;
use serde_json::json;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;

#[path = "support/cell_head_parent_use_fixture.rs"]
mod fixture;
#[path = "support/cell_head_artifact_memory.rs"]
mod memory;
#[path = "support/cell_head_artifact_numeric.rs"]
mod numeric;
#[path = "support/cell_head_artifact_owner.rs"]
mod publisher;
type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;
fn id(s: &str) -> StableId {
    match StableId::new(s) {
        Ok(id) => id,
        Err(error) => panic!("bounded authored fixture identity: {error:?}"),
    }
}
fn d(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}
fn private_dir(p: &Path) -> std::io::Result<()> {
    std::fs::create_dir_all(p)?;
    std::fs::set_permissions(p, std::fs::Permissions::from_mode(0o700))
}
fn new_file(p: &Path) -> std::io::Result<File> {
    OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(p)
}
fn write_new(p: &Path, bytes: &[u8]) -> std::io::Result<()> {
    let mut f = new_file(p)?;
    f.write_all(bytes)?;
    f.sync_all()?;
    File::open(p.parent().ok_or_else(|| std::io::Error::other("parent"))?)?.sync_all()
}
fn save(root: &Path, name: &str, value: &Value) -> std::io::Result<()> {
    write_new(
        &root.join(name),
        &serde_json::to_vec(value).map_err(std::io::Error::other)?,
    )
}
fn root(case: &str) -> TestResult<PathBuf> {
    let base = if let Some(p) = std::env::var_os("HEPTA_PARENT_USE_TEST_ROOT") {
        let p = PathBuf::from(p);
        assert!(p.is_absolute());
        private_dir(&p)?;
        p.canonicalize()?
    } else {
        let p = tempfile::tempdir()?.keep();
        private_dir(&p)?;
        p.canonicalize()?
    };
    let p = base.join(case);
    std::fs::create_dir(&p)?;
    std::fs::set_permissions(&p, std::fs::Permissions::from_mode(0o700))?;
    Ok(p)
}

#[path = "support/cell_head_prepared_successor_fixture.rs"]
mod successor;
const FRESH: &[u8] =
    include_bytes!("fixtures/dense_cell_head_publication/continuation-inputs.json");

#[path = "support/cell_head_successor_setup.rs"]
mod setup;

#[path = "support/cell_head_source_authority_fixture.rs"]
mod aggregate_fixture;
const THIRD: &[u8] = include_bytes!("fixtures/dense_cell_head_publication/gen4-inputs.json");
#[path = "support/cell_head_gen4_boundaries.rs"]
mod boundary;
#[path = "support/cell_head_gen4_fit.rs"]
mod gen4_fit;
#[path = "support/cell_head_gen4_reuse.rs"]
mod gen4_reuse;
#[path = "support/cell_head_gen4_setup.rs"]
mod gen4_setup;

#[tokio::test]
async fn actual_gen4_fit_publication_and_three_source_reentry() -> TestResult {
    let mut r = gen4_reuse::create("gen4-actual-positive", false).await?;
    gen4_reuse::read(&mut r, "gen4-actual-current-read").await?;
    gen4_controls::acknowledgements(&mut r).await?;
    gen4_controls::shapes(&r).await?;
    gen4_controls::independent_leases(&r).await?;
    gen4_reuse::read(&mut r, "gen4-clean-after-negative-controls").await?;
    gen4_reuse::finish(r, "positive").await
}

#[path = "support/cell_head_gen4_artifact_controls.rs"]
mod gen4_artifact_controls;
#[path = "support/cell_head_gen4_controls.rs"]
mod gen4_controls;
#[tokio::test]
async fn expired_old_replay_requires_new_current_three_source_purposes() -> TestResult {
    let mut r = gen4_reuse::create("gen4-expired-original-replay", true).await?;
    gen4_reuse::read(&mut r, "gen4-after-all-original-replay-expiry").await?;
    gen4_reuse::finish(r, "all-original-replay-expired").await
}
#[tokio::test]
async fn inherited_a_revocation_vetoes_actual_gen4() -> TestResult {
    gen4_controls::source_veto("gen4-inherited-a-revoked", 0).await
}
#[tokio::test]
async fn inherited_b_revocation_vetoes_actual_gen4() -> TestResult {
    gen4_controls::source_veto("gen4-inherited-b-revoked", 1).await
}
#[tokio::test]
async fn fresh_c_revocation_vetoes_actual_gen4() -> TestResult {
    gen4_controls::source_veto("gen4-fresh-c-revoked", 2).await
}
#[tokio::test]
async fn baseline_artifact_withdrawal_vetoes_actual_gen4() -> TestResult {
    gen4_artifact_controls::qualify("gen4-baseline-artifact-withdrawn", false).await
}
#[tokio::test]
async fn immediate_gen3_artifact_withdrawal_vetoes_actual_gen4() -> TestResult {
    gen4_artifact_controls::qualify("gen4-gen3-artifact-withdrawn", true).await
}

#[tokio::test]
async fn revoke_between_publication_and_observation_refuses_second_entry() -> TestResult {
    gen4_fit::gap_veto("gen4-publish-observe-gap-veto").await
}
