#[derive(Clone, Debug, Eq, PartialEq)]
pub enum QualifiedCompactionError {
    Contract(LaneCContractError),
    EmptyDigest(&'static str),
    DigestMismatch(&'static str),
    InvalidRetentionLimit,
    InvalidBudget,
    InputLimitExceeded,
    ProtectedReferenceLimitExceeded,
    DuplicateProtectedReference(String),
    ProtectedReferenceMissing(String),
    ProtectedReferencesExceedCapacity,
    ProtectedReferenceLost,
    InvalidLossAccounting,
    InvalidRecord(String),
    InvalidSourceSnapshot(String),
    SourceSnapshotNotHeadOnly(String),
    SourceSnapshotCoverageMismatch,
    SourceSnapshotRecordMismatch(String),
    InvalidInputCost(String),
    InvalidTokenizationCost,
    InvalidTokenizerKey,
    InvalidTokenizerSignature,
    TokenizationSubjectMismatch,
    TokenizationCostMismatch,
    InvalidSemanticPayloadCost,
    SemanticPayloadDigestMismatch,
    PayloadBudgetExceeded,
    RetentionBudgetExceeded,
    EmptyLineage,
    BrokenLineage(String),
    ResurrectionDenied(String),
    TombstoneRetained(String),
    DuplicateRetainedRecord(String),
    SnapshotMismatch,
    CheckpointGenerationMismatch,
    SemanticSnapshotMismatch,
    SemanticMemorySnapshotMismatch,
    SourceMemorySnapshotMismatch,
    TokenizerMismatch,
    PolicyCheckpointMismatch,
    SemanticPayloadMismatch,
    InvalidCheckpointIdentity,
    InvalidEvaluatorKey,
    InvalidEvaluatorSignature,
    EvaluatorMismatch,
    RetainedQueryRegression,
    ReconstructionFailed,
    ContradictionLoss,
    DeletionNonResurrectionFailed,
    AuthorityGranted,
    Arithmetic,
}

impl fmt::Display for QualifiedCompactionError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for QualifiedCompactionError {}

