//! Cleanup authority ends before entering the native publication operation.

#[derive(Default)]
pub(super) struct PublicationAttempt {
    attempted: bool,
}

impl PublicationAttempt {
    pub(super) fn run<E>(&mut self, publish: impl FnOnce() -> Result<(), E>) -> Result<(), E> {
        // An error does not prove that the namespace stayed unchanged.
        self.attempted = true;
        publish()
    }

    pub(super) fn finish<E>(
        self,
        result: Result<(), E>,
        cleanup: impl FnOnce() -> Result<(), E>,
    ) -> Result<(), E> {
        if result.is_err() && !self.attempted {
            cleanup()?;
        }
        result
    }
}

#[cfg(test)]
#[path = "durable_publication_tests.rs"]
mod tests;
