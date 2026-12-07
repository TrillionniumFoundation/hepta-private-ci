//! Observe actual authority costs without changing original permissions or durability.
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
#[path = "support/cell_head_revalidation_memory.rs"]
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
    std::fs::set_permissions(p, std::fs::Permissions::from_mode(/*mode*/ 0o700))
}
fn new_file(p: &Path) -> std::io::Result<File> {
    OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .mode(/*mode*/ 0o600)
        .open(p)
}
fn write_new(p: &Path, bytes: &[u8]) -> std::io::Result<()> {
    let started = std::time::Instant::now();
    let result: std::io::Result<()> = (|| {
        let mut f = new_file(p)?;
        f.write_all(bytes)?;
        f.sync_all()?;
        File::open(p.parent().ok_or_else(|| std::io::Error::other("parent"))?)?.sync_all()
    })();
    probe::record(
        "fixture-write",
        &p.display().to_string(),
        started,
        result.is_ok(),
    );
    result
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
    std::fs::set_permissions(&p, std::fs::Permissions::from_mode(/*mode*/ 0o700))?;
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
#[path = "support/cell_head_revalidation_boundaries.rs"]
mod boundary;
#[path = "support/cell_head_gen4_fit.rs"]
mod gen4_fit;
#[path = "support/cell_head_gen4_reuse.rs"]
mod gen4_reuse;
#[path = "support/cell_head_gen4_setup.rs"]
mod gen4_setup;

#[path = "support/cell_head_revalidation_probe.rs"]
mod probe;

#[tokio::test]
async fn actual_gen4_revalidation_costs() -> TestResult {
    probe::init()?;
    let output = PathBuf::from(std::env::var_os("HEPTA_PARENT_USE_TEST_ROOT").ok_or("probe root")?);
    write_new(
        &output.join("probe-pid.json"),
        &serde_json::to_vec(&json!({"pid":std::process::id()}))?,
    )?;
    let result: TestResult = async {
        let mut r = gen4_reuse::create("gen4-authority-cost-probe", /*expired*/ false).await?;
        let started = std::time::Instant::now();
        let at = r.f.third.clock.now_unix_ms()?;
        let read = gen4_reuse::read(&mut r, "profile-current-parent-read").await;
        boundary::phase(
            &r.f.c.root,
            "three-source-parent-recovery-and-read",
            started,
            at,
            r.f.third.clock.as_ref(),
        )?;
        read?;
        gen4_reuse::finish(r, "authority-cost-observation").await
    }
    .await;
    probe::seal(&output, &format!("{:?}", result.as_ref().err()))?;
    result
}
