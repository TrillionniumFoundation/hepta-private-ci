use super::*;

/// A MemoryRead runtime supplies a retrieval execution and the exact state
/// bytes that execution committed. The owner below only fences and persists
/// those bytes; it does not create a retrieval result from a query digest.
pub trait MemoryReadQualificationStepExecutorV1 {
    fn execute_step(
        &mut self,
        definition: &CellDefinitionV2,
        input_frontier_digest: Digest32,
        predecessor_state_digest: Digest32,
    ) -> Result<MemoryReadQualificationExecutionV1, MemoryReadQualificationExecutorErrorV1>;
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemoryReadQualificationExecutionV1 {
    pub execution: MemoryReadExecutionV1,
    pub state_bytes: Vec<u8>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum MemoryReadQualificationExecutorErrorV1 {
    Unavailable,
    Binding(&'static str),
}

impl fmt::Display for MemoryReadQualificationExecutorErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for MemoryReadQualificationExecutorErrorV1 {}

#[derive(Debug)]
pub enum MemoryReadQualificationOwnerErrorV1 {
    Contract(CellRoleContractErrorV1),
    Artifact(MemoryReadBundleOwnerErrorV1),
    State(DurableMemoryReadStateOwnerErrorV1),
    Durable(crate::DurableStateError),
    EmptyId(&'static str),
    EmptyDigest(&'static str),
    Binding(&'static str),
    InvalidRelativePath,
    Executor(MemoryReadQualificationExecutorErrorV1),
    Io,
}

impl fmt::Display for MemoryReadQualificationOwnerErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for MemoryReadQualificationOwnerErrorV1 {}

impl From<MemoryReadBundleOwnerErrorV1> for MemoryReadQualificationOwnerErrorV1 {
    fn from(value: MemoryReadBundleOwnerErrorV1) -> Self {
        Self::Artifact(value)
    }
}

impl From<DurableMemoryReadStateOwnerErrorV1> for MemoryReadQualificationOwnerErrorV1 {
    fn from(value: DurableMemoryReadStateOwnerErrorV1) -> Self {
        Self::State(value)
    }
}

impl From<CellRoleContractErrorV1> for MemoryReadQualificationOwnerErrorV1 {
    fn from(value: CellRoleContractErrorV1) -> Self {
        Self::Contract(value)
    }
}

impl From<crate::DurableStateError> for MemoryReadQualificationOwnerErrorV1 {
    fn from(value: crate::DurableStateError) -> Self {
        Self::Durable(value)
    }
}
