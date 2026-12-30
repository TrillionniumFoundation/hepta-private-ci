use super::AdmittedObservation;
use super::ObservationState;
use super::SNAPSHOT_SCHEMA;
use super::action_surface_digest;
use super::validate_action_target;
use crate::DocumentIdentity;
use crate::MAX_SAFE_INTEGER;
use crate::canonical_json;
use crate::sha256_hex;
use serde_json::Value;
use serde_json::json;
use url::Url;

fn make_document(generation: u64, revision: u64) -> DocumentIdentity {
    DocumentIdentity::new(
        Url::parse("https://example.test/form").expect("test URL"),
        generation,
        revision,
    )
    .expect("HTTP document")
}

fn observation() -> Value {
    json!({
        "schema": "hepta.browser.semantic-observation.v1",
        "title": "Form",
        "visibleText": "Ready",
        "links": [],
        "controls": [{
            "selector": "input:nth-of-type(1)",
            "tag": "input",
            "type": "text",
            "role": "",
            "name": "",
            "ariaLabel": "",
            "placeholder": "",
            "disabled": false,
            "checked": false,
        }],
        "forms": [],
        "viewport": {"width": 1280, "height": 720},
        "truncated": false,
    })
}

fn admitted() -> (
    ObservationState,
    DocumentIdentity,
    Value,
    AdmittedObservation,
) {
    let mut state = ObservationState::default();
    let document = make_document(3, 8);
    let wire = state
        .admit(document.clone(), observation(), 4096)
        .expect("observation");
    let snapshot = state.prepare(&document, &wire).expect("snapshot");
    (state, document, wire, snapshot)
}

#[test]
fn repeated_observation_advances_snapshot_without_advancing_physical_load() {
    let (mut state, document, first, _) = admitted();
    let second = state
        .admit(document.clone(), observation(), 4096)
        .expect("second");
    assert_eq!(first["pageGeneration"], second["pageGeneration"]);
    assert_eq!(
        first["physicalDocumentDigest"],
        second["physicalDocumentDigest"]
    );
    assert_eq!(first["semanticDigest"], second["semanticDigest"]);
    assert_eq!(first["observationRevision"], 1);
    assert_eq!(second["observationRevision"], 2);
    assert_ne!(first["documentDigest"], second["documentDigest"]);
    assert!(state.prepare(&document, &first).is_err());
    assert!(state.prepare(&document, &second).is_ok());
    assert_eq!(document.page_generation, 3);
    assert_eq!(
        document,
        super::super::DocumentIdentity::new(document.url.clone(), 3, 8,)
            .expect("physical identity")
    );
}

#[test]
fn snapshot_binds_physical_document_generation_and_semantics() {
    let (state, document, wire, _) = admitted();
    let expected = json!({
        "schema": SNAPSHOT_SCHEMA,
        "origin": document.origin,
        "pageGeneration": 3,
        "physicalDocumentDigest": document.digest,
        "observationRevision": 1,
        "semanticDigest": sha256_hex(canonical_json(&observation()).as_bytes()),
    });
    assert_eq!(
        wire["documentDigest"],
        sha256_hex(canonical_json(&expected).as_bytes())
    );
    assert!(state.prepare(&make_document(4, 8), &wire).is_err());
    assert!(state.prepare(&make_document(3, 9), &wire).is_err());
    let mut changed_page = wire.clone();
    changed_page["pageGeneration"] = json!(2);
    assert!(state.prepare(&document, &changed_page).is_err());
    let mut changed_digest = wire.clone();
    changed_digest["documentDigest"] = json!("2".repeat(64));
    assert!(state.prepare(&document, &changed_digest).is_err());
    let changed_url =
        DocumentIdentity::new(Url::parse("https://example.test/other").expect("URL"), 3, 8)
            .expect("document");
    assert!(state.prepare(&changed_url, &wire).is_err());
}

#[test]
fn internal_physical_projection_preserves_original_operation_payload() {
    let (_, document, wire, snapshot) = admitted();
    let mut payload = wire.clone();
    payload["operationId"] = json!("operation.1");
    payload["typedAction"] =
        json!({"kind": "type", "selector": "input:nth-of-type(1)", "text": "value"});
    let before = canonical_json(&payload);
    let original_digest = sha256_hex(before.as_bytes());
    let projected = snapshot
        .physical_payload(&payload)
        .expect("physical projection");
    assert_eq!(projected["documentDigest"], document.digest);
    assert!(document.matches(&projected));
    assert_eq!(canonical_json(&payload), before);
    assert_eq!(
        sha256_hex(canonical_json(&payload).as_bytes()),
        original_digest
    );
    assert_ne!(projected["documentDigest"], payload["documentDigest"]);
    assert_eq!(projected["operationId"], payload["operationId"]);
    assert_eq!(projected["typedAction"], payload["typedAction"]);
}

#[test]
fn invalidation_and_revision_exhaustion_never_reuse_an_observation() {
    let (mut state, document, wire, _) = admitted();
    state.invalidate();
    assert!(state.prepare(&document, &wire).is_err());
    let next = state
        .admit(document.clone(), observation(), 4096)
        .expect("next");
    assert_eq!(next["observationRevision"], 2);
    state.invalidate();
    state.revision = MAX_SAFE_INTEGER;
    assert!(
        state
            .admit(document.clone(), observation(), 4096)
            .unwrap_err()
            .contains("exhausted")
    );
    assert!(state.prepare(&document, &next).is_err());
    assert_eq!(state.revision, MAX_SAFE_INTEGER);
}

#[test]
fn malformed_or_over_budget_observations_cannot_create_a_snapshot() {
    let mut state = ObservationState::default();
    let doc = make_document(3, 8);
    assert!(state.admit(doc.clone(), observation(), 511).is_err());
    assert!(state.admit(doc.clone(), observation(), 262_145).is_err());
    let mut wrong_schema = observation();
    wrong_schema["schema"] = json!("unknown");
    assert!(state.admit(doc.clone(), wrong_schema, 4096).is_err());
    let mut bad_controls = observation();
    bad_controls["controls"] = json!({});
    assert!(state.admit(doc.clone(), bad_controls, 4096).is_err());
    let mut oversized = observation();
    oversized["visibleText"] = json!("x".repeat(8192));
    assert!(state.admit(doc.clone(), oversized, 4096).is_err());
    assert_eq!(state.revision, 0);
    assert!(state.admitted.is_none());
}

#[test]
fn actionable_drift_is_rejected_before_a_prepared_effect() {
    let (_, _, _, snapshot) = admitted();
    let mut current = observation();
    current["visibleText"] = json!("counter updated");
    snapshot
        .verify_surface(&current)
        .expect("non-actionable text");
    current["controls"][0]["disabled"] = json!(true);
    assert!(
        snapshot
            .verify_surface(&current)
            .unwrap_err()
            .contains("surface drifted")
    );
}

#[test]
fn fixed_action_guard_keeps_surface_validation_before_the_action() {
    let (_, _, _, snapshot) = admitted();
    let marker = "(()=>{window.effectCount+=1;return true;})()";
    let script = snapshot.guard_script(marker).expect("guard");
    assert!(
        script
            .find("JSON.stringify(canonical(surface))")
            .expect("guard position")
            < script.find(marker).expect("effect position")
    );
    assert!(script.contains("return false;"));
    assert!(script.contains("JSON.parse("));
    assert!(script.contains("input:nth-of-type(1)"));
}

#[test]
fn action_surface_digest_ignores_visible_text_but_tracks_actionable_drift() {
    let base = json!({
        "schema": "hepta.browser.semantic-observation.v1",
        "title": "Title A",
        "visibleText": "dynamic counter 1",
        "links": [{"text":"A","href":"https://example.com/a","selector":"a:nth-of-type(1)"}],
        "controls": [{"selector":"button:nth-of-type(1)","tag":"button","role":"","type":"","name":"","ariaLabel":"Go","placeholder":"","disabled":false,"checked":false}],
        "forms": [],
        "viewport": {"width":1280,"height":720},
        "truncated": false,
    });
    let text_changed = json!({
        "schema": "hepta.browser.semantic-observation.v1",
        "title": "Title B",
        "visibleText": "dynamic counter 2",
        "links": [{"text":"A","href":"https://example.com/a","selector":"a:nth-of-type(1)"}],
        "controls": [{"selector":"button:nth-of-type(1)","tag":"button","role":"","type":"","name":"","ariaLabel":"Go","placeholder":"","disabled":false,"checked":false}],
        "forms": [],
        "viewport": {"width":1280,"height":720},
        "truncated": false,
    });
    let control_changed = json!({
        "schema": "hepta.browser.semantic-observation.v1",
        "title": "Title B",
        "visibleText": "dynamic counter 2",
        "links": [{"text":"A","href":"https://example.com/a","selector":"a:nth-of-type(1)"}],
        "controls": [{"selector":"button:nth-of-type(1)","tag":"button","role":"","type":"","name":"","ariaLabel":"Go","placeholder":"","disabled":true,"checked":false}],
        "forms": [],
        "viewport": {"width":1280,"height":720},
        "truncated": false,
    });
    assert_eq!(
        action_surface_digest(&base).expect("base digest"),
        action_surface_digest(&text_changed).expect("text digest"),
    );
    assert_ne!(
        action_surface_digest(&base).expect("base digest"),
        action_surface_digest(&control_changed).expect("control digest"),
    );
}

#[test]
fn page_local_action_selector_must_be_observed_and_sensitive_targets_fail_closed() {
    let observation = json!({
        "controls": [
            {"selector":"button:nth-of-type(1)","tag":"button","type":"","disabled":false},
            {"selector":"input:nth-of-type(1)","tag":"input","type":"text","disabled":false},
            {"selector":"input:nth-of-type(2)","tag":"input","type":"password","disabled":false},
            {"selector":"input:nth-of-type(3)","tag":"input","type":"text","disabled":true}
        ]
    });

    let click_value = json!({"kind":"click","selector":"button:nth-of-type(1)"});
    assert!(
        validate_action_target(click_value.as_object().expect("click object"), &observation,)
            .is_ok()
    );

    let missing_value = json!({"kind":"click","selector":"#not-observed"});
    assert!(
        validate_action_target(
            missing_value.as_object().expect("missing object"),
            &observation,
        )
        .unwrap_err()
        .contains("not in the admitted action surface")
    );

    let password_value = json!({
        "kind":"type",
        "selector":"input:nth-of-type(2)",
        "text":"secret"
    });
    assert!(
        validate_action_target(
            password_value.as_object().expect("password object"),
            &observation,
        )
        .unwrap_err()
        .contains("password")
    );

    let disabled_value = json!({
        "kind":"type",
        "selector":"input:nth-of-type(3)",
        "text":"blocked"
    });
    assert!(
        validate_action_target(
            disabled_value.as_object().expect("disabled object"),
            &observation,
        )
        .unwrap_err()
        .contains("disabled")
    );
}

#[test]
fn snapshot_wire_digest_matches_the_node_canonical_vector() {
    let value = json!({"schema":"hepta.browser.observation-snapshot.v1","origin":"https://example.test","pageGeneration":3,"physicalDocumentDigest":"1111111111111111111111111111111111111111111111111111111111111111","observationRevision":1,"semanticDigest":"2222222222222222222222222222222222222222222222222222222222222222"});
    assert_eq!(
        canonical_json(&value),
        "{\"observationRevision\":1,\"origin\":\"https://example.test\",\"pageGeneration\":3,\"physicalDocumentDigest\":\"1111111111111111111111111111111111111111111111111111111111111111\",\"schema\":\"hepta.browser.observation-snapshot.v1\",\"semanticDigest\":\"2222222222222222222222222222222222222222222222222222222222222222\"}"
    );
    assert_eq!(
        sha256_hex(canonical_json(&value).as_bytes()),
        "19ad22d11c36b045d54d761c4b3c195b96dd29b6095c203be9590404b3d9755c"
    );
}

#[test]
fn fixed_action_guard_preserves_precondition_failure_and_actual_effect_errors() {
    let (_, _, _, snapshot) = admitted();
    let script = snapshot
        .guard_script("(()=>{globalThis.effectCount+=1;return true;})()")
        .expect("guard");
    run_guard_case(
        &script,
        "",
        "assert.equal(eval(guarded),true);assert.equal(effectCount,1);",
    );
    run_guard_case(
        &script,
        "input.disabled=true;",
        "assert.equal(eval(guarded),false);assert.equal(effectCount,0);",
    );
    run_guard_case(
        &script,
        "document.querySelectorAll=()=>{throw new Error('snapshot failure');};",
        "assert.equal(eval(guarded),false);assert.equal(effectCount,0);",
    );
    let effect_error = snapshot
        .guard_script("(()=>{globalThis.effectCount+=1;throw new Error('effect failure');})()")
        .expect("guarded error");
    run_guard_case(
        &effect_error,
        "",
        "assert.throws(()=>eval(guarded),/effect failure/);assert.equal(effectCount,1);",
    );
}

fn run_guard_case(script: &str, preparation: &str, assertions: &str) {
    // Execute the exact generated script against a deterministic DOM fixture.
    // No browser, network or external effect is involved.
    let fixture = r#"
const assert=require('node:assert/strict');
globalThis.effectCount=0;
const input={
 nodeType:1,tagName:'INPUT',previousElementSibling:null,parentElement:null,
 disabled:false,checked:false,
 getClientRects(){return [{}];},
 getAttribute(name){return name==='type'?'text':null;}
};
globalThis.innerWidth=1280;globalThis.innerHeight=720;
globalThis.getComputedStyle=()=>({display:'block',visibility:'visible'});
globalThis.document={
 URL:'https://example.test/form',baseURI:'https://example.test/form',
 title:'Form',body:{innerText:'Ready'},forms:[],
 querySelector(selector){return selector==='input:nth-of-type(1)'?input:null;},
 querySelectorAll(selector){return selector==='a[href]'?[]:[input];}
};
"#;
    let encoded = serde_json::to_string(script).expect("script JSON");
    let program = format!("{fixture}\n{preparation}\nconst guarded={encoded};\n{assertions}");
    let output = std::process::Command::new("node")
        .args(["--input-type=commonjs", "--eval", &program])
        .output()
        .expect("Node is required by the Browser worker qualification");
    assert!(
        output.status.success(),
        "generated action guard failed: {}",
        String::from_utf8_lossy(&output.stderr)
    );
}
