//! Distinct provenance and effect scopes for learned selection and an explicit
//! independent registered-program verification objective. Neither is a grant.

use codex_hepta_types::Digest32;

#[derive(Clone, Copy)]
pub(crate) enum RegisteredExecutionBasisV1 {
    SelectedPolicy {
        qualification: Digest32,
        workload: Digest32,
    },
    IndependentVerification {
        plan: Digest32,
        workload: Digest32,
    },
    ProspectiveBehavior {
        plan: Digest32,
        workload: Digest32,
    },
}

impl RegisteredExecutionBasisV1 {
    pub(crate) fn digest(self) -> Digest32 {
        match self {
            Self::SelectedPolicy { qualification, .. } => qualification,
            Self::IndependentVerification { plan, .. } | Self::ProspectiveBehavior { plan, .. } => {
                plan
            }
        }
    }
    pub(crate) fn workload(self) -> Digest32 {
        match self {
            Self::SelectedPolicy { workload, .. }
            | Self::IndependentVerification { workload, .. }
            | Self::ProspectiveBehavior { workload, .. } => workload,
        }
    }
    pub(crate) fn source_name(self) -> &'static str {
        match self {
            Self::SelectedPolicy { .. } => "qualification.bin",
            Self::IndependentVerification { .. } => "independent-verification-plan.json",
            Self::ProspectiveBehavior { .. } => "original-prospective-source.bin",
        }
    }
    pub(crate) fn domain(self) -> &'static [u8] {
        match self {
            Self::SelectedPolicy { .. } => {
                b"hepta.explicit-registered-fixture-program-execution.v1"
            }
            Self::IndependentVerification { .. } => {
                b"hepta.explicit-independent-registered-program-verification.v1"
            }
            Self::ProspectiveBehavior { .. } => {
                b"hepta.explicit-prospective-registered-program-behavior.v1"
            }
        }
    }
    pub(crate) fn observation_domain(self) -> &'static [u8] {
        match self {
            Self::SelectedPolicy { .. } => {
                b"hepta.agentd.selected-registered-program-observation.v1"
            }
            Self::IndependentVerification { .. } => {
                b"hepta.agentd.independently-verified-registered-program-observation.v1"
            }
            Self::ProspectiveBehavior { .. } => {
                b"hepta.agentd.prospectively-sampled-registered-program-observation.v1"
            }
        }
    }
    pub(crate) fn effect_scope(self) -> Digest32 {
        Digest32::of_parts(&[
            self.domain(),
            self.digest().as_array(),
            self.workload().as_array(),
        ])
    }
}
