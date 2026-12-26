"""Pinned telecom simulation, local custody only. No assistant write capability after setup."""
import ast
from dataclasses import dataclass
from datetime import date, timedelta
import json
import subprocess
from types import SimpleNamespace
from typing import Any, Dict, Literal, Optional

from .......data import require
from ..... import simulator as sim
from ..marginal import world
from .model import NTRAIN, NTEST, NAMES, BIND, USAGE, DETAILS, MASK, MISSING

PINS = {
    "split_tasks.json": "a5b01687eaaa5c669f792bff33c0d6ec13be36fd",
    "main_policy.md": "c55f5bd10c49a3d0b48f6e83a3168e6242fb2be7",
    "utils.py": "15ddf884b4592f290c3a7ab5396398956c45582e",
}
INITIAL = {"assistant": {"enable_roaming", "disable_roaming", "set_data_usage",
                         "suspend_line_for_overdue_bill"},
           "user": sim.INIT | {"simulate_network_search", "set_user_location",
                                "turn_roaming_off", "turn_roaming_on", "break_vpn",
                                "turn_data_saver_mode_on", "lock_sim_card", "break_apn_settings"}}


def extra(repo, name):
    prefix = "src/" if name.endswith(".py") else "data/"
    path = prefix+sim.DOMAIN+name
    git = ["git", "--no-lazy-fetch", "--no-replace-objects", "-C", str(repo)]
    oid = subprocess.check_output(git+["rev-parse", sim.REV+":"+path]).decode().strip()
    require(oid == PINS[name], "pinned public fixture")
    return subprocess.check_output(git+["cat-file", "blob", oid])


def library(repo):
    account, device, sync, db, user_db = world.library(repo)
    scope = dict(device.toggle_data.__globals__, date=date, timedelta=timedelta, Any=Any,
                 Dict=Dict, Literal=Literal, Optional=Optional, logger=SimpleNamespace(info=lambda *a: None))
    today, = [f for f in ast.parse(extra(repo, "utils.py")).body
              if isinstance(f, ast.FunctionDef) and f.name == "get_today"]
    exec(compile(ast.Module([today], []), "utils.py", "exec"), scope)

    def extend(cls, source, methods, defaults):
        scope0 = dict(scope)
        base, = [c for c in ast.parse(sim.blob(repo, source)).body if isinstance(c, ast.ClassDef)
                 and c.name == cls.__name__.removeprefix("Context")]
        defs = [n for n in base.body if isinstance(n, ast.FunctionDef) and n.name in methods]
        constants = [n for n in base.body if isinstance(n, ast.AnnAssign) and
                     isinstance(n.target, ast.Name) and n.target.id in defaults]
        require(len(defs) == len(methods) and len(constants) == len(defaults), "pinned methods")
        for n in defs:
            if n.name in ("get_data_usage", "get_details_by_id"):
                require("ToolType.READ" in ast.unparse(n.decorator_list[0]), "public read only")
            n.decorator_list = []
        exec(compile(ast.Module(constants+defs, []), source, "exec"), scope0)
        return type(cls.__name__, (cls,), {k: scope0[k] for k in methods | defaults})

    account = extend(account, "tools.py", {"_get_today", "suspend_line_for_overdue_bill",
                                          "set_data_usage", "get_data_usage", "get_details_by_id"}, set())
    device = extend(device, "user_tools.py", {"lock_sim_card", "break_apn_settings",
                                            "break_vpn", "_connect_vpn", "connect_vpn"},
                    {"default_vpn_details", "network_mode_preference"})
    return account, device, sync, db, user_db


def reason(t):
    return t["user_scenario"]["instructions"]["reason_for_call"]


def target(t):
    return {a["name"] for a in t["evaluation_criteria"]["actions"]
            if a.get("requestor", "assistant") == "assistant"}


@dataclass(frozen=True, repr=False)
class Binding:
    number: str
    line: str


class Fixtures:
    def __init__(self, repo, split):
        require(split in ("train", "test"), "requested split")
        require(b"identify the customer" in extra(repo, "main_policy.md"), "customer identification")
        groups = json.loads(extra(repo, "split_tasks.json"))
        train, test = [set(map(str, groups[k])) for k in ("train", "test")]
        require(not train & test and train | test == set(map(str, groups["base"]))
                and len(train) == NTRAIN == len(groups["train"])
                and len(test) == NTEST == len(groups["test"]), "official partitions")
        # IDs are used only for the official split. No ID or row number reaches the predictor.
        items = json.loads(sim.blob(repo, "tasks.json"))
        selected = test if split == "test" else train
        ref = [t for t in items if str(t["id"]) in train]
        self.items = [t for t in items if str(t["id"]) in selected]
        require({str(t["id"]) for t in self.items} == selected and len(self.items) == len(selected),
                "complete official split")
        reasons = sorted(set(map(reason, ref)))
        self.reasons = {key: n+1 for n, key in enumerate(reasons)}
        self.actions = sorted(set().union(*(target(t) for t in ref)))
        require(len(self.actions) == NAMES, "fixed train method menu")
        # Constant scripted user-supplied binding. No per-test identifier is used for lookup.
        init = [a for t in ref for a in t["initial_state"]["initialization_actions"]]
        phone, = {a["arguments"]["phone_number"] for a in init if a["func_name"] == "set_user_info"}
        line, = {a["arguments"]["line_id"] for a in init if a["env_type"] == "assistant"}
        self.binding = Binding(phone, line)
        self.lib = library(repo)

    def label(self, t):
        y = target(t)
        require(y <= set(self.actions), "public reference names in fixed training menu")
        return sum(1 << self.actions.index(name) for name in y)

    def sample(self, t):
        st = t["initial_state"]
        require(not st["initialization_data"] and not st["message_history"], "local initialization")
        return self.reasons.get(reason(t), 0), Simulation(self.lib, self.binding, st["initialization_actions"])


class Simulation:
    def __init__(self, library, binding, initial):
        accounts, users, env, db, user_db = library
        site = env()
        site.tools, site.user_tools = accounts(), users()
        site.tools.regional_settings = site.user_tools.regional_settings = None
        site.tools.db = db.model_copy(deep=True)
        site.user_tools.db = user_db.model_copy(deep=True)
        site.user_tools.default_vpn_details = site.user_tools.default_vpn_details.model_copy(deep=True)
        site.sync_tools()
        # The only state changes are the published offline simulator's preset conditions.
        for a in initial:
            role, method, args = a["env_type"], a["func_name"], a["arguments"]
            require(method in INITIAL[role], "fixture initializer only")
            getattr(site.tools if role == "assistant" else site.user_tools, method)(**args)
            site.sync_tools()
        self.site = site
        self.binding = binding
        self.valid = site.user_tools.db.surroundings.phone_number == binding.number
        self.original = (site.tools.db.model_copy(deep=True), site.user_tools.db.model_copy(deep=True))
        self.start()

    def start(self):
        self.owner = None

    def observe(self, call, query):
        """Called only after actual SDK approval. The reply is an allowed projection."""
        tools = self.site.tools
        if call == BIND:
            require(self.owner is None, "fresh identification")
            if not self.valid:
                return MISSING
            customer = tools.get_customer_by_phone(self.binding.number)
            if self.binding.line not in customer.line_ids:
                return MISSING
            self.owner = customer.customer_id
            return 0
        require(self.owner is not None, "first identify the customer")
        if call == USAGE:
            require(query in ("U", "UD"), "approved usage projection")
            data = tools.get_data_usage(self.owner, self.binding.line)
            return int(data["data_used_gb"] >= data["data_limit_gb"]+data["data_refueling_gb"])
        require(call == DETAILS and query in ("R", "S", "D", "UD"), "approved line projection")
        line = tools.get_details_by_id(self.binding.line)
        bits = (int(line.roaming_enabled) << 1) | (int(line.status.value.lower() == "suspended") << 2)
        return bits & MASK[query]

    def unchanged(self):
        require(self.original == (self.site.tools.db, self.site.user_tools.db), "no writes to either database")
