//! Closed publication profiles; callers cannot select an arbitrary marker.
use super::Digest32;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum CellHeadSourceAuthorityCommitmentV1 {
    TwoDomain(Digest32),
    ThreeDomain(Digest32),
}
impl CellHeadSourceAuthorityCommitmentV1 {
    pub(super) fn root(self) -> Digest32 {
        match self {
            Self::TwoDomain(root) | Self::ThreeDomain(root) => root,
        }
    }
    pub(super) fn profile(self) -> &'static str {
        match self {
            Self::TwoDomain(_) => "hepta.cell-head.source-authority-two-domain.v1",
            Self::ThreeDomain(_) => "hepta.cell-head.source-authority-three-domain.v1",
        }
    }
}
