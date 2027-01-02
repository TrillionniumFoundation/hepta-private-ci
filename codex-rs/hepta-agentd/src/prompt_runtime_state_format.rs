//! Disk format selection for existing canonical state and compacted identities.
//!
//! Main's formats 1..8 keep their exact representation before compaction.
//! Source format 2 is identified by its explicit compacted field. New combined
//! formats 9..16 retain the corresponding main capability flags without reusing
//! an old reader's version number.

use super::AgentdPromptRuntimeError;
use super::CANONICAL_COMPLETED_OUTPUT_RUNTIME_SCHEMA;
use super::COMPLETED_OUTPUT_RUNTIME_SCHEMA;
use super::PROMPT_RUNTIME_SCHEMA;
use super::PromptRuntimeState;
use super::StoredPromptRuntimeState;
use super::learning;
use super::recovery;

const COMPACTED_SCHEMA_OFFSET: u32 = 8;

pub(super) fn stored_schema(state: &PromptRuntimeState) -> u32 {
    let original = if state.learning_intent_schema {
        learning::LEARNING_INTENT_RUNTIME_SCHEMA
    } else if state.policy_ack_schema {
        if state.completed_output_schema {
            recovery::POLICY_ACK_COMPLETED_RUNTIME_SCHEMA
        } else {
            recovery::POLICY_ACK_RUNTIME_SCHEMA
        }
    } else {
        match (state.canonical_schema, state.completed_output_schema) {
            (false, false) => PROMPT_RUNTIME_SCHEMA,
            (true, false) => recovery::CANONICAL_RUNTIME_SCHEMA,
            (false, true) => COMPLETED_OUTPUT_RUNTIME_SCHEMA,
            (true, true) => CANONICAL_COMPLETED_OUTPUT_RUNTIME_SCHEMA,
        }
    };
    if state.compaction_schema {
        original + COMPACTED_SCHEMA_OFFSET
    } else {
        original
    }
}

pub(super) fn restore_schema(
    stored: &StoredPromptRuntimeState,
) -> Result<(u32, bool), AgentdPromptRuntimeError> {
    match (stored.schema, stored.compacted.is_some()) {
        (schema @ 1..=8, false) => Ok((schema, false)),
        // Source's schema 2 predates canonical fields. The ordinary-schema
        // validation rejects nonempty canonical data or completed-output data.
        (2, true) => Ok((PROMPT_RUNTIME_SCHEMA, true)),
        (schema @ 9..=16, true) => Ok((schema - COMPACTED_SCHEMA_OFFSET, true)),
        _ => Err(AgentdPromptRuntimeError::CorruptState),
    }
}
