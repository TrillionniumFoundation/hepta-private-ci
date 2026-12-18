//! Exact input-word observation of one real owner terminal CE evaluation.
//! The detached record supplies no policy, publication or numeric-error authority.

use std::fmt::Write;

use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::FrozenOwnerTerminalJointV1;
use super::OwnerTerminalJointError;
use super::OwnerTerminalJointEstimateV1;
use super::admit;
use super::evaluate_terminal_joint_from_owner_v1;
use crate::WorkControlV1;

const MAX_INPUT_BYTES: usize = 192 * 1024;
const SCHEME: &[u8] = b"hepta.owner-terminal-joint.numeric-observation.v1";

/// Created only by evaluating the private owner candidate and revalidating it.
/// No constructor accepts a public prediction, caller point or continuation.
#[derive(Clone, Debug, PartialEq)]
pub struct OwnerTerminalNumericObservationV1 {
    point: OwnerTerminalJointEstimateV1,
    input_json: String,
    input_digest: Digest32,
    observation_digest: Digest32,
}

impl OwnerTerminalNumericObservationV1 {
    pub fn point(&self) -> &OwnerTerminalJointEstimateV1 {
        &self.point
    }

    /// Canonical numeric-only JSON: exact integer counts and original F64 bits.
    /// A downstream interval checker still has its own finite input domain.
    pub fn input_json(&self) -> &str {
        &self.input_json
    }

    pub fn input_digest(&self) -> Digest32 {
        self.input_digest
    }

    pub fn observation_digest(&self) -> Digest32 {
        self.observation_digest
    }
}

impl FrozenOwnerTerminalJointV1 {
    /// Capture one existing owner evaluation without a second point computation.
    /// The original observed-unit terminal profile has exactly zero continuation.
    /// Structural work admission is conservative, not a CPU/RSS measurement or
    /// a cumulative budget shared across multiple calls. Deadline/cancel is the
    /// same caller-owned control throughout evaluation, encoding and revalidation.
    pub fn observe_numeric_from_owner_v1(
        &self,
        owner: &LedgerWriter,
        action: &StableId,
        now: u64,
        control: &WorkControlV1,
    ) -> Result<OwnerTerminalNumericObservationV1, OwnerTerminalJointError> {
        let samples = self.frozen.plan.samples.len();
        let base_work = self.frozen.dataset.snapshot.source_record_digests.len() + 4 * samples;
        // Freeze bounds source rows and samples by 4096; fit bounds each atom set.
        admit(control, (base_work + samples) as u64)?;
        let point = evaluate_terminal_joint_from_owner_v1(owner, self, action, now, control)?;
        let estimate = &point.estimate;
        let mut input_json = format!(
            "{{\"eta_f64_bits\":\"{:016x}\",\"point_f64_bits\":\"{:016x}\",\"atoms\":[",
            estimate.eta.to_bits(),
            estimate.value_f64.to_bits()
        );
        for (index, atom) in estimate.source.atoms.iter().enumerate() {
            control
                .checkpoint((base_work + index + 1) as u64)
                .map_err(OwnerTerminalJointError::WorkControl)?;
            if atom.next_state_id != self.terminal_boundary_id {
                return Err(OwnerTerminalJointError::Unsupported(
                    "numeric terminal boundary",
                ));
            }
            if index != 0 {
                input_json.push(',');
            }
            write!(
                input_json,
                "{{\"count\":{},\"reward_q32_raw\":{},\"continuation_f64_bits\":\"0000000000000000\"}}",
                atom.count,
                atom.outcome.raw()
            ).map_err(|_| OwnerTerminalJointError::Unsupported("numeric input encoding"))?;
            if input_json.len() + 2 > MAX_INPUT_BYTES {
                return Err(OwnerTerminalJointError::Unsupported(
                    "numeric input byte limit",
                ));
            }
        }
        input_json.push_str("]}");
        let input_digest = Digest32::of_bytes(input_json.as_bytes());
        let observation_digest = Digest32::of_parts(&[
            SCHEME,
            point.output_digest.as_array(),
            input_digest.as_array(),
        ]);
        owner
            .revalidate_dataset_snapshot(self.dataset(), now)
            .map_err(OwnerTerminalJointError::Ledger)?;
        control
            .checkpoint((base_work + estimate.source.atoms.len()) as u64)
            .map_err(OwnerTerminalJointError::WorkControl)?;
        Ok(OwnerTerminalNumericObservationV1 {
            point,
            input_json,
            input_digest,
            observation_digest,
        })
    }
}
