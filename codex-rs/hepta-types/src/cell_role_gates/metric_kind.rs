use crate::CellRoleV1;

/// Canonical role-specific acceptance metrics.  Values are intentionally
/// typed by unit in [`CellRoleMetricV1`], so latency and memory are not
/// confused with bounded quality percentages.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[allow(clippy::enum_variant_names)]
pub enum CellRoleMetricKindV1 {
    RepresentationOod,
    RepresentationCalibration,
    RepresentationMissingness,
    RepresentationDrift,
    RepresentationLatency,
    RepresentationMemory,
    MemoryReadRecallCoverage,
    MemoryReadContradictionDetection,
    MemoryReadFreshness,
    MemoryReadAbstention,
    MemoryReadSourceProvenance,
    PredictorNll,
    PredictorBrier,
    PredictorMultiStepError,
    PredictorCalibration,
    PredictorOod,
    PredictorWorldRevisionCompatibility,
    ValueBellmanResidual,
    ValueBias,
    ValueRiskCalibration,
    ValueCostPrediction,
    ValueNegativeTransfer,
    DecisionRegret,
    DecisionPropensity,
    DecisionCoverage,
    DecisionAbstention,
    DecisionTaskSuccess,
    EvaluatorFalseAccept,
    EvaluatorFalseReject,
    EvaluatorOodDetection,
    EvaluatorRetentionPrecision,
    EvaluatorRollbackPrecision,
    PlannerPlanValidity,
    PlannerConstraintViolation,
    PlannerCost,
    PlannerHorizon,
    PlannerRecovery,
    RouterRouteCoverage,
    RouterLoadBalance,
    RouterLatency,
    RouterResourceCost,
    RouterFallback,
    ActionProposalSchemaValidity,
    ActionProposalPreconditionValidity,
    ActionProposalEffectClassification,
    ActionProposalExpiryHandling,
    PlasticityUpdateUsefulness,
    PlasticityRetention,
    PlasticityForgetting,
    PlasticityRollback,
    PlasticityResourceCost,
    CommunicationDelivery,
    CommunicationOrdering,
    CommunicationDuplicateSuppression,
    CommunicationExpiry,
    CommunicationBackpressure,
}

impl CellRoleMetricKindV1 {
    pub const fn role(self) -> CellRoleV1 {
        match self {
            Self::RepresentationOod
            | Self::RepresentationCalibration
            | Self::RepresentationMissingness
            | Self::RepresentationDrift
            | Self::RepresentationLatency
            | Self::RepresentationMemory => CellRoleV1::Representation,
            Self::MemoryReadRecallCoverage
            | Self::MemoryReadContradictionDetection
            | Self::MemoryReadFreshness
            | Self::MemoryReadAbstention
            | Self::MemoryReadSourceProvenance => CellRoleV1::MemoryRead,
            Self::PredictorNll
            | Self::PredictorBrier
            | Self::PredictorMultiStepError
            | Self::PredictorCalibration
            | Self::PredictorOod
            | Self::PredictorWorldRevisionCompatibility => CellRoleV1::Predictor,
            Self::ValueBellmanResidual
            | Self::ValueBias
            | Self::ValueRiskCalibration
            | Self::ValueCostPrediction
            | Self::ValueNegativeTransfer => CellRoleV1::Value,
            Self::DecisionRegret
            | Self::DecisionPropensity
            | Self::DecisionCoverage
            | Self::DecisionAbstention
            | Self::DecisionTaskSuccess => CellRoleV1::Decision,
            Self::EvaluatorFalseAccept
            | Self::EvaluatorFalseReject
            | Self::EvaluatorOodDetection
            | Self::EvaluatorRetentionPrecision
            | Self::EvaluatorRollbackPrecision => CellRoleV1::Evaluator,
            Self::PlannerPlanValidity
            | Self::PlannerConstraintViolation
            | Self::PlannerCost
            | Self::PlannerHorizon
            | Self::PlannerRecovery => CellRoleV1::Planner,
            Self::RouterRouteCoverage
            | Self::RouterLoadBalance
            | Self::RouterLatency
            | Self::RouterResourceCost
            | Self::RouterFallback => CellRoleV1::Router,
            Self::ActionProposalSchemaValidity
            | Self::ActionProposalPreconditionValidity
            | Self::ActionProposalEffectClassification
            | Self::ActionProposalExpiryHandling => CellRoleV1::ActionProposal,
            Self::PlasticityUpdateUsefulness
            | Self::PlasticityRetention
            | Self::PlasticityForgetting
            | Self::PlasticityRollback
            | Self::PlasticityResourceCost => CellRoleV1::Plasticity,
            Self::CommunicationDelivery
            | Self::CommunicationOrdering
            | Self::CommunicationDuplicateSuppression
            | Self::CommunicationExpiry
            | Self::CommunicationBackpressure => CellRoleV1::Communication,
        }
    }

    pub const fn tag(self) -> u8 {
        match self {
            Self::RepresentationOod => 0,
            Self::RepresentationCalibration => 1,
            Self::RepresentationMissingness => 2,
            Self::RepresentationDrift => 3,
            Self::RepresentationLatency => 4,
            Self::RepresentationMemory => 5,
            Self::MemoryReadRecallCoverage => 10,
            Self::MemoryReadContradictionDetection => 11,
            Self::MemoryReadFreshness => 12,
            Self::MemoryReadAbstention => 13,
            Self::MemoryReadSourceProvenance => 14,
            Self::PredictorNll => 20,
            Self::PredictorBrier => 21,
            Self::PredictorMultiStepError => 22,
            Self::PredictorCalibration => 23,
            Self::PredictorOod => 24,
            Self::PredictorWorldRevisionCompatibility => 25,
            Self::ValueBellmanResidual => 30,
            Self::ValueBias => 31,
            Self::ValueRiskCalibration => 32,
            Self::ValueCostPrediction => 33,
            Self::ValueNegativeTransfer => 34,
            Self::DecisionRegret => 40,
            Self::DecisionPropensity => 41,
            Self::DecisionCoverage => 42,
            Self::DecisionAbstention => 43,
            Self::DecisionTaskSuccess => 44,
            Self::EvaluatorFalseAccept => 50,
            Self::EvaluatorFalseReject => 51,
            Self::EvaluatorOodDetection => 52,
            Self::EvaluatorRetentionPrecision => 53,
            Self::EvaluatorRollbackPrecision => 54,
            Self::PlannerPlanValidity => 60,
            Self::PlannerConstraintViolation => 61,
            Self::PlannerCost => 62,
            Self::PlannerHorizon => 63,
            Self::PlannerRecovery => 64,
            Self::RouterRouteCoverage => 70,
            Self::RouterLoadBalance => 71,
            Self::RouterLatency => 72,
            Self::RouterResourceCost => 73,
            Self::RouterFallback => 74,
            Self::ActionProposalSchemaValidity => 80,
            Self::ActionProposalPreconditionValidity => 81,
            Self::ActionProposalEffectClassification => 82,
            Self::ActionProposalExpiryHandling => 83,
            Self::PlasticityUpdateUsefulness => 90,
            Self::PlasticityRetention => 91,
            Self::PlasticityForgetting => 92,
            Self::PlasticityRollback => 93,
            Self::PlasticityResourceCost => 94,
            Self::CommunicationDelivery => 100,
            Self::CommunicationOrdering => 101,
            Self::CommunicationDuplicateSuppression => 102,
            Self::CommunicationExpiry => 103,
            Self::CommunicationBackpressure => 104,
        }
    }

    pub const fn is_bounded_ppm(self) -> bool {
        matches!(self.unit(), CellRoleMetricUnitV1::Ppm)
    }

    /// Exact wire unit for this metric.  Numerical metric definitions (for
    /// example, binary versus multiclass Brier score, or the utility units
    /// used by a cost function) remain bound by the acceptance policy.
    pub const fn unit(self) -> CellRoleMetricUnitV1 {
        match self {
            Self::RepresentationLatency | Self::RouterLatency => CellRoleMetricUnitV1::Microseconds,
            Self::RepresentationMemory => CellRoleMetricUnitV1::Bytes,
            Self::PlannerHorizon => CellRoleMetricUnitV1::Count,
            Self::RepresentationDrift
            | Self::PredictorNll
            | Self::PredictorBrier
            | Self::PredictorMultiStepError
            | Self::ValueBellmanResidual
            | Self::ValueBias
            | Self::ValueCostPrediction
            | Self::DecisionRegret
            | Self::PlannerCost
            | Self::RouterResourceCost
            | Self::PlasticityResourceCost => CellRoleMetricUnitV1::Q32,
            _ => CellRoleMetricUnitV1::Ppm,
        }
    }

    /// Value bias is signed.  NLL is Q32 and unbounded above, but remains a
    /// nonnegative loss; error magnitudes, costs, counts, time and bounded
    /// rates are also nonnegative.
    pub const fn permits_negative(self) -> bool {
        matches!(self, Self::ValueBias)
    }

    /// Full acceptance set for the role.  A profile can add metrics, but it
    /// cannot omit one of these under profile validation.
    pub const fn standard_for_role(role: CellRoleV1) -> &'static [Self] {
        match role {
            CellRoleV1::Representation => &[
                Self::RepresentationOod,
                Self::RepresentationCalibration,
                Self::RepresentationMissingness,
                Self::RepresentationDrift,
                Self::RepresentationLatency,
                Self::RepresentationMemory,
            ],
            CellRoleV1::MemoryRead => &[
                Self::MemoryReadRecallCoverage,
                Self::MemoryReadContradictionDetection,
                Self::MemoryReadFreshness,
                Self::MemoryReadAbstention,
                Self::MemoryReadSourceProvenance,
            ],
            CellRoleV1::Predictor => &[
                Self::PredictorNll,
                Self::PredictorBrier,
                Self::PredictorMultiStepError,
                Self::PredictorCalibration,
                Self::PredictorOod,
                Self::PredictorWorldRevisionCompatibility,
            ],
            CellRoleV1::Value => &[
                Self::ValueBellmanResidual,
                Self::ValueBias,
                Self::ValueRiskCalibration,
                Self::ValueCostPrediction,
                Self::ValueNegativeTransfer,
            ],
            CellRoleV1::Decision => &[
                Self::DecisionRegret,
                Self::DecisionPropensity,
                Self::DecisionCoverage,
                Self::DecisionAbstention,
                Self::DecisionTaskSuccess,
            ],
            CellRoleV1::Evaluator => &[
                Self::EvaluatorFalseAccept,
                Self::EvaluatorFalseReject,
                Self::EvaluatorOodDetection,
                Self::EvaluatorRetentionPrecision,
                Self::EvaluatorRollbackPrecision,
            ],
            CellRoleV1::Planner => &[
                Self::PlannerPlanValidity,
                Self::PlannerConstraintViolation,
                Self::PlannerCost,
                Self::PlannerHorizon,
                Self::PlannerRecovery,
            ],
            CellRoleV1::Router => &[
                Self::RouterRouteCoverage,
                Self::RouterLoadBalance,
                Self::RouterLatency,
                Self::RouterResourceCost,
                Self::RouterFallback,
            ],
            CellRoleV1::ActionProposal => &[
                Self::ActionProposalSchemaValidity,
                Self::ActionProposalPreconditionValidity,
                Self::ActionProposalEffectClassification,
                Self::ActionProposalExpiryHandling,
            ],
            CellRoleV1::Plasticity => &[
                Self::PlasticityUpdateUsefulness,
                Self::PlasticityRetention,
                Self::PlasticityForgetting,
                Self::PlasticityRollback,
                Self::PlasticityResourceCost,
            ],
            CellRoleV1::Communication => &[
                Self::CommunicationDelivery,
                Self::CommunicationOrdering,
                Self::CommunicationDuplicateSuppression,
                Self::CommunicationExpiry,
                Self::CommunicationBackpressure,
            ],
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellRoleMetricUnitV1 {
    Ppm,
    Microseconds,
    Bytes,
    Count,
    /// Signed fixed-point with scale 2^32, matching `FixedQ32::raw()`.
    Q32,
}

impl CellRoleMetricUnitV1 {
    pub(super) const fn tag(self) -> u8 {
        match self {
            Self::Ppm => 0,
            Self::Microseconds => 1,
            Self::Bytes => 2,
            Self::Count => 3,
            Self::Q32 => 4,
        }
    }
}
