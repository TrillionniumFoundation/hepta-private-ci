use std::fmt::Debug;
#[cfg(unix)]
use std::os::unix::fs::PermissionsExt;

pub(crate) fn artifact_test_dir() -> tempfile::TempDir {
    let mut builder = tempfile::Builder::new();
    builder.prefix("hepta-a-");
    #[cfg(unix)]
    builder.permissions(std::fs::Permissions::from_mode(/*mode*/ 0o700));
    builder
        .tempdir()
        .fixture("create isolated artifact test directory")
}

#[cfg(unix)]
pub(crate) fn private_artifact_test_dir() -> tempfile::TempDir {
    use std::fs::Permissions;
    use std::os::unix::fs::PermissionsExt;

    tempfile::Builder::new()
        .prefix("hepta-a-")
        .permissions(Permissions::from_mode(/*mode*/ 0o700))
        .tempdir()
        .fixture("create isolated private artifact test directory")
}

pub(crate) trait FixtureValue<T> {
    fn fixture(self, context: &str) -> T;
}

impl<T, E: Debug> FixtureValue<T> for Result<T, E> {
    fn fixture(self, context: &str) -> T {
        match self {
            Ok(value) => value,
            Err(error) => panic!("{context}: {error:?}"),
        }
    }
}

impl<T> FixtureValue<T> for Option<T> {
    fn fixture(self, context: &str) -> T {
        match self {
            Some(value) => value,
            None => panic!("{context}"),
        }
    }
}

pub(crate) trait FixtureError<E> {
    fn fixture_error(self, context: &str) -> E;
}

impl<T, E> FixtureError<E> for Result<T, E> {
    fn fixture_error(self, context: &str) -> E {
        match self {
            Ok(_) => panic!("{context}: expected error"),
            Err(error) => error,
        }
    }
}
