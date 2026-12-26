"""One shared-prefix construction per fixed context, no target/label or future-value oracle."""
import time
import torch
from single_path_generate import generate
from single_path_support import CAPS, ORDER, Q32, need, new_work
from single_law_graph import forced_tickets, MASS_DENOMINATOR, leaf_specs
from canonical_reward_fold import admitted, mass
from shared_ti_state import (PROFILE, TABLES, META_CAPS, TIContinuation,
                             admit_registry, suffix_choice)


def new_catalog_work():
    return dict(schema="hepta.shared-TI.catalog-work.v1", started=False, completed=False,
        registry_admission=[], probes=[], attempted_linear_mac=0, returned_linear_mac=0,
        network_attempted={k: 0 for k in CAPS}, network_returned={k: 0 for k in CAPS},
        reserved_path_linear_mac=0, reserved_extra_linear_mac=0, first_error=None, final_errors=[],
        observed_context_pairs=0, reused_node_records=0, reused_leaf_records=0,
        variants=[], training_updates=0, reverse_calls=0, full_tree_calls=0,
        random_draws=0, new_leaf_exp_calls=0, selection_uses_target=False,
        physical_cost=None, loading_and_residency_cost=None, decoder_cost=None)


def original_mean(group):
    need(group["policy"] == "mean600", "only_mean_shared_prefix")
    law, old_work, nodes, calls = admitted(group)
    leaves = law["leaves"]
    total = 0
    for k, (leaf, spec) in enumerate(zip(leaves, leaf_specs())):
        need(all(leaf[name] == spec[name] for name in
                 ("leaf_index", "route", "token", "initial_token", "refined_token"))
             and tuple(leaf["choices"]) == spec["choices"], "old_complete_mean_layout")
        n = mass(tuple(leaf["choices"]), nodes)
        need(leaf["leaf_index"] == k and leaf["numerator_hex"] == hex(n)
             and (n > 0) == leaf["output_evaluated"], "old_complete_mean_leaf")
        total += n
    need(total == MASS_DENOMINATOR and len(nodes) == 141
         and all(n > 0 for p, row in nodes.items()
                 for j, n in enumerate(row) if j in (
                     range(10) if len(row) == 10 else
                     (0, 1, 2) if len(p) == 1 else (0, 2) if p[1] == 1 else (0, 1))),
         "observed_full_positive_mean_support")
    return law, {tuple(row["prefix"]): row for row in law["nodes"]}


def compare_probe(group, nodes, probe, output, work, extension):
    j = probe["token"]
    need(output["route"] == "TI" and output["initial_token"] == 0
         and output["refined_token"] == j and output["leaf_index"] == 110 + j,
         "fixed_shared_probe_leaf")
    prefix, feature = (), 0
    for row in work["nodes"]:
        old = nodes[prefix]
        need(row["name"] == old["name"]
             and tuple(row["probability_hex"]) == tuple(old["probability_hex"])
             and tuple(row["counts"]) == tuple(old["counts"]), "old_prefix_node_words")
        if old["actor"] is not None:
            need(tuple(work["actor_features"][feature]["feature_hex"])
                 == tuple(old["actor_feature_hex"]), "old_prefix_actor_words")
            feature += 1
        prefix += (row["selected"],)
    need(feature == len(work["actor_features"]) == 2, "fixed_prefix_feature_exhaustion")
    state = extension.report()["shared_state"]
    for i in range(10):
        need(tuple(nodes[(i, 1, j)]["actor_feature_hex"][:90]) == tuple(state["context_hex"]),
             "all_initial_tokens_have_same_actual_TI_cache")
        old_leaf = group["law"]["leaves"][110 + 10 * i + j]
        need(tuple(old_leaf["image_hex"]) == tuple(state["selected_image_hex"]),
             "old_mean_TI_images_equal_real_shared_control")
    return {k: v for k, v in state.items() if k != "prefix_work"}


SUFFIX_CAPS = {k: 0 for k in CAPS}
SUFFIX_CAPS.update(linear_mac=4928, linear_bias_add=96, tanh=32, sigmoid=64,
                   add=64, copy=64, predicates=192)
CONSTRUCTION_CAPS = {k: 10 * CAPS[k] + 20 * SUFFIX_CAPS[k] +
    3 * (20000 if k == "predicates" else 320 if k == "copy" else 0) for k in CAPS}


def totals(record):
    attempted, returned = {k: 0 for k in CAPS}, {k: 0 for k in CAPS}
    for row in record["registry_admission"]:
        for k in CAPS:
            attempted[k] += row["work"]["attempted"][k]
            returned[k] += row["work"]["returned"][k]
    for row in record["probes"]:
        for k in CAPS:
            attempted[k] += row["path_work"]["attempted"][k]
            returned[k] += row["path_work"]["returned"][k]
        ext = row.get("extension")
        if ext is not None:
            for branch in ext["counterfactuals"]:
                for k in CAPS:
                    if branch["attempted_delta"] is not None:
                        attempted[k] += branch["attempted_delta"][k]
                    if branch["returned_delta"] is not None:
                        returned[k] += branch["returned_delta"][k]
    need(all(0 <= returned[k] <= attempted[k] <= CONSTRUCTION_CAPS[k] for k in CAPS),
         "shared_context_forward_total")
    record["network_attempted"], record["network_returned"] = attempted, returned
    record["attempted_linear_mac"] = attempted["linear_mac"]
    record["returned_linear_mac"] = returned["linear_mac"]


@torch.no_grad()
def build_catalog(policies, public, old_mean_group, *, work, deadline):
    """The outer caller authenticates original law/model/public bytes before this function."""
    need(type(work) is dict and work == new_catalog_work(), "fresh_shared_catalog")
    work["started"] = True
    try:
        need(time.monotonic() < deadline, "shared_catalog_deadline")
        law, nodes = original_mean(old_mean_group)
        registry = admit_registry(policies, public, deadline, work["registry_admission"])
        work["reused_node_records"], work["reused_leaf_records"] = 141, 320
        for j in range(10):
            need(time.monotonic() < deadline, "shared_catalog_deadline")
            extension = TIContinuation(registry, ("mean600", "mean600"))
            row = dict(token=j, status="started", path_work=new_work(), extension=None,
                       state=None, images={}, error=None)
            work["probes"].append(row)
            work["reserved_path_linear_mac"] += 14496
            work["reserved_extra_linear_mac"] += 2 * 4928
            need(work["reserved_path_linear_mac"] <= 144960
                 and work["reserved_extra_linear_mac"] <= 98560, "shared_probe_reservation")
            try:
                tickets = forced_tickets((0, 1, j, 2), nodes)
                output = generate(policies, public, (0, Q32, 0), 0, tickets,
                                  work=row["path_work"], deadline=deadline,
                                  ti_continuation=extension)
                extension.seal(output, row["path_work"])
                row["state"] = compare_probe(old_mean_group, nodes, row, output,
                                            row["path_work"], extension)
                if j:
                    prior = work["probes"][0]["state"]
                    need(row["state"]["base_logits_hex"] == prior["base_logits_hex"]
                         and row["state"]["context_hex"][:16] == prior["context_hex"][:16]
                         and row["state"]["context_hex"][26:] == prior["context_hex"][26:],
                         "same_root_cache_across_visible_tokens")
                row["images"]["mean600"] = row["state"]["selected_image_hex"]
                for name in ("initial_baseline", "full_root600"):
                    branch = extension.counterfactual(name)
                    row["images"][name] = branch["image_hex"]
                row["status"] = "complete"
            except BaseException as error:
                row["status"] = "failed"
                row["error"] = dict(type=type(error).__name__, message=str(error)[:1000])
                raise
            finally:
                row["extension"] = extension.report()
                try:
                    totals(work)
                except BaseException as error:
                    work["final_errors"].append(dict(type=type(error).__name__, message=str(error)[:1000]))
                    if row["error"] is None:
                        raise
            work["observed_context_pairs"] += 10
        need(work["returned_linear_mac"] == work["attempted_linear_mac"] == 243520
             and work["observed_context_pairs"] == 100, "complete_shared_construction")
        work["variants"] = [dict(index=i, table=table, selection_inputs=["refined_token"],
            public_partition="j<5 / j>=5", prefix_policy="mean600",
            law_counts="all original mean600 Q52 nodes unchanged",
            path_linear_mac="original route vector unchanged",
            baseline_on_policy_transfer=False, full_on_policy_transfer=False,
            no_new_root_coin=True) for i, table in enumerate(TABLES)]
        work["completed"] = True
        return dict(schema="hepta.shared-TI.catalog.v1", profile=PROFILE,
            index=old_mean_group["index"], identity=old_mean_group["identity"],
            variants=work["variants"], cells=[dict(token=r["token"], state=r["state"],
                images=r["images"]) for r in work["probes"]],
            probabilities_and_non_TI_images_from_original_mean=True,
            probe_nodes_match_original_words=True, all_TI_context_words_checked=True,
            other_original_probabilities_reused_not_new_forwards=True,
            full_support_mass=hex(MASS_DENOMINATOR),
            physical_cost=None, physical_budget_pass=None, decoder_cost=None)
    except BaseException as error:
        if work["first_error"] is None:
            work["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        try:
            totals(work)
        except BaseException as extra:
            work["final_errors"].append(dict(type=type(extra).__name__, message=str(extra)[:1000]))
        raise


def resolved_image(catalog, original_mean_group, table, leaf_index):
    need(catalog["schema"] == "hepta.shared-TI.catalog.v1" and catalog["profile"] == PROFILE
         and table in TABLES and type(leaf_index) is int and 0 <= leaf_index < 320
         and catalog["identity"] == original_mean_group["identity"]
         and catalog["index"] == original_mean_group["index"], "complete_shared_column_identity")
    old = original_mean_group["law"]["leaves"][leaf_index]
    if old["route"] != "TI":
        return old["image_hex"]
    j = old["refined_token"]
    cell = catalog["cells"][j]
    need(cell["token"] == j, "fixed_visible_cell")
    return cell["images"][suffix_choice(table, j)]
