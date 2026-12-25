use super::*;
use pretty_assertions::assert_eq;

#[test]
fn embedding_runtime_sqlite_home_constraint_is_exact() {
    let fixture = tempfile::tempdir().expect("native SQLite fixture root");
    let required = AbsolutePathBuf::from_absolute_path(fixture.path().join("hepta-private-sqlite"))
        .expect("absolute required SQLite home");
    let redirected = fixture.path().join("hepta-shared-sqlite");
    enforce_required_sqlite_home(Some(&required), required.as_path())
        .expect("the exact private SQLite root must be accepted");

    let error = enforce_required_sqlite_home(Some(&required), &redirected)
        .expect_err("a redirected SQLite root must fail closed");
    assert_eq!(
        (
            ErrorKind::InvalidInput,
            format!(
                "embedding runtime requires SQLite home {}, but configuration resolved {}",
                required.as_path().display(),
                redirected.display(),
            ),
        ),
        (error.kind(), error.to_string()),
    );
}
