"""Verify every returned wire byte against independently decoded input and law."""
from .q_contract import SYNTHETIC_EVIDENCE, SYNTHETIC_SOURCE
from .q_decode import record
from .q_io import canonical, identity

P = "affine_observation_floor_v1.contract."
D = "dyadic_endpoint_v1.contract."
GEN = ("encoder_generations", "generator_generations",
       "emission_generations", "critic_generations")

def wire_identity(value, budget):
    row = record(value, D + "WireIdentity", budget)
    budget.require(type(row["bytes"]) is int and row["bytes"] > 0, "wire identity size")
    digest = row["sha256"]
    budget.require(type(digest) is str and len(digest) == 64
                   and all(c in "0123456789abcdef" for c in digest), "wire identity digest")
    return {"bytes": row["bytes"], "sha256": digest}

def binding_json(value, budget):
    binding = record(value, P + "FloorBinding", budget)
    budget.require(binding["innovation_id"] == "floor35-synthetic", "fixed synthetic binding")
    expected = tuple(bytes((i,)) * 32 for i in range(1, 10))
    budget.require(binding["output_semantics_digest"] == expected[0], "output semantic binding")
    for index, key in enumerate(GEN):
        budget.require(binding[key] == expected[1 + 2 * index:3 + 2 * index], "generation pair")
    pair = (binding["upstream_source_identity"], binding["upstream_evidence_identity"])
    budget.require((pair[0] is None) == (pair[1] is None), "declared upstream pair")
    if pair[0] is not None:
        for item, literal in zip(pair, (SYNTHETIC_SOURCE, SYNTHETIC_EVIDENCE)):
            budget.require(wire_identity(item, budget) == identity(literal), "fixed declared upstream identity")
    return binding

def check_wires(spec, result, ref, source, evidence, budget):
    binding = binding_json(spec["binding"], budget)
    source_id = wire_identity(result["source_identity"], budget)
    evidence_id = wire_identity(result["evidence_identity"], budget)
    budget.require(type(result["source_wire"]) is bytes and result["source_wire"] == source,
                   "returned and retained source bytes")
    budget.require(type(result["evidence_wire"]) is bytes and result["evidence_wire"] == evidence,
                   "returned and retained evidence bytes")
    budget.require(len(source) <= 8191 and len(evidence) <= 4096, "proved source/evidence cap")
    budget.require(identity(source) == source_id and identity(evidence) == evidence_id,
                   "exact wire byte hashes")
    expected_source = {
        "domain": "hepta.affine-joint-observation-floor.source.v1",
        "N": ref["N"], "Y": ref["Y"], "q": spec["q"], "r": spec["r"],
        "outcome_ids": spec["outcome_ids"], "innovation_id": binding["innovation_id"],
        "output_semantics_digest": binding["output_semantics_digest"].hex(),
        "generations": tuple(tuple(d.hex() for d in binding[key]) for key in GEN),
        "upstream_source_identity": None, "upstream_evidence_identity": None,
        "endpoints": [],
    }
    for key in ("base", "end"):
        end = record(spec[key], P + "CountEndpoint", budget)
        expected_source["endpoints"].append({
            "belief": tuple(str(x) for x in end["belief"]),
            "kernel": tuple(tuple(tuple(str(x) for x in row) for row in matrix)
                            for matrix in end["kernel"])})
    for key in ("upstream_source_identity", "upstream_evidence_identity"):
        if binding[key] is not None:
            expected_source[key] = wire_identity(binding[key], budget)
    expected_evidence = {
        "domain": "hepta.affine-joint-observation-floor.evidence.v1",
        "source": source_id,
        "branches": tuple({
            "outcome_id": name, "support": ref["kinds"][j],
            "a": str(ref["a"][j]), "c": str(ref["c"][j]), "s": str(ref["s"][j]),
            "basic_numerator": str(ref["basic"][j]),
            "improved_numerator": str(ref["improved"][j]),
        } for j, name in enumerate(spec["outcome_ids"])),
        "denominator_exponent": ref["denominator_exponent"],
        "global_basic_numerator": str(min(ref["basic"])),
        "global_improved_numerator": str(min(ref["improved"])),
        "all_branches_positive": min(ref["improved"]) > 0,
        "true_joint_law_floor": None, "physical_calibration": None,
        "full_host_cost": None, "execution_authority": "DENY_ALL",
        "scope": "DECLARED_AFFINE_JOINT_MODEL_ONLY",
    }
    budget.require(source == canonical(expected_source)[:-1], "complete canonical source wire")
    budget.require(evidence == canonical(expected_evidence)[:-1], "complete canonical evidence wire")
    return {"source": source_id, "evidence": evidence_id}
