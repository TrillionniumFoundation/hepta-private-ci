//! Original owner fixtures and literal clocks; no native dispatch or new authority.
use super::*;
use std::sync::TryLockError;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

fn case() -> Case {
    let (value, _) = signed::signed_fixture();
    Case::new(&value, /*expiry*/ 1_000, /*value_weight*/ Q24)
}

fn load_clock(case: &Case, clock: Box<dyn FnMut() -> u64 + Send>) -> AgentdCellParameterReaderV1 {
    AgentdCellParameterReaderV1::load(
        AgentdCellParameterOwnersV1 {
            parameters: Arc::clone(&case.parameters),
            artifacts: Arc::clone(&case.published.artifacts),
        },
        case.selection(),
        case.published.inputs(),
        clock,
    )
    .expect("original owner closure")
}

#[test]
fn callback_holds_original_owners_and_returns_owned_material() {
    let case = case();
    let mut reader = case.loaded();
    let expected = (reader.bundle().bundle_digest, reader.head_bytes().to_vec());
    let parameters = Arc::clone(&case.parameters);
    let artifacts = Arc::clone(&case.published.artifacts);
    let result = reader
        .with_current_material(|bundle, head| {
            // The joined probe cannot obtain the mutable owners needed to publish.
            std::thread::scope(|scope| {
                scope
                    .spawn(|| {
                        assert!(matches!(
                            parameters.try_lock(),
                            Err(TryLockError::WouldBlock)
                        ));
                        assert!(matches!(
                            artifacts.try_lock(),
                            Err(TryLockError::WouldBlock)
                        ));
                    })
                    .join()
                    .expect("original owner contention probe");
            });
            (bundle.bundle_digest, head.to_vec())
        })
        .expect("current during synchronous use");
    drop(reader);
    assert_eq!(result, expected);
    assert!(parameters.try_lock().is_ok());
    case.published.advance_current();
}

#[test]
fn changed_original_current_never_invokes_callback() {
    for parameter_head in [true, false] {
        let case = case();
        let mut reader = case.loaded();
        if parameter_head {
            let mut owner = case.parameters.lock().expect("original parameters");
            let target = owner.records()[0].bundle_id.clone();
            let head = owner.head_digest();
            owner
                .rollback_to_old_bundle(head, &target, id("current-use-rollback"))
                .expect("real successor publication");
        } else {
            case.published.advance_current();
        }
        let mut calls = 0;
        assert!(matches!(
            reader.with_current_material(|_, _| calls += 1),
            Err(AgentdCellParameterErrorV1::Closure(_))
        ));
        assert_eq!(calls, 0);
        assert!(matches!(
            reader.require_current(),
            Err(AgentdCellParameterErrorV1::Invalidated)
        ));
    }
}

#[test]
fn expiry_or_clock_regression_after_callback_retains_attempt_and_invalidates() {
    for finish in [1_001, 205] {
        let case = case();
        let clock = Arc::new(AtomicU64::new(/*value*/ 200));
        let sampled = Arc::clone(&clock);
        let mut reader = load_clock(&case, Box::new(move || sampled.load(Ordering::SeqCst)));
        clock.store(/*value*/ 210, Ordering::SeqCst);
        let mut calls = 0;
        let result = reader.with_current_material(|_, _| {
            calls += 1;
            clock.store(finish, Ordering::SeqCst);
            vec![7_u8]
        });
        if finish == 205 {
            assert!(matches!(
                result,
                Err(AgentdCellParameterErrorV1::Closure(
                    CellParameterClosureErrorV1::Clock
                ))
            ));
        } else {
            assert!(matches!(
                result,
                Err(AgentdCellParameterErrorV1::Closure(_))
            ));
        }
        assert_eq!(calls, 1);
        clock.store(/*value*/ 210, Ordering::SeqCst);
        assert!(matches!(
            reader.with_current_material(|_, _| calls += 1),
            Err(AgentdCellParameterErrorV1::Invalidated)
        ));
        assert_eq!(calls, 1);
        assert!(case.parameters.try_lock().is_ok());
        assert!(case.published.artifacts.try_lock().is_ok());
    }
}

#[test]
fn legacy_single_sample_and_callback_error_remain_distinct() {
    let case = case();
    let calls = Arc::new(AtomicUsize::new(/*value*/ 0));
    let sampled = Arc::clone(&calls);
    let mut reader = load_clock(
        &case,
        Box::new(move || {
            sampled.fetch_add(/*value*/ 1, Ordering::SeqCst);
            20
        }),
    );
    calls.store(/*value*/ 0, Ordering::SeqCst);
    reader.require_current().expect("legacy refresh");
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    let result = reader.with_current_material(|_, _| Err::<(), _>("numeric rejection"));
    assert_eq!(
        result.expect("owner remains valid"),
        Err("numeric rejection")
    );
    assert_eq!(calls.load(Ordering::SeqCst), 3);
    reader
        .require_current()
        .expect("numerical error is not owner replacement");
    assert_eq!(calls.load(Ordering::SeqCst), 4);
}

#[test]
fn busy_original_owner_rejects_without_callback_or_retry() {
    for parameters in [true, false] {
        let case = case();
        let mut reader = case.loaded();
        let mut calls = 0;
        let mut check = || {
            assert!(matches!(
                reader.with_current_material(|_, _| calls += 1),
                Err(AgentdCellParameterErrorV1::Busy)
            ));
        };
        if parameters {
            let _held = case.parameters.lock().expect("parameter contention");
            check();
        } else {
            let _held = case
                .published
                .artifacts
                .lock()
                .expect("artifact contention");
            check();
        }
        assert_eq!(calls, 0);
        assert!(matches!(
            reader.require_current(),
            Err(AgentdCellParameterErrorV1::Invalidated)
        ));
        assert!(case.parameters.try_lock().is_ok());
        assert!(case.published.artifacts.try_lock().is_ok());
    }
}

#[test]
fn callback_panic_keeps_original_guards_and_reader_fail_closed() {
    let case = case();
    let mut reader = case.loaded();
    let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        reader.with_current_material::<()>(|_, _| panic!("explicit callback failure"))
    }));
    assert!(result.is_err());
    assert!(case.parameters.is_poisoned());
    assert!(case.published.artifacts.is_poisoned());
    assert!(matches!(
        reader.require_current(),
        Err(AgentdCellParameterErrorV1::Invalidated)
    ));
}
