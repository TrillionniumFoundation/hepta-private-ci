//! Test-only fixture extraction with the original failure text and call site.

/// Extracts a required fixture value while retaining its failure context.
pub(crate) trait FixtureValue<T> {
    #[track_caller]
    fn fixture_value(self, context: &str) -> T;

    #[track_caller]
    fn required_value(self) -> T;
}

impl<T, E: std::fmt::Debug> FixtureValue<T> for Result<T, E> {
    fn fixture_value(self, context: &str) -> T {
        match self {
            Ok(value) => value,
            Err(error) => panic!("{context}: {error:?}"),
        }
    }

    fn required_value(self) -> T {
        self.fixture_value("called `Result::unwrap()` on an `Err` value")
    }
}

impl<T> FixtureValue<T> for Option<T> {
    fn fixture_value(self, context: &str) -> T {
        match self {
            Some(value) => value,
            None => panic!("{context}"),
        }
    }

    fn required_value(self) -> T {
        self.fixture_value("called `Option::unwrap()` on a `None` value")
    }
}

/// Extracts an expected fixture error without weakening the failure assertion.
pub(crate) trait FixtureError<E> {
    #[track_caller]
    fn required_error(self) -> E;
}

impl<T: std::fmt::Debug, E> FixtureError<E> for Result<T, E> {
    fn required_error(self) -> E {
        match self {
            Err(error) => error,
            Ok(value) => panic!("called `Result::unwrap_err()` on an `Ok` value: {value:?}"),
        }
    }
}
