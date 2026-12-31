"""Bounded ASCII JSON identities of admitted counts, never input normalization."""

import json
from hashlib import sha256

from dyadic_endpoint_v1.contract import WireIdentity

from .contract import WIRE_CAP


def _finish(value, work):
    data = work.effect("wire_encode", lambda: json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
        allow_nan=False,
    ).encode("ascii"))
    work.require(len(data) <= WIRE_CAP, "FLOOR_WIRE_CAP")
    digest = work.effect("wire_hash", lambda: sha256(data).hexdigest())
    work.clock()
    return data, WireIdentity(len(data), digest)


def encode_source(spec, n, work):
    binding = spec.binding
    value = {
        "domain": "hepta.affine-joint-observation-floor.source.v1",
        "N": n, "Y": len(spec.outcome_ids), "q": spec.q, "r": spec.r,
        "outcome_ids": spec.outcome_ids,
        "innovation_id": binding.innovation_id,
        "output_semantics_digest": binding.output_semantics_digest.hex(),
        "generations": tuple(tuple(d.hex() for d in pair) for pair in (
            binding.encoder_generations, binding.generator_generations,
            binding.emission_generations, binding.critic_generations,
        )),
        "upstream_source_identity": None,
        "upstream_evidence_identity": None,
        "endpoints": tuple({
            "belief": tuple(str(x) for x in endpoint.belief),
            "kernel": tuple(tuple(tuple(str(x) for x in row) for row in matrix)
                            for matrix in endpoint.kernel),
        } for endpoint in (spec.base, spec.end)),
    }
    if binding.upstream_source_identity is not None:
        for key, identity in (("upstream_source_identity", binding.upstream_source_identity),
                              ("upstream_evidence_identity", binding.upstream_evidence_identity)):
            value[key] = {"bytes": identity.bytes, "sha256": identity.sha256}
    return _finish(value, work)


def encode_evidence(branches, exponent, basic, improved, source_identity, work):
    return _finish({
        "domain": "hepta.affine-joint-observation-floor.evidence.v1",
        "source": {"bytes": source_identity.bytes, "sha256": source_identity.sha256},
        "branches": tuple({
            "outcome_id": b.outcome_id, "support": b.support.value,
            "a": str(b.a), "c": str(b.c), "s": str(b.s),
            "basic_numerator": str(b.basic_numerator),
            "improved_numerator": str(b.improved_numerator),
        } for b in branches),
        "denominator_exponent": exponent,
        "global_basic_numerator": str(basic),
        "global_improved_numerator": str(improved),
        "all_branches_positive": improved > 0,
        "true_joint_law_floor": None, "physical_calibration": None,
        "full_host_cost": None, "execution_authority": "DENY_ALL",
        "scope": "DECLARED_AFFINE_JOINT_MODEL_ONLY",
    }, work)
