"""Fresh complete RR input/innovation issues, independent of model execution.

The production source uses direct OS integer draws. Every 63-bit seed is sampled
with replacement; equality is neither an error nor a reason to draw again.
Injected sources exist only for deterministic pure components and are labelled
as such, never admitted by the production gate controller.
"""

import secrets

from joint_gate import PROFILE, digest, require, sha
from positive_rr import draw_shape, validate_shape


SCHEMA = "hepta.neural-joint-gate.direct-os-issue.v1"
FRESH_MODE = "fresh_os_exact_independent"
CONTROL_MODE = "deterministic_component_control_not_scientific"
SEED_BITS = 63
SEED_LIMIT = 1 << SEED_BITS
PROFILE_SHA256 = digest(PROFILE.specification())


def address_key(address):
    require(isinstance(address, (tuple, list)) and address
            and all(type(i) is int and 0 <= i <= PROFILE.cap for i in address),
            "A nonroot registered RR address is required")
    return ".".join(map(str, address))


def shape_addresses(shape):
    counts = validate_shape(shape, PROFILE)
    cores, emissions = [], []

    def visit(node):
        address = tuple(node["address"])
        if address:
            cores.append(address_key(address))
        if node["depth"] == PROFILE.horizon:
            emissions.append(address_key(address))
        else:
            for child in node["children"]:
                visit(child)

    visit(shape)
    require(len(cores) == len(set(cores)) == counts["core_callbacks"]
            and len(emissions) == len(set(emissions)) == counts["leaf_callbacks"],
            "Registered shape address coverage is inconsistent")
    return tuple(cores), tuple(emissions), counts


def _seed(value):
    return type(value) is int and 0 <= value < SEED_LIMIT


def validate_case(case, freeze_sha256=None, index=None, require_fresh=False):
    require(isinstance(case, dict) and set(case) == {
        "schema", "draw_mode", "freeze_sha256", "block_index", "profile_sha256",
        "mask", "public_seed", "target_seeds", "root_streams"},
        "The issue must contain exactly the registered complete input contract")
    require(case["schema"] == SCHEMA and case["draw_mode"] in (FRESH_MODE, CONTROL_MODE)
            and sha(case["freeze_sha256"]) and case["profile_sha256"] == PROFILE_SHA256,
            "The issue schema, source mode or frozen profile changed")
    require(not require_fresh or case["draw_mode"] == FRESH_MODE,
            "A deterministic component issue cannot enter scientific capital")
    require(type(case["block_index"]) is int and case["block_index"] >= 1
            and (index is None or case["block_index"] == index)
            and (freeze_sha256 is None or case["freeze_sha256"] == freeze_sha256),
            "A fresh block belongs to another freeze or sequence index")
    require(type(case["mask"]) is int and 1 <= case["mask"] <= 15
            and _seed(case["public_seed"]), "Invalid declared input law")
    require(type(case["target_seeds"]) is list and len(case["target_seeds"]) == 2
            and all(_seed(value) for value in case["target_seeds"]),
            "Exactly two independent with-replacement target seeds are required")
    require(type(case["root_streams"]) is list and len(case["root_streams"]) == 4,
            "A complete issue has four independent roots, coupled only across models")
    totals = {"root_count": 4, "core_seed_draws": 0, "emission_seed_draws": 0,
              "auxiliary_integer_draws": 0, "public_seed_draws": 1,
              "target_seed_draws": 2, "mask_integer_draws": 1}
    for root_index, root in enumerate(case["root_streams"]):
        require(isinstance(root, dict) and set(root) == {
            "index", "shape", "shape_sha256", "counts", "core_seeds", "emission_seeds"}
            and type(root["index"]) is int and root["index"] == root_index,
            "Missing, repeated or reordered root identity")
        cores, emissions, counts = shape_addresses(root["shape"])
        require(root["shape_sha256"] == digest(root["shape"]) and root["counts"] == counts,
                "A complete pre-drawn auxiliary shape changed")
        for name, keys in (("core_seeds", cores), ("emission_seeds", emissions)):
            mapping = root[name]
            require(type(mapping) is dict and set(mapping) == set(keys)
                    and all(_seed(value) for value in mapping.values()),
                    "Every reached edge/terminal needs exactly one retained 63-bit seed")
        def check_receipts(node):
            require(type(node["depth"]) is int and type(node["address"]) is list
                    and all(type(value) is int for value in node["address"]),
                    "Shape coordinates must retain exact integer types")
            if node["depth"] == PROFILE.horizon:
                return
            probability = PROFILE.constants()[1][node["depth"]]
            for row in node["auxiliary_coins"]:
                receipt = row["receipt"]
                require(isinstance(receipt, dict) and set(receipt) == {
                    "draw_mode", "numerator", "denominator", "sampled_integer"}
                    and receipt["draw_mode"] == case["draw_mode"]
                    and type(receipt["numerator"]) is int
                    and type(receipt["denominator"]) is int
                    and receipt["numerator"] == probability.numerator
                    and receipt["denominator"] == probability.denominator
                    and type(receipt["sampled_integer"]) is int
                    and 0 <= receipt["sampled_integer"] < probability.denominator
                    and row["continue"] == (receipt["sampled_integer"] < probability.numerator),
                    "The retained exact auxiliary integer does not produce this shape")
            for child in node["children"]:
                check_receipts(child)
        check_receipts(root["shape"])
        totals["core_seed_draws"] += counts["core_callbacks"]
        totals["emission_seed_draws"] += counts["leaf_callbacks"]
        totals["auxiliary_integer_draws"] += counts["auxiliary_coin_draws"]
    require(12 <= totals["core_seed_draws"] <= 620
            and 4 <= totals["emission_seed_draws"] <= 500
            and 12 <= totals["auxiliary_integer_draws"] <= 496,
            "The full four-root auxiliary population exceeded the fixed cap")
    totals["two_model_actual_core_calls"] = 2 * totals["core_seed_draws"]
    totals["two_model_actual_outputs"] = 2 * totals["emission_seed_draws"]
    totals["seed_equalities_are_legal_with_replacement"] = True
    return totals


def issue_case(freeze_sha256, index, *, randbelow=None, randbits=None):
    require(sha(freeze_sha256) and type(index) is int and index >= 1,
            "A durable model/protocol freeze and positive block index are required")
    injected = randbelow is not None or randbits is not None
    require(not injected or (callable(randbelow) and callable(randbits)),
            "Inject both component sources or neither")
    draw_below = randbelow if injected else secrets.randbelow
    draw_bits = randbits if injected else secrets.randbits
    mode = CONTROL_MODE if injected else FRESH_MODE

    def below(bound):
        value = draw_below(bound)
        require(type(value) is int and 0 <= value < bound, "Integer source violated randbelow")
        return value

    def seed_value():
        value = draw_bits(SEED_BITS)
        require(_seed(value), "Integer source violated the full 63-bit seed domain")
        return value

    def coin(address, trial, probability):
        value = below(probability.denominator)
        return value < probability.numerator, {
            "draw_mode": mode, "numerator": probability.numerator,
            "denominator": probability.denominator, "sampled_integer": value}

    # All input variables and four complete shapes/maps are materialized before
    # the caller can encode, generate, inspect targets or update capital.
    mask = below(15) + 1
    public_seed = seed_value()
    target_seeds = [seed_value(), seed_value()]
    shapes = [draw_shape(PROFILE, coin) for _ in range(4)]
    roots = []
    for root_index, shape in enumerate(shapes):
        cores, emissions, counts = shape_addresses(shape)
        roots.append({"index": root_index, "shape": shape, "shape_sha256": digest(shape),
                      "counts": counts, "core_seeds": {key: seed_value() for key in cores},
                      "emission_seeds": {key: seed_value() for key in emissions}})
    case = {"schema": SCHEMA, "draw_mode": mode, "freeze_sha256": freeze_sha256,
            "block_index": index, "profile_sha256": PROFILE_SHA256,
            "mask": mask, "public_seed": public_seed, "target_seeds": target_seeds,
            "root_streams": roots}
    validate_case(case, freeze_sha256, index, require_fresh=not injected)
    return case


def specification():
    return {"schema": SCHEMA, "mask_law": "independent secrets.randbelow(15)+1",
            "public_seed_law": "independent uniform integer on [0,2**63), with replacement",
            "input_distribution": "nu_seed: frozen public renderer pushforward of uniform mask and independent 63-bit public seed; not claimed equal to the analytic latent prior",
            "target_seed_law": "two independent uniform 63-bit integers, with replacement",
            "auxiliary_law": "direct independent secrets.randbelow(exact rational denominator)",
            "core_and_emission_law": "one independent secrets.randbits(63) per recorded address and family",
            "root_count_per_model": 4, "root_pairing": "same four complete issues shared between old/new models",
            "collision_rejection_or_deduplication": False,
            "all_four_shapes_and_maps_before_any_model": True,
            "integer_transport": "Python integer JSON read/write only; no 63-bit seed passes through JavaScript Number",
            "actor_or_model_access_to_auxiliary_geometry": False,
            "hashes_certify_identity_not_independence": True,
            "profile_sha256": PROFILE_SHA256,
            "conditional_totality_of_numeric_forward_still_required": True}
