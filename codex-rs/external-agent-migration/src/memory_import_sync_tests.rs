use super::*;
use pretty_assertions::assert_eq;
use std::collections::VecDeque;
use tempfile::TempDir;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Step {
    WriteResource,
    MovePrevious,
    Publish,
    Rollback,
    Cleanup,
    Instructions,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Fault {
    Before(Step),
    AfterMovePrevious,
}

#[derive(Default)]
struct FixtureOperations {
    faults: VecDeque<Fault>,
    moves: Vec<(PathBuf, PathBuf)>,
    cleanup_paths: Vec<PathBuf>,
}

impl FixtureOperations {
    fn with_faults(faults: impl IntoIterator<Item = Fault>) -> Self {
        Self {
            faults: faults.into_iter().collect(),
            ..Self::default()
        }
    }

    fn fails_before(&mut self, step: Step) -> bool {
        if self.faults.front() == Some(&Fault::Before(step)) {
            self.faults.pop_front();
            true
        } else {
            false
        }
    }

    fn error(step: Step) -> io::Error {
        io::Error::other(format!("fixture {step:?} failure"))
    }
}

impl resource_sync::Operations for FixtureOperations {
    fn write(&mut self, path: &Path, contents: &[u8]) -> io::Result<()> {
        let step = if path
            .file_name()
            .is_some_and(|name| name == "instructions.md")
        {
            Some(Step::Instructions)
        } else if path.file_name().is_some_and(|name| name == "MEMORY.md") {
            Some(Step::WriteResource)
        } else {
            None
        };
        if let Some(step) = step
            && self.fails_before(step)
        {
            fs::write(path, b"partial write")?;
            return Err(Self::error(step));
        }
        fs::write(path, contents)
    }

    fn rename(&mut self, from: &Path, to: &Path) -> io::Result<()> {
        self.moves.push((from.to_path_buf(), to.to_path_buf()));
        let step = if to.file_name().is_some_and(|name| name == "previous") {
            Step::MovePrevious
        } else if from.file_name().is_some_and(|name| name == "previous") {
            Step::Rollback
        } else {
            Step::Publish
        };
        if self.fails_before(step) {
            return Err(Self::error(step));
        }
        fs::rename(from, to)?;
        if step == Step::MovePrevious && self.faults.front() == Some(&Fault::AfterMovePrevious) {
            self.faults.pop_front();
            return Err(Self::error(step));
        }
        Ok(())
    }

    fn remove_owned(&mut self, path: &Path) -> io::Result<()> {
        self.cleanup_paths.push(path.to_path_buf());
        if self.fails_before(Step::Cleanup) {
            return Err(Self::error(Step::Cleanup));
        }
        fs::remove_dir_all(path)
    }
}

struct Fixture {
    root: TempDir,
    codex_home: PathBuf,
    files: Vec<ExternalMemoryFile>,
}

impl Fixture {
    fn new() -> io::Result<Self> {
        let root = TempDir::new()?;
        let codex_home = root.path().join(".codex");
        let mut fixture = Self {
            root,
            codex_home,
            files: Vec::new(),
        };
        fixture.add_source("project-a")?;
        let target = fixture.target("project-a");
        fs::create_dir_all(target.join("notes"))?;
        fs::write(target.join(PROJECT_SCOPE_FILE), b"{\"cwd\":\"old-scope\"}")?;
        fs::write(target.join("MEMORY.md"), b"old main")?;
        fs::write(target.join("notes/old-only.md"), b"old detail")?;
        fs::write(
            extension_root(&fixture.codex_home).join("instructions.md"),
            EXTENSION_INSTRUCTIONS,
        )?;
        Ok(fixture)
    }

    fn add_source(&mut self, project_key: &str) -> io::Result<()> {
        let cwd = self.root.path().join(format!("cwd-{project_key}"));
        let source = self.root.path().join("source").join(project_key);
        fs::create_dir_all(&cwd)?;
        fs::create_dir_all(source.join("notes"))?;
        for (relative, contents) in [
            ("MEMORY.md", b"new main".as_slice()),
            ("notes/new-only.md", b"new detail".as_slice()),
        ] {
            let source_path = source.join(relative);
            fs::write(&source_path, contents)?;
            self.files.push(ExternalMemoryFile {
                project_key: project_key.to_string(),
                project_cwd: Some(cwd.clone()),
                source_path,
                relative_path: PathBuf::from(relative),
            });
        }
        Ok(())
    }

    fn target(&self, key: &str) -> PathBuf {
        resources_root(&self.codex_home).join(key)
    }

    fn run(
        &self,
        selected: &[&str],
        operations: &mut FixtureOperations,
    ) -> io::Result<MemoryImportOutcome> {
        copy_resources_with_operations(
            &self.codex_home,
            &self.files,
            &selected.iter().copied().collect(),
            operations,
        )
    }

    fn staging_paths(&self) -> io::Result<Vec<PathBuf>> {
        let mut paths = fs::read_dir(resources_root(&self.codex_home))?
            .map(|entry| entry.map(|entry| entry.path()))
            .collect::<io::Result<Vec<_>>>()?;
        paths.retain(|path| {
            path.file_name()
                .is_some_and(|name| name.to_string_lossy().starts_with(".memory-import-"))
        });
        paths.sort();
        Ok(paths)
    }

    fn expected_new_tree(&self, key: &str) -> io::Result<Option<BTreeMap<PathBuf, Vec<u8>>>> {
        Ok(Some(BTreeMap::from([
            (PathBuf::from("MEMORY.md"), b"new main".to_vec()),
            (PathBuf::from("notes/new-only.md"), b"new detail".to_vec()),
            (
                PathBuf::from(PROJECT_SCOPE_FILE),
                serde_json::to_vec(&serde_json::json!({
                    "cwd": self.root.path().join(format!("cwd-{key}")),
                }))
                .map_err(io::Error::other)?,
            ),
        ])))
    }
}

fn tree(path: &Path) -> io::Result<Option<BTreeMap<PathBuf, Vec<u8>>>> {
    let metadata = match fs::symlink_metadata(path) {
        Ok(metadata) => metadata,
        Err(error) if error.kind() == io::ErrorKind::NotFound => return Ok(None),
        Err(error) => return Err(error),
    };
    if !metadata.is_dir() {
        return Ok(Some(BTreeMap::from([(PathBuf::new(), fs::read(path)?)])));
    }
    fn collect(
        root: &Path,
        directory: &Path,
        files: &mut BTreeMap<PathBuf, Vec<u8>>,
    ) -> io::Result<()> {
        for entry in fs::read_dir(directory)? {
            let entry = entry?;
            let path = entry.path();
            if entry.file_type()?.is_dir() {
                collect(root, &path, files)?;
            } else {
                files.insert(
                    path.strip_prefix(root)
                        .map_err(io::Error::other)?
                        .to_path_buf(),
                    fs::read(&path)?,
                );
            }
        }
        Ok(())
    }
    let mut files = BTreeMap::new();
    collect(path, path, &mut files)?;
    Ok(Some(files))
}

enum Workspace {
    Unchanged,
    Changed,
}

fn failed_result(
    synchronized: &[&str],
    project_key: &str,
    message: impl Into<String>,
    workspace: Workspace,
) -> MemoryImportOutcome {
    MemoryImportOutcome {
        synchronized_projects: synchronized.iter().map(|key| (*key).to_string()).collect(),
        failures: vec![MemoryImportFailure {
            project_key: project_key.to_string(),
            message: message.into(),
        }],
        workspace_changed: matches!(workspace, Workspace::Changed),
    }
}

fn failed_outcome(step: Step) -> MemoryImportOutcome {
    failed_result(
        &[],
        "project-a",
        format!("failed to synchronize selected memory project-a: fixture {step:?} failure"),
        Workspace::Unchanged,
    )
}

fn assert_unchanged_after_fault(fault: Fault, primary_step: Step) -> io::Result<()> {
    let fixture = Fixture::new()?;
    let old = tree(&fixture.target("project-a"))?;
    let mut operations = FixtureOperations::with_faults([fault]);
    let outcome = fixture.run(&["project-a"], &mut operations)?;
    assert_eq!(outcome, failed_outcome(primary_step));
    assert_eq!(tree(&fixture.target("project-a"))?, old);
    assert_eq!(fixture.staging_paths()?, Vec::<PathBuf>::new());
    assert_eq!(operations.cleanup_paths.len(), 1);
    assert_eq!(operations.faults, VecDeque::new());
    Ok(())
}

#[test]
fn partial_staging_write_preserves_old_project_and_removes_owned_staging() -> io::Result<()> {
    assert_unchanged_after_fault(Fault::Before(Step::WriteResource), Step::WriteResource)
}

#[test]
fn failed_move_preserves_old_project_and_removes_owned_staging() -> io::Result<()> {
    assert_unchanged_after_fault(Fault::Before(Step::MovePrevious), Step::MovePrevious)
}

#[test]
fn late_move_error_restores_the_actual_saved_project_before_cleanup() -> io::Result<()> {
    assert_unchanged_after_fault(Fault::AfterMovePrevious, Step::MovePrevious)
}

#[test]
fn failed_publication_rolls_back_all_old_resource_and_scope_bytes() -> io::Result<()> {
    assert_unchanged_after_fault(Fault::Before(Step::Publish), Step::Publish)
}

#[test]
fn failed_rollback_retains_the_only_old_copy_and_reports_changed() -> io::Result<()> {
    let fixture = Fixture::new()?;
    let old = tree(&fixture.target("project-a"))?;
    let mut operations = FixtureOperations::with_faults([
        Fault::Before(Step::Publish),
        Fault::Before(Step::Rollback),
    ]);
    let outcome = fixture.run(&["project-a"], &mut operations)?;
    let paths = fixture.staging_paths()?;
    assert_eq!(paths.len(), 1);
    let previous = paths[0].join("previous");
    assert_eq!(
        outcome,
        failed_result(
            &[],
            "project-a",
            format!(
                "failed to synchronize selected memory project-a: fixture Publish failure; rollback failed: fixture Rollback failure; recovery paths are {} and {}; staging retained at {}",
                fixture.target("project-a").display(),
                previous.display(),
                paths[0].display(),
            ),
            Workspace::Changed
        )
    );
    assert_eq!(tree(&fixture.target("project-a"))?, None);
    assert_eq!(tree(&previous)?, old);
    assert_eq!(owned_project_keys(&fixture.codex_home)?, BTreeSet::new());
    assert_eq!(operations.cleanup_paths, Vec::<PathBuf>::new());
    assert_eq!(operations.faults, VecDeque::new());
    Ok(())
}

#[test]
fn first_publication_failure_leaves_no_partial_project() -> io::Result<()> {
    let mut fixture = Fixture::new()?;
    fixture.add_source("project-b")?;
    let mut operations = FixtureOperations::with_faults([Fault::Before(Step::Publish)]);
    let outcome = fixture.run(&["project-b"], &mut operations)?;
    assert_eq!(
        outcome,
        failed_result(
            &[],
            "project-b",
            "failed to synchronize selected memory project-b: fixture Publish failure",
            Workspace::Unchanged
        )
    );
    assert_eq!(tree(&fixture.target("project-b"))?, None);
    assert_eq!(fixture.staging_paths()?, Vec::<PathBuf>::new());
    assert_eq!(operations.cleanup_paths.len(), 1);
    assert_eq!(operations.faults, VecDeque::new());
    Ok(())
}

#[test]
fn cleanup_failure_preserves_the_completed_publication_or_removal() -> io::Result<()> {
    for removing in [false, true] {
        let mut fixture = Fixture::new()?;
        let old = tree(&fixture.target("project-a"))?;
        if removing {
            fixture.files.clear();
        }
        let mut operations = FixtureOperations::with_faults([Fault::Before(Step::Cleanup)]);
        let outcome = fixture.run(&["project-a"], &mut operations)?;
        let paths = fixture.staging_paths()?;
        assert_eq!(paths.len(), 1);
        assert_eq!(
            outcome,
            failed_result(
                &["project-a"],
                "project-a",
                format!(
                    "failed to synchronize selected memory project-a: fixture Cleanup failure; staging cleanup failed at {}: fixture Cleanup failure",
                    paths[0].display(),
                ),
                Workspace::Changed
            )
        );
        let expected = if removing {
            None
        } else {
            fixture.expected_new_tree("project-a")?
        };
        assert_eq!(tree(&fixture.target("project-a"))?, expected);
        assert_eq!(tree(&paths[0].join("previous"))?, old);
        assert_eq!(
            owned_project_keys(&fixture.codex_home)?,
            if removing {
                BTreeSet::new()
            } else {
                BTreeSet::from(["project-a".to_string()])
            }
        );
        assert_eq!(operations.cleanup_paths, paths);
        assert_eq!(operations.faults, VecDeque::new());
    }
    Ok(())
}

#[test]
fn one_project_failure_preserves_another_projects_success() -> io::Result<()> {
    let mut fixture = Fixture::new()?;
    fixture.add_source("project-b")?;
    let old = tree(&fixture.target("project-a"))?;
    let mut operations = FixtureOperations::with_faults([Fault::Before(Step::WriteResource)]);
    let outcome = fixture.run(&["project-a", "project-b"], &mut operations)?;
    assert_eq!(
        outcome,
        MemoryImportOutcome {
            synchronized_projects: vec!["project-b".to_string()],
            failures: failed_outcome(Step::WriteResource).failures,
            workspace_changed: true,
        }
    );
    assert_eq!(tree(&fixture.target("project-a"))?, old);
    assert_eq!(
        tree(&fixture.target("project-b"))?,
        fixture.expected_new_tree("project-b")?
    );
    assert_eq!(fixture.staging_paths()?, Vec::<PathBuf>::new());
    assert_eq!(operations.faults, VecDeque::new());
    Ok(())
}

#[test]
fn instructions_error_does_not_discard_published_projects_or_changed_flag() -> io::Result<()> {
    let mut fixture = Fixture::new()?;
    fixture.add_source("project-b")?;
    let instructions = extension_root(&fixture.codex_home).join("instructions.md");
    fs::write(&instructions, b"old generated instructions")?;
    let mut operations = FixtureOperations::with_faults([Fault::Before(Step::Instructions)]);
    let outcome = fixture.run(&["project-a", "project-b"], &mut operations)?;
    assert_eq!(
        outcome,
        failed_result(
            &["project-a", "project-b"],
            "project-a",
            "failed to update memory instructions after synchronizing project-a: fixture Instructions failure",
            Workspace::Changed
        )
    );
    assert_eq!(
        tree(&fixture.target("project-a"))?,
        fixture.expected_new_tree("project-a")?
    );
    assert_eq!(
        tree(&fixture.target("project-b"))?,
        fixture.expected_new_tree("project-b")?
    );
    // The existing instructions write remains a write, not a new atomic API.
    assert_eq!(fs::read(instructions)?, b"partial write");
    assert_eq!(fixture.staging_paths()?, Vec::<PathBuf>::new());
    assert_eq!(operations.faults, VecDeque::new());
    Ok(())
}

#[test]
fn existing_plain_file_is_moved_before_publishing_the_project_directory() -> io::Result<()> {
    let fixture = Fixture::new()?;
    let target = fixture.target("project-a");
    fs::remove_dir_all(&target)?;
    fs::write(&target, b"previous unscoped file")?;
    let mut operations = FixtureOperations::default();
    let outcome = fixture.run(&["project-a"], &mut operations)?;
    assert_eq!(
        outcome,
        MemoryImportOutcome {
            synchronized_projects: vec!["project-a".to_string()],
            failures: Vec::new(),
            workspace_changed: true,
        }
    );
    assert_eq!(tree(&target)?, fixture.expected_new_tree("project-a")?);
    assert_eq!(fixture.staging_paths()?, Vec::<PathBuf>::new());
    assert_eq!(operations.moves.len(), 2);
    Ok(())
}

#[test]
fn failed_staging_cleanup_is_reported_without_touching_the_old_project() -> io::Result<()> {
    let fixture = Fixture::new()?;
    let old = tree(&fixture.target("project-a"))?;
    let mut operations = FixtureOperations::with_faults([
        Fault::Before(Step::WriteResource),
        Fault::Before(Step::Cleanup),
    ]);
    let outcome = fixture.run(&["project-a"], &mut operations)?;
    let paths = fixture.staging_paths()?;
    assert_eq!(paths.len(), 1);
    assert_eq!(
        outcome,
        failed_result(
            &[],
            "project-a",
            format!(
                "failed to synchronize selected memory project-a: fixture WriteResource failure; staging cleanup failed at {}: fixture Cleanup failure",
                paths[0].display(),
            ),
            Workspace::Changed
        )
    );
    assert_eq!(tree(&fixture.target("project-a"))?, old);
    assert_eq!(
        owned_project_keys(&fixture.codex_home)?,
        BTreeSet::from(["project-a".to_string()])
    );
    assert_eq!(operations.cleanup_paths, paths);
    assert_eq!(operations.faults, VecDeque::new());
    Ok(())
}
