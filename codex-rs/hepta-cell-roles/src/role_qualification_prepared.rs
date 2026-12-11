use super::AuthorityPosture;
use super::CellRoleMetricReceiptV1;
use super::Digest32;
use super::RoleIndependentEvaluatorReceiptV1;
use super::RoleQualificationComponentsV1;
use super::RoleQualificationErrorV1;
use super::RoleQualificationFaultKindV1;
use super::RoleQualificationHarnessV1;
use super::RoleQualificationOwnerV1;
use super::RoleQualificationReceiptV1;
use super::require_digest;

/// Frozen owner evidence from one preparation call. Its private records are
/// consumed by typed finalization without invoking the owner again.
/// This does not authenticate an evaluator or provide durable exactly-once execution.
pub struct RoleQualificationPreparedV1 {
    components: RoleQualificationComponentsV1,
    metric_receipt: CellRoleMetricReceiptV1,
    input_frontier_digest: Digest32,
    fault_kind: RoleQualificationFaultKindV1,
    evidence_digest: Digest32,
}

impl RoleQualificationPreparedV1 {
    /// The exact owner evidence digest to give the independent evaluator.
    #[must_use]
    pub fn evidence_digest(&self) -> Digest32 {
        self.evidence_digest
    }
}

impl RoleQualificationHarnessV1 {
    /// Validate the frozen bindings, then collect one reload, step, and fault.
    /// Keep the returned bundle until the evaluator binds its evidence digest.
    pub fn prepare_independent_evaluation<O: RoleQualificationOwnerV1>(
        &self,
        owner: &mut O,
        input_frontier_digest: Digest32,
        metric_receipt: &CellRoleMetricReceiptV1,
        fault_kind: RoleQualificationFaultKindV1,
    ) -> Result<RoleQualificationPreparedV1, RoleQualificationErrorV1> {
        self.validate_bindings()?;
        let components =
            self.collect_components(owner, input_frontier_digest, metric_receipt, fault_kind)?;
        let evidence_digest = components.evidence_digest();
        require_digest(evidence_digest, "evaluated receipt")?;
        Ok(RoleQualificationPreparedV1 {
            components,
            metric_receipt: metric_receipt.clone(),
            input_frontier_digest,
            fault_kind,
            evidence_digest,
        })
    }

    /// Consume frozen evidence and bind its typed independent evaluator receipt.
    /// Finalization only validates records; it has no owner parameter or owner effects.
    pub fn qualify_with_independent_evaluator(
        &self,
        prepared: RoleQualificationPreparedV1,
        evaluator: &RoleIndependentEvaluatorReceiptV1,
    ) -> Result<RoleQualificationReceiptV1, RoleQualificationErrorV1> {
        self.validate_bindings()?;
        let components = &prepared.components;
        if components.definition_digest
            != self
                .definition
                .content_digest()
                .map_err(RoleQualificationErrorV1::Definition)?
        {
            return Err(RoleQualificationErrorV1::Binding("prepared definition"));
        }
        require_digest(prepared.input_frontier_digest, "input frontier")?;
        if components.step.input_frontier_digest != prepared.input_frontier_digest {
            return Err(RoleQualificationErrorV1::Binding("step receipt"));
        }
        if components.fault.kind != prepared.fault_kind {
            return Err(RoleQualificationErrorV1::Binding("fault receipt"));
        }
        let evidence_digest = self.evidence_bundle_digest(
            &components.artifact,
            &components.step,
            &prepared.metric_receipt,
            &components.fault,
        )?;
        let metric_receipt_digest = prepared
            .metric_receipt
            .content_digest(&self.metric_profile)
            .map_err(RoleQualificationErrorV1::Metric)?;
        if evidence_digest != prepared.evidence_digest
            || metric_receipt_digest != components.metric_receipt_digest
        {
            return Err(RoleQualificationErrorV1::Binding("prepared evidence"));
        }
        evaluator.validate_against(&self.definition, evidence_digest)?;
        if evaluator.proposer_id != prepared.metric_receipt.proposer_id {
            return Err(RoleQualificationErrorV1::Binding("evaluator proposer"));
        }
        let receipt = RoleQualificationReceiptV1 {
            cell_id: self.definition.cell_id.clone(),
            generation: self.definition.generation,
            role: self.definition.role,
            definition_digest: components.definition_digest,
            artifact_receipt_digest: components.artifact.content_digest(),
            step_receipt_digest: components
                .step
                .content_digest()
                .map_err(RoleQualificationErrorV1::Contract)?,
            metric_receipt_digest,
            fault_receipt_digest: components.fault.content_digest(),
            evaluator_receipt_digest: evaluator.content_digest(),
            origin: components.artifact.origin,
            authority: AuthorityPosture::DENY_ALL,
        };
        receipt.validate()?;
        Ok(receipt)
    }
}

#[cfg(test)]
#[path = "role_qualification_prepared_tests.rs"]
mod tests;
