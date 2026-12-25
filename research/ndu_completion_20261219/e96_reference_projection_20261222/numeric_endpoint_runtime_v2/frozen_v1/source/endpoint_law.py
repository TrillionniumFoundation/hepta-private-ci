"""Explicit adapter from one actual endpoint to the frozen complete-history reference."""
from exact_law import history_law as legacy_history_law, SHAPES as LEGACY_SHAPES
from forward_ledger import need

SHAPES = {k: s for k, s in LEGACY_SHAPES.items() if k.startswith("physical_")}
SHAPES.update({"actor_" + str(k): LEGACY_SHAPES["baseline_actor_" + str(k)] for k in range(3)})


def history_law(registry):
    need(set(registry) == set(SHAPES), "single_endpoint_registry")
    # The legacy reference requires two actor-role names. Both aliases below refer
    # to the one actual endpoint's returned nodes. Only its baseline law is asked
    # for; this adapter performs and claims no second actor/model execution.
    aliases = {k: registry[k] for k in SHAPES if k.startswith("physical_")}
    for k in range(3):
        nodes = registry["actor_" + str(k)]
        aliases["baseline_actor_" + str(k)] = nodes
        aliases["edited_actor_" + str(k)] = nodes
    return legacy_history_law(aliases, "baseline")
