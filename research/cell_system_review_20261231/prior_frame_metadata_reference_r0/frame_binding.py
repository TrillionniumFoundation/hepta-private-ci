"""Immutable reference binding checks, not a business-owner implementation."""
from dataclasses import dataclass

from frame_metadata import ExactFrame, Material, MigrationMath, generation, migrate_metadata


def digest_value(value):
    if (type(value) is not str or len(value) != 64 or value == "0" * 64
            or any(x not in "0123456789abcdef" for x in value)):
        raise ValueError("nonzero canonical content digest required")


@dataclass(frozen=True)
class SnapshotClaim:
    owner_identity: str
    scope: str
    definition: str
    source_frontier: str
    model_digest: str
    checkpoint_digest: str
    previous_checkpoint_digest: str
    frame_digest: str
    generation: int
    writer_epoch: int
    revision: int
    last_observation_micros: int
    pending: bool
    fenced: bool

    def validate(self):
        for value in (self.owner_identity, self.scope, self.definition,
                      self.source_frontier, self.model_digest,
                      self.checkpoint_digest, self.frame_digest):
            digest_value(value)
        if self.previous_checkpoint_digest != "0" * 64:
            digest_value(self.previous_checkpoint_digest)
        for value in (self.generation, self.writer_epoch, self.revision,
                      self.last_observation_micros):
            generation(value)
        if type(self.pending) is not bool or type(self.fenced) is not bool:
            raise ValueError("explicit original owner posture required")


@dataclass(frozen=True)
class TargetClaim:
    selection_digest: str
    model_digest: str
    definition_digest: str
    generation: int

    def validate(self):
        for value in (self.selection_digest, self.model_digest, self.definition_digest):
            digest_value(value)
        generation(self.generation)


@dataclass(frozen=True)
class BoundProposal:
    expected: SnapshotClaim
    target: TargetClaim
    before: ExactFrame
    prefix: ExactFrame | None
    prefix_claim: SnapshotClaim | None
    math: MigrationMath


def prepare_proposal(expected, actual_claim, before, prefix, prefix_claim, candidate, target):
    """Bind all source claims and candidate content together, with no writes.

    actual_claim must eventually come from the original locked owner. Here it
    is supplied data, so successful comparison is neither a permit nor a receipt.
    """
    if type(expected) is not SnapshotClaim or type(actual_claim) is not SnapshotClaim:
        raise ValueError("complete expected/current claims required")
    expected.validate()
    actual_claim.validate()
    if type(target) is not TargetClaim:
        raise ValueError("original selection target content required")
    target.validate()
    if (expected != actual_claim or actual_claim.pending or actual_claim.fenced
            or type(before) is not ExactFrame or type(candidate) is not Material):
        raise ValueError("stale, pending or fenced source")
    before.validate()
    if (expected.model_digest != before.material.digest()
            or expected.frame_digest != before.digest()
            or expected.generation != before.generation):
        raise ValueError("source model/frame/generation mismatch")
    if before.history:
        if type(prefix_claim) is not SnapshotClaim or type(prefix) is not ExactFrame:
            raise ValueError("original historical prefix source claim required")
        prefix_claim.validate()
        prefix.validate()
        if (prefix_claim.owner_identity != expected.owner_identity
                or prefix_claim.scope != expected.scope
                or prefix_claim.definition != expected.definition
                or prefix_claim.source_frontier != expected.source_frontier
                or prefix_claim.model_digest != expected.model_digest
                or prefix_claim.generation != expected.generation
                or prefix_claim.checkpoint_digest != expected.previous_checkpoint_digest
                or prefix_claim.frame_digest != prefix.digest()
                or prefix_claim.revision >= expected.revision
                or prefix_claim.last_observation_micros > expected.last_observation_micros):
            raise ValueError("original historical prefix binding mismatch")
    elif prefix_claim is not None or expected.previous_checkpoint_digest != "0" * 64:
        raise ValueError("genesis must have no historical prefix claim")
    if target.model_digest != candidate.digest():
        raise ValueError("candidate model differs from selected target content")
    math = migrate_metadata(before, candidate, target.generation, prefix)
    return BoundProposal(expected, target, before, prefix, prefix_claim, math)


def revalidate_proposal(proposal, actual_claim):
    """Recheck a single immutable aggregate; never installs or advances a writer."""
    if type(proposal) is not BoundProposal or type(proposal.math) is not MigrationMath:
        raise ValueError("complete proposal required")
    checked = prepare_proposal(
        proposal.expected, actual_claim, proposal.before, proposal.prefix,
        proposal.prefix_claim, proposal.math.after.material, proposal.target)
    if checked != proposal:
        raise ValueError("proposal components were replaced independently")
    return proposal
