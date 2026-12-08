//! Content-bound external DEV observations. This authenticates no historical
//! worker or native Observer and supplies no Decision, propensity or risk claim.
//! This adapter accepts only the original frozen five-suite protocol. Its full
//! file hash and the PLAN's canonical content hash are distinct byte domains.

use codex_hepta_types::Digest32;
use serde::Serialize;

use crate::SemanticPredictionResultV1 as Result;
use crate::source_memory_raw::RawObject;

#[path = "external_finite_observation_checks.rs"]
mod checks;

#[cfg(test)]
#[path = "external_finite_observation_tests.rs"]
mod tests;

const PROTOCOL_FILE_SHA: &str = "f620881fc984e3056e09135d25a602d54363069003d5d365974fbd62ce51539f";
const PROTOCOL_CONTENT_SHA: &str =
    "94264d4cde984ef68960abb06cff2eb30443d3531a2a34724a01cf2dd536c2dc";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ExternalFiniteObservationPinsV1 {
    pub plan: Digest32,
    pub attempt: Digest32,
    pub execution: Digest32,
    pub observation: Digest32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum ExternalFiniteSuiteResultV1 {
    Failure,
    NoObservedFailure,
    Unknown,
}

/// Only a complete original-byte join constructs this value. A later native
/// owner may attest its receipt/import; that cannot backdate execution custody.
pub struct ExternalFiniteObservationV1 {
    pins: ExternalFiniteObservationPinsV1,
    event: Digest32,
    receipt: Digest32,
    result: ExternalFiniteSuiteResultV1,
    originals: [String; 4],
}

impl ExternalFiniteObservationV1 {
    pub fn from_original_bytes(
        plan: &[u8],
        attempt: &[u8],
        execution: &[u8],
        observation: &[u8],
        pins: ExternalFiniteObservationPinsV1,
    ) -> Result<Self> {
        let original = [plan, attempt, execution, observation];
        for (bytes, expected) in
            original
                .iter()
                .zip([pins.plan, pins.attempt, pins.execution, pins.observation])
        {
            if bytes.is_empty()
                || bytes.len() > 4 * 1024 * 1024
                || Digest32::of_bytes(bytes) != expected
            {
                return Err("exact bounded external original bytes required".into());
            }
        }
        let p = RawObject::parse(plan)?;
        p.fields("schema protocol_sha256 protocol sources runtime events")?;
        let a = RawObject::parse(attempt)?;
        a.fields("schema plan_sha256 slot public event random_bytes population_indices inputs")?;
        let e = RawObject::parse(execution)?;
        let o = RawObject::parse(observation)?;
        o.fields("admitted_complete_child receipt receipt_content_sha256 reported_solve_attempts unknown_reason")?;
        if p.text("schema")? != "hepta.event-memory-dev-plan.v1"
            || a.text("schema")? != "hepta.event-memory-attempt.v1"
            || e.text("schema")? != "hepta.event-memory-process.v1"
            || e.text("role")? != "suite"
            || p.digest("protocol_sha256")?.to_string() != PROTOCOL_FILE_SHA
            || p.hash("protocol")?.to_string() != PROTOCOL_CONTENT_SHA
            || a.digest("plan_sha256")? != pins.plan
            || e.digest("plan_sha256")? != pins.plan
            || e.digest("attempt_sha256")? != pins.attempt
        {
            return Err("external plan/attempt/execution identity differs".into());
        }
        let r = o.object("receipt")?;
        r.fields("schema operation_id public event source_group split origin checks")?;
        let origin = r.object("origin")?;
        origin.fields("attempt_sha256 execution_receipt_sha256")?;
        if r.text("schema")? != "hepta.event-scoped-observation.v1"
            || r.text("source_group")? != "development/public-event-memory"
            || r.text("split")? != "train"
            || r.digest("operation_id")? != pins.attempt
            || origin.digest("attempt_sha256")? != pins.attempt
            || origin.digest("execution_receipt_sha256")? != pins.execution
            || r.raw("public")? != a.raw("public")?
            || r.raw("event")? != a.raw("event")?
            || o.digest("receipt_content_sha256")? != o.hash("receipt")?
        {
            return Err("external observation does not join full originals".into());
        }
        let inputs = checks::attempt_inputs(&p, &a)?;
        let result = match checks::child_result(&p, &a, &e, &inputs, pins.attempt) {
            Ok((failed, original_checks)) => {
                if r.raw("checks")? != original_checks {
                    return Err("observation changed original verified checks".into());
                }
                o.require_literal("admitted_complete_child", "true")?;
                o.require_literal("reported_solve_attempts", "4")?;
                o.require_literal("unknown_reason", "null")?;
                if failed {
                    ExternalFiniteSuiteResultV1::Failure
                } else {
                    ExternalFiniteSuiteResultV1::NoObservedFailure
                }
            }
            Err(_) => {
                o.require_literal("admitted_complete_child", "false")?;
                o.require_literal("reported_solve_attempts", "null")?;
                r.require_literal("checks", "[]")?;
                let reason = o.text("unknown_reason")?;
                if reason.is_empty() || reason.len() > 4096 {
                    return Err("bounded external unknown reason required".into());
                }
                ExternalFiniteSuiteResultV1::Unknown
            }
        };
        Ok(Self {
            pins,
            event: r.hash("event")?,
            receipt: o.hash("receipt")?,
            result,
            originals: original
                .map(|bytes| String::from_utf8(bytes.to_vec()))
                .into_iter()
                .collect::<std::result::Result<Vec<_>, _>>()?
                .try_into()
                .map_err(|_| "four originals required")?,
        })
    }
    pub fn pins(&self) -> ExternalFiniteObservationPinsV1 {
        self.pins
    }
    pub fn event_digest(&self) -> Digest32 {
        self.event
    }
    pub fn receipt_digest(&self) -> Digest32 {
        self.receipt
    }
    pub fn result(&self) -> ExternalFiniteSuiteResultV1 {
        self.result
    }

    /// Complete original documents fit the actual Memory body's 64 KiB bound.
    /// This is descriptive source material, not an owner signature or Dataset.
    pub(crate) fn memory_body(&self) -> Result<String> {
        let body = serde_json::to_string(
            &serde_json::json!({"schema":"hepta.external-finite-observation.import-source.v1",
            "origin":"content-bound-external-unanchored", "native_execution_custody":false, "independent_science_n":0,
            "adoption_status":"NO_ADOPTION", "operation_sha256":self.pins.attempt.to_string(), "event_sha256":self.event.to_string(),
            "receipt_content_sha256":self.receipt.to_string(), "suite_result":self.result,
            "original_plan":self.originals[0], "original_attempt":self.originals[1], "original_execution":self.originals[2], "original_observation":self.originals[3]}),
        )?;
        if body.len() > 64 * 1024 {
            return Err("complete imported Memory body exceeds native bound".into());
        }
        Ok(body)
    }
}
