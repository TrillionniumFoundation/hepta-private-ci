use super::*;

/// A role runtime supplies one already validated typed step and the exact
/// bytes that the state owner must commit for that step.  The runtime remains
/// outside this crate: this trait is what prevents the qualification bridge
/// from fabricating an output or a state digest from an input digest alone.
pub trait RoleQualificationStepExecutorV1 {
    fn execute_step(
        &mut self,
        definition: &CellDefinitionV2,
        input_frontier_digest: Digest32,
        predecessor_state_digest: Digest32,
    ) -> Result<RoleQualificationExecutionV1, RoleQualificationExecutorErrorV1>;
}

/// Result returned by [`RoleQualificationStepExecutorV1`].
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RoleQualificationExecutionV1 {
    pub step: CellStepReceiptV1,
    pub state_bytes: Vec<u8>,
}

/// Bounded error surface for a runtime supplied to the qualification owner.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RoleQualificationExecutorErrorV1 {
    Unavailable,
    Binding(&'static str),
}

impl fmt::Display for RoleQualificationExecutorErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for RoleQualificationExecutorErrorV1 {}

/// Executor for one real typed learned-role runtime output.
///
/// The caller supplies the concrete adapter input, the adapter context, and
/// the exact bytes produced by its state owner.  This is the production bridge
/// for Representation, Predictor, Value, Decision and Evaluator: it invokes
/// the role adapter, verifies every definition/frontier binding, and only then
/// hands the state-fenced step to [`ProductionRoleQualificationOwnerV1`].
/// There is deliberately no fallback that hashes an input frontier into state
/// bytes.
#[derive(Clone, Debug)]
pub struct AdapterRoleQualificationExecutorV1 {
    input: LearnedRoleRuntimeInputV1,
    context: CellAdapterContextV1,
    state_bytes: Vec<u8>,
    consumed: bool,
}

impl AdapterRoleQualificationExecutorV1 {
    pub fn new(
        input: LearnedRoleRuntimeInputV1,
        context: CellAdapterContextV1,
        state_bytes: Vec<u8>,
    ) -> Result<Self, RoleQualificationExecutorErrorV1> {
        if state_bytes.is_empty() {
            return Err(RoleQualificationExecutorErrorV1::Binding("state bytes"));
        }
        if input.role() != context.role {
            return Err(RoleQualificationExecutorErrorV1::Binding("runtime role"));
        }
        Ok(Self {
            input,
            context,
            state_bytes,
            consumed: false,
        })
    }
}

impl RoleQualificationStepExecutorV1 for AdapterRoleQualificationExecutorV1 {
    fn execute_step(
        &mut self,
        definition: &CellDefinitionV2,
        input_frontier_digest: Digest32,
        predecessor_state_digest: Digest32,
    ) -> Result<RoleQualificationExecutionV1, RoleQualificationExecutorErrorV1> {
        if self.consumed {
            return Err(RoleQualificationExecutorErrorV1::Unavailable);
        }
        definition
            .validate()
            .map_err(|_| RoleQualificationExecutorErrorV1::Binding("definition"))?;
        let capability_digest = definition
            .capability_digest()
            .map_err(|_| RoleQualificationExecutorErrorV1::Binding("capability"))?;
        if self.context.cell_id != definition.cell_id
            || self.context.generation != definition.generation
            || self.context.scope_digest != definition.scope_digest
            || self.context.role != definition.role
            || self.context.capability_digest != capability_digest
            || self.context.input_frontier_digest != input_frontier_digest
            || self.context.state_predecessor_digest != predecessor_state_digest
        {
            return Err(RoleQualificationExecutorErrorV1::Binding("runtime context"));
        }
        if self.input.role() != definition.role {
            return Err(RoleQualificationExecutorErrorV1::Binding("runtime role"));
        }
        let execution = self
            .input
            .adapt(&self.context, &self.state_bytes)
            .map_err(|_| RoleQualificationExecutorErrorV1::Unavailable)?;
        if execution.receipt.state_predecessor_digest != predecessor_state_digest
            || execution.receipt.state_successor_digest != Digest32::of_bytes(&self.state_bytes)
        {
            return Err(RoleQualificationExecutorErrorV1::Binding(
                "runtime state fence",
            ));
        }
        self.consumed = true;
        Ok(RoleQualificationExecutionV1 {
            step: execution.receipt,
            state_bytes: self.state_bytes.clone(),
        })
    }
}

/// Errors produced while wiring the real artifact/state owners to the
/// harness.  The trait implementation below intentionally maps these errors
/// to the harness' bounded owner errors, while callers that construct the
/// owner still get a useful binding reason.
#[derive(Debug)]
pub enum ProductionRoleQualificationOwnerErrorV1 {
    Definition(CellRoleContractErrorV1),
    Artifact(crate::ProductionOwnerError),
    State(DurableLearnedRoleOwnerErrorV1),
    Durable(crate::DurableStateError),
    TypedRole(TypedRoleOwnerErrorV1),
    EmptyId(&'static str),
    EmptyDigest(&'static str),
    Binding(&'static str),
    InvalidRelativePath,
    Executor(RoleQualificationExecutorErrorV1),
}

impl fmt::Display for ProductionRoleQualificationOwnerErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for ProductionRoleQualificationOwnerErrorV1 {}

impl From<crate::ProductionOwnerError> for ProductionRoleQualificationOwnerErrorV1 {
    fn from(value: crate::ProductionOwnerError) -> Self {
        Self::Artifact(value)
    }
}

impl From<DurableLearnedRoleOwnerErrorV1> for ProductionRoleQualificationOwnerErrorV1 {
    fn from(value: DurableLearnedRoleOwnerErrorV1) -> Self {
        Self::State(value)
    }
}

impl From<crate::DurableStateError> for ProductionRoleQualificationOwnerErrorV1 {
    fn from(value: crate::DurableStateError) -> Self {
        Self::Durable(value)
    }
}

impl From<TypedRoleOwnerErrorV1> for ProductionRoleQualificationOwnerErrorV1 {
    fn from(value: TypedRoleOwnerErrorV1) -> Self {
        Self::TypedRole(value)
    }
}
