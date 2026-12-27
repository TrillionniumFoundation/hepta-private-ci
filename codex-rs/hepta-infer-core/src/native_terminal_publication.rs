//! Recoverable Agentd terminal publication in the existing native journal.
use super::*;

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum NativeTerminalPublicationPhase {
    Succeeded,
    Failed,
    Cancelled,
    Indeterminate,
}

/// Full authenticated handoff persisted before the effect-entry RPC. The
/// original six-field owner is immutable; later verified revisions are separate.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeTerminalOwnerBinding {
    pub owner: NativeOwnerBinding,
    pub owner_revision: u64,
    pub authority_epoch: u64,
    pub fence_digest: String,
    pub deadline_ms: u64,
    pub effect_entered: bool,
}

/// Bounded facts for the logical notification, without provider text,
/// protected output references or token-usage refinements.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeTerminalPublicationBasis {
    pub status: NativeRunStatus,
    pub boundary_status: NativeBoundaryStatus,
    pub terminal_observed: bool,
    pub owner_authority: NativeOwnerAuthority,
    pub correlation_digest: Option<String>,
    pub turn_id: String,
    pub cancel_requested: bool,
    pub has_stop_reason: bool,
    /// An exact durable owner State winner has overtaken an earlier notice.
    #[serde(default)]
    pub owner_state_advanced: bool,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub owner_state_history_digest: Option<String>,
}

/// One superseded terminal intent which may already have reached Agentd.
/// Both fixed intents compete for the same expected lifecycle revision.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeSupersededTerminalIntent {
    pub basis: NativeTerminalPublicationBasis,
    pub phase: NativeTerminalPublicationPhase,
    pub terminal_observed: bool,
    pub publication_digest: String,
    pub attempts: u32,
    pub last_error_digest: Option<String>,
}

/// The only nonterminal State phases in the durable Agentd lifecycle.
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum NativeTerminalOwnerState {
    Cancelling,
    Indeterminate,
}

/// Normalized evidence from an authenticated, immutable revision-history
/// response. The caller validates the original full snapshot, incarnation,
/// six-field effect binding and complete receipt before invoking this port.
/// Core retains its digest and exact revision; this grants no execution authority.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeTerminalStateWinner {
    pub owner: NativeTerminalOwnerBinding,
    pub resulting_revision: u64,
    pub phase: NativeTerminalOwnerState,
    pub receipt_digest: String,
}

/// A notice proven to have lost its exact revision to an owner State event.
/// Neither this notice nor its possible older terminal intent was acknowledged;
/// both remain available for audit and are ineligible for retransmission.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeRetiredTerminalPublication {
    pub owner: NativeTerminalOwnerBinding,
    pub intent: NativeSupersededTerminalIntent,
    pub superseded_terminal: Option<NativeSupersededTerminalIntent>,
    pub winner: NativeTerminalStateWinner,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeTerminalPublication {
    pub owner: NativeTerminalOwnerBinding,
    pub basis: NativeTerminalPublicationBasis,
    pub phase: NativeTerminalPublicationPhase,
    pub terminal_observed: bool,
    pub publication_digest: String,
    pub attempts: u32,
    pub last_error_digest: Option<String>,
    pub acknowledged_revision: Option<u64>,
    pub acknowledged_digest: Option<String>,
    /// Current qualification differs from a retained terminal intent.
    /// The superseded intent is for reconciliation only, never retransmission.
    pub qualification_lost: bool,
    pub superseded_terminal: Option<NativeSupersededTerminalIntent>,
    /// Agentd allows at most Dispatched -> Cancelling -> Indeterminate.
    /// Keep both immutable losers across later notices, ACKs and checkpoints.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub retired_state_winners: Vec<NativeRetiredTerminalPublication>,
}

impl NativeTerminalPublication {
    #[must_use]
    pub fn pending(&self) -> bool {
        self.acknowledged_revision.is_none()
    }
}

fn same_terminal_owner_identity(
    left: &NativeTerminalOwnerBinding,
    right: &NativeTerminalOwnerBinding,
) -> bool {
    left.owner == right.owner
        && left.authority_epoch == right.authority_epoch
        && left.fence_digest == right.fence_digest
        && left.deadline_ms == right.deadline_ms
}

fn validate_terminal_owner(owner: &NativeTerminalOwnerBinding) -> Result<(), Error> {
    owner.owner.validate()?;
    validate_digest(&owner.fence_digest, "native terminal owner fence")?;
    if owner.authority_epoch == 0
        || owner.deadline_ms == 0
        || (!owner.effect_entered && owner.owner_revision != owner.owner.expected_revision)
        || (owner.effect_entered && owner.owner_revision <= owner.owner.expected_revision)
    {
        return Err(Error::InvalidIdentity(
            "native terminal owner revision/epoch/deadline",
        ));
    }
    Ok(())
}

fn terminal_basis(record: &NativeRunRecord) -> Result<NativeTerminalPublicationBasis, Error> {
    let output = record
        .observation
        .as_ref()
        .ok_or(Error::TerminalObservationMissing)?;
    let history = record
        .terminal_publication
        .as_ref()
        .map(|publication| publication.retired_state_winners.as_slice())
        .unwrap_or(&[]);
    Ok(NativeTerminalPublicationBasis {
        status: output.status,
        boundary_status: output.boundary_status,
        terminal_observed: output.terminal_observed,
        owner_authority: output.owner_authority.clone(),
        correlation_digest: output.codex_terminal_correlation_digest.clone(),
        turn_id: output.turn_id.clone(),
        cancel_requested: record.cancel_requested,
        has_stop_reason: output.stop_reason.is_some(),
        owner_state_advanced: !history.is_empty(),
        owner_state_history_digest: state_history_digest(history)?,
    })
}

fn terminal_phase(
    basis: &NativeTerminalPublicationBasis,
) -> (NativeTerminalPublicationPhase, bool) {
    if !basis.terminal_observed
        || basis.owner_authority != NativeOwnerAuthority::ObservedReady
        || basis.correlation_digest.is_none()
    {
        return (NativeTerminalPublicationPhase::Indeterminate, false);
    }
    match (basis.status, basis.boundary_status) {
        (NativeRunStatus::Completed, NativeBoundaryStatus::Succeeded)
            if !basis.cancel_requested && !basis.has_stop_reason && !basis.owner_state_advanced =>
        {
            (NativeTerminalPublicationPhase::Succeeded, true)
        }
        (NativeRunStatus::Failed, NativeBoundaryStatus::Failed) => {
            (NativeTerminalPublicationPhase::Failed, true)
        }
        (
            NativeRunStatus::Interrupted,
            NativeBoundaryStatus::Interrupted | NativeBoundaryStatus::Cancelled,
        ) => (NativeTerminalPublicationPhase::Cancelled, true),
        _ => (NativeTerminalPublicationPhase::Indeterminate, false),
    }
}

fn terminal_publication_digest(
    request_id: &str,
    owner: &NativeTerminalOwnerBinding,
    basis: &NativeTerminalPublicationBasis,
    phase: NativeTerminalPublicationPhase,
    terminal_observed: bool,
) -> Result<String, Error> {
    let bytes = serde_json::to_vec(&(request_id, owner, basis, phase, terminal_observed))
        .map_err(|_| Error::CorruptJournal("native terminal publication encode"))?;
    Ok(sha256_hex(b"hepta.native.terminal-publication.v2", &bytes))
}

fn new_terminal_publication(
    record: &NativeRunRecord,
    owner: NativeTerminalOwnerBinding,
) -> Result<NativeTerminalPublication, Error> {
    validate_terminal_owner(&owner)?;
    if !owner.effect_entered || owner.owner_revision == u64::MAX {
        return Err(Error::InvalidTransition);
    }
    let retired_state_winners = record
        .terminal_publication
        .as_ref()
        .map(|publication| publication.retired_state_winners.clone())
        .unwrap_or_default();
    let qualification_lost = retired_state_winners.iter().any(retired_terminal_intent);
    let basis = terminal_basis(record)?;
    let (phase, terminal_observed) = terminal_phase(&basis);
    let publication_digest = terminal_publication_digest(
        &record.request.request_id,
        &owner,
        &basis,
        phase,
        terminal_observed,
    )?;
    Ok(NativeTerminalPublication {
        owner,
        basis,
        phase,
        terminal_observed,
        publication_digest,
        attempts: 0,
        last_error_digest: None,
        acknowledged_revision: None,
        acknowledged_digest: None,
        qualification_lost,
        superseded_terminal: None,
        retired_state_winners,
    })
}

/// Keep an unacknowledged intent while storing newer provider facts. Its ACK
/// atomically enqueues the newer logical phase when one is needed.
pub(super) fn refresh_terminal_publication(record: &mut NativeRunRecord) -> Result<(), Error> {
    let Some(owner) = record.terminal_owner.clone() else {
        return Ok(());
    };
    if !owner.effect_entered || record.observation.is_none() {
        return Ok(());
    }
    let desired = terminal_phase(&terminal_basis(record)?);
    if let Some(previous) = &record.terminal_publication {
        if previous.pending() {
            if previous.terminal_observed && desired != (previous.phase, previous.terminal_observed)
            {
                if previous.superseded_terminal.is_some() {
                    return Err(Error::Conflict);
                }
                let superseded = NativeSupersededTerminalIntent {
                    basis: previous.basis.clone(),
                    phase: previous.phase,
                    terminal_observed: previous.terminal_observed,
                    publication_digest: previous.publication_digest.clone(),
                    attempts: previous.attempts,
                    last_error_digest: previous.last_error_digest.clone(),
                };
                let mut replacement = new_terminal_publication(record, previous.owner.clone())?;
                if replacement.phase != NativeTerminalPublicationPhase::Indeterminate
                    || replacement.terminal_observed
                {
                    return Err(Error::Conflict);
                }
                replacement.qualification_lost = true;
                replacement.superseded_terminal = Some(superseded);
                record.terminal_publication = Some(replacement);
            }
            return Ok(());
        }
        let acknowledged = acknowledged_terminal_phase(previous)?;
        if acknowledged.1 {
            // Delivery is historical evidence, independent of later owner
            // loss. Keep the newer observation and never send after terminality.
            let qualification_lost = desired != acknowledged
                || previous
                    .retired_state_winners
                    .iter()
                    .any(retired_terminal_intent);
            record
                .terminal_publication
                .as_mut()
                .ok_or(Error::InvalidTransition)?
                .qualification_lost = qualification_lost;
            return Ok(());
        }
        if (previous.phase, previous.terminal_observed) == desired {
            return Ok(());
        }
    }
    record.terminal_publication = Some(new_terminal_publication(record, owner)?);
    Ok(())
}

fn state_history_digest(
    history: &[NativeRetiredTerminalPublication],
) -> Result<Option<String>, Error> {
    if history.is_empty() {
        return Ok(None);
    }
    let bytes = serde_json::to_vec(history)
        .map_err(|_| Error::CorruptJournal("native terminal state history encode"))?;
    Ok(Some(sha256_hex(
        b"hepta.native.terminal-state-history.v1",
        &bytes,
    )))
}

fn retired_terminal_intent(retired: &NativeRetiredTerminalPublication) -> bool {
    retired.intent.terminal_observed || retired.superseded_terminal.is_some()
}

fn validate_state_winner(winner: &NativeTerminalStateWinner) -> Result<(), Error> {
    validate_terminal_owner(&winner.owner)?;
    validate_digest(&winner.receipt_digest, "native terminal state receipt")?;
    if !winner.owner.effect_entered
        || winner.owner.owner_revision.checked_add(/*rhs*/ 1) != Some(winner.resulting_revision)
        || winner.resulting_revision == u64::MAX
    {
        return Err(Error::Conflict);
    }
    Ok(())
}

fn state_winner_can_follow(
    previous: &[NativeRetiredTerminalPublication],
    phase: NativeTerminalOwnerState,
) -> bool {
    match previous.last() {
        None => true,
        Some(last) => {
            previous.len() == 1
                && last.winner.phase == NativeTerminalOwnerState::Cancelling
                && phase == NativeTerminalOwnerState::Indeterminate
        }
    }
}

pub(super) fn apply_terminal_state_winner(
    record: &mut NativeRunRecord,
    publication_digest: &str,
    winner: NativeTerminalStateWinner,
) -> Result<(), Error> {
    validate_digest(publication_digest, "native terminal publication")?;
    validate_state_winner(&winner)?;
    let publication = record
        .terminal_publication
        .as_ref()
        .ok_or(Error::InvalidTransition)?
        .clone();
    if !publication.pending()
        || publication.publication_digest != publication_digest
        || publication.owner != winner.owner
        || record.terminal_owner.as_ref() != Some(&winner.owner)
        || !state_winner_can_follow(&publication.retired_state_winners, winner.phase)
    {
        return Err(Error::Conflict);
    }
    let retired = NativeRetiredTerminalPublication {
        owner: publication.owner.clone(),
        intent: NativeSupersededTerminalIntent {
            basis: publication.basis.clone(),
            phase: publication.phase,
            terminal_observed: publication.terminal_observed,
            publication_digest: publication.publication_digest.clone(),
            attempts: publication.attempts,
            last_error_digest: publication.last_error_digest.clone(),
        },
        superseded_terminal: publication.superseded_terminal.clone(),
        winner: winner.clone(),
    };
    let mut owner = publication.owner.clone();
    owner.owner_revision = winner.resulting_revision;
    let mut carried = publication;
    carried.retired_state_winners.push(retired);
    record.terminal_owner = Some(owner.clone());
    record.terminal_publication = Some(carried);
    // The staged predecessor now carries the immutable State fact. Derivation
    // retains the provider observation but never upgrades late success.
    record.terminal_publication = Some(new_terminal_publication(record, owner)?);
    Ok(())
}

fn validate_retired_intent(
    record: &NativeRunRecord,
    owner: &NativeTerminalOwnerBinding,
    intent: &NativeSupersededTerminalIntent,
) -> Result<(), Error> {
    validate_terminal_intent(
        &record.request.request_id,
        owner,
        &intent.basis,
        intent.phase,
        intent.terminal_observed,
        &intent.publication_digest,
    )?;
    validate_terminal_basis_history(record, &intent.basis)?;
    if (intent.attempts == 0) != intent.last_error_digest.is_none() {
        return Err(Error::CorruptJournal("native retired intent retry"));
    }
    if let Some(digest) = &intent.last_error_digest {
        validate_digest(digest, "native retired intent error")?;
    }
    Ok(())
}

fn validate_retired_state_winners(
    record: &NativeRunRecord,
    publication: &NativeTerminalPublication,
) -> Result<(), Error> {
    let history = &publication.retired_state_winners;
    if history.len() > 2
        || publication.basis.owner_state_advanced != !history.is_empty()
        || publication.basis.owner_state_history_digest != state_history_digest(history)?
        || publication
            .superseded_terminal
            .as_ref()
            .is_some_and(|intent| {
                intent.basis.owner_state_advanced != !history.is_empty()
                    || intent.basis.owner_state_history_digest
                        != publication.basis.owner_state_history_digest
            })
    {
        return Err(Error::CorruptJournal("native terminal state history"));
    }
    for (index, retired) in history.iter().enumerate() {
        validate_state_winner(&retired.winner)?;
        if retired.owner != retired.winner.owner
            || !same_terminal_owner_identity(&retired.owner, &publication.owner)
            || retired.winner.resulting_revision > publication.owner.owner_revision
            || !state_winner_can_follow(&history[..index], retired.winner.phase)
            || (index > 0
                && history[index - 1].winner.resulting_revision > retired.owner.owner_revision)
            || retired.intent.basis.owner_state_advanced != (index > 0)
            || retired.intent.basis.owner_state_history_digest
                != state_history_digest(&history[..index])?
        {
            return Err(Error::CorruptJournal(
                "native retired state winner identity",
            ));
        }
        validate_retired_intent(record, &retired.owner, &retired.intent)?;
        if let Some(superseded) = &retired.superseded_terminal {
            validate_retired_intent(record, &retired.owner, superseded)?;
            if !superseded.terminal_observed
                || retired.intent.phase != NativeTerminalPublicationPhase::Indeterminate
                || retired.intent.terminal_observed
                || superseded.publication_digest == retired.intent.publication_digest
                || superseded.basis.owner_state_advanced != (index > 0)
                || superseded.basis.owner_state_history_digest
                    != state_history_digest(&history[..index])?
            {
                return Err(Error::CorruptJournal("native retired superseded intent"));
            }
        }
    }
    Ok(())
}

fn acknowledged_terminal_phase(
    publication: &NativeTerminalPublication,
) -> Result<(NativeTerminalPublicationPhase, bool), Error> {
    let digest = publication
        .acknowledged_digest
        .as_ref()
        .ok_or(Error::InvalidTransition)?;
    if digest == &publication.publication_digest {
        return Ok((publication.phase, publication.terminal_observed));
    }
    let superseded = publication
        .superseded_terminal
        .as_ref()
        .ok_or(Error::Conflict)?;
    if digest != &superseded.publication_digest {
        return Err(Error::Conflict);
    }
    Ok((superseded.phase, superseded.terminal_observed))
}

pub(super) fn apply_terminal_owner(
    record: &mut NativeRunRecord,
    binding: NativeTerminalOwnerBinding,
) -> Result<(), Error> {
    validate_terminal_owner(&binding)?;
    if record.owner_binding.as_ref() != Some(&binding.owner)
        || record.owner_abort.is_some()
        || record.dispatch_rejection.is_some()
        || record.retirement.is_some()
    {
        return Err(Error::AssignmentMismatch);
    }
    match &record.terminal_owner {
        None => {
            if record.state != NativeReservationState::Reserved
                || record.dispatch.is_some()
                || record.observation.is_some()
                || binding.effect_entered
            {
                return Err(Error::InvalidTransition);
            }
        }
        Some(previous) => {
            if !same_terminal_owner_identity(previous, &binding)
                || binding.owner_revision < previous.owner_revision
                || (previous.effect_entered && !binding.effect_entered)
                || (previous.effect_entered
                    && record.terminal_publication.is_none()
                    && binding.owner_revision != previous.owner_revision)
                || record
                    .terminal_publication
                    .as_ref()
                    .is_some_and(|publication| {
                        publication.pending()
                            || acknowledged_terminal_phase(publication)
                                .map_or(true, |(_, terminal)| terminal)
                    })
            {
                return Err(Error::Conflict);
            }
            if !previous.effect_entered
                && (!binding.effect_entered
                    || binding.owner.expected_revision.checked_add(/*rhs*/ 1)
                        != Some(binding.owner_revision)
                    || record.dispatch.is_none()
                    || !matches!(
                        record.state,
                        NativeReservationState::Dispatching | NativeReservationState::Indeterminate
                    ))
            {
                return Err(Error::InvalidTransition);
            }
        }
    }
    record.terminal_owner = Some(binding);
    refresh_terminal_publication(record)
}

pub(super) fn apply_terminal_publication_failure(
    record: &mut NativeRunRecord,
    publication_digest: &str,
    error_digest: &str,
) -> Result<(), Error> {
    validate_digest(publication_digest, "native terminal publication")?;
    validate_digest(error_digest, "native terminal publication error")?;
    let publication = record
        .terminal_publication
        .as_mut()
        .ok_or(Error::InvalidTransition)?;
    if !publication.pending() || publication.publication_digest != publication_digest {
        return Err(Error::Conflict);
    }
    publication.attempts = publication
        .attempts
        .checked_add(/*rhs*/ 1)
        .ok_or(Error::ArithmeticOverflow)?;
    publication.last_error_digest = Some(error_digest.to_string());
    Ok(())
}

pub(super) fn apply_terminal_publication_ack(
    record: &mut NativeRunRecord,
    publication_digest: &str,
    owner_revision: u64,
) -> Result<(), Error> {
    validate_digest(publication_digest, "native terminal publication")?;
    let publication = record
        .terminal_publication
        .as_mut()
        .ok_or(Error::InvalidTransition)?;
    let known_intent = publication.publication_digest == publication_digest
        || publication
            .superseded_terminal
            .as_ref()
            .is_some_and(|intent| intent.publication_digest == publication_digest);
    if !publication.pending()
        || !known_intent
        || publication.owner.owner_revision.checked_add(/*rhs*/ 1) != Some(owner_revision)
    {
        return Err(Error::Conflict);
    }
    // A saturated diagnostic counter cannot consume the reserved ACK.
    publication.attempts = publication.attempts.saturating_add(/*rhs*/ 1);
    publication.last_error_digest = None;
    publication.acknowledged_revision = Some(owner_revision);
    publication.acknowledged_digest = Some(publication_digest.to_string());
    let owner = record
        .terminal_owner
        .as_mut()
        .ok_or(Error::InvalidTransition)?;
    if owner.owner_revision != publication.owner.owner_revision {
        return Err(Error::Conflict);
    }
    owner.owner_revision = owner_revision;
    refresh_terminal_publication(record)
}

pub(super) fn validate_terminal_state(record: &NativeRunRecord) -> Result<(), Error> {
    let Some(owner) = &record.terminal_owner else {
        return if record.terminal_publication.is_none() {
            Ok(())
        } else {
            Err(Error::CorruptJournal(
                "native terminal publication has no owner",
            ))
        };
    };
    validate_terminal_owner(owner)?;
    if record.owner_binding.as_ref() != Some(&owner.owner) {
        return Err(Error::CorruptJournal("native terminal owner identity"));
    }
    if !owner.effect_entered {
        return if record.terminal_publication.is_none() {
            Ok(())
        } else {
            Err(Error::CorruptJournal(
                "unentered owner has terminal publication",
            ))
        };
    }
    if record.dispatch.is_none() || record.owner_abort.is_some() {
        return Err(Error::CorruptJournal("native terminal owner effect"));
    }
    let Some(publication) = &record.terminal_publication else {
        return if record.observation.is_none() {
            Ok(())
        } else {
            Err(Error::CorruptJournal("native terminal publication missing"))
        };
    };
    validate_terminal_owner(&publication.owner)?;
    if record.observation.is_none()
        || !publication.owner.effect_entered
        || publication.owner.owner_revision == u64::MAX
        || !same_terminal_owner_identity(owner, &publication.owner)
    {
        return Err(Error::CorruptJournal("native terminal publication owner"));
    }
    validate_terminal_intent(
        &record.request.request_id,
        &publication.owner,
        &publication.basis,
        publication.phase,
        publication.terminal_observed,
        &publication.publication_digest,
    )?;
    validate_terminal_basis_history(record, &publication.basis)?;
    validate_retired_state_winners(record, publication)?;
    if let Some(superseded) = &publication.superseded_terminal {
        validate_terminal_intent(
            &record.request.request_id,
            &publication.owner,
            &superseded.basis,
            superseded.phase,
            superseded.terminal_observed,
            &superseded.publication_digest,
        )?;
        validate_terminal_basis_history(record, &superseded.basis)?;
        if !superseded.terminal_observed
            || publication.phase != NativeTerminalPublicationPhase::Indeterminate
            || publication.terminal_observed
            || superseded.publication_digest == publication.publication_digest
            || (superseded.attempts == 0) != superseded.last_error_digest.is_none()
        {
            return Err(Error::CorruptJournal("native superseded terminal intent"));
        }
        if let Some(digest) = &superseded.last_error_digest {
            validate_digest(digest, "native superseded terminal error")?;
        }
    }
    if let Some(digest) = &publication.last_error_digest {
        validate_digest(digest, "native terminal publication error")?;
    }
    match publication.acknowledged_revision {
        None => {
            if publication.acknowledged_digest.is_some()
                || owner.owner_revision != publication.owner.owner_revision
                || (publication.attempts == 0) != publication.last_error_digest.is_none()
                || publication.qualification_lost
                    != (publication.superseded_terminal.is_some()
                        || publication
                            .retired_state_winners
                            .iter()
                            .any(retired_terminal_intent))
                || (publication.terminal_observed
                    && terminal_phase(&terminal_basis(record)?)
                        != (publication.phase, publication.terminal_observed))
            {
                return Err(Error::CorruptJournal("native terminal pending identity"));
            }
        }
        Some(revision) => {
            if publication.owner.owner_revision.checked_add(/*rhs*/ 1) != Some(revision)
                || owner.owner_revision < revision
                || publication.attempts == 0
                || publication.last_error_digest.is_some()
            {
                return Err(Error::CorruptJournal("native terminal acknowledgement"));
            }
            let acknowledged = acknowledged_terminal_phase(publication)?;
            let desired = terminal_phase(&terminal_basis(record)?);
            let qualification_lost = if acknowledged.1 {
                desired != acknowledged
                    || publication
                        .retired_state_winners
                        .iter()
                        .any(retired_terminal_intent)
            } else {
                if desired != (publication.phase, publication.terminal_observed) {
                    return Err(Error::CorruptJournal("new terminal intent missing"));
                }
                publication.superseded_terminal.is_some()
                    || publication
                        .retired_state_winners
                        .iter()
                        .any(retired_terminal_intent)
            };
            if publication.qualification_lost != qualification_lost {
                return Err(Error::CorruptJournal("native terminal qualification"));
            }
        }
    }
    Ok(())
}

fn validate_terminal_intent(
    request_id: &str,
    owner: &NativeTerminalOwnerBinding,
    basis: &NativeTerminalPublicationBasis,
    phase: NativeTerminalPublicationPhase,
    terminal_observed: bool,
    digest: &str,
) -> Result<(), Error> {
    if !basis.turn_id.is_empty() {
        validate_identity(&basis.turn_id, "native terminal publication turn")?;
    }
    if let Some(digest) = &basis.correlation_digest {
        validate_digest(digest, "native terminal publication correlation")?;
    }
    if let NativeOwnerAuthority::Lost { reason } = &basis.owner_authority
        && (reason.is_empty() || reason.len() > 4096)
    {
        return Err(Error::CorruptJournal(
            "native terminal publication owner loss",
        ));
    }
    if let Some(digest) = &basis.owner_state_history_digest {
        validate_digest(digest, "native terminal state history")?;
    }
    if basis.owner_state_advanced != basis.owner_state_history_digest.is_some()
        || basis.terminal_observed == (basis.status == NativeRunStatus::Indeterminate)
        || (basis.turn_id.is_empty() && basis.terminal_observed)
        || (phase, terminal_observed) != terminal_phase(basis)
        || digest
            != terminal_publication_digest(request_id, owner, basis, phase, terminal_observed)?
    {
        return Err(Error::CorruptJournal(
            "native terminal publication identity",
        ));
    }
    Ok(())
}

pub(super) const TERMINAL_PUBLICATION_ACK_HEADROOM_BYTES: u64 = 8 * 1024;
// The original 8 KiB reserve includes two bounded State reconciliations and
// the final ACK. Each reconciliation releases only its own 2 KiB allowance.
pub(super) const TERMINAL_STATE_WINNER_HEADROOM_BYTES: u64 = 2 * 1024;

pub(super) fn terminal_publication_headroom(record: &NativeRunRecord) -> u64 {
    let Some(publication) = &record.terminal_publication else {
        return 0;
    };
    if !publication.pending() {
        return 0;
    }
    let newer_phase = terminal_basis(record)
        .map(|basis| terminal_phase(&basis) != (publication.phase, publication.terminal_observed))
        .unwrap_or(false);
    let acknowledgements = if newer_phase {
        // Preserve both the older intent's ACK and the next intent's ACK.
        2 * TERMINAL_PUBLICATION_ACK_HEADROOM_BYTES
    } else {
        TERMINAL_PUBLICATION_ACK_HEADROOM_BYTES
    };
    let retired = publication.retired_state_winners.len().min(/*other*/ 2) as u64;
    acknowledgements - retired * TERMINAL_STATE_WINNER_HEADROOM_BYTES
}

impl DurableInferenceControl {
    /// Persist the complete handoff before effect entry, then record only an
    /// authenticated entry/cancellation revision. This is no provider permit.
    pub fn bind_native_terminal_owner(
        &mut self,
        request_id: &str,
        binding: NativeTerminalOwnerBinding,
    ) -> Result<NativeRunRecord, Error> {
        validate_terminal_owner(&binding)?;
        let record = self
            .native
            .records
            .get(request_id)
            .ok_or(Error::RequestNotFound)?;
        if record.terminal_owner.as_ref() == Some(&binding) {
            return Ok(record.clone());
        }
        self.commit_native(
            request_id,
            Event::BindTerminalOwner {
                request_id: request_id.to_string(),
                binding,
            },
        )
    }

    /// Retire a pending notice only when immutable Agentd history proves a
    /// nonterminal State operation won that exact revision. The caller must
    /// authenticate and validate the complete original response first. An
    /// Observation winner belongs to the existing exact ACK path instead.
    pub fn reconcile_native_terminal_state_winner(
        &mut self,
        request_id: &str,
        publication_digest: &str,
        winner: NativeTerminalStateWinner,
    ) -> Result<NativeRunRecord, Error> {
        validate_digest(publication_digest, "native terminal publication")?;
        validate_state_winner(&winner)?;
        let record = self
            .native
            .records
            .get(request_id)
            .ok_or(Error::RequestNotFound)?;
        let publication = record
            .terminal_publication
            .as_ref()
            .ok_or(Error::InvalidTransition)?;
        if publication.retired_state_winners.iter().any(|retired| {
            retired.intent.publication_digest == publication_digest && retired.winner == winner
        }) {
            return Ok(record.clone());
        }
        self.commit_native(
            request_id,
            Event::TerminalStateWinner {
                request_id: request_id.to_string(),
                publication_digest: publication_digest.to_string(),
                winner,
            },
        )
    }

    /// Failed delivery retains the exact intent. The WAL check prevents retry
    /// records from consuming the bytes reserved for its eventual ACK.
    pub fn record_native_terminal_publication_failure(
        &mut self,
        request_id: &str,
        publication_digest: &str,
        error_digest: &str,
    ) -> Result<NativeRunRecord, Error> {
        self.commit_native(
            request_id,
            Event::TerminalPublicationFailed {
                request_id: request_id.to_string(),
                publication_digest: publication_digest.to_string(),
                error_digest: error_digest.to_string(),
            },
        )
    }

    /// The caller validates the complete receipt identity and phase. Core also
    /// requires the exact pending digest and one lifecycle revision transition,
    /// including when the RPC reply reports an idempotent operation.
    pub fn acknowledge_native_terminal_publication(
        &mut self,
        request_id: &str,
        publication_digest: &str,
        owner_revision: u64,
    ) -> Result<NativeRunRecord, Error> {
        validate_digest(publication_digest, "native terminal publication")?;
        let record = self
            .native
            .records
            .get(request_id)
            .ok_or(Error::RequestNotFound)?;
        let publication = record
            .terminal_publication
            .as_ref()
            .ok_or(Error::InvalidTransition)?;
        if publication.acknowledged_digest.as_deref() == Some(publication_digest)
            && publication.acknowledged_revision == Some(owner_revision)
        {
            return Ok(record.clone());
        }
        self.commit_native(
            request_id,
            Event::TerminalPublicationAcknowledged {
                request_id: request_id.to_string(),
                publication_digest: publication_digest.to_string(),
                owner_revision,
            },
        )
    }
}

fn validate_terminal_basis_history(
    record: &NativeRunRecord,
    basis: &NativeTerminalPublicationBasis,
) -> Result<(), Error> {
    let current = record
        .observation
        .as_ref()
        .ok_or(Error::TerminalObservationMissing)?;
    if (basis.owner_state_advanced
        && record
            .terminal_publication
            .as_ref()
            .is_none_or(|publication| publication.retired_state_winners.is_empty()))
        || (matches!(basis.owner_authority, NativeOwnerAuthority::Lost { .. })
            && basis.owner_authority != current.owner_authority)
        || (basis.terminal_observed
            && (!current.terminal_observed
                || basis.status != current.status
                || basis.boundary_status != current.boundary_status
                || basis.correlation_digest != current.codex_terminal_correlation_digest
                || (basis.has_stop_reason && current.stop_reason.is_none())
                || (basis.owner_authority == NativeOwnerAuthority::Unverified
                    && current.owner_authority == NativeOwnerAuthority::ObservedReady)))
    {
        return Err(Error::CorruptJournal("native terminal history changed"));
    }
    Ok(())
}
