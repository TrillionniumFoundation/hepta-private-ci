//! The restored generic reader uses the current opaque view's original clock window.
use super::*;
use pretty_assertions::assert_eq;
use std::cell::Cell;

#[test]
fn typed_load_refuses_outside_current_window_before_decoding() {
    let f = Fixture::new();
    let mut registry = ArtifactRegistry::new();
    f.add(
        &mut registry,
        "baseline",
        /*previous*/ None,
        /*value*/ 1,
    );
    let current = f.save(&registry, "current.snapshot");
    for now in [19, 101] {
        let decodes = Cell::new(/*value*/ 0_usize);
        let result = TypedSelectedCandidateV5::load(
            must(File::open(&current.path)),
            f.payload("baseline"),
            f.selection(&current, "baseline"),
            f.view(&current),
            now,
            digest("typed-u64"),
            |bytes, manifest| {
                decodes.set(decodes.get() + 1);
                decode(bytes, manifest)
            },
        );
        assert!(matches!(
            result,
            Err(TypedCandidateErrorV5::Current(
                PinnedCandidateLoadError::CurrentValidity
            ))
        ));
        assert_eq!(decodes.get(), 0);
    }
}

#[test]
fn typed_cached_use_refuses_expiry_and_stays_closed_without_consuming() {
    let f = Fixture::new();
    let mut registry = ArtifactRegistry::new();
    f.add(
        &mut registry,
        "baseline",
        /*previous*/ None,
        /*value*/ 1,
    );
    let current = f.save(&registry, "current.snapshot");
    let mut typed = f.load(&current, "baseline");
    let calls = Cell::new(/*value*/ 0_usize);
    assert_eq!(
        typed.with_current(f.view(&current), /*now*/ 101, |value| {
            calls.set(calls.get() + 1);
            *value
        }),
        Err(PinnedCandidateLoadError::CurrentValidity)
    );
    assert_eq!(calls.get(), 0);
    assert_eq!(
        typed.with_current(f.view(&current), /*now*/ 20, |value| {
            calls.set(calls.get() + 1);
            *value
        }),
        Err(PinnedCandidateLoadError::Unavailable)
    );
    assert_eq!(calls.get(), 0);
}
