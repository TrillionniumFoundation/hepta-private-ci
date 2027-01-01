//! Conservative retained-payload charge, checked before cloning a request.
//! This bounds logical allocation payload, not allocator metadata or process RSS.

use codex_hepta_intelligence::ParameterPlasticityProductRequestV1;

use super::RetainedParameterContextV1;

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub(super) struct ContextCharge {
    pub(super) bytes: usize,
    pub(super) elements: usize,
}

impl ContextCharge {
    fn vector<T>(&mut self, values: &[T], identifiers_per_element: usize) -> Option<()> {
        // StableId is limited to 128 UTF-8 bytes by its original constructor.
        let each =
            std::mem::size_of::<T>().checked_add(identifiers_per_element.checked_mul(128)?)?;
        self.bytes = self.bytes.checked_add(each.checked_mul(values.len())?)?;
        self.elements = self.elements.checked_add(values.len())?;
        Some(())
    }

    pub(super) fn request(request: &ParameterPlasticityProductRequestV1) -> Option<Self> {
        // The fixed request/manifest fields contain fewer than 64 StableIds;
        // each evaluation's fixed nested receipts contain fewer than 24.
        // The exact Rust struct sizes below include all inline storage.
        let mut charge = Self {
            bytes: std::mem::size_of::<RetainedParameterContextV1>().checked_add(64 * 128)?,
            elements: 1,
        };
        let profile = &request.generator_profile;
        charge.vector(&profile.norm_layers, /*identifiers_per_element*/ 1)?;
        charge.vector(&profile.signals, /*identifiers_per_element*/ 2)?;
        charge.vector(
            &profile.mutation_policy.rules,
            /*identifiers_per_element*/ 2,
        )?;
        charge.vector(&profile.update_scales, /*identifiers_per_element*/ 0)?;
        charge.vector(
            &request.generated.norm_layers,
            /*identifiers_per_element*/ 1,
        )?;
        charge.vector(
            &request.generated.candidates,
            /*identifiers_per_element*/ 1,
        )?;
        for candidate in &request.generated.candidates {
            charge.vector(
                &candidate.parameter_deltas,
                /*identifiers_per_element*/ 2,
            )?;
        }
        charge.vector(&request.coverage.gaps, /*identifiers_per_element*/ 1)?;
        charge.vector(&request.evaluations, /*identifiers_per_element*/ 24)?;
        for evaluation in &request.evaluations {
            charge.vector(
                &evaluation.bundle.metrics,
                /*identifiers_per_element*/ 1,
            )?;
            charge.vector(&evaluation.metric_roles, /*identifiers_per_element*/ 1)?;
            charge.vector(
                &evaluation.bundle.retention_receipt_digests,
                /*identifiers_per_element*/ 0,
            )?;
            charge.vector(
                &evaluation.bundle.snapshot_ids,
                /*identifiers_per_element*/ 1,
            )?;
            charge.vector(
                &evaluation.bundle.future_window_ids,
                /*identifiers_per_element*/ 1,
            )?;
        }
        Some(charge)
    }
}
