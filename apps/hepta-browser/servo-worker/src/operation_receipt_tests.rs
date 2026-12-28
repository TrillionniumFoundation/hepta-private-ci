use super::*;

fn document(page_generation: u64, url: &str) -> DocumentIdentity {
    DocumentIdentity::new(Url::parse(url).expect("test URL"), page_generation, 1)
        .expect("HTTP document")
}

#[test]
fn navigation_terminality_binds_exact_target_generation_and_url() {
    assert_eq!(
        navigation_observation(
            2,
            Some("https://example.com/b"),
            true,
            2,
            "https://example.com/b"
        ),
        NavigationObservation::MatchingDocument,
    );
    assert_eq!(
        navigation_observation(
            1,
            Some("https://example.com/a"),
            true,
            2,
            "https://example.com/b"
        ),
        NavigationObservation::Waiting,
    );
    assert_eq!(
        navigation_observation(
            2,
            Some("https://example.com/b"),
            false,
            2,
            "https://example.com/b"
        ),
        NavigationObservation::Waiting,
    );
    assert_eq!(
        navigation_observation(
            2,
            Some("https://example.com/redirect"),
            true,
            2,
            "https://example.com/b"
        ),
        NavigationObservation::DifferentDocument,
    );
}

#[test]
fn newer_navigation_cannot_complete_an_older_operation() {
    assert_eq!(
        navigation_observation(
            3,
            Some("https://example.com/b"),
            false,
            2,
            "https://example.com/a"
        ),
        NavigationObservation::Superseded,
    );
    assert_eq!(
        navigation_observation(
            3,
            Some("https://example.com/b"),
            true,
            2,
            "https://example.com/a"
        ),
        NavigationObservation::Superseded,
    );
}

#[test]
fn document_actions_require_the_exact_observed_document_identity() {
    let first = document(7, "https://example.com/a");
    let second = document(8, "https://example.com/b");
    assert!(source_document_matches(
        Some(&first),
        first.page_generation,
        Some(&first.digest),
    ));
    assert!(!source_document_matches(
        Some(&second),
        first.page_generation,
        Some(&first.digest),
    ));
    assert!(!source_document_matches(
        Some(&first),
        first.page_generation,
        Some(&second.digest),
    ));
}

#[test]
fn fixed_action_templates_recheck_the_observed_url() {
    let mut click = Map::new();
    click.insert("selector".to_string(), Value::String("#submit".to_string()));
    let script = bind_fixed_script(
        &fixed_click(&click).expect("click action"),
        &Url::parse("https://example.com/form").expect("test URL"),
    )
    .expect("bound script");
    assert!(script.contains("location.href!==\"https://example.com/form\""));
}

fn navigation_observation(
    current_page_generation: u64,
    current_url: Option<&str>,
    load_complete: bool,
    target_page_generation: u64,
    target_url: &str,
) -> NavigationObservation {
    let navigation = PendingNavigation {
        page_generation: target_page_generation,
        load_revision: 1,
        target: Url::parse(target_url).expect("target URL"),
    };
    let current = current_url.map(|value| Url::parse(value).expect("current URL"));
    navigation.observe(current_page_generation, 1, current.as_ref(), load_complete)
}

fn source_document_matches(
    current: Option<&DocumentIdentity>,
    page_generation: u64,
    document_digest: Option<&str>,
) -> bool {
    current.is_some_and(|document| {
        document
            .matches(&json!({"pageGeneration": page_generation, "documentDigest": document_digest}))
    })
}

fn pending(payload_digest: String) -> StoredOperation {
    StoredOperation {
        payload_digest,
        terminal: None,
        pending_navigation: None,
        pending_script: None,
    }
}

#[test]
fn terminal_receipt_binds_operation_payload_and_observed_document() {
    let source = document(7, "https://example.com/a");
    let payload_digest = sha256_hex(b"original full request");
    let effect = succeeded("click", &sha256_hex(b"actual outcome"));
    let mut first = pending(payload_digest.clone());
    first
        .observe_terminal("operation.first", &effect, 7, Some(&source))
        .expect("terminal observation");
    let receipt = operation_receipt("operation.first", &first, 7, Some(&source));
    assert_eq!(receipt["operationId"], "operation.first");
    assert_eq!(receipt["operationPayloadDigest"], payload_digest);
    assert_eq!(receipt["observedPageGeneration"], 7);
    assert_eq!(receipt["observedDocumentDigest"], source.digest);
    assert_eq!(receipt["terminalObserved"], true);
    let mut second = pending(payload_digest);
    second
        .observe_terminal("operation.second", &effect, 7, Some(&source))
        .expect("second identity");
    assert_ne!(first.terminal, second.terminal);
    let mut changed = pending(sha256_hex(b"different complete request"));
    changed
        .observe_terminal("operation.first", &effect, 7, Some(&source))
        .expect("changed request");
    assert_ne!(first.terminal, changed.terminal);
}

#[test]
fn saved_terminal_does_not_move_with_the_next_document_or_later_observation() {
    let source = document(7, "https://example.com/a");
    let next = document(8, "https://example.com/b");
    let mut operation = pending(sha256_hex(b"request"));
    operation
        .observe_terminal(
            "operation.1",
            &succeeded("click", &sha256_hex(b"outcome")),
            7,
            Some(&source),
        )
        .expect("first terminal");
    let first = operation_receipt("operation.1", &operation, 7, Some(&source));
    operation
        .observe_terminal(
            "operation.1",
            &failed("click", "later unrelated failure"),
            8,
            Some(&next),
        )
        .expect("terminal retained");
    assert_eq!(
        operation_receipt("operation.1", &operation, 8, Some(&next)),
        first
    );
}

#[test]
fn late_script_result_is_retained_by_the_original_operation() {
    let source = document(7, "https://example.com/a");
    let result = Rc::new(RefCell::new(None));
    let callback = result.clone();
    let mut operation = pending(sha256_hex(b"request"));
    operation.pending_script = Some(PendingScript {
        source: source.clone(),
        action: "click".to_string(),
        result,
    });
    assert_eq!(
        operation_receipt("operation.1", &operation, 7, Some(&source))["terminalObserved"],
        false
    );
    let script = operation
        .pending_script
        .as_ref()
        .expect("retained callback owner");
    assert!(Rc::ptr_eq(&script.result, &callback));
    assert_eq!(
        script.observe(Some(&source), &sha256_hex(b"outcome"))["terminalObserved"],
        false
    );
    *callback.borrow_mut() = Some(Ok(true));
    let observed = script.observe(Some(&source), &sha256_hex(b"outcome"));
    assert_eq!(
        script.observe(Some(&source), &sha256_hex(b"outcome")),
        observed
    );
    operation
        .observe_terminal("operation.1", &observed, 7, Some(&source))
        .expect("late actual result");
    assert_eq!(
        operation_receipt("operation.1", &operation, 7, Some(&source))["status"],
        "succeeded"
    );
    assert!(operation.pending_script.is_none());
}

#[test]
fn document_change_and_evaluation_error_do_not_manufacture_a_failed_action() {
    let source = document(7, "https://example.com/a");
    let reloaded = DocumentIdentity::new(source.url.clone(), 7, 2).expect("reloaded document");
    let result = Rc::new(RefCell::new(Some(Ok(true))));
    let script = PendingScript {
        source: source.clone(),
        action: "click".to_string(),
        result: result.clone(),
    };
    assert_eq!(
        script.observe(Some(&reloaded), &sha256_hex(b"outcome"))["terminalObserved"],
        false
    );
    assert_eq!(
        script.observe(None, &sha256_hex(b"outcome"))["terminalObserved"],
        false
    );
    *result.borrow_mut() = Some(Err("callback failed after entry".to_string()));
    assert_eq!(
        script.observe(Some(&source), &sha256_hex(b"outcome"))["terminalObserved"],
        false
    );
}

#[test]
fn requested_load_consumes_one_reservation_and_external_loads_advance_generation() {
    assert_eq!(
        advance_page_generation(0, 0, 1, None).expect("private bootstrap"),
        (0, None)
    );
    assert_eq!(
        advance_page_generation(1, 1, 2, Some(2)).expect("admitted navigation"),
        (1, None)
    );
    assert_eq!(
        advance_page_generation(1, 2, 3, None).expect("same URL reload"),
        (2, None)
    );
    assert_eq!(
        advance_page_generation(1, 1, 3, Some(2)).expect("requested plus additional load"),
        (2, None)
    );
    assert_eq!(
        advance_page_generation(1, 1, 1, Some(2)).expect("request still pending"),
        (1, Some(2))
    );
}

#[test]
fn load_identity_regression_and_safe_integer_exhaustion_are_refused() {
    assert!(advance_page_generation(1, 3, 2, None).is_err());
    assert!(advance_page_generation(1, MAX_SAFE_INTEGER, MAX_SAFE_INTEGER + 1, None).is_err());
    assert!(advance_page_generation(MAX_SAFE_INTEGER, 1, 2, None).is_err());
    assert_eq!(
        advance_page_generation(MAX_SAFE_INTEGER, 1, 2, Some(2))
            .expect("one already-reserved generation"),
        (MAX_SAFE_INTEGER, None)
    );
}
