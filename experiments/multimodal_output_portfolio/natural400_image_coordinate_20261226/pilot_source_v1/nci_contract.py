"""Two fixed shared-image-coordinate rounds; no hidden baseline replacement."""
from fractions import Fraction as Q
import natural400_core as core
from natural400_bank import Observations
from natural400_kernel import FrozenInnovationKernel
from nhp_contract import CInitial, INDICES, point, word, digest
from nhp_owner import inventory
from image_coordinate_proposal import COORDINATES, MAX_STEPS

PROFILE = "natural400.static8.four-coordinates.two-rounds.strict-CE.v1"
PHASE = "natural_image_coordinate"
MODE = 1
DELTA = Q(1, 10**12)
RETURN_TOLERANCE = Q(1, 10**12)

def preflight(original_C, current, kernel, baseline, selected_identity):
    if (type(original_C) is not core.Owner or type(current) is not core.Owner
            or type(kernel) is not FrozenInnovationKernel or type(baseline) is not CInitial):
        raise TypeError("Actual separately restored C/current owner and frozen kernel required")
    original_C.validate(); current.validate(); kernel.check(); baseline.validate()
    digest(selected_identity)
    if (original_C.identity != baseline.owner_identity or current.identity != selected_identity
            or kernel.source_id != baseline.kernel_identity
            or current.input_weights.identity != original_C.input_weights.identity):
        raise ValueError("Separate original historical C and selected-current identity mismatch")
    return {"profile": PROFILE, "historical_owner": original_C.identity,
            "starting_owner": current.identity, "kernel": kernel.source_id,
            "baseline_binding": baseline.identity(), "historical_B_word": baseline.external_ce_f64le,
            "current_parameters": inventory(current), "coordinates": COORDINATES,
            "rounds": MAX_STEPS, "new_initializers": 0, "old_tree_resealed": False}

def observations(batch, baseline):
    if type(batch) is not Observations:
        raise TypeError("Original complete bank training observations")
    batch.validate(); baseline.validate()
    if (batch.split != "train" or batch.indices != INDICES
            or batch.identity != baseline.observations_identity
            or tuple(p.identity for p in batch.packets) != baseline.packet_identities):
        raise ValueError("The original eight training observations must remain fixed")
    if any(j not in packet.memories[MODE].missing for packet in batch.packets for j in COORDINATES):
        raise ValueError("Every predeclared image coordinate must be input-only missing in all eight rows")
    return {"indices": batch.indices, "identity": batch.identity,
            "coordinates": COORDINATES, "packet_identities": baseline.packet_identities,
            "eval_accessed": False}
