//! Typed artifact transition decisions over the bounded HIA predicate ABI.
//!
//! The existing owners retain identity, digest, clock, transaction and writer
//! validation. This module performs no registry writes or external effects.

use codex_hepta_types::StableId;
use codex_utils_hia_native::NativeAbiError;

use crate::ArtifactClosureError;
use crate::ArtifactLifecycleEventV1;
use crate::ArtifactRegistryError;
use crate::ArtifactState;
use crate::IterationCandidateStateV1;

#[derive(Clone, Copy)]
enum Domain {
    Lifecycle,
    Iteration,
    Registry,
}

#[derive(Clone, Copy)]
enum ActorRelation {
    Independent,
    Producer,
}

impl ActorRelation {
    fn from_ids(producer: &StableId, actor: &StableId) -> Self {
        if producer == actor {
            Self::Producer
        } else {
            Self::Independent
        }
    }
}

#[derive(Debug, Eq, PartialEq)]
enum Decision {
    Accepted,
    ProducerSelfDecision,
    InvalidLifecycle,
    TerminalIteration,
    InvalidIteration,
    ProducerSelfEvaluation,
    RevokedRegistry,
    RepeatedRegistryState,
}

pub(crate) fn lifecycle(
    producer_id: &StableId,
    event: &ArtifactLifecycleEventV1,
) -> Result<(), ArtifactClosureError> {
    match execute(
        Domain::Lifecycle,
        u64::from(event.prior_state.tag()),
        u64::from(event.next_state.tag()),
        ActorRelation::from_ids(producer_id, &event.actor_id),
    ) {
        Ok(Decision::Accepted) => Ok(()),
        Ok(Decision::ProducerSelfDecision) => Err(ArtifactClosureError::ProducerSelfDecision),
        Ok(Decision::InvalidLifecycle) => Err(ArtifactClosureError::InvalidLifecycleTransition),
        Ok(
            Decision::TerminalIteration
            | Decision::InvalidIteration
            | Decision::ProducerSelfEvaluation
            | Decision::RevokedRegistry
            | Decision::RepeatedRegistryState,
        )
        | Err(()) => Err(ArtifactClosureError::InternalInvariant),
    }
}

pub(crate) fn iteration(
    from: IterationCandidateStateV1,
    to: IterationCandidateStateV1,
) -> Result<(), String> {
    match execute(
        Domain::Iteration,
        iteration_tag(from),
        iteration_tag(to),
        ActorRelation::Independent,
    ) {
        Ok(Decision::Accepted) => Ok(()),
        Ok(Decision::TerminalIteration) => {
            Err("terminal iteration candidate cannot transition".to_owned())
        }
        Ok(Decision::InvalidIteration) => Err("invalid iteration candidate transition".to_owned()),
        Ok(
            Decision::ProducerSelfDecision
            | Decision::InvalidLifecycle
            | Decision::ProducerSelfEvaluation
            | Decision::RevokedRegistry
            | Decision::RepeatedRegistryState,
        )
        | Err(()) => Err("native iteration transition boundary rejected".to_owned()),
    }
}

pub(crate) fn registry(
    prior: ArtifactState,
    next: ArtifactState,
    producer_id: &StableId,
    actor_id: &StableId,
    artifact_id: &StableId,
) -> Result<(), ArtifactRegistryError> {
    match execute(
        Domain::Registry,
        registry_tag(prior),
        registry_tag(next),
        ActorRelation::from_ids(producer_id, actor_id),
    ) {
        Ok(Decision::Accepted) => Ok(()),
        Ok(Decision::ProducerSelfEvaluation) => Err(ArtifactRegistryError::ProducerSelfEvaluates(
            artifact_id.to_string(),
        )),
        Ok(Decision::RevokedRegistry) => Err(
            ArtifactRegistryError::RevokedArtifactCannotTransition(artifact_id.to_string()),
        ),
        Ok(Decision::RepeatedRegistryState) => Err(ArtifactRegistryError::StateAlreadyApplied(
            artifact_id.to_string(),
        )),
        Ok(
            Decision::ProducerSelfDecision
            | Decision::InvalidLifecycle
            | Decision::TerminalIteration
            | Decision::InvalidIteration,
        )
        | Err(()) => Err(ArtifactRegistryError::InternalInvariant),
    }
}

fn execute(domain: Domain, prior: u64, next: u64, actor: ActorRelation) -> Result<Decision, ()> {
    execute_with(
        domain,
        prior,
        next,
        actor,
        codex_utils_hia_native::artifact_lifecycle,
    )
}

fn execute_with(
    domain: Domain,
    prior: u64,
    next: u64,
    actor: ActorRelation,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<Decision, ()> {
    let kind = match domain {
        Domain::Lifecycle => 0,
        Domain::Iteration => 1,
        Domain::Registry => 2,
    };
    let actor = match actor {
        ActorRelation::Independent => 0,
        ActorRelation::Producer => 1,
    };
    let mut source = [0_u8; 48];
    for (word, value) in source
        .chunks_exact_mut(8)
        .zip([1_u64, kind, prior, next, actor, 0])
    {
        word.copy_from_slice(&value.to_le_bytes());
    }
    let mut output = [0xA5_u8; 16];
    let mut workspace = [];
    let written = invoke(&source, &mut output, &mut workspace).map_err(|_| ())?;
    if written != 16 || u64::from_le_bytes(output[..8].try_into().map_err(|_| ())?) != 1 {
        return Err(());
    }
    let status = u64::from_le_bytes(output[8..].try_into().map_err(|_| ())?);
    match (domain, status) {
        (_, 0) => Ok(Decision::Accepted),
        (Domain::Lifecycle, 1) => Ok(Decision::ProducerSelfDecision),
        (Domain::Lifecycle, 2) => Ok(Decision::InvalidLifecycle),
        (Domain::Iteration, 3) => Ok(Decision::TerminalIteration),
        (Domain::Iteration, 4) => Ok(Decision::InvalidIteration),
        (Domain::Registry, 5) => Ok(Decision::ProducerSelfEvaluation),
        (Domain::Registry, 6) => Ok(Decision::RevokedRegistry),
        (Domain::Registry, 7) => Ok(Decision::RepeatedRegistryState),
        _ => Err(()),
    }
}

fn iteration_tag(state: IterationCandidateStateV1) -> u64 {
    match state {
        IterationCandidateStateV1::Drafted => 0,
        IterationCandidateStateV1::StaticallyValidated => 1,
        IterationCandidateStateV1::SandboxTested => 2,
        IterationCandidateStateV1::IndependentlyEvaluated => 3,
        IterationCandidateStateV1::ReviewRequested => 4,
        IterationCandidateStateV1::AcceptedCandidate => 5,
        IterationCandidateStateV1::Selected => 6,
        IterationCandidateStateV1::Promoted => 7,
        IterationCandidateStateV1::Released => 8,
        IterationCandidateStateV1::Rejected => 9,
        IterationCandidateStateV1::Quarantined => 10,
        IterationCandidateStateV1::Superseded => 11,
    }
}

fn registry_tag(state: ArtifactState) -> u64 {
    match state {
        ArtifactState::Candidate => 0,
        ArtifactState::Quarantined => 1,
        ArtifactState::Revoked => 2,
    }
}

#[cfg(test)]
#[path = "transition_native_tests.rs"]
mod tests;
