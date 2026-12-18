use std::cell::Cell;

use pretty_assertions::assert_eq;

use super::PublicationAttempt;

#[derive(Debug, PartialEq, Eq)]
enum Failure {
    BeforePublication,
    NativePublication,
    Verification,
}

#[test]
fn failure_before_publication_cleans_the_owned_staging_object() {
    let staging_exists = Cell::new(true);
    let publication = PublicationAttempt::default();
    let result = publication.finish(Err(Failure::BeforePublication), || {
        staging_exists.set(false);
        Ok(())
    });
    assert_eq!(
        (result, staging_exists.get()),
        (Err(Failure::BeforePublication), false)
    );
}

#[test]
fn native_error_after_namespace_change_never_cleans_the_published_object() {
    let destination_exists = Cell::new(false);
    let cleanup_calls = Cell::new(0);
    let mut publication = PublicationAttempt::default();
    let result = publication.run(|| {
        destination_exists.set(true);
        Err(Failure::NativePublication)
    });
    let result = publication.finish(result, || {
        cleanup_calls.set(cleanup_calls.get() + 1);
        destination_exists.set(false);
        Ok(())
    });
    assert_eq!(
        (result, destination_exists.get(), cleanup_calls.get()),
        (Err(Failure::NativePublication), true, 0)
    );
}

#[test]
fn verification_failure_after_publication_never_cleans_the_published_object() {
    let destination_exists = Cell::new(false);
    let cleanup_calls = Cell::new(0);
    let mut publication = PublicationAttempt::default();
    let result = publication
        .run(|| {
            destination_exists.set(true);
            Ok(())
        })
        .and(Err(Failure::Verification));
    let result = publication.finish(result, || {
        cleanup_calls.set(cleanup_calls.get() + 1);
        destination_exists.set(false);
        Ok(())
    });
    assert_eq!(
        (result, destination_exists.get(), cleanup_calls.get()),
        (Err(Failure::Verification), true, 0)
    );
}
