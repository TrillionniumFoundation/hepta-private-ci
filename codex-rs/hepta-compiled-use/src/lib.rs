//! Proposal-only compiled computer-use transport.
//!
//! This crate is intentionally a fixed-ABI *data plane* scaffold.  It can
//! validate and queue five bounded UI actions without a model-to-tool RPC on
//! the hot path, but it never accepts machine code, writes executable memory,
//! grants capabilities or invokes an OS/browser API.  A separately owned,
//! reviewed sandbox may implement [`SandboxActionPortV1`] later.

#![forbid(unsafe_code)]

mod action;

pub use action::ACTION_ABI_VERSION_V1;
pub use action::ACTION_FRAME_BYTES_V1;
pub use action::ActionArgumentsV1;
pub use action::ActionErrorV1;
pub use action::ActionFrameV1;
pub use action::ActionOpcodeV1;
pub use action::CapabilityGrantV1;
pub use action::CapabilityV1;

use std::collections::VecDeque;
use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;

const MAX_QUEUE_CAPACITY: usize = 1024;
const MAX_PROPOSAL_ACTIONS: usize = 64;

/// A compiled-use action plan is persisted as a proposal before a product
/// caller binds it to a sandbox. It contains only typed frames, never code.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CompiledUseProposalV1 {
    pub generation: u64,
    pub capability_digest: Digest32,
    pub actions: Vec<ActionFrameV1>,
    pub proposal_digest: Digest32,
    pub authority: AuthorityPosture,
}

pub fn propose_compiled_use_v1(
    verifier: ActionVerifierV1,
    actions: Vec<ActionFrameV1>,
) -> Result<CompiledUseProposalV1, ActionErrorV1> {
    let proposal_digest = compiled_use_proposal_digest(verifier, &actions)?;
    Ok(CompiledUseProposalV1 {
        generation: verifier.generation,
        capability_digest: verifier.grant.digest,
        actions,
        proposal_digest,
        authority: AuthorityPosture::DENY_ALL,
    })
}

pub fn verify_compiled_use_proposal_v1(
    verifier: ActionVerifierV1,
    proposal: &CompiledUseProposalV1,
) -> Result<(), ActionErrorV1> {
    if proposal.authority.grants_any()
        || proposal.generation != verifier.generation
        || proposal.capability_digest != verifier.grant.digest
    {
        return Err(ActionErrorV1::CapabilityDenied);
    }
    let rebuilt = compiled_use_proposal_digest(verifier, &proposal.actions)?;
    if rebuilt != proposal.proposal_digest {
        return Err(ActionErrorV1::DigestMismatch);
    }
    Ok(())
}

// Validate borrowed actions before retaining any payload copy. The fixed frame
// and incremental digest preserve the proposal wire format with bounded scratch.
fn compiled_use_proposal_digest(
    verifier: ActionVerifierV1,
    actions: &[ActionFrameV1],
) -> Result<Digest32, ActionErrorV1> {
    if actions.is_empty() || actions.len() > MAX_PROPOSAL_ACTIONS {
        return Err(ActionErrorV1::ProposalLimit);
    }
    let mut digest = Digest32Builder::default();
    digest.update(b"hepta.compiled-use.proposal.v1\0");
    digest.update(&verifier.generation.to_be_bytes());
    digest.update(verifier.grant.digest.as_array());
    for (index, action) in actions.iter().enumerate() {
        let frame = verifier.validate_and_encode(action)?;
        let expected = u64::try_from(index)
            .ok()
            .and_then(|value| value.checked_add(1))
            .ok_or(ActionErrorV1::SequenceMismatch)?;
        if action.sequence != expected {
            return Err(ActionErrorV1::SequenceMismatch);
        }
        digest.update(&frame);
    }
    Ok(digest.finish())
}

/// Validates frames before they enter the local queue.  This is a verifier,
/// not an authority issuer; the grant digest and mask must be supplied by the
/// existing control plane.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ActionVerifierV1 {
    pub generation: u64,
    pub grant: CapabilityGrantV1,
}

/// A frame that passed the exact verifier binding. The inner frame is private
/// so a sandbox port cannot be called with an unchecked action by accident.
#[derive(Debug, Eq, PartialEq)]
pub struct VerifiedActionV1(ActionFrameV1);

impl VerifiedActionV1 {
    #[must_use]
    pub fn frame(&self) -> &ActionFrameV1 {
        &self.0
    }
}

impl ActionVerifierV1 {
    pub fn verify(&self, action: &ActionFrameV1) -> Result<(), ActionErrorV1> {
        self.validate_and_encode(action).map(|_| ())
    }

    pub fn verify_and_bind(
        &self,
        action: &ActionFrameV1,
    ) -> Result<VerifiedActionV1, ActionErrorV1> {
        self.verify(action)?;
        Ok(VerifiedActionV1(action.clone()))
    }

    fn validate_and_encode(
        &self,
        action: &ActionFrameV1,
    ) -> Result<[u8; ACTION_FRAME_BYTES_V1], ActionErrorV1> {
        if self.generation == 0 || !self.grant.is_well_formed() {
            return Err(ActionErrorV1::InvalidCapabilityGrant);
        }
        if action.generation != self.generation {
            return Err(ActionErrorV1::GenerationMismatch);
        }
        if action.capability_digest != self.grant.digest
            || !self
                .grant
                .allows(action.arguments.opcode().required_capability())
        {
            return Err(ActionErrorV1::CapabilityDenied);
        }
        action.encode()
    }
}

/// Bounded shared-memory-shaped queue.  The backing is deliberately owned by
/// this process and represented as fixed frames; an OS shared-memory adapter
/// can implement the same ABI later without granting this crate unsafe memory
/// access or execution authority.
#[derive(Debug)]
pub struct SharedMemoryQueueV1 {
    verifier: ActionVerifierV1,
    capacity: usize,
    next_sequence: u64,
    frames: VecDeque<[u8; ACTION_FRAME_BYTES_V1]>,
}

impl SharedMemoryQueueV1 {
    pub fn new(verifier: ActionVerifierV1, capacity: usize) -> Result<Self, ActionErrorV1> {
        if capacity == 0 || capacity > MAX_QUEUE_CAPACITY {
            return Err(ActionErrorV1::MissingBinding);
        }
        if verifier.generation == 0 || !verifier.grant.is_well_formed() {
            return Err(ActionErrorV1::InvalidCapabilityGrant);
        }
        Ok(Self {
            verifier,
            capacity,
            next_sequence: 1,
            frames: VecDeque::with_capacity(capacity),
        })
    }

    pub fn push(&mut self, action: ActionFrameV1) -> Result<(), ActionErrorV1> {
        let frame = self.verifier.validate_and_encode(&action)?;
        if action.sequence != self.next_sequence {
            return Err(ActionErrorV1::SequenceMismatch);
        }
        if self.frames.len() >= self.capacity {
            return Err(ActionErrorV1::QueueFull);
        }
        let next_sequence = self
            .next_sequence
            .checked_add(1)
            .ok_or(ActionErrorV1::SequenceMismatch)?;
        self.frames.push_back(frame);
        self.next_sequence = next_sequence;
        Ok(())
    }

    /// Queue a bounded, consecutive batch. A rejection leaves the entries
    /// and next sequence unchanged. This does not grant execution authority.
    pub fn push_batch(&mut self, actions: &[ActionFrameV1]) -> Result<(), ActionErrorV1> {
        if actions.is_empty() || actions.len() > MAX_PROPOSAL_ACTIONS {
            return Err(ActionErrorV1::ProposalLimit);
        }

        let mut staged = Vec::with_capacity(actions.len());
        let mut next_sequence = self.next_sequence;
        for action in actions {
            let frame = self.verifier.validate_and_encode(action)?;
            if action.sequence != next_sequence {
                return Err(ActionErrorV1::SequenceMismatch);
            }
            next_sequence = next_sequence
                .checked_add(1)
                .ok_or(ActionErrorV1::SequenceMismatch)?;
            staged.push(frame);
        }
        if staged.len() > self.capacity - self.frames.len() {
            return Err(ActionErrorV1::QueueFull);
        }

        self.frames.extend(staged);
        self.next_sequence = next_sequence;
        Ok(())
    }

    /// Pop a frame only after rechecking its ABI, digest, capability and
    /// generation against this queue's verifier. A rejection retains the head.
    pub fn pop(&mut self) -> Result<VerifiedActionV1, ActionErrorV1> {
        self.pop_with_current_verifier(self.verifier)
    }

    /// Recheck the queued frame against a fresh verifier supplied by the owner.
    /// A rejection leaves the queue unchanged. This does not replace an
    /// independent sandbox's final-use authorization check.
    pub fn pop_with_current_verifier(
        &mut self,
        current: ActionVerifierV1,
    ) -> Result<VerifiedActionV1, ActionErrorV1> {
        if current.generation == 0 || !current.grant.is_well_formed() {
            return Err(ActionErrorV1::InvalidCapabilityGrant);
        }
        if current.generation != self.verifier.generation {
            return Err(ActionErrorV1::GenerationMismatch);
        }
        if current.grant.digest != self.verifier.grant.digest {
            return Err(ActionErrorV1::CapabilityDenied);
        }

        let frame = self.frames.front().ok_or(ActionErrorV1::QueueEmpty)?;
        let action = ActionFrameV1::decode(frame)?;
        self.verifier.verify(&action)?;
        // The matching digest does not attest that the two masks are equal.
        if !current
            .grant
            .allows(action.arguments.opcode().required_capability())
        {
            return Err(ActionErrorV1::CapabilityDenied);
        }

        self.frames.pop_front();
        Ok(VerifiedActionV1(action))
    }

    pub fn len(&self) -> usize {
        self.frames.len()
    }

    pub fn is_empty(&self) -> bool {
        self.frames.is_empty()
    }
}

/// A capability-aware execution boundary owned by a separate sandbox.  This
/// crate only defines the ABI and verification contract.
pub trait SandboxActionPortV1 {
    type Output;
    type Error: StdError;

    fn submit(&mut self, action: VerifiedActionV1) -> Result<Self::Output, Self::Error>;
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum SandboxErrorV1 {
    NotConfigured,
    Denied,
}
impl fmt::Display for SandboxErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for SandboxErrorV1 {}

/// Safe default: the scaffold can never turn a proposal into an OS effect.
#[derive(Debug, Default)]
pub struct DenyByDefaultSandboxV1;

impl SandboxActionPortV1 for DenyByDefaultSandboxV1 {
    type Output = ();
    type Error = SandboxErrorV1;

    fn submit(&mut self, _action: VerifiedActionV1) -> Result<Self::Output, Self::Error> {
        Err(SandboxErrorV1::NotConfigured)
    }
}

#[cfg(test)]
#[path = "tests.rs"]
mod tests;
