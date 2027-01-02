//! Read-only refusal boundary for a Gaussian proposal at an original retained
//! selection. A valid old selection cannot adopt newly supplied model bytes.
//! No writer, worker, task admission or checkpoint commit is opened here.

use std::fs::File;

use codex_hepta_types::Digest32;

use crate::gaussian_parameter_material::GaussianParameterMaterialErrorV1;
use crate::gaussian_parameter_material::GaussianParameterMaterialV1;
use crate::gaussian_parameter_material::gaussian_parameter_material_semantics_v1;

use super::RetainedSelectionErrorV1;
use super::RetainedSelectionPinsV1;
use super::art;
use super::checked_retained_selection;
use super::ledger;

/// Original owner material is supplied together, or the proposal is refused.
/// The independently retained head and scope have the same caller obligations
/// as RetainedSelectionPinsV1. A self-supplied checkpoint pin is not authority.
pub struct GaussianRetainedOwnerEvidenceV1<'a> {
    pub checkpoint: File,
    pub pins: RetainedSelectionPinsV1<'a>,
    pub ticket: &'a art::SignedArtifactSelectionV1,
    pub selector_attestation: &'a ledger::SignedLearningEvidenceV1,
}

pub struct GaussianRetainedAdoptionInputsV1<'a> {
    pub material_bytes: &'a [u8],
    pub original_owner: Option<GaussianRetainedOwnerEvidenceV1<'a>>,
}

#[derive(Debug, thiserror::Error)]
pub enum GaussianRetainedAdoptionErrorV1 {
    #[error("original retained-selection owner evidence is missing")]
    MissingOriginalOwner,
    #[error("original retained selection rejected the read")]
    Original(#[from] RetainedSelectionErrorV1),
    #[error("complete Gaussian material is invalid")]
    Material(#[from] GaussianParameterMaterialErrorV1),
    #[error("complete Gaussian material was not selected by the original owner")]
    MaterialNotSelected,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum GaussianAdoptionRefusalReasonV1 {
    /// This API has no authenticated Gaussian risk/full-cost evaluation,
    /// current task-use admission or committed new-task checkpoint. Nonzero
    /// fit/gate/selection digest claims cannot supply any of those permissions.
    GaussianUseEvidenceNotPresented,
}

/// A verified read of an unchanged retained model, accompanied by an explicit
/// adoption refusal. It is not a new selection, current-use token or receipt.
/// The original wait remains NextTask; no inference or owner stage advances.
#[derive(Debug)]
pub struct GaussianRetainedAdoptionRefusalV1 {
    material: GaussianParameterMaterialV1,
    checkpoint: art::LearningIterationSnapshotReceiptV1,
    retained_bundle: Digest32,
    original_selection: Digest32,
    wait: art::RetainedUseWaitV1,
}

impl GaussianRetainedAdoptionRefusalV1 {
    pub const fn reason(&self) -> GaussianAdoptionRefusalReasonV1 {
        GaussianAdoptionRefusalReasonV1::GaussianUseEvidenceNotPresented
    }

    pub const fn checkpoint(&self) -> art::LearningIterationSnapshotReceiptV1 {
        self.checkpoint
    }

    pub const fn retained_bundle(&self) -> Digest32 {
        self.retained_bundle
    }

    pub const fn original_selection(&self) -> Digest32 {
        self.original_selection
    }

    pub const fn wait(&self) -> art::RetainedUseWaitV1 {
        self.wait
    }

    /// Content only. These bytes are not accompanied by fresh-use permission.
    pub const fn material(&self) -> &GaussianParameterMaterialV1 {
        &self.material
    }
}

/// Reuse the original snapshot replay, Artifact selector and detached learning
/// evidence verifier. Match the complete selected payload, never only the
/// opaque model tag or rounded parameter. A successfully checked retained
/// payload still returns a refusal, because no new Gaussian use was admitted.
///
/// This bounded read never appends a learning receipt, updates an artifact
/// head, seeds a task, calls a worker or writes a checkpoint. Reopening after a
/// refusal observes the same original file; it does not infer a new owner ACK.
pub fn reject_gaussian_adoption_at_retained_selection_v1(
    inputs: GaussianRetainedAdoptionInputsV1<'_>,
    now_unix_seconds: u64,
) -> Result<GaussianRetainedAdoptionRefusalV1, GaussianRetainedAdoptionErrorV1> {
    use GaussianRetainedAdoptionErrorV1 as Error;
    let original = inputs.original_owner.ok_or(Error::MissingOriginalOwner)?;
    let (wait, iteration) = checked_retained_selection(
        original.checkpoint,
        &original.pins,
        original.ticket,
        original.selector_attestation,
        now_unix_seconds,
    )?;
    let material = GaussianParameterMaterialV1::decode(inputs.material_bytes)?;
    let ticket = original.ticket;
    if ticket.content_digest != material.digest()
        || ticket.encoded_size_bytes != inputs.material_bytes.len() as u64
        || ticket.compatibility_digest != gaussian_parameter_material_semantics_v1()
    {
        return Err(Error::MaterialNotSelected);
    }
    let snapshot = iteration.snapshot();
    let selection = snapshot
        .receipts
        .last()
        .ok_or(RetainedSelectionErrorV1::Mismatch("missing selection"))?;
    let art::LearningIterationObservationV1::Selection {
        candidate_bundle,
        selection_digest,
    } = &selection.observation
    else {
        return Err(RetainedSelectionErrorV1::Mismatch("not a selection").into());
    };
    Ok(GaussianRetainedAdoptionRefusalV1 {
        material,
        checkpoint: original.pins.owner_checkpoint,
        retained_bundle: *candidate_bundle,
        original_selection: *selection_digest,
        wait,
    })
}
