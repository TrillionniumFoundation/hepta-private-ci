"""Actual fixed-677d promise integration, hidden J and unknown preaction error rate.
One complete 22-column forward cohort. No optimizer, entropy, adoption, exp/log.
Only pre-forward catalogue construction calls the fixed recursive evaluator.
"""
import io
import lzma
from pathlib import Path
import zipfile
import zlib
from fractions import Fraction as F

import torch
import dyadic64_controller as D
import episode_policy_adapter as A
import neural_media_codecs as C
import neural_media_model as M
import neural_media_tree_promise as T
import worker_helpers as W
import recursive_event_ndu as R
import promise_event_compiler as PC
import promise_event_adapter as PM
import promise_tree_caller as V

BANK_SHA256 = "909d479dfe4b72615bbafa36ea5973dda1266cf816abdca74e978b0226fa644c"
ARCHIVE_SHA256 = "27a5632dddea320ed38e48bc64d1fa57162f48482e750319930e97e25a82b130"
ZIP_SHA256 = "ea21a3415ab3f1cc78d07f63101a8b8bb55ff1d90848827b5dfaca737b10dc67"
MODULE_GIT = (
    (D, "88071665c31c0f1c77e2c75dcc09503e9dd40dff"),
    (A, "6523f1269da702d8f3be54c7b53662bae7cb89f9"),
    (C, "1e6ede5207f0a41ab642e5d551460e025e1b5f97"),
    (M, "281650ab9c84f747bf87d44b771c5837e12ae51b"),
    (T, "3f69d522a7bb27221d03f148142f1604446c7a8a"),
    (R, "b46b2c5f8a9c17018ce0b915d0dccca0d517f8cf"),
    (PC, "c1842a6aa47b61d03f1e9844023b4b50406f6932"),
    (PM, "459c96582a1faddd9a2072043dc7dccdbcd9aa6c"),
    (V, "7bbc4bb99ff93c249bdcdc052c306db45fd4c886"),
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


def decoded_saved_bulk(raw, pin):
    require(type(raw) is bytes and len(raw) <= 4 << 20
            and D.identity(raw) == {k: pin[k] for k in ("bytes", "sha256", "git_blob")},
            "exact_saved_bulk_input")
    dec = zlib.decompressobj(31)
    decoded = dec.decompress(raw, (12 << 20)+1)
    require(dec.eof and not dec.unused_data and not dec.unconsumed_tail
            and len(decoded) <= 12 << 20 and D.identity(decoded) == pin["decoded"],
            "saved_single_member_full_CRC_and_decoded_identity")
    return decoded


def prepare_promises(plan_raw, audit_raw, graph_inputs, saved_bulk):
    require(len(graph_inputs) == 22 and set(saved_bulk) == {"p64", "all_A", "replay"},
            "complete_prior_saved_law_inputs")
    prepared = PC.prepare_catalog_inputs(plan_raw, audit_raw, graph_inputs)
    low = PC.compile_prepared_catalog(prepared, "hidden_J")
    probabilities = {key: ["1", "1"] for key in prepared.families}
    high = PC.compile_prepared_catalog(prepared, "hidden_J", probabilities)
    catalogue_bytes = {}
    for name, catalog in (("p64", low), ("all_A", high)):
        raw, pin = saved_bulk[name]
        expected = decoded_saved_bulk(raw, pin)
        catalogue_bytes[name] = D.canonical(PC.catalog_record(catalog))
        require(catalogue_bytes[name] == expected, "complete_catalogue_pre_forward_equality")
        del expected
    replay_raw, replay_pin = saved_bulk["replay"]
    replay = D.parse(decoded_saved_bulk(replay_raw, replay_pin))
    require(len(replay["columns"]) == 22 and replay["record_visibility"] == "private_audit_only"
            and replay["new_model_or_entropy_calls"] == 0, "saved_complete_hidden_unknown_replay")
    replay_columns = {}
    for row in replay["columns"]:
        key = row["domain"], row["policy_root_key_hex"], row["column_id"]
        require(key not in replay_columns and row["catalog_id"] == low.identity
                and row["probability_mode"] == "unknown_preaction_error_rate"
                and len(row["events"]) == 127, "fixed_replay_reference_key")
        replay_columns[key] = row
    originals, order = {}, []
    for raw, pin in graph_inputs:
        wrapper = PC.pinned(raw, pin, 4 << 20)
        key = wrapper["domain"], wrapper["policy_root_key_hex"], wrapper["tree"]["controller"]["private_column_id"]
        require(key not in originals and key in replay_columns, "every_original_conditional_column")
        originals[key] = raw, pin
        order.append(key)
    require(len(originals) == len(replay_columns) == 22, "same22_columns")
    return low, high, catalogue_bytes, replay, replay_columns, originals, order


def build_verified_cohort(bank_root, archive_raw, plan_raw, public_mapping_raw,
                          feature_mapping_raw, exp_cache_raw, audit_raw, graph_inputs, saved_bulk, save_graph):
    """Complete real forward/decoder call chain; no actual entropy draw.
    Deterministic source words enumerate the already selected support columns.
    This component needs ROOT's separately reviewed and authorized execution carrier.
    """
    sources_before = module_bytes()
    require(callable(save_graph), "fixed_driver_streaming_graph_writer")
    low, high, catalogue_bytes, saved_replay, replay_columns, originals, expected_order = prepare_promises(
        plan_raw, audit_raw, graph_inputs, saved_bulk)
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
    observed_order, promise_checks = [], []
    completed_graph_bytes = 0
    global_endpoints = {d: {"success": [F(), F()], "all_error_A": [F(), F()]} for d in adapters}
    for domain, adapter in adapters.items():
        seen = set()
        for packet in packets:
            # Neither reference records nor targets enter the tree builder or adapter.
            first = V.build_with_promises(
                model, packet["embedding"], packet["mask"], plan_raw, domain, low, (0, 0, 0),
                shared_reference, shared_counts, probability_mode="unknown_preaction_error_rate",
                all_A_catalog=high)
            root = first["controller"]["policy_root_key_hex"]
            require(root in references and root not in seen, "actual_observed_root_lookup")
            seen.add(root)
            context, reference, raw_payloads, original_id = references[root]
            row = adapter.controller.roots[root]
            trees = [first]
            if len(row["columns"]) == 2:
                trees.append(V.build_with_promises(
                    model, packet["embedding"], packet["mask"], plan_raw, domain, low,
                    (0, (1 << 32)-1, (1 << 32)-1), shared_reference, shared_counts,
                    probability_mode="unknown_preaction_error_rate", all_A_catalog=high))
            derived = []
            for index, tree in enumerate(trees):
                require(tree["controller"]["policy_root_key_hex"] == root
                        and tree["controller"]["private_column_id"] == row["columns"][index]["id"],
                        "actual_persistent_selected_column")
                # Numeric target scoring starts only after this complete tree exists.
                key = domain, root, row["columns"][index]["id"]
                original_raw, original_pin = originals[key]
                record = V.score_and_compare_after_generation(
                    tree, packet["targets"], low, original_raw, original_pin)
                verify_physical(tree, reference, raw_payloads)
                prior = replay_columns[key]
                views = [saved_replay["public_views"][e["public_view_id"]] for e in prior["events"]]
                require(record["public_event_views"] == views, "all127_actual_public_views_equal_saved_replay")
                require([e["private_column_promise"] for e in record["controller_events"]]
                        == [e["private_column_promise"] for e in prior["events"]],
                        "all127_actual_private_promises_equal_saved_replay")
                observed_order.append(key)
                promise_checks.append({"domain": domain, "policy_root_key_hex": root,
                    "column_id": key[2], "actual_events": 127, "saved_graph": original_pin,
                    "complete_physical_comparison": True, "public_views_values_equal": True,
                    "private_promises_equal": True})
                graph = {"domain": domain, "policy_root_key_hex": root,
                         "original_tree_identity": original_id, "tree": record}
                encoded = D.canonical(graph)
                encoded_bytes = len(encoded)
                completed_graph_bytes += encoded_bytes
                require(encoded_bytes <= 12 << 20 and completed_graph_bytes <= 264 << 20,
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
                graphs.append(save_graph(len(graphs), graph, encoded))
                del graph, record, encoded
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
    require(len(graphs) == 22 and len(roots) == 16 and observed_order == expected_order,
            "all_supported_columns_and_roots_in_original_order")
    require(set(replay_columns) == set(observed_order), "exact_original_replay_column_coverage")
    require(D.canonical(PC.catalog_record(low)) == catalogue_bytes["p64"]
            and D.canonical(PC.catalog_record(high)) == catalogue_bytes["all_A"],
            "complete_immutable_catalogue_postimages")
    return {"schema": "hepta.fixed677d.promise.actual-column-trees.v1",
            "status": "COMPLETE_FIXED_COLUMN_PROMISE_FORWARD_LAWS", "generator_checkpoint": A.CHECKPOINT,
            "controller_id": A.PLAN_ID, "bank_receipt": bank_receipt, "sources": sources_before,
            "graphs": graphs, "root_laws": roots,
            "global_cost_intervals": {d: {k: list(map(D.pair, v)) for k, v in rows.items()}
                                      for d, rows in global_endpoints.items()},
            "global_prior": ["1", "8"], "full_trees": 22,
            "completed_graph_record_bytes": completed_graph_bytes,
            "graphs_streamed_after_full_column_checks": True,
            "actual_head_outputs": 1672, "generation_decodes": 1672,
            "input_and_target_decodes": 64, "reference_policy_calls": 198,
            "column_act_calls_for_enumeration": 990,
            "new_entropy_calls": 0, "new_exp_log_DP_LP_calls": 0,
            "general_recursive_evaluator_calls_during_physical_generation": 0,
            "pre_forward_catalogue_evaluations": 2,
            "pre_forward_fixed_R_aggregate_upper_bound": 864,
            "promise_values_installed": True,
            "actual_T_visibility": "hidden_J",
            "actual_T_probability_mode": "unknown_preaction_error_rate",
            "other_three_T_profiles_reexecuted": False,
            "saved_four_profile_menu_is_separate_evidence": True,
            "all_actual_public_and_private_views_compared": promise_checks,
            "catalogue_ids": {"p64": low.identity, "all_A": high.identity},
            "source_uniformity_or_independence_verified": False,
            "actual_preaction_source_cost": None,
            "weights_updated": False, "acceptance_or_deployment": False}
