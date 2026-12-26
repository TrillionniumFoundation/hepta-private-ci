//! Independently selected, read-only parameter reuse by a distinct task.
//! The original Reader, owner clock, scope, receipt and bytes remain unchanged.
//! Target RunStart, state publication and FinalUse remain separate authorities.

use std::sync::Arc;

use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactSelectionVerifierV1;
use codex_hepta_learning_artifacts::CellParameterClosureErrorV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerServiceError;
use codex_hepta_learning_artifacts::SignedArtifactSelectionV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::AgentdCellParameterErrorV1;
use super::AgentdCellParameterReaderV1;
use super::lock_error;

/// Retains the original owner; a new task never becomes its parameter origin.
/// The independent selector signs the canonical origin/target selection ID.
/// This material cannot issue a target execution or state-writer grant.
pub struct AgentdCellParameterNextUseV1 {
    origin: AgentdCellParameterReaderV1,
    target_use_scope: CellScopeV1,
    verifier: ArtifactSelectionVerifierV1,
    signed: SignedArtifactSelectionV1,
    selection_digest: Digest32,
}

impl AgentdCellParameterNextUseV1 {
    /// Pure request identity for the existing independent selector to sign.
    /// The ID binds both task scopes, the complete frozen definition, and the
    /// original parameter bundle/frontier. A generic artifact selection ID or
    /// a selection for another run cannot satisfy this additional profile.
    pub fn selection_id_for(
        origin: &AgentdCellParameterReaderV1,
        target_use_scope: &CellScopeV1,
    ) -> Result<StableId, AgentdCellParameterErrorV1> {
        let source = origin.scope();
        if source.principal_digest != target_use_scope.principal_digest
            || source.agent_id != target_use_scope.agent_id
            || source.cell_id != target_use_scope.cell_id
            || source.run_id == target_use_scope.run_id
        {
            return Err(AgentdCellParameterErrorV1::Binding);
        }
        let mut bytes = b"hepta.cell.parameter-next-use.selection.v1\0".to_vec();
        for digest in [
            source.digest(),
            origin.bundle().bundle_digest,
            origin.selection_receipt().head_digest,
            origin
                .definition()
                .semantic_digest()
                .map_err(AgentdCellParameterErrorV1::Cell)?,
            target_use_scope.digest(),
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        let digest = Digest32::of_bytes(&bytes);
        StableId::new(format!("cell-next-use-v1:{digest}"))
            .map_err(|_| AgentdCellParameterErrorV1::Binding)
    }

    pub fn bind(
        origin: AgentdCellParameterReaderV1,
        target_use_scope: CellScopeV1,
        verifier: ArtifactSelectionVerifierV1,
        signed: SignedArtifactSelectionV1,
    ) -> Result<Self, AgentdCellParameterErrorV1> {
        if signed.selection_id != Self::selection_id_for(&origin, &target_use_scope)? {
            return Err(AgentdCellParameterErrorV1::Binding);
        }
        let head = &origin.bundle().head.artifact;
        if signed.artifact_kind != ArtifactKind::Parameters
            || signed.artifact_id != head.artifact_id
            || signed.content_digest != head.content_digest
            || signed.support_digest != head.manifest_digest
            || signed.compatibility_digest != head.compatibility_digest
            || signed.encoded_size_bytes != head.encoded_size_bytes
        {
            return Err(AgentdCellParameterErrorV1::Binding);
        }
        let mut next = Self {
            origin,
            target_use_scope,
            verifier,
            signed,
            selection_digest: Digest32::ZERO,
        };
        next.require_current()?;
        Ok(next)
    }

    pub fn origin(&self) -> &AgentdCellParameterReaderV1 {
        &self.origin
    }

    pub fn target_use_scope(&self) -> &CellScopeV1 {
        &self.target_use_scope
    }

    pub fn selection_digest(&self) -> Digest32 {
        self.selection_digest
    }

    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    /// Refresh both the original parameter frontier and the exact independent
    /// selection using only the original owner clock. Failure is terminal;
    /// no replacement selection, clock, CURRENT or parameter owner is loaded.
    pub fn require_current(&mut self) -> Result<(), AgentdCellParameterErrorV1> {
        if self.origin.invalidated {
            return Err(AgentdCellParameterErrorV1::Invalidated);
        }
        self.origin.invalidated = true;
        let parameters = Arc::clone(&self.origin.owners.parameters);
        let artifacts_owner = Arc::clone(&self.origin.owners.artifacts);
        let mut artifacts_guard = None;
        let mut selected_digest = None;
        parameters.with_current(&mut |owner| {
            let artifacts = artifacts_guard.insert(artifacts_owner.try_lock().map_err(lock_error)?);
            let before = (self.origin.clock)();
            self.origin
                .loaded
                .revalidate(owner, artifacts, before)
                .map_err(AgentdCellParameterErrorV1::Closure)?;
            let current = artifacts
                .current_registry_view(before)
                .map_err(owner_error)?;
            let after = (self.origin.clock)();
            self.origin
                .loaded
                .revalidate(owner, artifacts, after)
                .map_err(AgentdCellParameterErrorV1::Closure)?;
            artifacts
                .revalidate_current_registry_view(&current, after)
                .map_err(owner_error)?;
            let selected = self
                .verifier
                .verify(&self.signed, &current, after)
                .map_err(AgentdCellParameterErrorV1::Selection)?;
            selected_digest = Some(selected.selection_digest());
            Ok(())
        })?;
        self.selection_digest = selected_digest.ok_or(AgentdCellParameterErrorV1::Binding)?;
        self.origin.invalidated = false;
        drop(artifacts_guard);
        Ok(())
    }
}

fn owner_error(error: LearningArtifactOwnerServiceError) -> AgentdCellParameterErrorV1 {
    AgentdCellParameterErrorV1::Closure(CellParameterClosureErrorV1::Owner(error))
}
