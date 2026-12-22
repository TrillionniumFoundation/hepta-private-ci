//! Driver for unmodified frozen cognitive revision observations.

#![allow(dead_code)]

#[path = "sources/codex-rs/hepta-memory/src/cognitive_model.rs"]
mod cognitive_model;
#[path = "sources/codex-rs/hepta-memory/src/framing.rs"]
mod framing;
mod original_logic;

use std::io::BufRead;
use std::io::Write;

use codex_hepta_contracts::Sha256Digest;
use cognitive_model::CognitiveScope;
use cognitive_model::MemoryLifecycleState;
use cognitive_model::MemoryRevisionDraft;
use cognitive_model::MemoryVerification;
use original_logic::CognitiveStoreError;
use serde_json::json;
use serde_json::Value;

fn scope(value: &Value, current: bool) -> CognitiveScope {
    match value["kind"].as_str().expect("scope kind") {
        "agent" => CognitiveScope::AgentPrivate,
        "workspace" => {
            let value = value["digest"].as_str().expect("workspace digest");
            let workspace_sha256 = if current {
                // Current rows reach the decision only after original decode_scope.
                Sha256Digest::parse(value.to_string()).expect("decoded current scope")
            } else {
                // The original public type also permits unchecked serde construction.
                serde_json::from_value::<Sha256Digest>(json!(value))
                    .expect("original draft digest deserialization")
            };
            CognitiveScope::WorkspacePrivate { workspace_sha256 }
        }
        other => panic!("unknown typed scope {other}"),
    }
}

fn draft(value: &Value) -> MemoryRevisionDraft {
    let transition = value["operation"].as_u64().expect("operation") == 1;
    let lifecycle = match value["draft_lifecycle"].as_str().expect("draft lifecycle") {
        "active" => MemoryLifecycleState::Active,
        "tombstoned" => MemoryLifecycleState::Tombstoned {
            reason: value["reason"].as_str().unwrap_or("retired").to_string(),
        },
        other => panic!("unknown typed lifecycle {other}"),
    };
    MemoryRevisionDraft {
        scope: if transition {
            scope(&value["draft_scope"], false)
        } else {
            CognitiveScope::AgentPrivate
        },
        content: value["content"].as_str().unwrap_or("x").to_string(),
        verification: MemoryVerification::Verified,
        lifecycle,
        valid_from_unix_seconds: value["valid_from"].as_i64().unwrap_or(0),
        valid_to_unix_seconds: value["valid_to"].as_i64(),
        citations: Vec::new(),
    }
}

fn error(value: CognitiveStoreError) -> Value {
    let (class, message) = match value {
        CognitiveStoreError::Invalid(message) => ("Invalid", message),
        CognitiveStoreError::AccessDenied(message) => ("AccessDenied", message),
        CognitiveStoreError::Conflict(message) => ("Conflict", message),
        CognitiveStoreError::Corrupt(message) => ("Corrupt", message),
        CognitiveStoreError::Unavailable(message) => ("Unavailable", message),
    };
    json!({"status": "error", "class": class, "message": message})
}

fn evaluate(value: &Value) -> Value {
    let draft = draft(value);
    match value["operation"].as_u64().expect("operation") {
        0 => match original_logic::validate_revision_draft(&draft) {
            Ok(()) => json!({"status": "accepted", "next_revision": null}),
            Err(value) => error(value),
        },
        1 => match original_logic::transition(
            value["current_revision"]
                .as_i64()
                .expect("current signed revision"),
            value["expected_revision"]
                .as_u64()
                .expect("expected unsigned revision"),
            scope(&value["current_scope"], true),
            value["current_lifecycle"]
                .as_str()
                .expect("current lifecycle")
                .to_string(),
            &draft,
        ) {
            Ok(next_revision) => json!({"status": "accepted", "next_revision": next_revision}),
            Err(value) => error(value),
        },
        other => panic!("unknown observation phase {other}"),
    }
}

fn main() {
    let input = std::io::stdin();
    let output = std::io::stdout();
    let mut output = std::io::BufWriter::new(output.lock());
    for line in input.lock().lines() {
        let line = line.expect("read original observation");
        let value: Value = serde_json::from_str(&line).expect("parse original observation");
        serde_json::to_writer(&mut output, &evaluate(&value)).expect("write original result");
        output.write_all(b"\n").expect("write result delimiter");
    }
    output.flush().expect("flush original results");
}
