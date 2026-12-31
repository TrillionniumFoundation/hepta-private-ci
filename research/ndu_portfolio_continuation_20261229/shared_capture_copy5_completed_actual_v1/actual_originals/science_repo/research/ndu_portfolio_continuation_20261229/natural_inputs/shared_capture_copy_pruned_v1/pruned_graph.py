"""Five real native actions, with complete analytic coverage in the fourth binding."""
from shared_capture_conditional_selector_v1.conditional_graph import FrozenGroup
from shared_capture_copy_catalog_v1.copy_catalog import catalog
from shared_capture_copy_catalog_v1.copy_graph import encode_group as original_encode_group
from .pruned_contract import digest, require
from .pruned_cover import validate_cover

def encode_group(query, law, scope, storage_proof_json, source_generation, cover):
    cover = validate_cover(cover, query, law, scope, storage_proof_json, source_generation)
    record = cover.record()
    plans = [p for p in catalog(query) if p["image_mode"] == "copy"]
    require([p["key"] for p in plans] == record["evaluated_keys"] and len(plans) == 5,
            "exact five evaluated plans in the original order")
    original = original_encode_group(query, law, plans)
    fourth = digest({"schema": "hepta.copy-pruned-state-map-binding.v1",
        "original_five_plan_binding": original.bindings[3],
        "dominance_cover_sha256": cover.identity(),
        "storage_scope_sha256": scope.identity(),
        "storage_proof_sha256": record["storage_proof_sha256"],
        "full_catalog_identity": record["catalog_identity"],
        "source_generation": source_generation})
    bindings = original.bindings[:3] + (fourth,)
    first, old_binding, rest = original.raw.split(b"\n", 2)
    require(old_binding == ("BIND\t" + "\t".join(original.bindings)).encode("ascii"),
            "the original qualified BIND record")
    raw = first + b"\n" + ("BIND\t" + "\t".join(bindings)).encode("ascii") + b"\n" + rest
    require(len(raw) <= 2097152, "unchanged native input cap")
    return FrozenGroup(raw, bindings, original.profile_words, original.layers,
                       original.actions, original.terminal, original.plan_keys)
