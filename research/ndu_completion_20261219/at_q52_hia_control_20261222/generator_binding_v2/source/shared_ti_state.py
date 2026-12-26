"""Fixed shared-cache image continuation; reuses the original path Ledger, not an Owner."""
import copy
import time
import torch
from torch.nn import functional as F
from model import key
from single_path_support import ORDER, Q32, CAPS, Ledger, admit_model, need, new_work

PROFILE = "hepta.shared-mean-TI-cache.visible-token-halves.v1"
TABLES = tuple((a, b) for a in ORDER for b in ORDER)
META_CAPS = dict(copy_values=154, exported_values=1116, record_units=12288)
_PRIVATE = object()


def new_meta():
    return dict(schema="hepta.shared-TI.observation.v1", attempted={k: 0 for k in META_CAPS},
        returned={k: 0 for k in META_CAPS}, events=[], first_error=None)


def observed(meta, deadline, name, charges, function):
    need(time.monotonic() < deadline and len(meta["events"]) < 16, "shared_observation_bound")
    need(all(k in META_CAPS and type(v) is int and v >= 0
             and meta["attempted"][k] + v <= META_CAPS[k] for k, v in charges.items()),
         "shared_observation_reservation")
    row = dict(name=name, charges=dict(charges), returned=False)
    meta["events"].append(row)
    for k, v in charges.items():
        meta["attempted"][k] += v
    try:
        answer = function()
        for k, v in charges.items():
            meta["returned"][k] += v
        row["returned"] = True
        need(time.monotonic() < deadline, "shared_observation_deadline")
        return answer
    except BaseException as error:
        if meta["first_error"] is None:
            meta["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        raise


def words(value):
    return tuple(float(v).hex() for v in value.reshape(-1).tolist())


class Registry:
    def __init__(self, token, policies, public, deadline, admission):
        need(token is _PRIVATE, "private_shared_registry")
        self.models, self.public, self.deadline = dict(policies), public, deadline
        self.admission = admission


@torch.no_grad()
def admit_registry(policies, public, deadline, record):
    need(type(record) is list and not record, "fresh_registry_admission")
    need(type(policies) is dict and tuple(policies) == ORDER, "shared_three_original_models")
    for name in ORDER:
        row = dict(policy=name, work=new_work(), complete=False)
        record.append(row)
        ledger = Ledger(row["work"], deadline, 14496)
        admit_model(policies[name], public, ledger)
        need(row["work"]["attempted"] == row["work"]["returned"]
             and row["work"]["returned"]["linear_mac"] == 0, "registry_no_forward")
        row["complete"] = True
    return Registry(_PRIVATE, policies, public, deadline, record)


def suffix_choice(table, token):
    need(type(table) is tuple and table in TABLES, "fixed_two_cell_suffix_table")
    need(type(token) is int and 0 <= token < 10, "visible_refined_token")
    return table[int(token >= 5)]


def run_image_refiner(model, context, base_logits, ledger):
    def linear(layer, value):
        weight, bias = model.theta[key(layer + ".weight")], model.theta[key(layer + ".bias")]
        need(value.numel() == weight.shape[1], "single_shared_suffix_row")
        answer = ledger.call(layer, dict(linear_mac=weight.numel(), linear_bias_add=bias.numel()),
                             lambda: F.linear(value, weight, bias))
        need(type(answer) is torch.Tensor and answer.dtype == torch.float64
             and answer.device.type == "cpu", "shared_suffix_float64")
        return answer
    middle = linear("image_refiner.0", context)
    middle = ledger.call("image_refiner/tanh", dict(tanh=32), middle.tanh)
    correction = linear("image_refiner.2", middle)
    logits = ledger.call("image_ti/add", dict(add=64), lambda: base_logits + correction)
    return ledger.call("image_ti/sigmoid", dict(sigmoid=64), logits.sigmoid)


class TIContinuation:
    """One real path; at most two explicitly charged counterfactual suffixes afterwards."""
    def __init__(self, registry, table):
        need(type(registry) is Registry and type(table) is tuple and table in TABLES,
             "shared_continuation_profile")
        self.registry, self.table = registry, table
        self.meta, self.state, self.started, self.sealed = new_meta(), None, False, False
        self.branch_rows, self.used, self.path_work = [], set(), None

    def prepare(self, policies, public, counts, ticket):
        need(not self.started and self.state is None, "single_shared_path_invocation")
        need(tuple(policies) == ORDER and all(policies[n] is self.registry.models[n] for n in ORDER)
             and public is self.registry.public and counts == (0, Q32, 0) and ticket == 0,
             "mean_prefix_registry_and_root")
        self.started = True

    def _observe(self, name, charges, function):
        return observed(self.meta, self.registry.deadline, name, charges, function)

    def _state_words(self):
        return words(self.state["context"]) + words(self.state["base_logits"])

    def _stable(self, name):
        current = self._observe(name, dict(exported_values=154), self._state_words)
        need(current == self.state["words"], "shared_prefix_cache_unchanged")

    def refine(self, context, base_logits, initial, token, ledger):
        need(self.started and self.state is None and type(ledger) is Ledger,
             "one_shared_TI_capture")
        w = ledger.work
        self.path_work = w
        need(w["selected_policy"] == "mean600" and w["attempted"] == w["returned"]
             and w["returned"]["linear_mac"] == 9568
             and w["internal_tickets_consumed"] == 4
             and tuple(r["selected"] for r in w["nodes"]) == (initial, 1, token, 2)
             and 0 <= initial < 10 and 0 <= token < 10, "actual_complete_TI_prefix")
        need(type(context) is torch.Tensor and type(base_logits) is torch.Tensor
             and tuple(context.shape) == (1, 1, 1, 90)
             and tuple(base_logits.shape) == (1, 1, 1, 64)
             and all(v.dtype == torch.float64 and v.device.type == "cpu"
                     and not v.requires_grad for v in (context, base_logits)),
             "shared_cache_tensor_layout")
        ctx, logits = self._observe("capture_cache", dict(copy_values=154),
                                  lambda: (context.clone(), base_logits.clone()))
        snapshot = self._observe("capture_prefix_account", dict(record_units=4096),
                                 lambda: copy.deepcopy(w))
        self.state = dict(context=ctx, base_logits=logits, initial=initial, token=token,
                          prefix=snapshot, linear_limit=ledger.limits["linear_mac"], words=None)
        self.state["words"] = self._observe("capture_cache_words",
                                           dict(exported_values=154), self._state_words)
        need(tuple(w["actor_features"][-1]["feature_hex"][:90]) == self.state["words"][:90],
             "actual_actor_context_is_shared_cache")
        source = suffix_choice(self.table, token)
        self.used.add(source)
        self.state["selected_source"] = source
        return run_image_refiner(self.registry.models[source], ctx, logits, ledger)

    def annotate(self, output, work):
        need(self.started and output["policy"] == "mean600", "shared_complete_policy_identity")
        identity = dict(policy="shared_TI_" + str(TABLES.index(self.table)),
            prefix_policy="mean600", continuation_profile=PROFILE, suffix_table=self.table,
            selected_suffix_source=None if self.state is None else self.state["selected_source"])
        work["composition"] = dict(identity)
        return dict(output, **identity)

    def seal(self, output, work):
        need(self.state is not None and not self.sealed and work is self.path_work
             and work["completed"] is True and output["policy"] == "shared_TI_" + str(TABLES.index(self.table))
             and output["prefix_policy"] == "mean600" and output["continuation_profile"] == PROFILE
             and tuple(output["suffix_table"]) == self.table
             and output["route"] == "TI" and output["token"] == self.state["token"]
             and output["initial_token"] == self.state["initial"]
             and output["leaf_index"] == 110 + 10 * self.state["initial"] + self.state["token"]
             and work["attempted"] == work["returned"] and work["returned"]["linear_mac"] == 14496,
             "shared_real_path_completion")
        self._stable("post_selected_cache")
        image_words = self._observe("selected_image_words", dict(exported_values=64),
                                    lambda: words(output["image"]))
        self.sealed = True
        self.state["selected_image_hex"] = image_words
        return image_words

    @torch.no_grad()
    def counterfactual(self, source):
        need(self.sealed and source in ORDER and source not in self.used and len(self.used) < 3,
             "distinct_bounded_counterfactual")
        self.used.add(source)
        row = dict(source=source, status="started", work=None, attempted_delta=None,
                   returned_delta=None, image_hex=None, error=None)
        self.branch_rows.append(row)
        try:
            self._stable("pre_counterfactual_cache")
            prefix = self.state["prefix"]
            need(prefix["attempted"] == prefix["returned"]
                 and prefix["returned"]["linear_mac"] == 9568, "carried_prefix_budget")
            work = new_work()
            ledger = Ledger(work, self.registry.deadline, self.state["linear_limit"])
            copied = self._observe("fork_existing_prefix", dict(record_units=4096),
                                   lambda: copy.deepcopy(prefix))
            work.clear()
            work.update(copied)
            row["work"] = work
            image = run_image_refiner(self.registry.models[source],
                                     self.state["context"], self.state["base_logits"], ledger)
            need(ledger.call("output/domain", dict(predicates=192),
                 lambda: bool(torch.isfinite(image).all()) and bool((image >= 0).all())
                 and bool((image <= 1).all())), "finite_shared_unit_image")
            output = ledger.call("output/copy", dict(copy=64), lambda: image.reshape(64).clone())
            need(work["attempted"] == work["returned"] and work["returned"]["linear_mac"] == 14496,
                 "shared_suffix_preserves_root_budget")
            work["route"], work["leaf_index"], work["completed"] = (
                "TI", 110 + 10 * self.state["initial"] + self.state["token"], True)
            self._stable("post_counterfactual_cache")
            row["image_hex"] = self._observe("counterfactual_image_words", dict(exported_values=64),
                                            lambda: words(output))
            row["attempted_delta"] = {k: work["attempted"][k] - prefix["attempted"][k] for k in CAPS}
            row["returned_delta"] = {k: work["returned"][k] - prefix["returned"][k] for k in CAPS}
            need(row["attempted_delta"] == row["returned_delta"]
                 and all(v >= 0 for v in row["returned_delta"].values())
                 and row["returned_delta"]["linear_mac"] == 4928, "counterfactual_delta_only")
            row["status"] = "completed"
            return row
        except BaseException as error:
            row["status"] = "failed"
            row["error"] = dict(type=type(error).__name__, message=str(error)[:1000])
            if row["work"] is not None:
                row["work"]["first_error"] = row["error"]
                row["attempted_delta"] = {k: row["work"]["attempted"][k]
                    - self.state["prefix"]["attempted"][k] for k in CAPS}
                row["returned_delta"] = {k: row["work"]["returned"][k]
                    - self.state["prefix"]["returned"][k] for k in CAPS}
            raise

    def report(self):
        state = self.state
        return dict(profile=PROFILE, table=self.table, started=self.started, sealed=self.sealed,
            observation=self.meta, counterfactuals=self.branch_rows,
            shared_state=None if state is None else dict(
                initial=state["initial"], token=state["token"],
                context_hex=None if state["words"] is None else state["words"][:90],
                base_logits_hex=None if state["words"] is None else state["words"][90:], spent_linear_mac=9568,
                original_linear_budget=18000, effective_path_limit=state["linear_limit"],
                prefix_work=state["prefix"], selected_source=state.get("selected_source"),
                selected_image_hex=state.get("selected_image_hex")),
            physical_cost=None, loading_and_residency_cost=None, decoder_cost=None,
            selected_model_meaning="Only the original image_refiner on the shared mean600 cache")
