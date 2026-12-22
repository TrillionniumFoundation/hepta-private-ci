use std::future::Future;
use std::future::poll_fn;
use std::panic::AssertUnwindSafe;
use std::panic::catch_unwind;
use std::pin::Pin;
use std::task::Context;
use std::task::Poll;
use std::task::Waker;
use std::thread;

use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use super::ACTIVE;
use super::FIXED_INPUT_BYTES;
use super::LearningEvidenceSignatureContextV1;
use super::strict_verifications;
use super::verify_exact;

fn active_size() -> Option<(usize, usize)> {
    ACTIVE.with(|active| {
        active
            .borrow()
            .as_ref()
            .map(|scope| (scope.equations.len(), scope.bytes))
    })
}

fn equation(seed: u8, message: &[u8]) -> ([u8; 32], [u8; 64]) {
    let signer = SigningKey::from_bytes(&[seed; 32]);
    (
        signer.verifying_key().to_bytes(),
        signer.sign(message).to_bytes(),
    )
}

fn poll_once<F: Future>(future: Pin<&mut F>) -> Poll<F::Output> {
    future.poll(&mut Context::from_waker(Waker::noop()))
}

#[test]
fn learning_evidence_signature_context_isolates_requests_and_later_child_poll() {
    let message = b"one request does not authorize another request";
    let (public, signature) = equation(/*seed*/ 31, message);
    let start = strict_verifications();
    let mut first = LearningEvidenceSignatureContextV1::new();
    let mut second = LearningEvidenceSignatureContextV1::new();
    first.run(|| assert_eq!(verify_exact(&public, message, &signature), Ok(())));
    second.run(|| assert_eq!(verify_exact(&public, message, &signature), Ok(())));
    assert_eq!(strict_verifications() - start, 2);
    first.run(|| assert_eq!(verify_exact(&public, message, &signature), Ok(())));
    assert_eq!(strict_verifications() - start, 2);

    // Creating an independent child future does not capture the parent's TLS.
    // Poll it separately only after the parent poll has returned Ready.
    let mut parent = Box::pin(first.run_future(poll_fn(move |_| {
        assert_eq!(verify_exact(&public, message, &signature), Ok(()));
        Poll::Ready(async move {
            assert_eq!(active_size(), None);
            assert_eq!(verify_exact(&public, message, &signature), Ok(()));
            assert_eq!(active_size(), None);
        })
    })));
    let child = match poll_once(parent.as_mut()) {
        Poll::Ready(child) => child,
        Poll::Pending => panic!("the parent only creates the child future"),
    };
    drop(parent);
    assert_eq!(active_size(), None);
    assert_eq!(strict_verifications() - start, 2);
    let mut child = Box::pin(child);
    assert!(matches!(poll_once(child.as_mut()), Poll::Ready(())));
    assert_eq!(strict_verifications() - start, 3);
    first.run(|| assert_eq!(verify_exact(&public, message, &signature), Ok(())));
    assert_eq!(strict_verifications() - start, 3);
    assert_eq!(active_size(), None);
}

#[test]
fn learning_evidence_signature_context_cancel_clears_before_and_after_first_poll() {
    let message = b"cancellation cannot retain a request's equations";
    let (public, signature) = equation(/*seed*/ 32, message);
    let mut context = LearningEvidenceSignatureContextV1::new();
    let start = strict_verifications();
    context.run(|| assert_eq!(verify_exact(&public, message, &signature), Ok(())));
    assert_eq!(strict_verifications() - start, 1);
    let never_polled = context.run_future(async {
        panic!("cancellation before polling must never execute the future");
    });
    drop(never_polled);
    context.run(|| assert_eq!(verify_exact(&public, message, &signature), Ok(())));
    assert_eq!(strict_verifications() - start, 2);

    let mut pending = Box::pin(context.run_future(poll_fn(|_| {
        assert_eq!(verify_exact(&public, message, &signature), Ok(()));
        Poll::<()>::Pending
    })));
    assert!(matches!(poll_once(pending.as_mut()), Poll::Pending));
    assert_eq!(active_size(), None);
    assert_eq!(strict_verifications() - start, 2);
    assert_eq!(verify_exact(&public, message, &signature), Ok(()));
    assert_eq!(strict_verifications() - start, 3);
    drop(pending);
    assert_eq!(active_size(), None);
    context.run(|| assert_eq!(verify_exact(&public, message, &signature), Ok(())));
    assert_eq!(strict_verifications() - start, 4);
}

#[test]
fn learning_evidence_signature_context_panic_restores_parent_and_clears_child() {
    let message = b"nested poll panic restores the exact parent";
    let (public, signature) = equation(/*seed*/ 33, message);
    let mut parent = LearningEvidenceSignatureContextV1::new();
    let start = strict_verifications();
    parent.run(|| {
        assert_eq!(verify_exact(&public, message, &signature), Ok(()));
        let expected_parent = Some((1, FIXED_INPUT_BYTES + message.len()));
        let mut child = LearningEvidenceSignatureContextV1::new();
        let mut pending = Box::pin(child.run_future(async {
            assert_eq!(active_size(), Some((0, 0)));
            assert_eq!(verify_exact(&public, message, &signature), Ok(()));
            panic!("exercise unwind during an actual inner future poll");
        }));
        let result = catch_unwind(AssertUnwindSafe(|| {
            let _ = poll_once(pending.as_mut());
        }));
        assert!(result.is_err());
        assert_eq!(active_size(), expected_parent);
        assert_eq!(verify_exact(&public, message, &signature), Ok(()));
        assert_eq!(strict_verifications() - start, 2);
        drop(pending);
        child.run(|| assert_eq!(verify_exact(&public, message, &signature), Ok(())));
        assert_eq!(strict_verifications() - start, 3);
        assert_eq!(active_size(), expected_parent);
        assert_eq!(verify_exact(&public, message, &signature), Ok(()));
        assert_eq!(strict_verifications() - start, 3);
    });
    assert_eq!(active_size(), None);
}

#[test]
fn learning_evidence_signature_context_moves_between_threads_without_tls_leaks() {
    let message = b"the request owns equations while its future is suspended";
    let (public, signature) = equation(/*seed*/ 34, message);
    let mut context = LearningEvidenceSignatureContextV1::new();
    let mut previously_polled = false;
    let pending = Box::pin(context.run_future(poll_fn(move |_| {
        let start = strict_verifications();
        assert_eq!(verify_exact(&public, message, &signature), Ok(()));
        if previously_polled {
            assert_eq!(strict_verifications() - start, 0);
            Poll::Ready(())
        } else {
            previously_polled = true;
            assert_eq!(strict_verifications() - start, 1);
            Poll::Pending
        }
    })));
    let completed = thread::scope(|scope| {
        let (pending, first_thread) = scope
            .spawn(move || {
                let mut pending = pending;
                assert_eq!(active_size(), None);
                let start = strict_verifications();
                assert!(matches!(poll_once(pending.as_mut()), Poll::Pending));
                assert_eq!(active_size(), None);
                assert_eq!(strict_verifications() - start, 1);
                assert_eq!(verify_exact(&public, message, &signature), Ok(()));
                assert_eq!(strict_verifications() - start, 2);
                (pending, thread::current().id())
            })
            .join()
            .expect("first executor thread");
        scope
            .spawn(move || {
                assert_ne!(thread::current().id(), first_thread);
                let mut pending = pending;
                assert_eq!(active_size(), None);
                let start = strict_verifications();
                assert!(matches!(poll_once(pending.as_mut()), Poll::Ready(())));
                assert_eq!(active_size(), None);
                assert_eq!(strict_verifications() - start, 0);
                assert_eq!(verify_exact(&public, message, &signature), Ok(()));
                assert_eq!(strict_verifications() - start, 1);
                pending
            })
            .join()
            .expect("second executor thread")
    });
    drop(completed);
    assert_eq!(active_size(), None);
    let start = strict_verifications();
    context.run(|| assert_eq!(verify_exact(&public, message, &signature), Ok(())));
    assert_eq!(strict_verifications() - start, 0);
    assert_eq!(active_size(), None);
}
