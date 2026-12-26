"""Only the pinned public simulator is mutable. There is no external service adapter."""
import ast
from dataclasses import dataclass
import json
from types import SimpleNamespace

from prefix import task_root
from .......data import require
from ..... import fit, simulator as sim
from .....context import adapt
from .....queries.audit import protected
from .protocol import ALLOW, SEARCH, BASE, OUTER, N

LOCATION = {"disable_roaming", "simulate_network_search", "turn_roaming_on",
            "turn_roaming_off", "set_user_location"}


def library(repo):
    tools, users, env, db, user_db = adapt.extended(repo)

    def extend(cls, source, name):
        tree = ast.parse(sim.blob(repo, source))
        node, = [f for c in tree.body if isinstance(c, ast.ClassDef) and c.name == cls.__name__.removeprefix("Context")
                 for f in c.body if isinstance(f, ast.FunctionDef) and f.name == name]
        node.decorator_list = []
        scope = dict(users.toggle_data.__globals__, logger=SimpleNamespace(info=lambda *args: None))
        exec(compile(ast.Module([node], []), source, "exec"), scope)
        return type(cls.__name__, (cls,), {name: scope[name]})

    return (extend(tools, "tools.py", "disable_roaming"),
            extend(users, "user_tools.py", "turn_roaming_on"), env, db, user_db)


@dataclass(repr=False, frozen=True)
class Recipe:
    initial: tuple
    assertion: tuple


def inventory(repo):
    old, _ = fit.sources(repo)
    past, _ = sim.inventory(repo, old)
    train = {adapt.signature(t.initial) for t in past["train"]}
    seen = {adapt.signature(t.initial) for k in ("four", "many") for t in past[k]}
    archive = json.loads(sim.blob(repo, "tasks.json"))
    # Bind the unique public simulation target from the older, already exposed fixture.
    targets = {json.dumps(a["arguments"], sort_keys=True) for t in archive
               if [q["func_name"] for q in (t["evaluation_criteria"]["env_assertions"] or [])]
               == [sim.GOAL] for a in t["initial_state"]["initialization_actions"]
               if a["func_name"] == "enable_roaming" and a["env_type"] == "assistant"}
    target, = targets
    binder = json.loads(target)
    groups = {"on": {}, "off": {}}
    for t in archive:
        if task_root("telecom", t["id"]) in old:
            continue
        st, criteria = t["initial_state"], t["evaluation_criteria"]
        checks = criteria["env_assertions"] or []
        if criteria["reward_basis"] != ["ENV_ASSERTION"] or st["initialization_data"] or st["message_history"]:
            continue
        if [q["func_name"] for q in checks] != [sim.GOAL]:
            continue
        calls = st["initialization_actions"]
        if [a["func_name"] for a in calls if a["env_type"] == "assistant"] != ["disable_roaming"]:
            continue
        original = tuple((a["func_name"], a["arguments"]) for a in calls)
        names = {k for k, _ in original}
        require(names <= sim.INIT | LOCATION and all(args == binder for k, args in original
                                                      if k == "disable_roaming"),
                "unique fixture scope")
        signature = adapt.signature([(k, v) for k, v in original if k in sim.INIT])
        if len(signature) < 4:
            continue
        key = "on" if "turn_roaming_on" in names else "off"
        q, = checks
        require(q["env_type"] == "user" and q["arguments"] == {"expected_status": True}
                and q["assert_value"] is True and signature not in groups[key], "one positive goal")
        groups[key][signature] = Recipe(original, (q["func_name"], q["arguments"], q["assert_value"]))
    shared = [sig for sig in groups["on"] if sig in groups["off"]]
    require(len(shared) == N and not train.intersection(shared) and len(seen.intersection(shared)) == 160,
            "matched base histories")
    return {k: [v[s] for s in shared] for k, v in groups.items()}, binder


def changed(before, after):
    """Count changed leaves and require a single authorized flag change."""
    if before == after:
        return 0
    if isinstance(before, dict):
        require(before.keys() == after.keys(), "same public schema")
        total = 0
        for k, value in before.items():
            if k == "roaming_enabled" and value != after[k]:
                require(value is False and after[k] is True, "one permitted transition")
                total += 1
            else:
                total += changed(value, after[k])
        return total
    if isinstance(before, list):
        return sum(changed(a, b) for a, b in zip(before, after, strict=True))
    raise ValueError("unrelated public fixture change")


class Mock(adapt.Scenario):
    def __init__(self, lib, recipe, binder):
        tools, users, env, db, user_db = lib
        self.binder = binder
        self.world = env()
        self.world.tools = tools()
        self.world.tools.db = db.model_copy(deep=True)
        self.world.user_tools = users()
        self.world.user_tools.db = user_db.model_copy(deep=True)
        self.world.sync_tools()
        self.tests, self.speed = (recipe.assertion,), False
        for name, args in recipe.initial:
            if name == "disable_roaming":
                self.world.tools.disable_roaming(**binder)
                self.world.sync_tools()
            elif name in ("turn_roaming_on", "simulate_network_search"):
                getattr(self.world.user_tools, name)(**args)
                self.world.sync_tools()
            else:
                require(name in adapt.INIT, "registered fixture initialization")
                self._call(name, **args)

    def copy(self):
        fresh = object.__new__(Mock)
        template = self.world
        fresh.world = type(template)()
        for attr in ("tools", "user_tools"):
            original = getattr(template, attr)
            module = type(original)()
            module.db = original.db.model_copy(deep=True)
            setattr(fresh.world, attr, module)
        fresh.tests, fresh.speed, fresh.binder = self.tests, self.speed, self.binder
        return fresh

    def frame(self):
        data = protected(self)
        data["device"].pop("roaming_enabled")
        data["surroundings"].pop("roaming_allowed")
        return data

    def apply(self, action):
        if action == ALLOW:
            self.world.tools.enable_roaming(**self.binder)
            self.world.sync_tools()
        elif action == SEARCH:
            self.world.user_tools.simulate_network_search()
            self.world.sync_tools()
        elif action == OUTER:
            self._call(adapt.MORE[0])
        else:
            require(BASE <= action < OUTER, "fixed mock operation")
            self.request(action-BASE)

    def state(self):
        return self.world.tools.db, self.world.user_tools.db
