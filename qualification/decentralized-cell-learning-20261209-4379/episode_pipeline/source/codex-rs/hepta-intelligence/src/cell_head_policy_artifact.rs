//! Bounded persistence and deterministic action semantics for a real CellHead.
//!
//! This is the HCHPOL01 profile, not the native cell-circuit JSON profile. A
//! decoded artifact is reconstructed by CellHeadV1::new, including its canonical
//! parameter digest. Source permission and deployment remain host-owned.

use std::collections::BTreeSet;
use std::error::Error;
use std::fmt;

use codex_hepta_neuron::CellHeadError;
use codex_hepta_neuron::CellHeadOutputV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::MAX_CELL_HEAD_ACTION_WIDTH_V1;
use codex_hepta_neuron::MAX_CELL_HEAD_INPUT_WIDTH_V1;
use codex_hepta_neuron::MAX_CELL_HEAD_PARAMS_V1;
use codex_hepta_neuron::MAX_CELL_HEAD_Q24_V1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

const MAGIC: &[u8; 8] = b"HCHPOL01";
const MAX_BYTES: usize = 16 * 1024 * 1024;
const MAX_ID_BYTES: usize = 256;

/// Actual head plus ordered labels and a complete deterministic action rule.
/// Ties, insufficient positive margin and native uncertainty abstention select
/// the explicit abstention action. No softmax or teacher probability is inferred.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadPolicyV1 {
    head: CellHeadV1,
    ordered_actions: Vec<StableId>,
    abstention_action: StableId,
    minimum_margin_q24: i64,
}

impl CellHeadPolicyV1 {
    pub fn new(
        head: CellHeadV1,
        ordered_actions: Vec<StableId>,
        abstention_action: StableId,
        minimum_margin_q24: i64,
    ) -> Result<Self, CellHeadPolicyErrorV1> {
        let actions: BTreeSet<_> = ordered_actions.iter().collect();
        if ordered_actions.len() != head.action_width()
            || actions.len() != ordered_actions.len()
            || actions.contains(&abstention_action)
            || !(0..=2 * MAX_CELL_HEAD_Q24_V1).contains(&minimum_margin_q24)
        {
            return Err(CellHeadPolicyErrorV1::ActionContract);
        }
        Ok(Self {
            head,
            ordered_actions,
            abstention_action,
            minimum_margin_q24,
        })
    }

    #[must_use]
    pub fn head(&self) -> &CellHeadV1 {
        &self.head
    }

    #[must_use]
    pub fn ordered_actions(&self) -> &[StableId] {
        &self.ordered_actions
    }

    #[must_use]
    pub fn abstention_action(&self) -> &StableId {
        &self.abstention_action
    }

    /// Execute the actual Q24 head; a returned probability-one action follows
    /// this profile's declared rule, not an inferred stochastic teacher policy.
    pub fn evaluate(
        &self,
        batch: &SharedFeatureBatchV1,
    ) -> Result<(StableId, CellHeadOutputV1), CellHeadPolicyErrorV1> {
        let output = self.head.evaluate(batch)?;
        let mut ranked: Vec<_> = output
            .action_logits_q24
            .iter()
            .copied()
            .enumerate()
            .collect();
        ranked.sort_by(|left, right| right.1.cmp(&left.1).then(left.0.cmp(&right.0)));
        let winner = ranked
            .first()
            .ok_or(CellHeadPolicyErrorV1::ActionContract)?;
        let insufficient_margin = ranked.get(1).is_some_and(|runner_up| {
            let margin = winner.1 - runner_up.1;
            margin == 0 || margin < self.minimum_margin_q24
        });
        let action = if output.abstain || insufficient_margin {
            self.abstention_action.clone()
        } else {
            self.ordered_actions[winner.0].clone()
        };
        Ok((action, output))
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellHeadPolicyErrorV1 {
    Encoding,
    ResourceLimit,
    ActionContract,
    Head(CellHeadError),
}

impl fmt::Display for CellHeadPolicyErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for CellHeadPolicyErrorV1 {}
impl From<CellHeadError> for CellHeadPolicyErrorV1 {
    fn from(value: CellHeadError) -> Self {
        Self::Head(value)
    }
}

/// Identity of the codec and action rule; exact runtime bytes are bound
/// separately by ProductArtifactPayloadV1's runtime_digest.
#[must_use]
pub fn cell_head_policy_adapter_digest_v1() -> Digest32 {
    Digest32::of_bytes(b"hepta.cell-head.policy.HCHPOL01.be.v1;canonical-head;ordered-actions;strict-unique-max;gap-at-least-minimum;native-uncertainty-or-tie-or-low-gap=explicit-abstention")
}

/// Canonical owned bytes for later immutable ProductArtifactPayloadV1 borrowing.
pub fn encode_cell_head_policy_v1(policy: &CellHeadPolicyV1) -> Vec<u8> {
    let head = &policy.head;
    let mut bytes = MAGIC.to_vec();
    push_id(&mut bytes, head.cell_id());
    bytes.extend_from_slice(&head.generation().get().to_be_bytes());
    bytes.extend_from_slice(head.encoder_digest().as_array());
    bytes.extend_from_slice(head.head_digest().as_array());
    bytes.extend_from_slice(&(head.input_width() as u32).to_be_bytes());
    bytes.extend_from_slice(&(head.action_width() as u32).to_be_bytes());
    bytes.extend_from_slice(&head.abstain_threshold_q24().to_be_bytes());
    bytes.extend_from_slice(&policy.minimum_margin_q24.to_be_bytes());
    for action in &policy.ordered_actions {
        push_id(&mut bytes, action);
    }
    push_id(&mut bytes, &policy.abstention_action);
    for value in head.weights_q24().iter().chain(head.bias_q24()) {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    bytes
}

/// Decode only this bounded profile, reject trailing/truncated input, and
/// reconstruct the real head. Neither bytes nor their digest grant source use.
pub fn decode_cell_head_policy_v1(bytes: &[u8]) -> Result<CellHeadPolicyV1, CellHeadPolicyErrorV1> {
    if bytes.len() > MAX_BYTES {
        return Err(CellHeadPolicyErrorV1::ResourceLimit);
    }
    let mut reader = Reader { bytes, offset: 0 };
    if reader.take(MAGIC.len())? != MAGIC {
        return Err(CellHeadPolicyErrorV1::Encoding);
    }
    let cell_id = reader.id()?;
    let generation = Generation::new(u64::from_be_bytes(reader.array()?))
        .map_err(|_| CellHeadPolicyErrorV1::Encoding)?;
    let encoder = Digest32::from_array(reader.array()?);
    let expected_head = Digest32::from_array(reader.array()?);
    let width = u32::from_be_bytes(reader.array()?) as usize;
    let actions = u32::from_be_bytes(reader.array()?) as usize;
    if !(1..=MAX_CELL_HEAD_INPUT_WIDTH_V1).contains(&width)
        || !(1..=MAX_CELL_HEAD_ACTION_WIDTH_V1).contains(&actions)
    {
        return Err(CellHeadPolicyErrorV1::ResourceLimit);
    }
    let rows = actions + 2;
    let count = rows
        .checked_mul(width)
        .filter(|value| *value <= MAX_CELL_HEAD_PARAMS_V1)
        .ok_or(CellHeadPolicyErrorV1::ResourceLimit)?;
    let threshold = i64::from_be_bytes(reader.array()?);
    let margin = i64::from_be_bytes(reader.array()?);
    let ordered_actions = (0..actions)
        .map(|_| reader.id())
        .collect::<Result<Vec<_>, _>>()?;
    let abstention = reader.id()?;
    if bytes.len() - reader.offset != (count + rows) * 8 {
        return Err(CellHeadPolicyErrorV1::Encoding);
    }
    let weights = (0..count)
        .map(|_| reader.array().map(i64::from_be_bytes))
        .collect::<Result<Vec<_>, _>>()?;
    let bias = (0..rows)
        .map(|_| reader.array().map(i64::from_be_bytes))
        .collect::<Result<Vec<_>, _>>()?;
    let head = CellHeadV1::new(
        cell_id,
        generation,
        encoder,
        expected_head,
        width,
        actions,
        weights,
        bias,
        threshold,
    )?;
    CellHeadPolicyV1::new(head, ordered_actions, abstention, margin)
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    bytes.extend_from_slice(&(value.as_str().len() as u16).to_be_bytes());
    bytes.extend_from_slice(value.as_str().as_bytes());
}

struct Reader<'a> {
    bytes: &'a [u8],
    offset: usize,
}

impl<'a> Reader<'a> {
    fn take(&mut self, count: usize) -> Result<&'a [u8], CellHeadPolicyErrorV1> {
        let end = self
            .offset
            .checked_add(count)
            .filter(|end| *end <= self.bytes.len())
            .ok_or(CellHeadPolicyErrorV1::Encoding)?;
        let value = &self.bytes[self.offset..end];
        self.offset = end;
        Ok(value)
    }

    fn array<const N: usize>(&mut self) -> Result<[u8; N], CellHeadPolicyErrorV1> {
        self.take(N)?
            .try_into()
            .map_err(|_| CellHeadPolicyErrorV1::Encoding)
    }

    fn id(&mut self) -> Result<StableId, CellHeadPolicyErrorV1> {
        let length = u16::from_be_bytes(self.array()?) as usize;
        if !(1..=MAX_ID_BYTES).contains(&length) {
            return Err(CellHeadPolicyErrorV1::ResourceLimit);
        }
        let text =
            std::str::from_utf8(self.take(length)?).map_err(|_| CellHeadPolicyErrorV1::Encoding)?;
        StableId::new(text).map_err(|_| CellHeadPolicyErrorV1::Encoding)
    }
}

#[cfg(test)]
#[path = "cell_head_policy_artifact_tests.rs"]
mod tests;
