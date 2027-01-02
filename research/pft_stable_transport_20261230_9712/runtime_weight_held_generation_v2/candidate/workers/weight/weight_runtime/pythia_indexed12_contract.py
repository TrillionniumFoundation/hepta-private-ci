"""New indexed12 contract. The old boolean profile and retained schema are unchanged."""
from pathlib import Path
import re

from .errors import canonical, loads, need
from .pythia_field_contract import (blob_identity, bump, package_snapshot, read_exact,
                                   read_assets, software_metadata)

PROFILE_NAME = "pythia14m_indexed12_v1"
PROFILE_PATH = Path(__file__).with_name("PYTHIA_INDEXED12_PROFILE_V1.json")
PROFILE_PIN = {"bytes":25560,"sha256":"9845ae0c5af26a2e704e1d46e25bfef05184393094425ddd64a7e734d7bde570"}
PROFILE_SHA256 = PROFILE_PIN["sha256"]
BUDGET_SCHEMA = "hepta.weight.pythia-indexed12-budget.v1"
ROLES = ("field", "parent_counterfactual")
COUNTER_KEYS = ("attempted", "admitted", "invoked", "returned", "validated",
                "positions_reserved", "positions_invoked", "positions_returned",
                "positions_validated", "field_reserved", "parent_counterfactual_reserved",
                "field_positions", "parent_counterfactual_positions")


def load_profile(counts):
    profile = loads(read_exact(PROFILE_PATH.resolve(), PROFILE_PIN, counts))
    need(profile["schema"] == "hepta.weight.pythia14m-indexed12-profile.v1" and
         profile["profile"] == PROFILE_NAME and profile["generation"] == "2" and
         len(profile["parent_state"]) == 76, "FIELD_PROFILE", "Unexpected indexed12 profile")
    return profile


def check_config(config, profile):
    need(type(config) is dict and set(config) ==
         {"profile", "generation", "assets", "worker_package_sha256", "hepta_root"},
         "FIELD_CONFIG", "Exactly the indexed12 provider configuration is required")
    need(config["profile"] == PROFILE_NAME and type(config["generation"]) is str and
         config["generation"] == "2", "FIELD_GENERATION", "Indexed12 generation differs")
    need(type(config["assets"]) is dict and set(config["assets"]) == set(profile["assets"]),
         "FIELD_ASSET_ROSTER", "Exactly the seven fixed assets are required")
    need(type(config["worker_package_sha256"]) is str and
         re.fullmatch("[0-9a-f]{64}", config["worker_package_sha256"]),
         "FIELD_SOURCE_PIN", "An owner-admitted worker package digest is required")
    need(type(config["hepta_root"]) is str, "FIELD_HEPTA_ROOT", "Canonical Hepta root required")


class RequestBudget:
    def __init__(self, generation, tokenizer_sha256, token_count, limits):
        self.generation, self.tokenizer_sha256 = generation, tokenizer_sha256
        self.token_count, self.limits = token_count, dict(limits)
        self.counts = {key: 0 for key in COUNTER_KEYS}

    def begin(self, params, intervention=False):
        c = self.counts
        c["attempted"] += 1
        need(c["attempted"] <= self.limits["max_probe_attempts"],
             "FIELD_REQUEST_CAP", "Indexed12 request attempt cap exhausted")
        need(intervention is False and type(params) is dict and
             set(params) in ({"inputs"}, {"inputs", "timeout_ms"}),
             "FIELD_PROBE_SCOPE", "Only uninstrumented typed probes are admitted")
        timeout = params.get("timeout_ms", 120000)
        need(type(timeout) is int and 1000 <= timeout <= 120000,
             "FIELD_TIMEOUT", "Request deadline must be 1000..120000 milliseconds")
        value = params["inputs"]
        need(type(value) is dict and set(value) ==
             {"generation", "tokenizer_sha256", "input_ids", "role"},
             "FIELD_INPUT_SCHEMA", "Unexpected indexed12 input fields")
        need(type(value["generation"]) is str and value["generation"] == self.generation and
             value["tokenizer_sha256"] == self.tokenizer_sha256,
             "FIELD_INPUT_IDENTITY", "Generation or tokenizer differs")
        role, ids = value["role"], value["input_ids"]
        need(type(role) is str and role in ROLES, "FIELD_ROLE", "Unknown counterfactual role")
        need(type(ids) is list and 1 <= len(ids) <= self.limits["max_tokens_per_probe"] and
             all(type(x) is int and 0 <= x < self.token_count for x in ids),
             "FIELD_TOKENS", "One nonempty unpadded token prefix is required")
        need(c["positions_reserved"] + len(ids) <= self.limits["max_token_positions"] and
             c[role + "_reserved"] < self.limits["max_" + role + "_probes"] and
             c[role + "_positions"] + len(ids) <= self.limits["max_" + role + "_positions"],
             "FIELD_POSITION_CAP", "Role or total request budget exhausted")
        from .errors import digest
        c["admitted"] += 1
        c["positions_reserved"] += len(ids)
        c[role + "_reserved"] += 1
        c[role + "_positions"] += len(ids)
        return {"attempt": c["attempted"], "ids": tuple(ids), "input_sha256": digest(value),
                "positions": len(ids), "timeout_ms": timeout, "role": role}

    def event(self, name, request):
        need(name in ("invoked", "returned", "validated"), "FIELD_COUNTER", "Unknown event")
        self.counts[name] += 1
        self.counts["positions_" + name] += request["positions"]


def merge_retained_budget(previous, current):
    need(type(current) is dict and set(current) ==
         {"schema", "generation", "binding_id", "counts", "poisoned"} and
         current["schema"] == BUDGET_SCHEMA and current["generation"] == "2" and
         type(current["poisoned"]) is bool and type(current["binding_id"]) is str and
         re.fullmatch("[0-9a-f]{64}", current["binding_id"]),
         "FIELD_RETAINED_BUDGET", "Indexed12 retained identity is malformed")
    c = current["counts"]
    need(type(c) is dict and set(c) == set(COUNTER_KEYS) and
         all(type(v) is int and v >= 0 for v in c.values()),
         "FIELD_RETAINED_BUDGET", "Counters must be exact nonnegative integers")
    need(0 <= c["validated"] <= c["returned"] <= c["invoked"] <= c["admitted"] <= 152 and
         c["admitted"] <= c["attempted"] <= 153 and
         0 <= c["positions_validated"] <= c["positions_returned"] <=
         c["positions_invoked"] <= c["positions_reserved"] <= 2032 and
         c["field_reserved"] <= 88 and c["parent_counterfactual_reserved"] <= 64 and
         c["field_positions"] <= 1136 and c["parent_counterfactual_positions"] <= 896 and
         c["field_reserved"] + c["parent_counterfactual_reserved"] == c["admitted"] and
         c["field_positions"] + c["parent_counterfactual_positions"] == c["positions_reserved"],
         "FIELD_RETAINED_BUDGET", "Retained count ordering, roles or caps differ")
    if previous is None:
        return loads(canonical(current))
    old = merge_retained_budget(None, previous)
    need({k: old[k] for k in ("schema", "generation", "binding_id")} ==
         {k: current[k] for k in ("schema", "generation", "binding_id")},
         "FIELD_RETAINED_BUDGET", "Different profile generations cannot merge")
    merged = {**current, "poisoned": old["poisoned"] or current["poisoned"],
              "counts": {k: max(old["counts"][k], c[k]) for k in COUNTER_KEYS}}
    # Cumulative records must be comparable; independent maxima could otherwise
    # invent role sums from conflicting or corrupted completed ledgers.
    need(all(old["counts"][k] <= c[k] for k in COUNTER_KEYS) or
         all(c[k] <= old["counts"][k] for k in COUNTER_KEYS),
         "FIELD_RETAINED_BUDGET", "Retained cumulative records are incomparable")
    return merged
