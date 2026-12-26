//! Role transition and metric validation records.
//!
//! These contracts bind prior state and evaluation evidence. They do not
//! install an artifact, change a route, or grant promotion authority.

use std::error::Error as StdError;
use std::fmt;

use crate::AuthorityPosture;
use crate::CellRoleV1;
use crate::Digest32;
use crate::StableId;

mod metric_kind;
mod metric_receipts;

pub use metric_kind::CellRoleMetricKindV1;
pub use metric_kind::CellRoleMetricUnitV1;
pub use metric_receipts::CellRoleMetricProfileV1;
pub use metric_receipts::CellRoleMetricReceiptV1;
pub use metric_receipts::CellRoleMetricV1;

#[cfg(test)]
mod tests;

pub const ROLE_GATES_SCHEMA_V1: &str = "hepta.cell-role.gates.v1";
const PPM_MAX_V1: u64 = 1_000_000;

/// State migration semantics must be named at the transition boundary.  A
/// role split cannot silently copy or reset state just because two schemas
/// happen to have the same shape.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellRoleStateTransformKindV1 {
    Copy,
    Partition,
    Revalidate,
    Reset,
    Custom,
}

impl CellRoleStateTransformKindV1 {
    pub const fn tag(self) -> u8 {
        match self {
            Self::Copy => 0,
            Self::Partition => 1,
            Self::Revalidate => 2,
            Self::Reset => 3,
            Self::Custom => 4,
        }
    }
}

/// Versioned, witnessed state migration plan for one role transition.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellRoleStateTransformV1 {
    pub kind: CellRoleStateTransformKindV1,
    pub source_state_schema_digest: Digest32,
    pub destination_state_schema_digest: Digest32,
    /// Digest of the executable/pure transform specification.  The transform
    /// itself is owned by the state owner; this record only binds it.
    pub transform_digest: Digest32,
    pub precondition_digest: Digest32,
    /// Maximum explicitly accepted information loss, expressed in ppm.
    pub loss_budget_ppm: u32,
}

impl CellRoleStateTransformV1 {
    pub fn validate(&self) -> Result<(), CellRoleGateErrorV1> {
        require_digest(self.source_state_schema_digest, "source state schema")?;
        require_digest(
            self.destination_state_schema_digest,
            "destination state schema",
        )?;
        require_digest(self.transform_digest, "state transform")?;
        require_digest(self.precondition_digest, "state precondition")?;
        if u64::from(self.loss_budget_ppm) > PPM_MAX_V1 {
            return Err(CellRoleGateErrorV1::InvalidPpm("state loss budget"));
        }
        if self.kind == CellRoleStateTransformKindV1::Copy
            && self.source_state_schema_digest != self.destination_state_schema_digest
        {
            return Err(CellRoleGateErrorV1::CopySchemaMismatch);
        }
        Ok(())
    }

    pub fn content_digest(&self) -> Result<Digest32, CellRoleGateErrorV1> {
        self.validate()?;
        Ok(digest_parts(
            b"hepta.cell-role.state-transform.v1",
            &[
                &[self.kind.tag()],
                self.source_state_schema_digest.as_array(),
                self.destination_state_schema_digest.as_array(),
                self.transform_digest.as_array(),
                self.precondition_digest.as_array(),
                &self.loss_budget_ppm.to_be_bytes(),
            ],
        ))
    }
}

/// Whether the parent and child roles are intentionally the same or an
/// explicitly governed cross-role transition.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellRoleTransitionModeV1 {
    SameRole,
    CrossRoleExplicit,
}

impl CellRoleTransitionModeV1 {
    const fn tag(self) -> u8 {
        match self {
            Self::SameRole => 0,
            Self::CrossRoleExplicit => 1,
        }
    }
}

/// Explicit semantic-role transition used by role-specific split governance.
///
/// `CellSplitV1` remains unchanged.  A caller must present this record in
/// addition to a topology split when a child has a different semantic role.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellRoleTransitionV1 {
    pub transition_id: StableId,
    pub parent_role: CellRoleV1,
    pub child_role: CellRoleV1,
    pub mode: CellRoleTransitionModeV1,
    pub parent_definition_digest: Digest32,
    pub child_definition_digest: Digest32,
    /// Compatibility of typed input/output/termination ports and owner ABI.
    pub compatibility_digest: Digest32,
    pub state_transform: CellRoleStateTransformV1,
    pub port_abi_digest: Digest32,
    pub evaluation_profile_digest: Digest32,
    pub lineage_digest: Digest32,
    pub authority: AuthorityPosture,
}

impl CellRoleTransitionV1 {
    pub fn validate(&self) -> Result<(), CellRoleGateErrorV1> {
        require_id(&self.transition_id, "transition")?;
        for (label, digest) in [
            ("parent definition", self.parent_definition_digest),
            ("child definition", self.child_definition_digest),
            ("compatibility", self.compatibility_digest),
            ("port ABI", self.port_abi_digest),
            ("evaluation profile", self.evaluation_profile_digest),
            ("lineage", self.lineage_digest),
        ] {
            require_digest(digest, label)?;
        }
        if self.authority.grants_any() {
            return Err(CellRoleGateErrorV1::AuthorityGrant);
        }
        self.state_transform.validate()?;
        let roles_match = self.parent_role == self.child_role;
        match (roles_match, self.mode) {
            (true, CellRoleTransitionModeV1::SameRole)
            | (false, CellRoleTransitionModeV1::CrossRoleExplicit) => Ok(()),
            (true, CellRoleTransitionModeV1::CrossRoleExplicit) => {
                Err(CellRoleGateErrorV1::RedundantCrossRoleTransition)
            }
            (false, CellRoleTransitionModeV1::SameRole) => {
                Err(CellRoleGateErrorV1::ImplicitRoleTransition)
            }
        }
    }

    pub fn content_digest(&self) -> Result<Digest32, CellRoleGateErrorV1> {
        self.validate()?;
        let state_digest = self.state_transform.content_digest()?;
        Ok(digest_parts(
            b"hepta.cell-role.transition.v1",
            &[
                self.transition_id.as_str().as_bytes(),
                &[self.parent_role.tag()],
                &[self.child_role.tag()],
                &[self.mode.tag()],
                self.parent_definition_digest.as_array(),
                self.child_definition_digest.as_array(),
                self.compatibility_digest.as_array(),
                state_digest.as_array(),
                self.port_abi_digest.as_array(),
                self.evaluation_profile_digest.as_array(),
                self.lineage_digest.as_array(),
            ],
        ))
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellRoleGateErrorV1 {
    EmptyId(&'static str),
    EmptyDigest(&'static str),
    AuthorityGrant,
    InvalidPpm(&'static str),
    CopySchemaMismatch,
    ImplicitRoleTransition,
    RedundantCrossRoleTransition,
    EmptyMetricProfile(CellRoleV1),
    EmptyMetricReceipt(CellRoleV1),
    MetricRoleMismatch {
        expected: CellRoleV1,
        actual: CellRoleV1,
    },
    DuplicateMetric(CellRoleMetricKindV1),
    MissingCanonicalMetric(CellRoleMetricKindV1),
    MissingMetric(CellRoleMetricKindV1),
    ZeroSampleCount(CellRoleMetricKindV1),
    MetricUnitMismatch(CellRoleMetricKindV1),
    InvalidMetricValue(CellRoleMetricKindV1),
    ProfileDigestMismatch,
    BaselineDigestMismatch,
    FutureWindowDigestMismatch,
    EvaluatorIsProposer,
}

impl fmt::Display for CellRoleGateErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for CellRoleGateErrorV1 {}

fn require_id(id: &StableId, label: &'static str) -> Result<(), CellRoleGateErrorV1> {
    if id.as_str().is_empty() {
        Err(CellRoleGateErrorV1::EmptyId(label))
    } else {
        Ok(())
    }
}

fn require_digest(digest: Digest32, label: &'static str) -> Result<(), CellRoleGateErrorV1> {
    if digest.is_zero() {
        Err(CellRoleGateErrorV1::EmptyDigest(label))
    } else {
        Ok(())
    }
}

fn digest_parts(domain: &[u8], parts: &[&[u8]]) -> Digest32 {
    let mut bytes = Vec::new();
    bytes.extend_from_slice(domain);
    for part in parts {
        bytes.extend_from_slice(&(part.len() as u64).to_be_bytes());
        bytes.extend_from_slice(part);
    }
    Digest32::of_bytes(&bytes)
}
