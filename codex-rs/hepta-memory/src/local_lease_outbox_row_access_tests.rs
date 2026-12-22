//! Shared validator regression sources. No database or candidate interpreter.
use super::super::AgentId;
use super::super::LocalLeaseOutboxError;
use super::super::Sha256Digest;
use super::super::checked_event_row;
use super::super::checked_lease_rows;
use super::super::checked_occurrence_outcome;
use super::super::checked_outbox_row;
use super::super::event_digest;
use super::super::outbox_digest;
use super::CheckedRow;
use super::CognitiveStoreError;
use crate::cognitive_test_support::agent_id;
use pretty_assertions::assert_eq;
use std::cell::RefCell;
use std::collections::BTreeMap;

#[derive(Clone)]
enum Value {
    Text(String),
    Integer(i64),
    Null,
    Missing(&'static str),
}
struct ScriptRow {
    values: BTreeMap<String, Value>,
    reads: RefCell<Vec<String>>,
}
impl ScriptRow {
    fn new(values: impl IntoIterator<Item = (&'static str, Value)>) -> Self {
        Self {
            values: values
                .into_iter()
                .map(|(key, value)| (key.to_owned(), value))
                .collect(),
            reads: RefCell::new(Vec::new()),
        }
    }
    fn value(&self, kind: &str, column: &str) -> Result<Value, CognitiveStoreError> {
        self.reads.borrow_mut().push(format!("{kind}:{column}"));
        match self
            .values
            .get(column)
            .unwrap_or_else(|| panic!("unexpected read {kind}:{column}"))
            .clone()
        {
            Value::Missing(name) => Err(crate::cognitive_store::unavailable(
                sqlx::Error::ColumnNotFound(name.into()),
            )),
            value => Ok(value),
        }
    }
}
impl CheckedRow for ScriptRow {
    fn get_text(&self, column: &str) -> Result<String, CognitiveStoreError> {
        match self.value("text", column)? {
            Value::Text(value) => Ok(value),
            Value::Null => Ok(String::new()),
            _ => panic!("unexpected text getter"),
        }
    }
    fn get_i64(&self, column: &str) -> Result<i64, CognitiveStoreError> {
        match self.value("i64", column)? {
            Value::Integer(value) => Ok(value),
            Value::Null => Ok(0),
            _ => panic!("unexpected integer getter"),
        }
    }
    fn get_optional_i64(&self, column: &str) -> Result<Option<i64>, CognitiveStoreError> {
        match self.value("optional", column)? {
            Value::Integer(value) => Ok(Some(value)),
            Value::Null => Ok(None),
            _ => panic!("unexpected optional getter"),
        }
    }
}

#[test]
fn lease_capacity_precedes_every_column_even_on_the_first_row() {
    let rows: Vec<_> = (0..4097).map(|_| ScriptRow::new([])).collect();
    let error = checked_lease_rows(&rows, "lease", &agent_id(/*suffix*/ 1)).unwrap_err();
    assert!(matches!(error, LocalLeaseOutboxError::Corrupt(ref value)
        if value == "lease journal exceeds 4096 rows"));
    assert!(rows.iter().all(|row| row.reads.borrow().is_empty()));
}

#[test]
fn contiguous_sequence_precedes_owner_and_later_decode_errors() {
    let rows = [ScriptRow::new([("lease_sequence", Value::Integer(2))])];
    let error = checked_lease_rows(&rows, "lease", &agent_id(/*suffix*/ 1)).unwrap_err();
    assert!(matches!(error, LocalLeaseOutboxError::Corrupt(ref value)
        if value == "lease sequence is not contiguous"));
    assert_eq!(*rows[0].reads.borrow(), ["i64:lease_sequence"]);
}

#[test]
fn negative_sequence_and_foreign_owner_keep_the_original_first_error() {
    let rows = [ScriptRow::new([("lease_sequence", Value::Integer(-1))])];
    let error = checked_lease_rows(&rows, "lease", &agent_id(/*suffix*/ 1)).unwrap_err();
    assert!(matches!(error, LocalLeaseOutboxError::Corrupt(ref value)
        if value == "lease_sequence is negative"));
    let rows = [ScriptRow::new([
        ("lease_sequence", Value::Integer(1)),
        (
            "owner_agent_id",
            Value::Text(agent_id(/*suffix*/ 2).as_str().into()),
        ),
    ])];
    let error = checked_lease_rows(&rows, "lease", &agent_id(/*suffix*/ 1)).unwrap_err();
    assert!(matches!(error, LocalLeaseOutboxError::Corrupt(ref value)
        if value == "local lease journal contains a foreign owner"));
    assert_eq!(
        *rows[0].reads.borrow(),
        ["i64:lease_sequence", "text:owner_agent_id"]
    );
}

#[test]
fn zero_generation_is_rejected_before_fence_and_binding_reads() {
    let rows = [ScriptRow::new([
        ("lease_sequence", Value::Integer(1)),
        (
            "owner_agent_id",
            Value::Text(agent_id(/*suffix*/ 1).as_str().into()),
        ),
        ("generation", Value::Integer(0)),
    ])];
    let error = checked_lease_rows(&rows, "lease", &agent_id(/*suffix*/ 1)).unwrap_err();
    assert!(matches!(error, LocalLeaseOutboxError::Invalid(ref value)
        if value == "generation must be non-zero"));
    assert_eq!(rows[0].reads.borrow().last().unwrap(), "i64:generation");
}

#[test]
fn partially_populated_binding_precedes_previous_hash_decoding() {
    let rows = [ScriptRow::new([
        ("lease_sequence", Value::Integer(1)),
        (
            "owner_agent_id",
            Value::Text(agent_id(/*suffix*/ 1).as_str().into()),
        ),
        ("generation", Value::Integer(1)),
        ("fencing_token", Value::Text("fence".into())),
        ("state", Value::Text("active".into())),
        ("authority_epoch", Value::Integer(1)),
        ("owner_epoch", Value::Null),
        ("lease_expires_at_unix_seconds", Value::Null),
    ])];
    let error = checked_lease_rows(&rows, "lease", &agent_id(/*suffix*/ 1)).unwrap_err();
    assert!(matches!(error, LocalLeaseOutboxError::Corrupt(ref value)
        if value == "lease binding columns are partially populated"));
    assert_eq!(
        rows[0].reads.borrow().last().unwrap(),
        "optional:lease_expires_at_unix_seconds"
    );
}

fn event(owner: &AgentId, payload: &str, fence: &str) -> ScriptRow {
    let payload_sha = Sha256Digest::for_bytes(payload.as_bytes());
    let previous = Sha256Digest::for_bytes(b"previous");
    let digest = event_digest(
        "lease",
        /*sequence*/ 1,
        "event",
        "occurrence",
        owner,
        /*generation*/ 1,
        fence,
        "indeterminate",
        &payload_sha,
        &previous,
    );
    ScriptRow::new([
        ("event_sequence", Value::Integer(1)),
        ("event_id", Value::Text("event".into())),
        ("occurrence_key", Value::Text("occurrence".into())),
        ("owner_agent_id", Value::Text(owner.as_str().into())),
        ("generation", Value::Integer(1)),
        ("fencing_token", Value::Text(fence.into())),
        ("event_kind", Value::Text("indeterminate".into())),
        ("payload_json", Value::Text(payload.into())),
        ("payload_sha256", Value::Text(payload_sha.as_str().into())),
        ("previous_sha256", Value::Text(previous.as_str().into())),
        ("event_sha256", Value::Text(digest.as_str().into())),
    ])
}

#[test]
fn stored_event_text_does_not_gain_request_nul_validation() {
    let row = event(&agent_id(/*suffix*/ 1), "stored\0payload", "stored\0fence");
    let value = checked_event_row("lease", &row).unwrap();
    assert_eq!(value.payload_json.as_bytes(), b"stored\0payload");
    assert_eq!(value.fencing_token.as_bytes(), b"stored\0fence");
}

#[test]
fn event_field_decode_errors_precede_later_payload_hash_comparison() {
    let mut row = event(&agent_id(/*suffix*/ 1), "payload", "fence");
    row.values
        .insert("payload_json".into(), Value::Text("changed".into()));
    row.values
        .insert("event_sha256".into(), Value::Missing("event_sha256"));
    let error = checked_event_row("lease", &row).unwrap_err();
    let expected: LocalLeaseOutboxError =
        crate::cognitive_store::unavailable(sqlx::Error::ColumnNotFound("event_sha256".into()))
            .into();
    assert_eq!(format!("{error:?}"), format!("{expected:?}"));
    assert_eq!(row.reads.borrow().last().unwrap(), "text:event_sha256");
}

#[test]
fn occurrence_owner_error_precedes_outcome_transition_policy() {
    // A valid row with a foreign owner and transition-before-admission shape.
    // The exact original owner error must occur before any HIA/outcome call.
    let rows = [event(&agent_id(/*suffix*/ 2), "payload", "fence")];
    let error = checked_occurrence_outcome(&rows, "lease", "occurrence", &agent_id(/*suffix*/ 1))
        .unwrap_err();
    assert!(matches!(error, LocalLeaseOutboxError::Corrupt(ref value)
        if value == "occurrence event belongs to a foreign owner"));
}

#[test]
fn stored_outbox_payload_and_fence_keep_original_full_bytes() {
    let owner = agent_id(/*suffix*/ 1);
    let payload = "stored\0outbox";
    let fence = "fence\0stored";
    let payload_sha = Sha256Digest::for_bytes(payload.as_bytes());
    let previous = Sha256Digest::for_bytes(b"previous");
    let digest = outbox_digest(
        "lease",
        /*sequence*/ 1,
        "outbox",
        "event",
        "occurrence",
        &owner,
        /*generation*/ 1,
        fence,
        "topic",
        &payload_sha,
        &previous,
    );
    let row = ScriptRow::new([
        ("outbox_sequence", Value::Integer(1)),
        ("outbox_id", Value::Text("outbox".into())),
        ("event_id", Value::Text("event".into())),
        ("occurrence_key", Value::Text("occurrence".into())),
        ("owner_agent_id", Value::Text(owner.as_str().into())),
        ("generation", Value::Integer(1)),
        ("fencing_token", Value::Text(fence.into())),
        ("topic", Value::Text("topic".into())),
        ("payload_json", Value::Text(payload.into())),
        ("payload_sha256", Value::Text(payload_sha.as_str().into())),
        ("previous_sha256", Value::Text(previous.as_str().into())),
        ("outbox_sha256", Value::Text(digest.as_str().into())),
    ]);
    let value = checked_outbox_row("lease", &row).unwrap();
    assert_eq!(value.payload_json.as_bytes(), payload.as_bytes());
    assert_eq!(value.fencing_token.as_bytes(), fence.as_bytes());
}
