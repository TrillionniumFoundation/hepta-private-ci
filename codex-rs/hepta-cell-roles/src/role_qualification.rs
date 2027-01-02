//! Shared qualification seam for every typed cell role.
//!
//! This module deliberately does not add a runtime, a store, or a promotion
//! path.  A role owner implements [`RoleQualificationOwnerV1`] using its
//! existing runtime and persistence owner.  The harness then joins the
//! owner's artifact/reload receipt, one normal step receipt, one fault
//! receipt, and the existing role-specific metric receipt into a replayable
//! evidence boundary.  Target-host and observer facts remain external inputs;
//! this type never manufactures them or marks a role production qualified.

use crate::RoleIndependentEvaluatorReceiptV1;
use crate::RoleQualificationArtifactReceiptV1;
use crate::RoleQualificationErrorV1;
use crate::RoleQualificationFaultKindV1;
use crate::RoleQualificationFaultReceiptV1;
use crate::RoleQualificationOwnerV1;
use crate::RoleQualificationReceiptV1;
use crate::qualification_records::digest_parts;
use crate::qualification_records::require_digest;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellDefinitionV2;
use codex_hepta_types::CellRoleMetricProfileV1;
use codex_hepta_types::CellRoleMetricReceiptV1;
use codex_hepta_types::CellStepReceiptV1;
use codex_hepta_types::Digest32;

/// Parameterized qualification harness shared by all role owners.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RoleQualificationHarnessV1 {
    pub definition: CellDefinitionV2,
    pub metric_profile: CellRoleMetricProfileV1,
}

impl RoleQualificationHarnessV1 {
    pub fn new(
        definition: CellDefinitionV2,
        metric_profile: CellRoleMetricProfileV1,
    ) -> Result<Self, RoleQualificationErrorV1> {
        let harness = Self {
            definition,
            metric_profile,
        };
        harness.validate_bindings()?;
        Ok(harness)
    }

    fn validate_bindings(&self) -> Result<(), RoleQualificationErrorV1> {
        self.definition
            .validate()
            .map_err(RoleQualificationErrorV1::Definition)?;
        let profile_digest = self
            .metric_profile
            .content_digest()
            .map_err(RoleQualificationErrorV1::Metric)?;
        if self.definition.role != self.metric_profile.role {
            return Err(RoleQualificationErrorV1::RoleMismatch {
                expected: self.definition.role,
                actual: self.metric_profile.role,
            });
        }
        if self.definition.objective_digest != self.metric_profile.objective_digest
            || self.definition.capability_profile.objective_digest
                != self.definition.objective_digest
        {
            return Err(RoleQualificationErrorV1::Binding("objective"));
        }
        if self.definition.capability_profile.evaluation_profile_digest != profile_digest {
            return Err(RoleQualificationErrorV1::Binding("evaluation profile"));
        }
        Ok(())
    }

    /// Ask the existing owner to reload, execute one bounded step, and
    /// exercise one fault scenario, then bind the results to the frozen
    /// profile/baseline and an external evaluator receipt.
    pub fn qualify<O: RoleQualificationOwnerV1>(
        &self,
        owner: &mut O,
        input_frontier_digest: Digest32,
        metric_receipt: &CellRoleMetricReceiptV1,
        fault_kind: RoleQualificationFaultKindV1,
        evaluator_receipt_digest: Digest32,
    ) -> Result<RoleQualificationReceiptV1, RoleQualificationErrorV1> {
        require_digest(input_frontier_digest, "input frontier")?;
        require_digest(evaluator_receipt_digest, "evaluator receipt")?;

        let components =
            self.collect_components(owner, input_frontier_digest, metric_receipt, fault_kind)?;
        let expected_definition_digest = components.definition_digest;

        let receipt = RoleQualificationReceiptV1 {
            cell_id: self.definition.cell_id.clone(),
            generation: self.definition.generation,
            role: self.definition.role,
            definition_digest: expected_definition_digest,
            artifact_receipt_digest: components.artifact.content_digest(),
            step_receipt_digest: components
                .step
                .content_digest()
                .map_err(RoleQualificationErrorV1::Contract)?,
            metric_receipt_digest: components.metric_receipt_digest,
            fault_receipt_digest: components.fault.content_digest(),
            evaluator_receipt_digest,
            origin: components.artifact.origin,
            authority: AuthorityPosture::DENY_ALL,
        };
        receipt.validate()?;
        Ok(receipt)
    }

    /// Qualification path with a typed independent evaluator receipt.  The
    /// evaluator signs/records the digest of all owner evidence before its
    /// own receipt is attached, preventing circular self-approval.
    pub fn qualify_with_independent_evaluator<O: RoleQualificationOwnerV1>(
        &self,
        owner: &mut O,
        input_frontier_digest: Digest32,
        metric_receipt: &CellRoleMetricReceiptV1,
        fault_kind: RoleQualificationFaultKindV1,
        evaluator: &RoleIndependentEvaluatorReceiptV1,
    ) -> Result<RoleQualificationReceiptV1, RoleQualificationErrorV1> {
        let components =
            self.collect_components(owner, input_frontier_digest, metric_receipt, fault_kind)?;
        let evidence_digest = components.evidence_digest();
        evaluator.validate_against(&self.definition, evidence_digest)?;
        if evaluator.proposer_id != metric_receipt.proposer_id {
            return Err(RoleQualificationErrorV1::Binding("evaluator proposer"));
        }
        let definition_digest = components.definition_digest;
        let receipt = RoleQualificationReceiptV1 {
            cell_id: self.definition.cell_id.clone(),
            generation: self.definition.generation,
            role: self.definition.role,
            definition_digest,
            artifact_receipt_digest: components.artifact.content_digest(),
            step_receipt_digest: components
                .step
                .content_digest()
                .map_err(RoleQualificationErrorV1::Contract)?,
            metric_receipt_digest: components.metric_receipt_digest,
            fault_receipt_digest: components.fault.content_digest(),
            evaluator_receipt_digest: evaluator.content_digest(),
            origin: components.artifact.origin,
            authority: AuthorityPosture::DENY_ALL,
        };
        receipt.validate()?;
        Ok(receipt)
    }

    /// Compute the exact pre-evaluator evidence digest that an independent
    /// evaluator must bind.  Owners can call this after collecting their
    /// durable artifact, step, metric, and fault receipts; the evaluator then
    /// submits a typed [`RoleIndependentEvaluatorReceiptV1`] carrying it.
    pub fn evidence_bundle_digest(
        &self,
        artifact: &RoleQualificationArtifactReceiptV1,
        step: &CellStepReceiptV1,
        metric_receipt: &CellRoleMetricReceiptV1,
        fault: &RoleQualificationFaultReceiptV1,
    ) -> Result<Digest32, RoleQualificationErrorV1> {
        self.validate_bindings()?;
        artifact.validate_against(&self.definition)?;
        step.validate()
            .map_err(RoleQualificationErrorV1::Contract)?;
        if step.cell_id != self.definition.cell_id
            || step.generation != self.definition.generation
            || step.role != self.definition.role
            || step.scope_digest != self.definition.scope_digest
            || step.capability_digest
                != self
                    .definition
                    .capability_digest()
                    .map_err(RoleQualificationErrorV1::Definition)?
        {
            return Err(RoleQualificationErrorV1::Binding("step receipt"));
        }
        metric_receipt
            .validate_structure_against(&self.metric_profile)
            .map_err(RoleQualificationErrorV1::Metric)?;
        if metric_receipt.cell_id != self.definition.cell_id
            || metric_receipt.generation != self.definition.generation
            || metric_receipt.role != self.definition.role
        {
            return Err(RoleQualificationErrorV1::Binding("metric receipt"));
        }
        fault.validate_against(&self.definition)?;
        let components = RoleQualificationComponentsV1 {
            definition_digest: self
                .definition
                .content_digest()
                .map_err(RoleQualificationErrorV1::Definition)?,
            artifact: artifact.clone(),
            step: step.clone(),
            metric_receipt_digest: metric_receipt
                .content_digest(&self.metric_profile)
                .map_err(RoleQualificationErrorV1::Metric)?,
            fault: fault.clone(),
        };
        Ok(components.evidence_digest())
    }

    fn collect_components<O: RoleQualificationOwnerV1>(
        &self,
        owner: &mut O,
        input_frontier_digest: Digest32,
        metric_receipt: &CellRoleMetricReceiptV1,
        fault_kind: RoleQualificationFaultKindV1,
    ) -> Result<RoleQualificationComponentsV1, RoleQualificationErrorV1> {
        // Public configuration fields can change after construction. Revalidate
        // the objective and profile before invoking any owner operation.
        self.validate_bindings()?;
        require_digest(input_frontier_digest, "input frontier")?;
        let owner_definition = owner.definition();
        let owner_definition_digest = owner_definition
            .content_digest()
            .map_err(RoleQualificationErrorV1::Definition)?;
        let expected_definition_digest = self
            .definition
            .content_digest()
            .map_err(RoleQualificationErrorV1::Definition)?;
        if owner_definition_digest != expected_definition_digest {
            return Err(RoleQualificationErrorV1::Binding("owner definition"));
        }
        let artifact = owner
            .reload_artifact()
            .map_err(RoleQualificationErrorV1::Owner)?;
        artifact.validate_against(&self.definition)?;
        let step = owner
            .step(input_frontier_digest)
            .map_err(RoleQualificationErrorV1::Owner)?;
        step.validate()
            .map_err(RoleQualificationErrorV1::Contract)?;
        if step.cell_id != self.definition.cell_id
            || step.generation != self.definition.generation
            || step.role != self.definition.role
            || step.scope_digest != self.definition.scope_digest
            || step.capability_digest
                != self
                    .definition
                    .capability_digest()
                    .map_err(RoleQualificationErrorV1::Definition)?
            || step.input_frontier_digest != input_frontier_digest
        {
            return Err(RoleQualificationErrorV1::Binding("step receipt"));
        }
        metric_receipt
            .validate_structure_against(&self.metric_profile)
            .map_err(RoleQualificationErrorV1::Metric)?;
        if metric_receipt.cell_id != self.definition.cell_id
            || metric_receipt.generation != self.definition.generation
            || metric_receipt.role != self.definition.role
        {
            return Err(RoleQualificationErrorV1::Binding("metric receipt"));
        }
        let fault = owner
            .exercise_fault(fault_kind)
            .map_err(RoleQualificationErrorV1::Owner)?;
        fault.validate_against(&self.definition)?;
        if fault.kind != fault_kind {
            return Err(RoleQualificationErrorV1::Binding("requested fault kind"));
        }
        Ok(RoleQualificationComponentsV1 {
            definition_digest: expected_definition_digest,
            artifact,
            step,
            metric_receipt_digest: metric_receipt
                .content_digest(&self.metric_profile)
                .map_err(RoleQualificationErrorV1::Metric)?,
            fault,
        })
    }
}

struct RoleQualificationComponentsV1 {
    definition_digest: Digest32,
    artifact: RoleQualificationArtifactReceiptV1,
    step: CellStepReceiptV1,
    metric_receipt_digest: Digest32,
    fault: RoleQualificationFaultReceiptV1,
}

impl RoleQualificationComponentsV1 {
    fn evidence_digest(&self) -> Digest32 {
        digest_parts(
            b"hepta.cell-role.qualification.evidence-bundle.v1",
            &[
                self.definition_digest.as_array(),
                self.artifact.content_digest().as_array(),
                self.step
                    .content_digest()
                    .unwrap_or(Digest32::ZERO)
                    .as_array(),
                self.metric_receipt_digest.as_array(),
                self.fault.content_digest().as_array(),
            ],
        )
    }
}

#[cfg(test)]
#[path = "role_qualification_tests.rs"]
mod tests;
