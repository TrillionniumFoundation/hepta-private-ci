use codex_hepta_head_candidate_research::*;
use codex_hepta_learning_artifacts::RevalidatingCandidate;
use codex_hepta_neuron::CellHeadTrainingErrorV1 as E;
use codex_hepta_neuron::*;
use codex_hepta_source_admission_research::*;
use codex_hepta_types::StableId;

#[derive(Debug)]
pub enum TemporalCreditTrainingErrorV1 {
    Storage(E),
    Source(SourceAdmissionErrorV1),
}
impl std::fmt::Display for TemporalCreditTrainingErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for TemporalCreditTrainingErrorV1 {}
impl From<E> for TemporalCreditTrainingErrorV1 {
    fn from(error: E) -> Self {
        Self::Storage(error)
    }
}

/// Complete historical inputs. Neither this data nor its decoder grants
/// authority; the live source/row/model owners must be entered again.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct FrozenScalarCreditMaterialV1 {
    pub(crate) request: CellUpdateRequestV1,
    pub(crate) source: AdmittedHeadSourceReceiptV1,
    pub(crate) payload: Vec<u8>,
    pub(crate) contract: TemporalCreditContractV1,
    pub(crate) parameter: ActionWeightV1,
    pub(crate) rows: Vec<ScalarCreditRowV1>,
}
impl FrozenScalarCreditMaterialV1 {
    /// Freeze the exact A3 payload and A2 inputs, without journal I/O or credit.
    /// The caller already owns permission for source/processing reads.
    pub fn from_current(
        owners: ScalarCreditSourceOwnersV1<'_>,
        loaded: &mut RevalidatingCandidate,
        operation: ScalarCreditOperationV1<'_>,
        proposal_id: StableId,
        budget: CellUpdateBudgetV1,
        now: u64,
    ) -> Result<Self, TemporalCreditTrainingErrorV1> {
        with_admitted_scalar_credit_v1(owners, loaded, operation, now, |source, port| {
            let input = port.borrowed_inputs();
            let parameter = input
                .parameter
                .parameter_id()
                .map_err(|_| E::InvalidInput)?;
            let request = CellUpdateRequestV1 {
                proposal_id,
                scope: input.scope.clone(),
                base_bundle_digest: input.base_bundle_digest,
                source_frontier: input.source_frontier,
                dataset_digest: port.dataset_digest(),
                dataset_bytes: port.dataset_bytes(),
                credit_profile_digest: port.credit_profile_digest(),
                trainable_mask_digest: action_mask_digest_v1(&[input.parameter])
                    .map_err(|_| E::InvalidInput)?,
                trainable_parameters: vec![parameter],
                from_generation: source.generation,
                candidate_generation: source.generation.next().map_err(|_| E::InvalidInput)?,
                budget,
            };
            let material = Self {
                request,
                source: source.clone(),
                payload: input.source_payload.to_vec(),
                contract: input.contract,
                parameter: input.parameter,
                rows: input.rows.to_vec(),
            };
            material.validate()?;
            Ok(material)
        })
        .map_err(TemporalCreditTrainingErrorV1::Source)?
        .map_err(TemporalCreditTrainingErrorV1::Storage)
    }

    pub fn request(&self) -> &CellUpdateRequestV1 {
        &self.request
    }
    pub fn source_receipt(&self) -> &AdmittedHeadSourceReceiptV1 {
        &self.source
    }
    pub fn borrowed_inputs(&self) -> ScalarCreditInputsV1<'_> {
        ScalarCreditInputsV1 {
            source_payload: &self.payload,
            source_pin: self.source.source_payload_digest,
            scope: &self.request.scope,
            base_bundle_digest: self.request.base_bundle_digest,
            source_frontier: self.request.source_frontier,
            contract: self.contract,
            parameter: self.parameter,
            rows: &self.rows,
        }
    }
    pub fn to_bytes(&self) -> Result<Vec<u8>, E> {
        crate::material_wire::encode_material(self)
    }
    /// Decode historical material without constructing a port or calling credit.
    pub fn from_bytes(bytes: &[u8]) -> Result<Self, E> {
        crate::material_wire::decode_material(bytes)
    }

    pub(crate) fn validate(&self) -> Result<(), E> {
        let identity = ScalarCreditUpdatePortV1::inspect_inputs(&self.borrowed_inputs())?;
        let head = decode_head_v1(&self.payload, self.source.source_payload_digest)
            .map_err(|_| E::InvalidInput)?;
        let r = &self.request;
        let s = &self.source;
        let parameter = self.parameter.parameter_id().map_err(|_| E::InvalidInput)?;
        let mask = action_mask_digest_v1(&[self.parameter]).map_err(|_| E::InvalidInput)?;
        if r.dataset_digest != identity.dataset_digest
            || r.dataset_bytes != identity.dataset_bytes
            || r.credit_profile_digest != identity.credit_profile_digest
            || r.from_generation.get() != self.contract.generation
            || r.from_generation.get().checked_add(1) != Some(r.candidate_generation.get())
            || r.trainable_parameters.as_slice() != std::slice::from_ref(&parameter)
            || r.trainable_mask_digest != mask
            || r.budget.maximum_dataset_bytes < identity.dataset_bytes
            || r.budget.maximum_dataset_bytes > 1_048_576
            || r.budget.maximum_steps < self.rows.len() as u64
            || r.budget.maximum_steps > 64
            || !(1..=10_000_000).contains(&r.budget.maximum_elapsed_micros)
            || r.budget.maximum_working_bytes < identity.working_bytes_bound
            || r.budget.maximum_working_bytes > 1_048_576
            || s.bundle_digest != r.base_bundle_digest
            || s.scope_digest != r.scope.digest()
            || s.declared_cell_source_frontier != r.source_frontier
            || s.generation != r.from_generation
            || s.generation != head.generation()
            || s.source_head_digest != head.head_digest()
            || s.encoder_digest != head.encoder_digest()
            || s.bundle_owner_head.is_zero()
            || s.source_manifest_digest.is_zero()
            || s.registry_receipt.binding.is_zero()
            || s.registry_receipt.head_digest.is_zero()
            || s.registry_receipt.file_digest.is_zero()
            || s.registry_receipt.records == 0
            || s.registry_receipt.encoded_bytes == 0
            || s.authority.grants_any()
        {
            return Err(E::ContextMismatch);
        }
        Ok(())
    }
}
