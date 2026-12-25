"""Every returned generator and actor node is recomputed for one actual weight endpoint."""
import time
import traceback
import numpy as np
import torch
from forward_ledger import Ledger, need, raw
from row_ops import draft_row, choose_token, actor_row, advance_row, terminal
from directed_path import compile_node
from exact_law import FEATURE_SHAPES
from endpoint_law import SHAPES


class EndpointLedger(Ledger):
    def __init__(self, model, checkpoint, tag):
        super().__init__(model, checkpoint, 680992, tag)
        self.limit = 646432

    def call(self, kind, name, *args):
        need(len(self.calls) < 384, "single_endpoint_dense_cap")
        return super().call(kind, name, *args)


def initialize(arrays):
    need(not arrays, "fresh_endpoint_arrays")
    for name, shape in SHAPES.items():
        arrays[name + "_probability"] = np.full(shape, np.nan, dtype=np.float64)
        arrays[name + "_counts"] = np.full(shape, -1, dtype=np.int64)
        if name.startswith("actor_"):
            arrays[name + "_logits"] = np.full(shape, np.nan, dtype=np.float64)
    for name, shape in FEATURE_SHAPES.items():
        arrays["feature_" + name] = np.full(shape, np.nan, dtype=np.float64)
    arrays["images"] = np.full((111, 64), np.nan, dtype=np.float64)
    for name in ("token", "macs", "image_index", "route"):
        arrays["leaf_" + name] = np.full(320, -1, dtype=np.int64)


def attempt(model, inputs, spec, edit, checkpoint, record, arrays):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    record.update(spec=dict(spec), complete=False, nodes=[], role="posthoc_weight_endpoint")
    ledger, primary, restored = None, None, None
    registry, images_seen = {k: [] for k in SHAPES}, set()
    try:
        need(spec["weight_role"] in ("baseline", "candidate"), "endpoint_role")
        initialize(arrays)
        ledger = EndpointLedger(model, checkpoint, spec)
        ledger.install()
        with torch.inference_mode():
            record["model_identity"] = edit(spec["weight_role"])
            initial = draft_row(model, inputs, ledger)
            arrays["h"] = initial.h.detach().numpy().reshape(16).copy()
            arrays["text0_logits"] = initial.text_logits.detach().numpy().reshape(10).copy()
            arrays["image0_logits"] = initial.image_logits.detach().numpy().reshape(64).copy()

            def node(probability, family, position):
                need(position == len(registry[family]), "endpoint_node_order")
                ref, table = compile_node(probability, family + "[" + str(position) + "]", record["nodes"])
                record["nodes"][-1].update(family=family, position=position)
                registry[family].append(ref)
                width = SHAPES[family][-1]
                arrays[family + "_probability"].reshape(-1, width)[position] = probability.detach().numpy().reshape(-1)
                arrays[family + "_counts"].reshape(-1, width)[position] = table["counts"]

            def actor(state, suffix, position):
                decision = actor_row(model, state, ledger)
                family = "actor_" + suffix
                node(decision.probability, family, position)
                arrays[family + "_logits"].reshape(-1, 3)[position] = decision.logits.detach().numpy().reshape(-1)
                arrays["feature_" + suffix].reshape(-1, 96)[position] = decision.feature.detach().numpy().reshape(-1)
                return decision

            def leaf(index, state, image_index):
                need(arrays["leaf_token"][index] == -1, "unique_endpoint_leaf")
                payload, image = terminal(state)
                if image_index in images_seen:
                    need(arrays["images"][image_index].astype("<f8", copy=False).tobytes() == raw(image),
                         "same_returned_prefix_image")
                else:
                    arrays["images"][image_index] = image.detach().numpy()
                    images_seen.add(image_index)
                arrays["leaf_token"][index] = payload["token"]
                arrays["leaf_macs"][index] = payload["macs"]
                arrays["leaf_image_index"][index] = image_index
                arrays["leaf_route"][index] = ("STOP", "T", "TI", "I", "IT").index(payload["route"])

            node(initial.probability, "physical_p0", 0)
            for i in range(10):
                root = actor(choose_token(initial, i), "0", i)
                leaf(i, root.after, 0)
                text = advance_row(model, root, 1, ledger)
                node(text.probability, "physical_pt", i)
                for j in range(10):
                    decision = actor(choose_token(text, j), "1", 10 * i + j)
                    leaf(10 + 10 * i + j, decision.after, 0)
                    leaf(110 + 10 * i + j, advance_row(model, decision, 2, ledger), 11 + 10 * i + j)
                image = actor(advance_row(model, root, 2, ledger), "2", i)
                leaf(210 + i, image.after, 1 + i)
                both = advance_row(model, image, 1, ledger)
                node(both.probability, "physical_pit", i)
                for j in range(10):
                    leaf(220 + 10 * i + j, choose_token(both, j), 1 + i)
        need(images_seen == set(range(111)) and len(record["nodes"]) == 141
             and all(n["returned"] for n in record["nodes"]), "all_actual_endpoint_nodes")
        need(all(np.isfinite(v).all() for v in arrays.values())
             and all((arrays["leaf_" + k] >= 0).all() for k in ("token", "macs", "image_index", "route")),
             "complete_endpoint_arrays")
        report = ledger.report()
        need(len(report["calls"]) == 384 and all(c["returned"] for c in report["calls"])
             and report["generator_macs"] == 611872 and report["actor_macs"] == 34560
             and report["attempted_macs"] == report["returned_macs"] == 646432,
             "actual_single_endpoint_dense_plan")
        checkpoint()
    except BaseException as error:
        primary = error
        record["failure"] = dict(type=type(error).__name__, message=str(error),
                                 traceback=traceback.format_exc())
    finally:
        try:
            with torch.inference_mode():
                edit("baseline")
            restored = True
        except BaseException as error:
            restored = False
            record["weight_restore_failure"] = dict(type=type(error).__name__, message=str(error))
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
                      baseline_restored=restored, complete=primary is None and restored is True
                      and ledger is not None and ledger.restore_observed is True)
    if primary is not None:
        raise primary
    need(record["complete"], "endpoint_complete")
    return registry
