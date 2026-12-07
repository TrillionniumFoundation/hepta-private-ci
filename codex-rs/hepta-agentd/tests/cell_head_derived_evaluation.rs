//! Real two-original-owner derived-model Evaluation, bounded authored inputs.
//! New evaluation data purpose, independent grading, adoption and rewards remain absent.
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
    StableId::new(s).expect("bounded authored fixture identity")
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

#[path = "support/cell_head_derived_evaluation_controls.rs"]
mod controls;
#[path = "support/cell_head_derived_evaluation_fixture.rs"]
mod evaluation;

#[tokio::test]
async fn original_evaluation_purposes_bind_plan_phase_work_and_budget() -> TestResult {
    controls::purposes().await
}

#[tokio::test]
async fn evaluation_result_survives_original_lease_revocation() -> TestResult {
    controls::postchecks(false).await
}

#[tokio::test]
async fn evaluation_result_survives_elapsed_deadline_refusal() -> TestResult {
    controls::postchecks(true).await
}

#[tokio::test]
async fn evaluation_inherited_policy_vetoes_execute_after_prepare() -> TestResult {
    controls::policy(false).await
}

#[tokio::test]
async fn evaluation_fresh_policy_vetoes_execute_after_prepare() -> TestResult {
    controls::policy(true).await
}

#[tokio::test]
async fn evaluation_baseline_artifact_withdrawal_vetoes_exact_owners() -> TestResult {
    controls::artifact(false).await
}

#[tokio::test]
async fn evaluation_child_artifact_withdrawal_vetoes_exact_owners() -> TestResult {
    controls::artifact(true).await
}
