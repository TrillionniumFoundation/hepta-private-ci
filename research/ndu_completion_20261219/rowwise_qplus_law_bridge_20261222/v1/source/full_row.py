"""Post-hoc complete row audit using the same actual operators as directed_path."""
import time
import traceback
import numpy as np
import torch
from forward_ledger import Ledger, need, raw
from row_ops import draft_row, choose_token, actor_row, advance_row, terminal
from directed_path import compile_node
from exact_law import SHAPES, FEATURE_SHAPES


def initialize(arrays):
    need(not arrays, "fresh_row_arrays")
    for name, shape in SHAPES.items():
        arrays[name + "_probability"] = np.full(shape, np.nan, dtype=np.float64)
        arrays[name + "_counts"] = np.full(shape, -1, dtype=np.int64)
        if "_actor_" in name:
            arrays[name + "_logits"] = np.full(shape, np.nan, dtype=np.float64)
    for name, shape in FEATURE_SHAPES.items():
        arrays["feature_" + name] = np.full(shape, np.nan, dtype=np.float64)
    arrays["images"] = np.full((111, 64), np.nan, dtype=np.float64)
    for name in ("token", "macs", "image_index", "route"):
        arrays["leaf_" + name] = np.full(320, -1, dtype=np.int64)


def attempt(model, inputs, spec, apply_arm, checkpoint, record, arrays):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    record.update(spec=dict(spec), complete=False, nodes=[], role="posthoc_counterfactual_audit")
    ledger, primary, registry, states = None, None, {n: [] for n in SHAPES}, []
    arm_restore, images_seen = None, set()
    try:
        initialize(arrays)
        ledger = Ledger(model, checkpoint, 680992, spec)
        ledger.install()
        with torch.inference_mode():
            apply_arm("baseline")
            initial = draft_row(model, inputs, ledger)
            arrays["h"] = initial.h.detach().numpy().reshape(16).copy()
            arrays["text0_logits"] = initial.text_logits.detach().numpy().reshape(10).copy()
            arrays["image0_logits"] = initial.image_logits.detach().numpy().reshape(64).copy()

            def node(probability, family, position):
                need(position == len(registry[family]), "node_family_order")
                ref, table = compile_node(probability, family + "[" + str(position) + "]", record["nodes"])
                record["nodes"][-1].update(family=family, position=position)
                registry[family].append(ref)
                width = SHAPES[family][-1]
                arrays[family + "_probability"].reshape(-1, width)[position] = probability.detach().numpy().reshape(-1)
                arrays[family + "_counts"].reshape(-1, width)[position] = table["counts"]
                return ref

            def actor(state, suffix, position, arm):
                decision = actor_row(model, state, ledger)
                family = arm + "_actor_" + suffix
                node(decision.probability, family, position)
                arrays[family + "_logits"].reshape(-1, 3)[position] = decision.logits.detach().numpy().reshape(-1)
                feature = arrays["feature_" + suffix].reshape(-1, 96)[position]
                if arm == "baseline":
                    feature[:] = decision.feature.detach().numpy().reshape(-1)
                    states.append((state, suffix, position, raw(decision.feature)))
                else:
                    need(feature.astype("<f8", copy=False).tobytes() == raw(decision.feature), "feature_arm_invariance")
                return decision

            def leaf(index, state, image_index):
                need(arrays["leaf_token"][index] == -1, "unique_leaf")
                payload, image = terminal(state)
                if image_index in images_seen:
                    need(arrays["images"][image_index].astype("<f8", copy=False).tobytes() == raw(image),
                         "shared_prefix_image_identity")
                else:
                    arrays["images"][image_index] = image.detach().numpy()
                    images_seen.add(image_index)
                arrays["leaf_token"][index] = payload["token"]
                arrays["leaf_macs"][index] = payload["macs"]
                arrays["leaf_image_index"][index] = image_index
                arrays["leaf_route"][index] = ("STOP", "T", "TI", "I", "IT").index(payload["route"])

            node(initial.probability, "physical_p0", 0)
            for i in range(10):
                root = actor(choose_token(initial, i), "0", i, "baseline")
                leaf(i, root.after, 0)
                text = advance_row(model, root, 1, ledger)
                node(text.probability, "physical_pt", i)
                for j in range(10):
                    text_decision = actor(choose_token(text, j), "1", 10 * i + j, "baseline")
                    leaf(10 + 10 * i + j, text_decision.after, 0)
                    both = advance_row(model, text_decision, 2, ledger)
                    leaf(110 + 10 * i + j, both, 11 + 10 * i + j)
                image = advance_row(model, root, 2, ledger)
                image_decision = actor(image, "2", i, "baseline")
                leaf(210 + i, image_decision.after, 1 + i)
                both = advance_row(model, image_decision, 1, ledger)
                node(both.probability, "physical_pit", i)
                for j in range(10):
                    leaf(220 + 10 * i + j, choose_token(both, j), 1 + i)
            need(len(states) == 120 and images_seen == set(range(111)), "complete_physical_audit")
            apply_arm("edited")
            for state, suffix, position, previous_feature in states:
                decision = actor(state, suffix, position, "edited")
                need(raw(decision.feature) == previous_feature, "same_returned_public_state")
        need(len(record["nodes"]) == 261 and all(n["returned"] for n in record["nodes"]), "complete_node_plan")
        need(all(np.isfinite(v).all() for v in arrays.values())
             and all((arrays["leaf_" + name] >= 0).all() for name in ("token", "macs", "image_index", "route")),
             "complete_row_arrays")
        report = ledger.report()
        need(len(report["calls"]) == 504 and all(c["returned"] for c in report["calls"])
             and report["generator_macs"] == 611872 and report["actor_macs"] == 69120
             and report["returned_macs"] == report["attempted_macs"] == 680992, "full_row_actual_dense_plan")
    except BaseException as error:
        primary = error
        record["failure"] = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())
    finally:
        try:
            with torch.inference_mode():
                apply_arm("baseline")
            arm_restore = True
        except BaseException as error:
            arm_restore = False
            record["arm_restore_failure"] = dict(type=type(error).__name__, message=str(error))
            if primary is None:
                primary = error
        if ledger is not None:
            try:
                ledger.restore()
            except BaseException as error:
                record["observer_restore_failure"] = dict(type=type(error).__name__, message=str(error))
                if primary is None:
                    primary = error
            record["dense"] = ledger.report()
        record.update(wall_ns=time.perf_counter_ns() - wall, cpu_ns=time.process_time_ns() - cpu,
                      arm_restore_observed=arm_restore, complete=primary is None and arm_restore is True
                      and ledger is not None and ledger.restore_observed is True)
    if primary is not None:
        raise primary
    need(record["complete"], "row_audit_complete")
    return registry

