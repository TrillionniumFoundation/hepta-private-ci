"""Encode one or five real native plans. This module does not invoke the native binary."""
from shared_capture_conditional_selector_v1.conditional_graph import FrozenGroup
from shared_capture_copy_catalog_v1.copy_graph import encode_group as original_encode_group
from shared_capture_copy_pruned_v1.pruned_contract import digest, require
from prefix_cover import validate_prefix_cover

WORK = dict(attempts=0, original_encodings=0, encoded_actions=0, encoded_terminal_atoms=0,
            encoded_bytes=0, completed=0)

def encode_prefix_group(query, law, scope, storage_proof_json, base_source_generation,
                        expected_new_source, base_cover, prefix_cover, plans):
    WORK["attempts"] += 1
    verified = validate_prefix_cover(prefix_cover, base_cover, query, law, scope,
        storage_proof_json, base_source_generation, expected_new_source, plans)
    record = verified.record()
    selected = [p for p in plans if p["key"] in record["evaluated_keys"]]
    require([p["key"] for p in selected] == record["evaluated_keys"] and
            len(selected) in (1, 5) and
            [digest(p) for p in selected] == record["evaluated_plan_sha256"],
            "exact certified singleton or complete original five-copy frontier")
    require((len(selected) == 1) == record["unique_generation_plan_certified"],
            "singleton only follows the complete strict proof")
    WORK["original_encodings"] += 1
    original = original_encode_group(query, law, selected)
    require(list(original.profile_words) == record["profile_words"],
            "unchanged actual profile and native ABI")
    fourth = digest(dict(schema="hepta.copy-prefix-state-map-binding.v1",
        original_evaluated_plan_binding=original.bindings[3],
        original_cover_sha256=base_cover.identity(), prefix_cover_sha256=verified.identity(),
        storage_scope_sha256=scope.identity(),
        storage_proof_sha256=record["storage_proof_sha256"],
        full_catalog_identity=record["catalog_identity"],
        evaluated_keys=record["evaluated_keys"],
        evaluated_plan_sha256=record["evaluated_plan_sha256"],
        original_source_generation=base_source_generation,
        new_runtime_generation=expected_new_source))
    bindings = original.bindings[:3] + (fourth,)
    first, old_binding, rest = original.raw.split(b"\n", 2)
    require(old_binding == ("BIND\t" + "\t".join(original.bindings)).encode("ascii"),
            "the original qualified BIND record")
    raw = first + b"\n" + ("BIND\t" + "\t".join(bindings)).encode("ascii") + b"\n" + rest
    require(len(raw) <= 2097152, "unchanged native graph byte cap")
    require(sum(map(len, original.actions)) == 8*len(selected),
            "all eight original actions per evaluated plan")
    WORK["encoded_actions"] += sum(map(len, original.actions))
    WORK["encoded_terminal_atoms"] += len(selected)*len(law.capture_ids)
    WORK["encoded_bytes"] += len(raw)
    WORK["completed"] += 1
    return FrozenGroup(raw, bindings, original.profile_words, original.layers,
                       original.actions, original.terminal, original.plan_keys)
