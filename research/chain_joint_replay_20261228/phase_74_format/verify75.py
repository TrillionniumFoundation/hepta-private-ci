#!/usr/bin/env python3
"""Read projected receipts and source metadata, without importing their programs."""
import argparse
import ast
import json
import math
import re
from pathlib import Path

import profile63 as p
from axis75 import canonical, distinct, need, sha


def doc(raw):
    return json.loads(raw, object_pairs_hook=distinct)


def digest(x):
    return bool(re.fullmatch("[0-9a-f]{64}", x))


def take(path):
    path = path.absolute()
    need(path.resolve(strict=True) == path and path.is_file()
         and 0 < path.stat().st_size <= 1024**2, "input scope")
    return path.read_bytes()


def check_records(raw):
    proc, receipt = doc(raw["session"]), doc(raw["report"])
    audit, edit = doc(raw["edit_audit"]), doc(raw["edit"])
    a = doc(raw["axes"])
    need(proc["exit_code"] == 0 and proc["stderr_bytes"] == 0
         and all(proc[k] is True for k in ("terminal_publication_confirmed", "output_complete",
                                         "output_durable", "launched", "audit_recorded"))
         and all(proc[k] is False for k in ("timed_out", "cancelled", "automatic_retry", "reused")),
         "format process")
    need(len(raw["report"]) == proc["stdout_bytes"]
         and sha(raw["report"]) == proc["stdout_sha256"]
         and raw["report"] == canonical(receipt) + b"\n", "complete stdout")
    need(receipt["script_sha256"] == sha(raw["writer"]), "writer")
    constants = {}
    for node in ast.parse(raw["writer"]).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name in ("PINS", "MANIFEST", "TRANSFER", "COMPARISON"):
                constants[name] = ast.literal_eval(node.value)
    need(list(constants["PINS"]) == receipt["stored_record_sha256"]
         and all(digest(x) for x in constants["PINS"]) and len(constants["PINS"]) == 3,
         "installed package record references")
    for key in ("MANIFEST", "TRANSFER", "COMPARISON"):
        need(digest(constants[key]) and constants[key] == receipt[key.lower() + "_sha256"], key)
    need(receipt["safetensors"] == [0, 8, 0] and receipt["separate_process"] is True
         and receipt["temporary_containers_deleted"] is True
         and receipt["different_trust_domains"] == 0, "format scope")
    need(all(receipt[k] is False for k in ("tmt1_claim", "training", "model_executed",
                                          "generated_checkpoint", "external_transfer")), "scope")
    need(audit["reader_artifacts"]["bytes.json"] == sha(raw["edit"])
         and audit["reader_artifacts"]["cell_bytes.py"] == sha(raw["edit_program"])
         and audit["both_projections_agree"] is True and audit["original_weights_copied"] is False
         and audit["reproduced_desktop"] is False, "two prior size projections")
    records = audit["receipt_projection"]
    need(len(records) == 2, "edit receipts")
    for rec in records.values():
        need(rec["exit_code"] == 0 and rec["output_complete"] and rec["output_durable"]
             and rec["log_bytes"]["stderr"] == {"seen": 0, "stored": 0}
             and rec["log_bytes"]["stdout"]["seen"] == rec["log_bytes"]["stdout"]["stored"] > 0,
             "stored edit outputs")
    need(all(edit[k] is False for k in ("production_authorized", "applied_update",
                                       "projected_chunk_hashes_are_authoritative",
                                       "generated_checkpoint", "executed_model", "network_experiment",
                                       "rollback_executed")) and edit["selected_bytes_written"] == 0,
         "edit projection boundary")
    need(all(edit[k] is True for k in ("prior_binding_must_be_retained", "body_unchanged",
                                      "old_npy_reframed_exactly", "new_npy_payload_reparsed",
                                      "before_identity_exact", "after_identity_exact", "reverse_identity_exact")),
         "edit evidence")
    need(b"before[4*width:]==current[4*width:]" in raw["edit_program"]
         and b'width=math.prod(row["shape"][1:])' in raw["edit_program"], "first-row source")
    need(a["manifest_sha256"] == receipt["manifest_sha256"] == edit["original_manifest_sha256"]
         and a["manifest_bytes"] == receipt["manifest_bytes"] == edit["manifest_bytes"]
         and a["groups_sha256"] == receipt["groups_sha256"]
         and a["tensor_spec_sha256"] == receipt["tensor_spec_sha256"], "common source")
    return a, edit, receipt


def coverage(a, e, r):
    total = a["count"]
    packs = r["packs"]
    need(a["piece_bytes"] == p.P and total == r["unique_keys"] == r["reverse_exact_files"]
         == e["file_count"] and r["original_stable_files"] == total + 1
         == e["verified_unchanged_original_files"], "source population")
    need(a["physical_rank"] == 1 and a["reshaped"] + a["equal_flat_shape"] == total
         and sum(a["rank_counts"].values()) == total
         and max(map(int, a["rank_counts"])) <= p.L["MAX_RANK"]
         and a["max_name_bytes"] <= p.L["MAX_TENSOR_NAME_BYTES"] and total <= p.L["MAX_TENSORS"]
         and a["tmt1_wire_bytes_if_one_roster"] <= p.L["MAX_CELL_TENSOR_CONTRACT_BYTES_V1"],
         "axis count bounds")
    need(len(a["packs"]) == len(packs) == r["pack_count"], "complete roster")
    ids = []
    for j, (pin, pack) in enumerate(zip(a["packs"], packs)):
        for key in ("index", "count", "payload_bytes", "header_bytes", "header_sha256",
                    "name_axes_dtype_offsets_sha256", "reverse_pairs_sha256"):
            need(pack[key] == pin[key], "pack " + str(j) + " " + key)
        order = pack["manifest_indices_in_data_order"]
        need(sha(canonical(order)) == pin["order_sha256"]
             and j == pack["index"] and pack["ordered_header_reencoded"] is True
             and len(order) == pack["count"] == pack["verified_shapes"]
             == pack["verified_f32"] == pack["verified_keys"], "order and typed roster")
        ids.extend(order)
        need(pack["header_prefix_bytes"] == 8 and pack["header_bytes"] % 8 == 0
             and 2 <= pack["header_bytes"] <= p.L["MAX_CELL_TENSOR_HEADER_BYTES_V1"]
             and pack["overhead_bytes"] == pack["header_bytes"] + 8
             and pack["container_bytes"] == pack["payload_bytes"] + pack["overhead_bytes"]
             and pack["reversed_npy_bytes"] == pack["payload_bytes"] + 128 * len(order)
             and digest(pack["data_sha256"]) and digest(pack["file_sha256"]), "file totals")
    need(sorted(ids) == list(range(total)), "exact partition")
    def summed(k):
        return sum(pack[k] for pack in packs)
    need(summed("payload_bytes") == a["payload_bytes"] == r["payload_bytes"] == e["chunk_payload_bytes"]
         and summed("container_bytes") == r["container_bytes"]
         and summed("overhead_bytes") == r["header_prefix_and_json_bytes"]
         and summed("reversed_npy_bytes") == r["npy_bytes"] == e["chunk_physical_bytes"]
         and r["npy_bytes"] + r["manifest_bytes"] == e["full_base_bytes"]
         and r["npy_bytes"] - r["container_bytes"] == r["original_minus_pack_bytes"]
         and r["container_bytes"] + r["manifest_bytes"] == r["container_plus_original_manifest"],
         "byte conservation")
    return [(pack["container_bytes"], 1) for pack in packs]


def edits(a, e, r):
    by_index = {row["index"]: row for row in a["selected"]}
    changed = e["changed_chunks"]
    need(len(by_index) == len(changed) == len(a["selected"]) > 0 and
         set(by_index) == {row["index"] for row in changed} and
         e["unchanged_base_tensor_files"] + len(changed) == a["count"], "changed roster")
    positions = []
    for row in changed:
        i = row["index"]
        item = by_index[i]
        j = item["pack"]
        pack = r["packs"][j]
        pin = [i, row["name"], row["file"], row["shape"], row["npy_bytes"],
               row["before_npy_sha256"], row["before_payload_sha256"]]
        need(sha(canonical(pin)) == item["key_and_prior_sha256"]
             and row["shape"] == item["logical"]
             and pack["manifest_indices_in_data_order"][item["ordinal"]] == i
             and row["before_payload_sha256"] != row["after_payload_sha256"]
             and row["before_npy_sha256"] != row["projected_after_npy_sha256"], "prior mapping")
        start, end = item["payload_interval"]
        width = math.prod(row["shape"][1:])
        need(row["changed_float32_words"] == width and 0 < row["changed_byte_positions"] <= 4 * width
             and 0 <= start < end <= pack["payload_bytes"] and end - start == row["payload_bytes"]
             == 4 * math.prod(row["shape"]) == 4 * item["flat"][0]
             and row["npy_bytes"] == end - start + 128, "first changed output row")
        b = start + pack["overhead_bytes"]
        z = b + 4 * width
        need(z <= end + pack["overhead_bytes"], "row extent")
        positions.append(dict(index=i, ordinal=item["ordinal"], pack=j, logical=item["logical"],
                              flat=item["flat"], changed_words=width,
                              changed_byte_positions=row["changed_byte_positions"],
                              tensor_interval=[b, b + end - start], changed_row_interval=[b, z],
                              storage_piece_interval=[b // p.P, p.ceil(z, p.P)],
                              transport_leaf_interval=[b // p.B, p.ceil(z, p.B)]))
    need(sum(x["changed_words"] for x in positions) * 4 == e["changed_float32_word_bytes"]
         and sum(x["changed_byte_positions"] for x in positions) == e["changed_byte_positions"]
         and sum(x["payload_bytes"] for x in changed) == e["projected_two_payload_bytes"]
         and sum(x["npy_bytes"] for x in changed) == e["projected_two_flat_npy_bytes"],
         "all edited row totals")
    need(len({x["pack"] for x in positions}) == 1, "one shared pack")
    pos = sorted(positions, key=lambda x: x["ordinal"])
    for k in ("storage_piece_interval", "transport_leaf_interval"):
        start, stop = pos[0][k]
        need(stop == start + 1 and all(x[k] == [start, stop] for x in pos), "single unit " + k)
    return pos


def union(first, new_terms):
    """One duty per version. Count all per-version identities even for shared manifests."""
    costs = p.add_cost(first + new_terms, p.P)
    count, n = costs["files"], costs["chunks"]
    u = p.catalog(count, n)
    duties = 2 * len(first)
    # Start with one duty for the union. Add the second root and any original
    # operation/funding pairs not accounted by counting distinct manifests.
    if u["direct_count_and_wire"]:
        u["crp1_upper_if_encodable"] += 128
        need(u["crp1_upper_if_encodable"] <= p.L["MAX_CELL_RETAINED_SHARD_PLAN_BYTES_V1"],
             "two-root CRP1 length")
    need(u["paged_count_and_wire"], "paged capacity")
    u["crr2_upper_if_encodable"] += 128 + 64 * (1 + duties - count)
    need(u["crr2_upper_if_encodable"] <= p.L["MAX_CELL_RETAINED_SHARD_ROOT_BYTES_V2"],
         "two-root CRR2 length")
    u.update(each_provider_new_arena_upper=costs["provider_arena_each"],
             each_provider_history_plus_new_if_prior_funded=n + p.add_cost(first, p.P)["chunks"])
    return u


def report(a, e, r, refs):
    rows = coverage(a, e, r)
    changed = edits(a, e, r)
    idx = changed[0]["pack"]
    pack = rows[idx]
    side = (a["manifest_bytes"], 1)
    # The three other members are positive, single-piece upper bounds only.
    complete = rows + [side] + [(p.P, 1)] * 3
    exact = p.size_envelope(rows, p.P)
    fixed = p.size_envelope(rows + [side], p.P)
    bound = p.size_envelope(complete, p.P)
    piece = changed[0]["storage_piece_interval"][0]
    leaf = changed[0]["transport_leaf_interval"][0]
    piece_length = min(p.P, pack[0] - p.P * piece)
    leaf_length = min(p.B, pack[0] - p.B * leaf)
    need(piece_length > 0 and leaf_length > 0, "addressed bytes")
    return dict(
        protocol_reference=refs["tree87"], source_subtree=refs["subtree"],
        scope=dict(official_roundtrip_report_checked=True, arrays_reparsed_here=False,
                   same_domain_parent_and_reader=True, edited_containers_materialized=False,
                   tmt1_executed=False, runtime_authority=False, wan_result=False),
        source=dict(safetensors=r["safetensors"], numpy=r["numpy"], python=r["python"],
                    original_npy_bytes=r["npy_bytes"], npy_headers=a["count"] * 128,
                    payload_bytes=r["payload_bytes"], total_header_overhead=r["header_prefix_and_json_bytes"],
                    original_minus_pack=r["original_minus_pack_bytes"], count=a["count"],
                    flat_axis_unchanged=a["equal_flat_shape"], reshaped=a["reshaped"],
                    rank_counts=a["rank_counts"], largest_dimension=a["max_dimension"],
                    longest_name_bytes=a["max_name_bytes"],
                    structural_tmt1_bytes=a["tmt1_wire_bytes_if_one_roster"]),
        measured_lengths_protocol_arithmetic=dict(containers=exact, with_original_sidecar=fixed,
                                                  changed_container=p.add_cost([pack], p.P)),
        changed_reference=dict(positions=changed, altered_bytes=e["changed_byte_positions"],
             altered_word_bytes=e["changed_float32_word_bytes"], only_prior_sidecar_available=True,
             conditional_distinct_piece_bytes=piece_length, conditional_distinct_leaf_bytes=leaf_length,
             container_roster_plus_second_pack=exact["payload"] + pack[0],
             container_payload_plus_one_piece_if_same_layout=exact["payload"] + piece_length),
        conditional_versions=dict(single_complete_upper=bound,
            two_tensor_rosters_one_changed_pack=union(rows, [pack]),
            two_with_unchanged_other_members=union(complete, [pack]),
            two_with_one_new_sidecar_piece=union(complete, [pack, (p.P, 1)]),
            two_with_new_sidecar_and_composition=union(complete, [pack, (p.P, 1), (p.P, 1)]),
            two_disjoint_same_size_caps=union(complete, complete)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", type=Path, required=True)
    parser.add_argument("--edits", type=Path, required=True)
    parser.add_argument("--projection", type=Path, required=True)
    parser.add_argument("--pins", type=Path, required=True)
    parser.add_argument("--source", type=Path, help="optional fixed public Chain checkout")
    opt = parser.parse_args()
    refs = p.bindings(opt.source)
    L = p.L = refs["limits"]
    p.P, p.B = L["MAX_CHUNK_BYTES"], L["CELL_BEP52_LEAF_BYTES_V2"]
    p.S, p.K = L["CELL_RS46_TOTAL_SHARDS_V1"], L["CELL_RS46_DATA_SHARDS_V1"]
    p.W = L["MAX_CELL_RETAINED_SHARD_CHUNKS_V1"]
    p.public_reference()
    raw = {k: take(path) for k, path in dict(report=opt.format / "receipt.json",
        session=opt.format / "process.json", writer=opt.format / "roundtrip.py",
        edit=opt.edits / "bytes.json", edit_program=opt.edits / "cell_bytes.py",
        edit_audit=opt.edits / "receipt.json", axes=opt.projection).items()}
    need(doc(take(opt.pins)) == {k: sha(v) for k, v in raw.items()}, "fixed evidence bytes")
    outcome = report(*check_records(raw), refs)
    print(json.dumps(outcome, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
