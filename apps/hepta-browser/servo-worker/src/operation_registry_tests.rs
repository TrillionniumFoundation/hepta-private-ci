use std::cell::RefCell;
use std::rc::Rc;

use url::Url;

use super::super::DocumentIdentity;
use super::super::operation_receipt::PendingScript;
use super::super::operation_receipt::operation_receipt;
use super::super::sha256_hex;
use super::super::succeeded;
use super::MAX_RETAINED_OPERATION_IDENTITIES;
use super::OperationRegistry;

fn document() -> DocumentIdentity {
    DocumentIdentity::new(
        Url::parse("https://example.com/form").expect("test URL"),
        /*page_generation*/ 7,
        /*load_revision*/ 1,
    )
    .expect("HTTP document")
}

fn fill(registry: &mut OperationRegistry, payload_digest: &str) {
    for index in 0..MAX_RETAINED_OPERATION_IDENTITIES {
        registry
            .reserve(&format!("operation.{index}"), payload_digest)
            .expect("within the worker lifetime limit");
    }
}

#[test]
fn full_registry_retains_pending_callbacks_and_replays_exact_terminal_receipts() {
    let payload_digest = sha256_hex(b"original request");
    let source = document();
    let mut registry = OperationRegistry::new();
    fill(&mut registry, &payload_digest);
    let callback = Rc::new(RefCell::new(None));
    registry
        .get_mut("operation.0")
        .expect("pending entry")
        .pending_script = Some(PendingScript {
        source: source.clone(),
        action: "click".to_string(),
        result: Rc::clone(&callback),
    });
    registry
        .get_mut("operation.1")
        .expect("terminal entry")
        .observe_terminal(
            "operation.1",
            &succeeded("click", &sha256_hex(b"observed outcome")),
            source.page_generation,
            Some(&source),
        )
        .expect("observed terminal");
    let terminal = operation_receipt(
        "operation.1",
        registry.get("operation.1").expect("retained terminal"),
        source.page_generation,
        Some(&source),
    );
    assert_eq!(registry.entries.len(), MAX_RETAINED_OPERATION_IDENTITIES);
    assert_eq!(
        registry
            .reserve("operation.new", &payload_digest)
            .err()
            .as_deref(),
        Some("worker operation identity capacity exhausted"),
    );
    let pending = registry
        .replay("operation.0", &payload_digest)
        .expect("valid replay")
        .expect("same pending");
    assert!(pending.terminal.is_none());
    assert!(Rc::ptr_eq(
        &pending
            .pending_script
            .as_ref()
            .expect("callback retained")
            .result,
        &callback
    ));
    let replay = registry
        .replay("operation.1", &payload_digest)
        .expect("valid replay")
        .expect("same terminal");
    assert_eq!(operation_receipt("operation.1", replay, 0, None), terminal);
    assert_eq!(
        registry
            .replay("operation.1", &sha256_hex(b"changed request"))
            .err()
            .as_deref(),
        Some("operation identity was reused with changed worker payload"),
    );
    assert!(
        registry
            .replay("operation.new", &payload_digest)
            .expect("unknown ID")
            .is_none()
    );
    for index in 0..MAX_RETAINED_OPERATION_IDENTITIES {
        assert!(registry.get(&format!("operation.{index}")).is_some());
    }
    assert_eq!(registry.entries.len(), MAX_RETAINED_OPERATION_IDENTITIES);
}

#[test]
fn actual_late_observation_remains_available_but_does_not_reopen_new_id_capacity() {
    let payload_digest = sha256_hex(b"request with a late script result");
    let source = document();
    let mut registry = OperationRegistry::new();
    fill(&mut registry, &payload_digest);
    let callback = Rc::new(RefCell::new(None));
    registry
        .get_mut("operation.0")
        .expect("original entry")
        .pending_script = Some(PendingScript {
        source: source.clone(),
        action: "click".to_string(),
        result: Rc::clone(&callback),
    });
    assert!(registry.reserve("operation.new", &payload_digest).is_err());
    *callback.borrow_mut() = Some(Ok(true));
    let prior = registry
        .get_mut("operation.0")
        .expect("same original entry");
    let observation = prior
        .pending_script
        .as_ref()
        .expect("same callback")
        .observe(Some(&source), &sha256_hex(b"actual outcome"));
    prior
        .observe_terminal(
            "operation.0",
            &observation,
            source.page_generation,
            Some(&source),
        )
        .expect("actual terminal observation");
    assert!(prior.pending_script.is_none());
    let terminal = operation_receipt("operation.0", prior, source.page_generation, Some(&source));
    assert_eq!(terminal["status"], "succeeded");
    assert_eq!(terminal["terminalObserved"], true);
    assert_eq!(Rc::strong_count(&callback), 1);
    assert_eq!(
        registry
            .reserve("operation.new", &payload_digest)
            .err()
            .as_deref(),
        Some("worker operation identity capacity exhausted"),
    );
    assert_eq!(
        operation_receipt(
            "operation.0",
            registry
                .replay("operation.0", &payload_digest)
                .expect("replay")
                .expect("retained terminal"),
            0,
            None
        ),
        terminal,
    );
    assert_eq!(registry.entries.len(), MAX_RETAINED_OPERATION_IDENTITIES);
}

#[test]
fn reservation_never_overwrites_an_existing_identity_and_rejects_unbounded_ids() {
    let payload_digest = sha256_hex(b"original request");
    let mut registry = OperationRegistry::new();
    registry
        .reserve("operation.0", &payload_digest)
        .expect("original reservation");
    let original = registry.get("operation.0").expect("original entry") as *const _;
    assert!(registry.reserve("operation.0", &payload_digest).is_err());
    assert!(
        registry
            .reserve("operation.0", &sha256_hex(b"replacement request"))
            .is_err()
    );
    assert_eq!(
        registry.get("operation.0").expect("same entry") as *const _,
        original
    );
    assert_eq!(
        registry
            .get("operation.0")
            .expect("same entry")
            .payload_digest,
        payload_digest
    );
    for invalid in [
        String::new(),
        "x".repeat(129),
        "operation/invalid".to_string(),
    ] {
        assert!(registry.reserve(&invalid, &payload_digest).is_err());
        assert!(registry.replay(&invalid, &payload_digest).is_err());
    }
    assert_eq!(registry.entries.len(), 1);
}
