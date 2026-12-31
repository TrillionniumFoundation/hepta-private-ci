"""Evidence-bound assimilation proposals; no service admission or activation."""

from .proposal import (
    AssimilationProposalBundle,
    ProposalError,
    build_assimilation_proposal,
    build_assimilation_proposal_native,
)

__all__ = [
    "AssimilationProposalBundle",
    "ProposalError",
    "build_assimilation_proposal",
    "build_assimilation_proposal_native",
]

