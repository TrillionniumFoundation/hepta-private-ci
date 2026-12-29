//! Opt-in external preference origin and successor adoption for the SAME
//! ledger. No natural-model calibration, new payment authority or P dynamics.
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_types::Digest32;

use super::RiccatiLedgerPhaseV1;
use super::RiccatiPortfolioLedgerV1;
use crate::NduAuthenticatedOwnerV1;
use crate::preference_artifact::AdoptedPreference;
use crate::preference_artifact::NduPreferenceAdoptionErrorV1 as E;
use crate::preference_artifact::NduPreferenceAdoptionReceiptV1;
use crate::preference_artifact::NduPreferenceAssuranceV1;
use crate::preference_artifact::NduPreferenceIntentV1;
use crate::preference_artifact::NduPreferenceMappingV1;
use crate::preference_artifact::NduPreferencePayloadV1;
use crate::preference_artifact::NduPreferenceUseV1;
use crate::preference_artifact::put_id;

#[derive(Clone, Copy)]
enum Stage {
    Origin,
    Successor,
}

impl RiccatiPortfolioLedgerV1 {
    pub fn preference_assurance(&self) -> NduPreferenceAssuranceV1 {
        match &self.preference_source {
            None => NduPreferenceAssuranceV1::CallerDeclared,
            Some(_) => NduPreferenceAssuranceV1::ExternalAuthorized,
        }
    }

    /// Pure intent for the existing issuer. This creates no grant or token.
    pub fn external_preference_origin_binding(
        &self,
        owner: &NduAuthenticatedOwnerV1,
        mapping: &NduPreferenceMappingV1,
        intent: &NduPreferenceIntentV1,
    ) -> Result<FinalUseBinding, E> {
        let boundary = self.preference_boundary(owner, mapping, intent, Stage::Origin)?;
        owner.preference_use_binding(boundary, intent)
    }

    /// Explicit fresh-origin opt-in. Failed reads preserve P/task state but
    /// fence this ledger. The prefix must already cover read/verification costs.
    pub fn bind_external_preference_origin_v1(
        &mut self,
        owner: &mut NduAuthenticatedOwnerV1,
        mapping: NduPreferenceMappingV1,
        admission: NduPreferenceUseV1<'_>,
    ) -> Result<NduPreferenceAdoptionReceiptV1, E> {
        admission.work.begin(admission.control)?;
        self.adopt_preference_inner(owner, mapping, admission, Stage::Origin)
    }

    pub fn selected_preference_update_binding(
        &self,
        owner: &NduAuthenticatedOwnerV1,
        intent: &NduPreferenceIntentV1,
    ) -> Result<FinalUseBinding, E> {
        let old = self
            .preference_source
            .as_ref()
            .ok_or(E::Binding("strict origin required"))?;
        let boundary = self.preference_boundary(owner, &old.mapping, intent, Stage::Successor)?;
        owner.preference_use_binding(boundary, intent)
    }

    pub fn adopt_selected_preference_v1(
        &mut self,
        owner: &mut NduAuthenticatedOwnerV1,
        admission: NduPreferenceUseV1<'_>,
    ) -> Result<NduPreferenceAdoptionReceiptV1, E> {
        admission.work.begin(admission.control)?;
        let mapping = self
            .preference_source
            .as_ref()
            .ok_or(E::Binding("strict origin required"))?
            .mapping
            .clone();
        self.adopt_preference_inner(owner, mapping, admission, Stage::Successor)
    }

    fn adopt_preference_inner(
        &mut self,
        owner: &mut NduAuthenticatedOwnerV1,
        mapping: NduPreferenceMappingV1,
        admission: NduPreferenceUseV1<'_>,
        stage: Stage,
    ) -> Result<NduPreferenceAdoptionReceiptV1, E> {
        let NduPreferenceUseV1 {
            intent,
            signed,
            reader,
            control,
            work,
        } = admission;
        let boundary = self.preference_boundary(owner, &mapping, intent, stage)?;
        let owner_scope = owner.preference_owner_scope(intent)?;
        let previous = self.context.preference_digest;
        let result = owner.consume_preference(
            boundary,
            NduPreferenceUseV1 {
                intent,
                signed,
                reader,
                control,
                work: &mut *work,
            },
            |state, selected_entry| {
                // Safe Rust holds exclusive owner/ledger borrows. Recheck the whole
                // local binding after the bounded read; no mutable prepared P escapes.
                let after = self.preference_local_boundary(&mapping, intent, stage, owner_scope)?;
                if after != boundary {
                    return Err(E::Binding("consumer state changed"));
                }
                let payload = NduPreferencePayloadV1 {
                    objective_digest: intent.payload.objective_digest,
                    subject_digest: intent.payload.subject_digest,
                    state,
                };
                let axes = mapping.project(&payload)?;
                let receipt = NduPreferenceAdoptionReceiptV1 {
                    old_state_digest: previous,
                    new_state_digest: payload.state.state_digest,
                    new_revision: payload.state.revision.get(),
                    selected_entry,
                    payload_digest: intent.artifact.projection_digest(),
                    axes_q32: axes,
                };
                self.context.preference_digest = payload.state.state_digest;
                self.context.preference_axes_q32 = axes;
                self.preference_source = Some(AdoptedPreference {
                    mapping,
                    payload,
                    selected_entry,
                    owner_scope,
                });
                Ok(receipt)
            },
        );
        if result.is_err() && work.availability_attempts() != 0 {
            // Retain every paid/returned prefix. A failed external read cannot
            // establish the complete accounted point; never resume old Ready.
            self.phase = RiccatiLedgerPhaseV1::Blocked;
            self.paid_cost = None;
        }
        result
    }

    fn preference_boundary(
        &self,
        owner: &NduAuthenticatedOwnerV1,
        mapping: &NduPreferenceMappingV1,
        intent: &NduPreferenceIntentV1,
        stage: Stage,
    ) -> Result<Digest32, E> {
        self.preference_local_boundary(
            mapping,
            intent,
            stage,
            owner.preference_owner_scope(intent)?,
        )
    }

    fn preference_local_boundary(
        &self,
        mapping: &NduPreferenceMappingV1,
        intent: &NduPreferenceIntentV1,
        stage: Stage,
        owner_scope: Digest32,
    ) -> Result<Digest32, E> {
        if self.phase != RiccatiLedgerPhaseV1::Ready || self.pending.is_some() {
            return Err(E::Binding("ledger not ready"));
        }
        let c = &self.context;
        let a = intent.accounting;
        if c.model_id.as_str().len() > 256
            || c.state_id.as_str().len() > 256
            || c.objective_digest != mapping.objective_digest
            || c.units_digest != mapping.units_digest
            || a.owner_epoch_digest != self.origin.owner_epoch_digest
            || a.accounting_manifest_digest != self.origin.accounting_manifest_digest
            || a.clock_contract_digest != self.origin.clock_contract_digest
            || a.receipt_digest.is_zero()
            || a.clock != c.clock
            || self.paid_cost != Some(a.paid_cost)
            || a.paid_cost != c.accumulated_cost_q32
        {
            return Err(E::Binding("objective/units/accounted point"));
        }
        let axes = mapping.project(&intent.payload)?;
        let snapshot = self.snapshot();
        match stage {
            Stage::Origin => {
                if self.preference_source.is_some()
                    || snapshot.version != 0
                    || snapshot.counts != [0; 4]
                    || !self.history.is_empty()
                    || self.journal.entries().next().is_some()
                    || self.context != self.origin.context
                    || c.preference_digest != intent.payload.state.state_digest
                    || c.preference_axes_q32 != axes
                {
                    return Err(E::Binding("fresh exact preference origin required"));
                }
            }
            Stage::Successor => {
                let old = self
                    .preference_source
                    .as_ref()
                    .ok_or(E::Binding("strict origin required"))?;
                if old.mapping != *mapping
                    || old.owner_scope != owner_scope
                    || old.payload.state.state_digest != c.preference_digest
                    || old.mapping.project(&old.payload)? != c.preference_axes_q32
                    || intent.payload.state.predecessor_digest != old.payload.state.state_digest
                    || old.payload.state.revision.next().ok() != Some(intent.payload.state.revision)
                {
                    return Err(E::Binding("stale generation/revision/predecessor"));
                }
            }
        }
        let mut bytes = b"hepta.mp1.external-preference-boundary.v1\0".to_vec();
        bytes.push(match stage {
            Stage::Origin => 0,
            Stage::Successor => 1,
        });
        for d in [
            self.origin.owner_epoch_digest,
            self.origin.prefix_receipt_digest,
            self.origin.accounting_manifest_digest,
            self.origin.clock_contract_digest,
            self.origin.query_digest,
            self.origin.action_map.digest(),
            c.dataset_digest,
            c.model_digest,
            c.objective_digest,
            c.units_digest,
            c.continuation_digest,
            c.preference_digest,
            a.receipt_digest,
            owner_scope,
        ] {
            bytes.extend_from_slice(d.as_array());
        }
        put_id(&mut bytes, &c.model_id);
        put_id(&mut bytes, &c.state_id);
        bytes.extend_from_slice(&snapshot.session_id.to_be_bytes());
        bytes.extend_from_slice(&snapshot.version.to_be_bytes());
        bytes.extend_from_slice(&snapshot.remaining_macs.to_be_bytes());
        bytes.extend_from_slice(snapshot.joint_digest().as_array());
        for n in snapshot.counts {
            bytes.extend_from_slice(&n.to_be_bytes());
        }
        bytes.extend_from_slice(&[c.clock, c.deadline]);
        bytes.extend_from_slice(&c.accumulated_cost_q32.raw().to_be_bytes());
        bytes.extend_from_slice(&self.origin.maximum_new_reservations.raw().to_be_bytes());
        for p in c.preference_axes_q32 {
            bytes.extend_from_slice(&p.raw().to_be_bytes());
        }
        if let Some(old) = &self.preference_source {
            bytes.extend_from_slice(&old.payload.state.revision.get().to_be_bytes());
            bytes.extend_from_slice(old.selected_entry.as_array());
        }
        put_id(&mut bytes, &mapping.subject_id);
        bytes.push(mapping.subject_class.tag());
        for d in [
            mapping.subject_digest,
            mapping.objective_digest,
            mapping.registry_digest,
            mapping.units_digest,
        ] {
            bytes.extend_from_slice(d.as_array());
        }
        for axis in &mapping.axes {
            put_id(&mut bytes, axis);
        }
        Ok(Digest32::of_bytes(&bytes))
    }
}
