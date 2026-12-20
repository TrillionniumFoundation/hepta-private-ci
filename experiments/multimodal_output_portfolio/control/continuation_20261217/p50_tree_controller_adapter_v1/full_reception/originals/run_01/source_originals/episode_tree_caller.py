"""Actual fixed-column tree caller; no optimizer, entropy draw, exp/log or adoption.
The execution carrier must pin this file and establish its declared process limits.
"""
import io
import lzma
from pathlib import Path
import zipfile
from fractions import Fraction as F

import torch
import dyadic64_controller as D
import episode_policy_adapter as A
import neural_media_codecs as C
import neural_media_model as M
import neural_media_tree_controller as T
import worker_helpers as W

BANK_SHA256 = "909d479dfe4b72615bbafa36ea5973dda1266cf816abdca74e978b0226fa644c"
ARCHIVE_SHA256 = "27a5632dddea320ed38e48bc64d1fa57162f48482e750319930e97e25a82b130"
ZIP_SHA256 = "ea21a3415ab3f1cc78d07f63101a8b8bb55ff1d90848827b5dfaca737b10dc67"
MODULE_GIT = (
    (D, "88071665c31c0f1c77e2c75dcc09503e9dd40dff"),
    (A, "6523f1269da702d8f3be54c7b53662bae7cb89f9"),
    (C, "1e6ede5207f0a41ab642e5d551460e025e1b5f97"),
    (M, "281650ab9c84f747bf87d44b771c5837e12ae51b"),
    (T, "a9c4e497b6122a04097b6d2d5dee30fe85f50ab9"),
    (W, "97481871a5e3907985dc8bc9cbfa88364450a4d8"),
)


def require(ok, reason):
    if not ok:
        raise D.Unknown(reason)


def module_bytes():
    records = {}
    for module, expected_git in MODULE_GIT:
        path = Path(module.__file__)
        require(path.is_file() and not path.is_symlink(), "ordinary_pinned_module")
        before = path.stat()
        require(before.st_size <= 65536, "bounded_module_file")
        with path.open("rb") as source:
            raw = source.read(65537)
        after = path.stat()
        require(all(getattr(before, k) == getattr(after, k)
                    for k in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")),
                "module_unchanged_during_read")
        require(len(raw) <= 65536 and D.identity(raw)["git_blob"] == expected_git,
                "exact_imported_module_source")
        records[module.__name__] = D.identity(raw)
    return records


def pinned_json(raw, binding):
    require(type(raw) is bytes and len(raw) <= 4 << 20
            and D.identity(raw) == binding, "fixed_saved_data_input")
    return D.parse(raw)


def saved_reference(archive_raw, plan):
    require(type(archive_raw) is bytes and len(archive_raw) == 3961184
            and D.sha(archive_raw) == ARCHIVE_SHA256
            and D.identity(archive_raw) == plan["input_binding"]["archive"], "original_failed59_archive")
    dec = lzma.LZMADecompressor(memlimit=64 << 20)
    raw = dec.decompress(archive_raw, max_length=32 << 20)
    require(dec.eof and not dec.unused_data and len(raw) == 23360175
            and D.sha(raw) == ZIP_SHA256, "complete_original_zip")
    refs = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos = z.infolist()
        require(len(infos) == len({i.filename for i in infos}) == 59
                and all(not i.is_dir() and i.file_size <= 4 << 20 for i in infos),
                "fixed_saved_namespace")
        manifest_raw = z.read("ARTIFACT_MANIFEST.json")
        require(D.identity(manifest_raw)["git_blob"] == "517e156e99424ebc154893fcdf105968db73d5c2",
                "original_failed_prefix_manifest")
        manifest = D.parse(manifest_raw)
        pins = {p["name"]: p for p in manifest["files"]}
        require(manifest["complete"] is False and len(pins) == 58
                and set(pins) | {"ARTIFACT_MANIFEST.json"} == {i.filename for i in infos},
                "preserve_original_failed_run")

        def member(name):
            data = z.read(name)
            require(len(data) == pins[name]["bytes"] and D.sha(data) == pins[name]["sha256"],
                    "original_member_identity")
            return data

        checkpoint = member("checkpoints/proposed.f32le")
        layout = D.parse(member("checkpoints/proposed.layout.json"))
        require(len(checkpoint) == 3308492 and D.sha(checkpoint) == A.CHECKPOINT,
                "fixed677d_checkpoint_not_the_new55_kernel")
        for context in range(8):
            original = member(f"train_candidate/tree_{context:02}.json")
            record = D.parse(original)
            require(record["schema"] == "neural-media-complete-tree-payload-v1"
                    and record["decoder_route"] == "text-initial-memory-v1"
                    and record["integer_total"] == 1024 and record["payloads_fully_saved"] is True
                    and record["all_canonical_paths_constructed"] is True
                    and record["failure_probability_count"] == 0
                    and len(record["policy_nodes"]) == 9 and len(record["payloads"]) == 76
                    and len(record["leaves"]) == 73 and len(record["first_branches"]) == 8,
                    "complete_fixed_reference_tree")
            storage = record["payload_storage"]
            bundle = member(storage["bundle"]["name"])
            require(len(bundle) == storage["bundle"]["bytes"]
                    and D.sha(bundle) == storage["bundle"]["sha256"]
                    and len(storage["offsets"]) == 76 and storage["offsets"][0] == 0,
                    "complete_reference_media_bundle")
            payloads = []
            for i, p in enumerate(record["payloads"]):
                lo, hi = storage["offsets"][i], storage["offsets"][i] + p["bytes"]
                require(hi == (storage["offsets"][i+1] if i < 75 else len(bundle)),
                        "contiguous_reference_payloads")
                value = bundle[lo:hi]
                require(len(value) == p["bytes"] and D.sha(value) == p["sha256"],
                        "full_reference_payload_identity")
                payloads.append(value)
            root = D.public_key(bytes.fromhex(record["policy_nodes"][0]["state_f32_hex"]), A.MASK)
            require(root not in refs and D.sha(bytes.fromhex(root)) == record["initial_public_sha256"],
                    "distinct_actual_public_roots")
            refs[root] = (context, record, tuple(payloads), D.identity(original))
    require(set(refs) == set(plan["domains"]["public_history"]), "same_compiled_eight_roots")
    return checkpoint, layout, refs


def verify_physical(tree, reference, raw_payloads):
    # Saved media is only consulted after the complete tree has been generated and scored.
    saved = T.episode_column_tree_record(tree)
    require(saved["initial_public_sha256"] == reference["initial_public_sha256"]
            and saved["encoder_memory"] == reference["encoder_memory"]
            and saved["requested_modalities"] == reference["requested_modalities"]
            and saved["root_legal_actions"] == reference["root_legal_actions"], "same_root_and_route")
    for actual, raw in zip(tree["payloads"], raw_payloads):
        require(actual["raw"] == raw, "all76_actual_payloads_equal_reference_bytes")
    for actual, expected in zip(saved["payloads"], reference["payloads"]):
        for key in ("mode", "bytes", "sha256", "head_f32_sha256", "decoded_valid", "decode_status",
                    "structural_complete", "feedback_f64_hex", "quality",
                    "emission_public_state_f32_hex", "model_head_argument_state_f32_hex",
                    "text_uses_encoder_memory"):
            require(actual[key] == expected[key], "same_actual_payload_field:" + key)
    renamed = {"reference_policy_f32_hex": "policy_f32_hex",
               "reference_normalized_probabilities": "normalized_represented_probabilities",
               "reference_integer_counts": "integer_counts"}
    for actual, expected in zip(saved["policy_nodes"], reference["policy_nodes"]):
        for key in ("public_history_sha256", "state_f32_hex", "remaining_refines",
                    "legal_actions", "completed_modalities", "encoder_memory_f32_sha256"):
            require(actual[key] == expected[key], "same_actual_node_field:" + key)
        for key, old_key in renamed.items():
            require(actual[key] == expected[old_key], "same_reference_NN_field:" + old_key)
    for actual, expected in zip(saved["leaves"], reference["leaves"]):
        for key in ("payload_ids", "depth", "path", "structural_complete", "terminal_status",
                    "quality", "fee", "reward", "reward_q32_raw"):
            require(actual[key] == expected[key], "same_actual_terminal_field:" + key)
    for actual, expected in zip(saved["first_branches"], reference["first_branches"]):
        for key in ("first_action", "public_key", "legal_actions", "stop_leaf", "refine_leaves"):
            require(actual[key] == expected[key], "same_actual_branch_field:" + key)
    return saved


def column_measures(tree, cache):
    quality, costs = [F() for _ in range(4)], [F(), F()]
    require(sum(leaf["count"] for leaf in tree["leaves"]) == 1024, "full_conditional_leaf_mass")
    for leaf in tree["leaves"]:
        mass = F(leaf["count"], 1024)
        for m, p in enumerate(leaf["payload_ids"]):
            quality[m] += mass * tree["payloads"][p]["quality"]
        endpoint = cache[leaf["reward_q32_raw"]]
        for side, key in enumerate(("lower_grid_integer", "upper_grid_integer")):
            costs[side] += mass * F(D.integer(endpoint[key]), 1 << 192)
    require(0 < costs[0] <= costs[1] <= 1, "saved_scaled_exponential_enclosure")
    return quality, costs


def build_verified_cohort(bank_root, archive_raw, plan_raw, public_mapping_raw,
                          feature_mapping_raw, exp_cache_raw):
    """Complete real forward/decoder call chain; no actual entropy draw.
    Deterministic source words enumerate the already selected support columns.
    This component needs ROOT's separately reviewed and authorized execution carrier.
    """
    sources_before = module_bytes()
    adapters = {d: A.EpisodePolicyAdapter(plan_raw, d)
                for d in ("public_history", "actor_feature")}
    plan = adapters["public_history"].plan
    mappings = {"public_history": pinned_json(public_mapping_raw, plan["input_binding"]["public_mapping"]),
                "actor_feature": pinned_json(feature_mapping_raw, plan["input_binding"]["feature_mapping"])}
    cache_record = pinned_json(exp_cache_raw, plan["input_binding"]["exp_cache"])
    require(cache_record["grid_bits"] == 192 and cache_record["center_q32_raw"] == 2662452046
            and len(cache_record["rows"]) == 408, "original408_cache_and_common_center")
    cache = {row["reward_q32_raw"]: row for row in cache_record["rows"]}
    require(len(cache) == 408 and all(
        0 < D.integer(r["lower_grid_integer"]) <= D.integer(r["upper_grid_integer"]) <= 1 << 192
        for r in cache.values()), "bounded_saved_endpoints")
    checkpoint, layout, references = saved_reference(archive_raw, plan)
    packets, input_records, bank_receipt = W.load_bank(
        Path(bank_root), BANK_SHA256, C, torch, "train")
    model = M.from_checkpoint(checkpoint, layout)
    require(type(model) is M.NeuralMedia and model.static is False, "exact_fixed_model_class")
    before, before_layout = model.checkpoint()
    require(before == checkpoint and before_layout == layout, "actual_checkpoint_before")
    graphs, roots, shared_reference, shared_counts = [], [], {}, {}
    completed_graph_bytes = 0
    global_endpoints = {d: {"success": [F(), F()], "all_error_A": [F(), F()]} for d in adapters}
    for domain, adapter in adapters.items():
        seen = set()
        for packet in packets:
            # Neither reference records nor targets enter the tree builder or adapter.
            first = T.build_tree_episode_column(
                model, packet["embedding"], packet["mask"], adapter, (0, 0, 0),
                shared_reference, shared_counts)
            root = first["controller"]["policy_root_key_hex"]
            require(root in references and root not in seen, "actual_observed_root_lookup")
            seen.add(root)
            context, reference, raw_payloads, original_id = references[root]
            row = adapter.controller.roots[root]
            trees = [first]
            if len(row["columns"]) == 2:
                trees.append(T.build_tree_episode_column(
                    model, packet["embedding"], packet["mask"], adapter,
                    (0, (1 << 32)-1, (1 << 32)-1), shared_reference, shared_counts))
            derived = []
            for index, tree in enumerate(trees):
                require(tree["controller"]["policy_root_key_hex"] == root
                        and tree["controller"]["private_column_id"] == row["columns"][index]["id"],
                        "actual_persistent_selected_column")
                # Numeric target scoring starts only after this complete tree exists.
                T.evaluate_tree(tree, packet["targets"])
                record = verify_physical(tree, reference, raw_payloads)
                encoded_bytes = len(D.canonical(record))
                completed_graph_bytes += encoded_bytes
                require(encoded_bytes <= 4 << 20 and completed_graph_bytes <= 88 << 20,
                        "bounded_complete_graph_records")
                counts = [node["integer_counts"] for node in tree["nodes"]]
                require(counts == row["columns"][index]["counts"], "full_actual_D16_column")
                u = D.occupancy(counts)
                D.check_local(mappings[domain], u, context, False)
                quality, costs = column_measures(tree, cache)
                expected_quality, expected_costs = D.measures(mappings[domain], cache, u, context)
                require(quality == expected_quality and costs == expected_costs,
                        "fresh_terminal_law_matches_original_matrix_and_cache")
                derived.append((u, quality, costs))
                graphs.append({"domain": domain, "policy_root_key_hex": root,
                               "original_tree_identity": original_id, "tree": record})
            p = D.rat(row["success_probability_A"])
            weights = [F(1)] if len(derived) == 1 else [p, 1-p]
            floors = [None] * 4
            for inequality in mappings[domain]["greater_equal_inequalities"]:
                if inequality["kind"] == "quality" and inequality["context"] == context:
                    mode = inequality["modality"]
                    require(floors[mode] is None, "unique_original_conditional_floor")
                    floors[mode] = D.rat(inequality["rhs"])
            require(all(v is not None for v in floors), "all_four_original_floors")
            endpoint_records = {}
            cases = (("success", weights), ("all_error_A", [F(1)] + [F(0)]*(len(derived)-1)))
            for label, rho in cases:
                mixed = [sum((rho[j]*derived[j][0][i] for j in range(len(derived))), F()) for i in range(45)]
                D.check_local(mappings[domain], mixed, context, True)
                quality = [sum((rho[j]*derived[j][1][m] for j in range(len(derived))), F()) for m in range(4)]
                costs = [sum((rho[j]*derived[j][2][side] for j in range(len(derived))), F()) for side in range(2)]
                require(all(quality[m] >= floors[m] for m in range(4)), "original_four_floors_without_reset")
                endpoint_records[label] = {"quality": list(map(D.pair, quality)),
                                           "cost_interval": list(map(D.pair, costs)),
                                           "occupancy": list(map(D.pair, mixed))}
                for side in range(2):
                    global_endpoints[domain][label][side] += costs[side]/8
            roots.append({"domain": domain, "policy_root_key_hex": root,
                          "original_kappa": list(map(D.pair, floors)), "endpoints": endpoint_records,
                          "members_may_violate_seed_conditional_floors": True})
        require(seen == set(references), "same_eight_roots_in_each_domain")
    after, after_layout = model.checkpoint()
    require(after == before and after_layout == before_layout, "no_weight_mutation")
    W.unchanged(Path(bank_root), input_records)
    require(W.sha(W.read_relative(Path(bank_root), "BANK_MANIFEST.json", 262144)) == BANK_SHA256
            and module_bytes() == sources_before, "bank_and_source_postimages")
    require(len(graphs) == 22 and len(roots) == 16, "all_supported_columns_and_roots")
    return {"schema": "hepta.fixed677d.dyadic64.actual-column-trees.v1",
            "status": "COMPLETE_FIXED_COLUMN_FORWARD_LAWS", "generator_checkpoint": A.CHECKPOINT,
            "controller_id": A.PLAN_ID, "bank_receipt": bank_receipt, "sources": sources_before,
            "graphs": graphs, "root_laws": roots,
            "global_cost_intervals": {d: {k: list(map(D.pair, v)) for k, v in rows.items()}
                                      for d, rows in global_endpoints.items()},
            "global_prior": ["1", "8"], "full_trees": 22,
            "completed_graph_record_bytes": completed_graph_bytes,
            "actual_head_outputs": 1672, "generation_decodes": 1672,
            "input_and_target_decodes": 64, "reference_policy_calls": 198,
            "column_act_calls_for_enumeration": 990,
            "new_entropy_calls": 0, "new_exp_log_DP_LP_calls": 0,
            "general_recursive_evaluator_calls": 0, "promise_values_installed": False,
            "source_uniformity_or_independence_verified": False,
            "actual_preaction_source_cost": None,
            "weights_updated": False, "acceptance_or_deployment": False}
