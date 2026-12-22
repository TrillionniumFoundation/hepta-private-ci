//! Public CLI behavior with a bound telemetry sink and existing-only recovery.
use super::*;
use codex_hepta_types::PhaseMetricEventV1;
use codex_hepta_types::PhaseMetricSinkErrorV1;
use pretty_assertions::assert_eq;
use std::os::unix::fs::PermissionsExt as _;

#[derive(Debug)]
struct FixtureMetricSink {
    healthy: bool,
}

impl PhaseMetricSinkV1 for FixtureMetricSink {
    fn record(&self, _event: PhaseMetricEventV1) -> Result<(), PhaseMetricSinkErrorV1> {
        if self.healthy {
            Ok(())
        } else {
            Err(PhaseMetricSinkErrorV1::Unavailable)
        }
    }

    fn healthy(&self) -> bool {
        self.healthy
    }

    fn flush(&self) -> Result<(), PhaseMetricSinkErrorV1> {
        if self.healthy {
            Ok(())
        } else {
            Err(PhaseMetricSinkErrorV1::Unavailable)
        }
    }
}

struct ConfigFixture {
    _directory: tempfile::TempDir,
    config: PathBuf,
    execution_root: PathBuf,
    pin: String,
}

fn valid_config() -> ConfigFixture {
    let directory = tempfile::tempdir().expect("private test root");
    let root = directory.path().canonicalize().expect("canonical root");
    let execution_root = root.join("split-execution");
    std::fs::create_dir(&execution_root).expect("empty owner directory");
    std::fs::set_permissions(
        &execution_root,
        std::fs::Permissions::from_mode(/*mode*/ 0o700),
    )
    .expect("private owner directory");
    let keys = (11_u8..15)
        .map(|index| {
            ed25519_dalek::SigningKey::from_bytes(&[index; 32])
                .verifying_key()
                .to_bytes()
                .iter()
                .map(|byte| format!("{byte:02x}"))
                .collect::<String>()
        })
        .collect::<Vec<_>>();
    let sockets = (0..4)
        .map(|index| root.join(format!("absent-owner-{index}.sock")))
        .collect::<Vec<_>>();
    let config = serde_json::json!({
        "schema": CONFIG_SCHEMA,
        "plan": {
            "splitId": "split-metrics-cli-test",
            "scopeDigest": "11".repeat(/*n*/ 32),
            "parentGeneration": 1,
            "childGeneration": 2,
            "parentArtifactDigest": "22".repeat(/*n*/ 32),
            "childArtifactDigest": "33".repeat(/*n*/ 32),
            "nduSnapshotDigest": "44".repeat(/*n*/ 32),
            "routeFenceDigest": "55".repeat(/*n*/ 32),
            "ownerIds": ["artifact-owner", "migration-owner", "cns-owner", "supervisor-owner"]
        },
        "executionRoot": execution_root,
        "ownerSocketPaths": sockets,
        "ownerVerifyingKeysHex": keys,
        "timeoutMillis": 1000
    });
    let bytes = serde_json::to_vec(&config).expect("original configuration");
    let pin = format!("{:x}", Sha256::digest(&bytes));
    let path = root.join("config.json");
    std::fs::write(&path, bytes).expect("write original config");
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(/*mode*/ 0o600))
        .expect("private config");
    ConfigFixture {
        _directory: directory,
        config: path,
        execution_root,
        pin,
    }
}

#[test]
fn recovery_is_explicit_and_never_dispatched_through_public_mutation_entries() {
    let root = tempfile::tempdir().expect("private root");
    let config = root.path().join("must-not-be-opened.json");
    let mut calls = 0_usize;
    let sink = Arc::new(FixtureMetricSink { healthy: true });
    let metrics = run_pinned_cell_split_execution_with_admission_and_metrics_v1(
        "reconcile",
        &config,
        &"00".repeat(/*n*/ 32),
        sink,
        |_| {
            calls += 1;
            Ok(())
        },
    )
    .expect_err("recovery cannot be disguised as mutation");
    let legacy = run_pinned_cell_split_execution_v1("reconcile", &config, &"00".repeat(/*n*/ 32))
        .expect_err("legacy recovery is explicit");
    let callback = run_pinned_cell_split_execution_with_admission_v1(
        "reconcile",
        &config,
        &"00".repeat(/*n*/ 32),
        |_| {
            calls += 1;
            Ok(())
        },
    )
    .expect_err("callback recovery is explicit");
    for error in [metrics, legacy, callback] {
        assert!(error.contains("explicit pending-only reconciliation API"));
    }
    assert_eq!(calls, 0);
    assert_eq!(std::fs::read_dir(root.path()).unwrap().count(), 0);
}

#[test]
fn pending_only_cli_recovery_cannot_initialize_missing_original_owner_history() {
    let fixture = valid_config();
    let before = std::fs::read(&fixture.config).expect("exact original pin");
    assert!(run_pinned_cell_split_reconcile_only_v1(&fixture.config, &fixture.pin).is_err());
    assert_eq!(
        std::fs::read_dir(&fixture.execution_root).unwrap().count(),
        0
    );
    assert_eq!(std::fs::read(&fixture.config).unwrap(), before);
}

#[test]
fn metrics_bound_selection_denial_precedes_original_owner_initialization() {
    let fixture = valid_config();
    let sink = Arc::new(FixtureMetricSink { healthy: true });
    let mut calls = 0_usize;
    let error = run_pinned_cell_split_execution_with_admission_and_metrics_v1(
        "advance",
        &fixture.config,
        &fixture.pin,
        sink,
        |plan| {
            calls += 1;
            assert_eq!(plan.split_id, "split-metrics-cli-test");
            Err("independent selection withdrawn".to_string())
        },
    )
    .expect_err("the configured sink cannot replace independent selection");
    assert_eq!(error, "independent selection withdrawn");
    assert_eq!(calls, 1);
    assert_eq!(
        std::fs::read_dir(&fixture.execution_root).unwrap().count(),
        0
    );
}

#[test]
fn metrics_outage_fences_new_effects_without_weakening_original_read_only_owner_checks() {
    let fixture = valid_config();
    let healthy = Arc::new(FixtureMetricSink { healthy: true });
    let mut admissions = 0_usize;
    let first = run_pinned_cell_split_execution_with_admission_and_metrics_v1(
        "advance",
        &fixture.config,
        &fixture.pin,
        healthy,
        |_| {
            admissions += 1;
            if admissions == 1 {
                Ok(())
            } else {
                Err("selection withdrawn during original owner open".to_string())
            }
        },
    )
    .expect_err("withdrawal after opening must preserve an empty effect prefix");
    assert_eq!(first, "selection withdrawn during original owner open");
    assert_eq!(admissions, 2);
    assert!(
        fixture
            .execution_root
            .join("cell-split-frozen-plan.json")
            .exists()
    );

    let stopped = Arc::new(FixtureMetricSink { healthy: false });
    let refused = run_pinned_cell_split_execution_with_admission_and_metrics_v1(
        "advance",
        &fixture.config,
        &fixture.pin,
        stopped.clone(),
        |_| Ok(()),
    )
    .expect_err("no new effect without healthy original telemetry");
    assert!(refused.contains("telemetry unavailable for new effects"));
    for state in ["prepared", "committed"] {
        assert!(
            !fixture
                .execution_root
                .join(format!("cell-split-00-{state}.json"))
                .exists()
        );
    }

    // The stronger current owner still requires original signed negative
    // readbacks. A dead sink must neither hide that error nor invent an empty
    // verified transcript when the original owner is unavailable.
    let original_error =
        run_pinned_cell_split_execution_v1("transcript", &fixture.config, &fixture.pin)
            .expect_err("missing original owner cannot verify an empty prefix");
    let mut readonly_admissions = 0_usize;
    let outage_error = run_pinned_cell_split_execution_with_admission_and_metrics_v1(
        "transcript",
        &fixture.config,
        &fixture.pin,
        stopped,
        |_| {
            readonly_admissions += 1;
            Err("read-only audit must not request mutation admission".to_string())
        },
    )
    .expect_err("outage preserves the exact original-owner refusal");
    assert_eq!(readonly_admissions, 0);
    assert_eq!(outage_error, original_error);
    assert!(
        !fixture
            .execution_root
            .join("cell-split-00-prepared.json")
            .exists()
    );
    assert!(
        !fixture
            .execution_root
            .join("cell-split-00-committed.json")
            .exists()
    );
}
