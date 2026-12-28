use super::*;

use std::os::unix::fs::PermissionsExt;

use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

pub(crate) struct RetainedTestFixture {
    _temporary: crate::intelligence_authority_test_support::AuthorityDirectory,
    pub(crate) directory: Directory,
    pub(crate) root: PathBuf,
    pub(crate) record: codex_hepta_learning_ledger::RunStartRecordV1,
    pub(crate) context: AgentdIntelligenceInvocationContextV1,
}

pub(crate) fn fixture() -> SemanticPredictionResultV1<RetainedTestFixture> {
    let temporary = crate::intelligence_authority_test_support::authority_test_directory()?;
    let directory = Directory::open(temporary.path())?;
    let writer = directory.write_new(OsStr::new("registered-writer.lock"), b"")?;
    let mut record = crate::objective_runtime::test_run_start_record(
        "retained-prediction",
        /*sequence*/ 1,
        RunStartObjectiveDispositionV1::Compiled,
    );
    let now = crate::intelligence_run_start::wall_clock_micros()?;
    record.admission.observed_at_unix_micros = now;
    record.admission.deadline_unix_micros =
        now.checked_add(30_000_000).ok_or("fixture deadline")?;
    record.authentication.expires_at_ms = record.admission.deadline_unix_micros.div_ceil(1_000);
    let context = AgentdIntelligenceInvocationContextV1::from_window(
        record.clone(),
        crate::intelligence_run_start::RunStartProvenance::from_record(&record)?,
        now,
        Instant::now() + Duration::from_secs(20),
        Some(writer.stdio_file()?),
    )?;
    let root = directory.path().to_owned();
    Ok(RetainedTestFixture {
        _temporary: temporary,
        directory,
        root,
        record,
        context,
    })
}

pub(crate) fn public_request(run_id: &str) -> SoftwareInferenceRequestV1 {
    SoftwareInferenceRequestV1 {
        schema: "hepta.software-inference-request.v1".into(),
        request_id: run_id.into(),
        candidates: [
            crate::SoftwarePublicCandidateV1 {
                candidate_id: "program.left".into(),
                view: crate::SoftwarePublicViewV1 {
                    schema: "hepta.software-view.v1".into(),
                    context: "numeric".into(),
                    specification: "Return the input value".into(),
                    source: "def solve(value): return value".into(),
                },
            },
            crate::SoftwarePublicCandidateV1 {
                candidate_id: "program.right".into(),
                view: crate::SoftwarePublicViewV1 {
                    schema: "hepta.software-view.v1".into(),
                    context: "numeric".into(),
                    specification: "Return the input value".into(),
                    source: "def solve(value): return value + 1".into(),
                },
            },
        ],
    }
}

/// A valid retained input layout with intentionally invalid model manifests.
/// These tests never execute the predictor, import a model or invent its result.
pub(crate) fn predictor(
    fixture: &RetainedTestFixture,
) -> SemanticPredictionResultV1<RetainedSoftwarePredictionProcessV1> {
    let project = fixture.directory.create_child(OsStr::new("project"))?;
    let experiments = project.create_child(OsStr::new("experiments"))?;
    let package = experiments.create_child(OsStr::new("verification_cell_verify1"))?;
    let mut source_pins = BTreeMap::new();
    let bytes = b"# retained descriptor fixture; never executed\n";
    for name in REQUIRED {
        package.write_new(OsStr::new(name), bytes)?;
        source_pins.insert(Path::new(PACKAGE).join(name), Digest32::of_bytes(bytes));
    }
    project.write_new(OsStr::new("assets.json"), b"{}")?;
    project.write_new(OsStr::new("checkpoint.json"), b"{}")?;
    RetainedSoftwarePredictionProcessV1::new(SoftwarePredictionProcessConfigV1 {
        python: PathBuf::from("/must-not-execute-retained-test-python"),
        project_root: project.path().to_owned(),
        assets: project.path().join("assets.json"),
        assets_digest: Digest32::of_bytes(b"{}"),
        checkpoint: project.path().join("checkpoint.json"),
        checkpoint_digest: Digest32::of_bytes(b"{}"),
        source_pins,
        maximum_elapsed: Duration::from_secs(1),
    })
}

#[test]
fn retained_input_refuses_added_links_and_named_replacement() -> SemanticPredictionResultV1<()> {
    let fixture = fixture()?;
    let input = fixture
        .directory
        .write_new(OsStr::new("input.bin"), b"original")?;
    assert_eq!(input.read(/*maximum*/ 8, &fixture.context)?, b"original");
    assert!(input.read(/*maximum*/ 7, &fixture.context).is_err());
    let path = fixture.directory.path().join("input.bin");
    let alias = fixture.directory.path().join("input-alias.bin");
    std::fs::hard_link(&path, &alias)?;
    assert!(input.read(/*maximum*/ 8, &fixture.context).is_err());
    std::fs::remove_file(alias)?;
    std::fs::rename(&path, fixture.directory.path().join("original-input.bin"))?;
    fixture
        .directory
        .write_new(OsStr::new("input.bin"), b"original")?;
    assert!(input.read(/*maximum*/ 8, &fixture.context).is_err());
    Ok(())
}

#[test]
fn retained_copy_checks_complete_bytes_digest_and_original_input() -> SemanticPredictionResultV1<()>
{
    let fixture = fixture()?;
    let source = fixture
        .directory
        .write_new(OsStr::new("source.bin"), b"bounded model bytes")?;
    let destination = fixture.directory.create_child(OsStr::new("destination"))?;
    let copied = source.copy_pinned(
        &destination,
        OsStr::new("good.bin"),
        Digest32::of_bytes(b"bounded model bytes"),
        /*expected_bytes*/ 19,
        &fixture.context,
    )?;
    assert_eq!(
        copied.read(/*maximum*/ 19, &fixture.context)?,
        b"bounded model bytes"
    );
    assert!(
        source
            .copy_pinned(
                &destination,
                OsStr::new("bad.bin"),
                Digest32::of_bytes(b"different"),
                /*expected_bytes*/ 19,
                &fixture.context,
            )
            .is_err()
    );
    assert!(
        source
            .copy_pinned(
                &destination,
                OsStr::new("short.bin"),
                Digest32::of_bytes(b"bounded model bytes"),
                /*expected_bytes*/ 18,
                &fixture.context,
            )
            .is_err()
    );
    Ok(())
}

#[test]
fn retained_parent_refuses_symlinks_permissions_and_directory_replacement()
-> SemanticPredictionResultV1<()> {
    let fixture = fixture()?;
    let parent = fixture.directory.create_child(OsStr::new("owner"))?;
    let input = parent.write_new(OsStr::new("input.bin"), b"source")?;
    std::os::unix::fs::symlink("input.bin", parent.path().join("alias.bin"))?;
    assert!(parent.open_file(OsStr::new("alias.bin")).is_err());
    std::fs::set_permissions(parent.path(), std::fs::Permissions::from_mode(0o777))?;
    assert!(parent.require_private().is_err());
    std::fs::set_permissions(parent.path(), std::fs::Permissions::from_mode(0o700))?;
    std::fs::rename(
        parent.path(),
        fixture.directory.path().join("retired-owner"),
    )?;
    fixture.directory.create_child(OsStr::new("owner"))?;
    assert!(input.read(/*maximum*/ 6, &fixture.context).is_err());
    Ok(())
}

#[test]
fn retained_attempt_lock_serializes_distinct_open_descriptions() -> SemanticPredictionResultV1<()> {
    let fixture = fixture()?;
    let original = fixture
        .directory
        .write_new(OsStr::new("attempt.lock"), b"")?;
    let lease = AttemptLease::acquire(original)?;
    assert!(
        AttemptLease::acquire(fixture.directory.open_file(OsStr::new("attempt.lock"))?).is_err()
    );
    lease.original.require_current()?;
    drop(lease);
    let recovered =
        AttemptLease::acquire(fixture.directory.open_file(OsStr::new("attempt.lock"))?)?;
    recovered.original.require_current()?;
    Ok(())
}

#[test]
fn retained_read_does_not_restart_the_original_elapsed_window() -> SemanticPredictionResultV1<()> {
    let fixture = fixture()?;
    let input = fixture
        .directory
        .write_new(OsStr::new("input.bin"), b"source")?;
    let now = crate::intelligence_run_start::wall_clock_micros()?;
    let deadline = Instant::now() + Duration::from_millis(5);
    let context = AgentdIntelligenceInvocationContextV1::from_window(
        fixture.record.clone(),
        crate::intelligence_run_start::RunStartProvenance::from_record(&fixture.record)?,
        now,
        deadline,
        fixture.context.writer_custody(),
    )?;
    std::thread::sleep(Duration::from_millis(10));
    assert!(input.read(/*maximum*/ 6, &context).is_err());
    assert_eq!(context.deadline(), deadline);
    Ok(())
}

#[test]
fn incomplete_prediction_attempt_is_never_reexecuted() -> SemanticPredictionResultV1<()> {
    let fixture = fixture()?;
    let predictor = predictor(&fixture)?;
    let attempts = fixture.directory.create_child(OsStr::new("attempts"))?;
    let request = public_request(fixture.record.snapshot.run_id.as_str());
    assert!(
        predictor
            .predict(&fixture.context, request.clone(), &attempts)
            .is_err()
    );
    let entries = std::fs::read_dir(attempts.path())?
        .map(|entry| entry.map(|entry| entry.file_name()))
        .collect::<Result<Vec<_>, _>>()?;
    assert_eq!(entries.len(), 1);
    let attempt = attempts.child(&entries[0])?;
    assert!(!attempt.contains(OsStr::new("terminal.json"))?);
    assert!(!attempt.contains(OsStr::new("stdout.json"))?);
    assert!(
        predictor
            .predict(&fixture.context, request, &attempts)
            .is_err()
    );
    assert_eq!(
        std::fs::read_dir(attempts.path())?
            .map(|entry| entry.map(|entry| entry.file_name()))
            .collect::<Result<Vec<_>, _>>()?,
        entries,
    );
    assert!(!attempt.contains(OsStr::new("terminal.json"))?);
    assert!(!attempt.contains(OsStr::new("stdout.json"))?);
    Ok(())
}

#[test]
fn retained_manifest_view_preserves_nested_and_hidden_file_rules() -> SemanticPredictionResultV1<()>
{
    let fixture = fixture()?;
    let models = fixture
        .directory
        .create_child(OsStr::new("visible-model"))?;
    models.write_new(OsStr::new("model.safetensors"), b"model")?;
    models.write_new(OsStr::new(".ignored"), b"hidden")?;
    let expected = std::collections::BTreeSet::from([PathBuf::from("model.safetensors")]);
    assert_eq!(
        models.visible_regular_files(/*maximum_entries*/ 16, &fixture.context)?,
        expected,
    );
    let nested = models.create_child(OsStr::new("nested"))?;
    nested.write_new(OsStr::new("extra.bin"), b"not declared")?;
    let visible = models.visible_regular_files(/*maximum_entries*/ 16, &fixture.context)?;
    assert!(visible.contains(Path::new("nested/extra.bin")));
    assert_ne!(visible, expected);
    assert!(
        models
            .visible_regular_files(/*maximum_entries*/ 1, &fixture.context)
            .is_err()
    );
    Ok(())
}
