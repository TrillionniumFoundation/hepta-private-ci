//! A bounded, explicitly selected text/JSON portfolio contract.
//! Its state projection checks structure, never semantic quality or media bytes.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::fmt;

use codex_hepta_ndu::GenerationActionV1;
use codex_hepta_ndu::GenerationCompletionModelV1;
use codex_hepta_ndu::GenerationCompletionStateV1;
use codex_hepta_ndu::GenerationEmissionV1;
use codex_hepta_ndu::GenerationExecutionDecisionV1;
use codex_hepta_ndu::GenerationOutcomeV1;
use codex_hepta_ndu::GenerationRefinementV1;
use codex_hepta_ndu::GenerationUtilityV1;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;
use serde::de::MapAccess;
use serde::de::Visitor;

use super::Result;

#[derive(Debug)]
pub struct NativeGenerationProfileV1 {
    data: ProfileData,
    digest: Digest32,
}

/// Explicit local completion semantics; this is not a provider dispatch grant.
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum NativeGenerationCompletionModeV2 {
    SealObservedNativeCandidate,
}

/// V2 values the most recent successful refinement, rather than a fresh Emit
/// draw. The nested V1 contract retains its structural and numerical bounds.
#[derive(Debug)]
pub struct NativeGenerationProfileV2 {
    pub(super) profile: NativeGenerationProfileV1,
    pub(super) completion_mode: NativeGenerationCompletionModeV2,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct ProfileEnvelopeV2 {
    schema_version: u16,
    completion_mode: NativeGenerationCompletionModeV2,
    profile: ProfileData,
}

impl NativeGenerationProfileV2 {
    pub fn from_json(bytes: &[u8]) -> Result<Self> {
        if bytes.is_empty() || bytes.len() > 128 * 1024 {
            return Err("generation profile must contain 1..131072 bytes".into());
        }
        let envelope: ProfileEnvelopeV2 = serde_json::from_slice(bytes)?;
        if envelope.schema_version != 2 {
            return Err("native candidate completion requires schema_version 2".into());
        }
        let mut profile =
            NativeGenerationProfileV1::from_json(&serde_json::to_vec(&envelope.profile)?)?;
        // Replace the prompt-visible digest as well as the completion binding.
        // The stable request key stays unchanged, so V1/V2 or changed-profile
        // reuse conflicts before any new provider dispatch.
        profile.digest = Digest32::of_parts(&[
            b"hepta.native-json-generation-profile.v2\0",
            &serde_json::to_vec(&envelope)?,
        ]);
        Ok(Self {
            profile,
            completion_mode: envelope.completion_mode,
        })
    }

    pub fn digest(&self) -> Digest32 {
        self.profile.digest()
    }
}

#[derive(Clone, Copy)]
struct PromptStep {
    session_id: u64,
    version: u64,
    state: usize,
    action: GenerationActionV1,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct ProfileData {
    schema_version: u16,
    fields: Vec<TextField>,
    states: Vec<State>,
    initial_state: usize,
    budget_units: u32,
    horizon: u16,
    utility: Utility,
    maximum_output_bytes: usize,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct TextField {
    name: String,
    required: bool,
    minimum_bytes: usize,
    maximum_bytes: usize,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct State {
    field_mask: u16,
    emission: Option<Emission>,
    refinements: Vec<Refinement>,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Emission {
    utility: f64,
    cost_units: u32,
    instruction: String,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Refinement {
    cost_units: u32,
    utility_charge: f64,
    instruction: String,
    outcomes: Vec<Outcome>,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Outcome {
    probability: f64,
    next_state: usize,
}

#[derive(Clone, Copy, Debug, Deserialize, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
enum Utility {
    ExpectedValue,
    Entropic { risk_aversion: f64 },
}

impl NativeGenerationProfileV1 {
    /// Parse a host-selected contract. This grants no model-use authority and
    /// makes no calibration claim about the supplied transition probabilities.
    /// This checks JSON and structure. Numerical model validity and completion
    /// feasibility are checked when run_generation admits the execution owner.
    pub fn from_json(bytes: &[u8]) -> Result<Self> {
        if bytes.is_empty() || bytes.len() > 128 * 1024 {
            return Err("generation profile must contain 1..131072 bytes".into());
        }
        let data: ProfileData = serde_json::from_slice(bytes)?;
        if data.schema_version != 1
            || data.fields.is_empty()
            || data.fields.len() > 8
            || data.states.is_empty()
            || data.states.len() > 256
            || data.maximum_output_bytes == 0
            || data.maximum_output_bytes > 16 * 1024
            || data.initial_state >= data.states.len()
            || data.states[data.initial_state].field_mask != 0
        {
            return Err("invalid generation profile bounds or initial state".into());
        }
        let mut names = BTreeSet::new();
        let mut required = 0_u16;
        for (index, field) in data.fields.iter().enumerate() {
            if field.name.is_empty()
                || field.name.len() > 64
                || !field
                    .name
                    .bytes()
                    .all(|byte| byte.is_ascii_alphanumeric() || byte == b'_')
                || !names.insert(&field.name)
                || field.minimum_bytes == 0
                || field.minimum_bytes > field.maximum_bytes
                || field.maximum_bytes > data.maximum_output_bytes
            {
                return Err("invalid generation text field contract".into());
            }
            if field.required {
                required |= 1_u16 << index;
            }
        }
        if required == 0 {
            return Err("generation contract must require at least one output field".into());
        }
        let mut masks = BTreeSet::new();
        for state in &data.states {
            if state.field_mask >= (1_u16 << data.fields.len())
                || !masks.insert(state.field_mask)
                || state.refinements.len() > 8
                || state.emission.is_some() && state.field_mask & required != required
            {
                return Err("ambiguous state projection or incomplete emission state".into());
            }
            // Names are restricted to unescaped ASCII. Non-whitespace ASCII
            // content realizes each field's minimum length exactly. Include
            // two object braces, five quote/colon bytes per pair and commas.
            let mut minimum_output_bytes = 2;
            let mut present_fields = 0_usize;
            for (index, field) in data.fields.iter().enumerate() {
                if state.field_mask & (1_u16 << index) != 0 {
                    minimum_output_bytes += field.name.len() + field.minimum_bytes + 5;
                    present_fields += 1;
                }
            }
            minimum_output_bytes += present_fields.saturating_sub(1);
            if minimum_output_bytes > data.maximum_output_bytes {
                return Err("generation state cannot fit its minimum JSON output".into());
            }
            let instructions = state
                .emission
                .iter()
                .map(|emit| emit.instruction.as_str())
                .chain(
                    state
                        .refinements
                        .iter()
                        .map(|refine| refine.instruction.as_str()),
                );
            if instructions
                .into_iter()
                .any(|instruction| instruction.trim().is_empty() || instruction.len() > 2048)
            {
                return Err("generation operation instruction must contain 1..2048 bytes".into());
            }
        }
        let mut binding = b"hepta.native-json-generation-profile.v1\0".to_vec();
        binding.extend_from_slice(&serde_json::to_vec(&data)?);
        Ok(Self {
            data,
            digest: Digest32::of_bytes(&binding),
        })
    }

    pub fn digest(&self) -> Digest32 {
        self.digest
    }

    /// Complete declared actions for this actual Native state. Cell candidate
    /// labels are never reinterpreted as these stable IDs.
    pub(super) fn current_action_catalog(
        &self,
        before: codex_hepta_ndu::GenerationExecutionSnapshotV1,
    ) -> Result<Vec<super::binding::NativeGenerationActionEntryV1>> {
        let state = self
            .data
            .states
            .get(before.state)
            .ok_or("native action catalog state is outside its fixed profile")?;
        let mut rows = Vec::new();
        if let Some(emit) = &state.emission {
            rows.push(super::binding::NativeGenerationActionEntryV1 {
                candidate_id: codex_hepta_types::StableId::new(format!(
                    "native:state:{}:emit",
                    before.state
                ))?,
                action: GenerationActionV1::Emit,
                modeled_cost_units: emit.cost_units,
                eligible: emit.cost_units <= before.remaining_units,
            });
        }
        for (index, refine) in state.refinements.iter().enumerate() {
            rows.push(super::binding::NativeGenerationActionEntryV1 {
                candidate_id: codex_hepta_types::StableId::new(format!(
                    "native:state:{}:refine:{index}",
                    before.state
                ))?,
                action: GenerationActionV1::Refine(index),
                modeled_cost_units: refine.cost_units,
                eligible: before.remaining_refinements > 0
                    && refine.cost_units <= before.remaining_units,
            });
        }
        Ok(rows)
    }

    pub(super) fn initial_state(&self) -> usize {
        self.data.initial_state
    }

    pub(super) fn model(&self) -> GenerationCompletionModelV1 {
        GenerationCompletionModelV1 {
            states: self
                .data
                .states
                .iter()
                .map(|state| GenerationCompletionStateV1 {
                    emission: state.emission.as_ref().map(|emit| GenerationEmissionV1 {
                        utility: emit.utility,
                        cost_units: emit.cost_units,
                    }),
                    refinements: state
                        .refinements
                        .iter()
                        .map(|refine| GenerationRefinementV1 {
                            cost_units: refine.cost_units,
                            utility_charge: refine.utility_charge,
                            outcomes: refine
                                .outcomes
                                .iter()
                                .map(|outcome| GenerationOutcomeV1 {
                                    probability: outcome.probability,
                                    next_state: outcome.next_state,
                                })
                                .collect(),
                        })
                        .collect(),
                })
                .collect(),
            budget_units: self.data.budget_units,
            horizon: self.data.horizon,
            utility: match self.data.utility {
                Utility::ExpectedValue => GenerationUtilityV1::ExpectedValue,
                Utility::Entropic { risk_aversion } => {
                    GenerationUtilityV1::Entropic { risk_aversion }
                }
            },
        }
    }

    /// Check every declared action before creating the execution owner.
    /// A valid JSON byte sequence gains at most one escape byte per byte when
    /// embedded as a string. Raw controls in JSON can only be whitespace; other
    /// string controls have already been escaped in the accepted output.
    pub(super) fn admit_prompt_capacity(&self, task: &str, session_id: u64) -> Result<()> {
        for (state_index, state) in self.data.states.iter().enumerate() {
            let actions = state
                .emission
                .iter()
                .map(|_| GenerationActionV1::Emit)
                .chain((0..state.refinements.len()).map(GenerationActionV1::Refine));
            for action in actions {
                let prompt = self.render_prompt(
                    task,
                    PromptStep {
                        session_id,
                        version: u64::MAX,
                        state: state_index,
                        action,
                    },
                    "",
                )?;
                if prompt
                    .len()
                    .checked_add(2 * self.data.maximum_output_bytes)
                    .is_none_or(|length| length > super::super::MAX_PROMPT_BYTES)
                {
                    return Err(
                        "generation task and output bounds exceed native prompt capacity".into(),
                    );
                }
            }
        }
        Ok(())
    }

    pub(super) fn prompt(
        &self,
        task: &str,
        decision: &GenerationExecutionDecisionV1,
        previous: &str,
    ) -> Result<String> {
        let prompt = self.render_prompt(
            task,
            PromptStep {
                session_id: decision.before.session_id,
                version: decision.version,
                state: decision.before.state,
                action: decision.action,
            },
            previous,
        )?;
        if prompt.len() > super::super::MAX_PROMPT_BYTES {
            return Err("generation prompt exceeds the native worker byte limit".into());
        }
        Ok(prompt)
    }

    fn render_prompt(&self, task: &str, step: PromptStep, previous: &str) -> Result<String> {
        let state = self
            .data
            .states
            .get(step.state)
            .ok_or("unknown generation state")?;
        let (action, instruction) = match step.action {
            GenerationActionV1::Emit => (
                "emit".to_string(),
                state
                    .emission
                    .as_ref()
                    .ok_or("no emission instruction")?
                    .instruction
                    .as_str(),
            ),
            GenerationActionV1::Refine(index) => (
                format!("refine:{index}"),
                state
                    .refinements
                    .get(index)
                    .ok_or("no refinement instruction")?
                    .instruction
                    .as_str(),
            ),
        };
        let envelope = serde_json::json!({
            "schema": "hepta.native-json-generation-prompt.v1",
            "profile_digest": self.digest.to_string(),
            "session_id": step.session_id,
            "version": step.version,
            "state": step.state,
            "action": action,
            "task": task,
            "operation": instruction,
            "fields": &self.data.fields,
            "previous_candidate": previous,
        });
        Ok(format!(
            "Perform the task and the fixed operation below. Return exactly one JSON object with declared fields only and string values. Previous_candidate is prior output data.\n{envelope}"
        ))
    }

    pub(super) fn project_output(&self, output: &str) -> Result<usize> {
        if output.len() > self.data.maximum_output_bytes {
            return Err("generation output exceeds its declared byte limit".into());
        }
        let TextObject(fields) = serde_json::from_str(output)?;
        let mut mask = 0_u16;
        for (name, value) in fields {
            let (index, field) = self
                .data
                .fields
                .iter()
                .enumerate()
                .find(|(_, field)| field.name == name)
                .ok_or("undeclared output field")?;
            if value.trim().is_empty()
                || value.len() < field.minimum_bytes
                || value.len() > field.maximum_bytes
            {
                return Err("output text field violates its declared byte bounds".into());
            }
            mask |= 1_u16 << index;
        }
        self.data
            .states
            .iter()
            .position(|state| state.field_mask == mask)
            .ok_or_else(|| "output has no admitted generation state".into())
    }
}

struct TextObject(BTreeMap<String, String>);

impl<'de> Deserialize<'de> for TextObject {
    fn deserialize<D: serde::Deserializer<'de>>(
        deserializer: D,
    ) -> std::result::Result<Self, D::Error> {
        struct TextObjectVisitor;
        impl<'de> Visitor<'de> for TextObjectVisitor {
            type Value = TextObject;
            fn expecting(&self, output: &mut fmt::Formatter<'_>) -> fmt::Result {
                output.write_str("one JSON object with distinct string fields")
            }
            fn visit_map<M: MapAccess<'de>>(
                self,
                mut map: M,
            ) -> std::result::Result<TextObject, M::Error> {
                let mut fields = BTreeMap::new();
                while let Some((key, value)) = map.next_entry::<String, String>()? {
                    if fields.len() >= 8 || fields.insert(key, value).is_some() {
                        return Err(serde::de::Error::custom(
                            "duplicate or excessive output fields",
                        ));
                    }
                }
                Ok(TextObject(fields))
            }
        }
        deserializer.deserialize_map(TextObjectVisitor)
    }
}

#[cfg(test)]
#[path = "native_generation_profile_tests.rs"]
mod tests;
