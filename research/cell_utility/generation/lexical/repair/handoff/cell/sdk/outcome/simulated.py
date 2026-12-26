"""Compiled methods operate on a new in-memory copy of the public mock database only."""
import ast
from collections import Counter
from copy import deepcopy
from datetime import date, timedelta
from types import SimpleNamespace
from typing import Any, Dict, Optional
import uuid

from .......data import require
from ..... import simulator as sim
from ..cachebit.meter import Cache, SCOPE
from ..cachebit.runner import PLAN, DONE
from ..cachebit.model import bit
from ..observation.fixture import reason
from . import protocol as p


def extend(repo, source):
    account, device, sync, db, user_db = source
    scope = dict(device.toggle_data.__globals__, date=date, timedelta=timedelta, Any=Any,
                 Dict=Dict, Optional=Optional, uuid=uuid, logger=SimpleNamespace(info=lambda *a: None))

    def add(cls, path, methods):
        base, = [node for node in ast.parse(sim.blob(repo, path)).body if isinstance(node, ast.ClassDef)
                 and node.name == cls.__name__.removeprefix("Context")]
        keep = [n for n in base.body if isinstance(n, ast.FunctionDef) and n.name in methods]
        require(len(keep) == len(methods), "approved official mock methods")
        for n in keep:
            n.decorator_list = []
        local = dict(scope)
        exec(compile(ast.Module(keep, []), path, "exec"), local)
        return type(cls.__name__, (cls,), {key: local[key] for key in methods})

    account = add(account, "tools.py", {"refuel_data", "_apply_one_time_charge",
                                        "assert_data_refueling_amount", "assert_no_overdue_bill"})
    device = add(device, "user_tools.py", {"_check_vpn_status", "check_vpn_status",
                                         "disconnect_vpn", "assert_service_status"})
    return account, device, sync, db, user_db


def boot(site, receive, send):
    """One extra approval to cache this scenario's unit price with the public plan limit."""
    site.start()
    for step in (p.BIND, p.DETAILS, PLAN):
        require(receive(1) == bytes([step]), "approved tariff access")
        if step == p.BIND:
            require(site.observe(step, "U") == 0, "fixed synthetic customer")
        elif step == p.DETAILS:
            source = site.site.tools.get_details_by_id(site.binding.line).plan_id
        else:
            rate = site.site.tools.get_details_by_id(source)
            cache = Cache(site.owner, site.binding.line, source, SCOPE, rate.data_limit_gb)
            unit = rate.data_refueling_price_per_gb
            require(unit > 0, "positive public tariff")
        send(bytes([0]))
    require(receive(3) == bytes([DONE, 3, 0]), "scoped startup")
    site.unchanged()
    return cache, unit


def training_amount(data):
    amounts = [a["arguments"]["gb_amount"] for t in data.items
               for a in t["evaluation_criteria"]["actions"] if a["name"] == "refuel_data"]
    require(Counter(map(float, amounts)) == {2: 38}, "earlier public demonstrations")
    require(data.actions[:2] == ["enable_roaming", "refuel_data"], "bounded core menu")
    return 2


def field(text, name):
    value, = [s[len(name):] for s in text.splitlines() if s.startswith(name)]
    return value


class Local:
    """Single task, single branch. Only this simulated user can invoke device methods."""
    def __init__(self, initial, arm, cache, unit, code, amount):
        self.s = deepcopy(initial)
        self.s.start()
        self.arm, self.cache, self.unit, self.code = arm, cache, unit, code
        self.wanted = 1 if arm == "one" else amount
        self.queue = [] if arm == "deny" else [p.BIND, p.LOCATION, p.DETAILS]
        self.steps = []
        self.values = {}
        self.offered = self.allowed = self.actual = 0
        self.approved = self.refused = self.seen = False
        self.rate = self.quote = self.quantity = 0
        self.excellent = self.connected = False
        self.device_steps = []

    def user(self, name, **kwargs):
        view = getattr(self.s.site.user_tools, name)(**kwargs)
        self.s.site.sync_tools()
        return view

    def invoke(self, step):
        require(self.queue and self.queue.pop(0) == step, "one expected offline operation")
        self.steps.append(step)
        if step == p.BIND:
            require(self.s.observe(step, "U") == 0, "identify scripted user")
            return 0
        require(self.s.owner is not None, "current identity")
        if step == p.LOCATION:
            self.away = self.s.site.user_tools.surroundings.is_abroad
            return int(self.away)  # explicit scripted response
        if step == p.DETAILS:
            line = self.s.site.tools.get_details_by_id(self.s.binding.line)
            require(self.cache.valid(self.s.owner, self.s.binding.line, line.plan_id, SCOPE)
                    and line.status.value == "Active", "fixed public active tariff")
            u = line.data_used_gb >= self.cache.limit+line.data_refueling_gb
            r = line.roaming_enabled
            self.valid = p.needed(self.away, u, r)
            self.queue = [p.PROPOSE]
            x = int(u)+2*int(r)
            k = p.kind(self.arm)
            if k in ("joint", "raw"):
                x |= 4*int(line.status.value == "Suspended")
            if k == "joint":
                return bit(self.code, x)
            return {"U": x & 1, "R": x & 2, "ur": x, "raw": x, "hand": x}.get(k, 0)
        if step in (p.NETWORK, p.MODE, p.SAVER, p.LINK):
            if step == p.NETWORK:
                text = self.user("check_network_status")
                value = (int(field(text, "Airplane Mode: ") == "ON")
                         +2*int(field(text, "Mobile Data Enabled: ") == "No")
                         +4*int(field(text, "Data Roaming Enabled: ") == "No"))
            if step == p.MODE:
                value = int(field(self.user("check_network_mode_preference"), "Network Mode Preference: ") == "2g_only")
            if step == p.SAVER:
                value = int(self.user("check_data_restriction_status").startswith("Data Saver mode is ON"))
            if step == p.LINK:
                value = int(self.user("check_vpn_status").startswith("VPN is ON and connected"))
            self.values[step] = value
            if step == p.LINK:
                self.queue.extend(p.actions(self.away, self.values)+[p.REPORT])
            return value
        if step == p.ASK:
            require(self.allowed & 2, "simulation need and proposal")
            self.quantity = self.wanted
            return self.quantity
        if step == p.PRICE:
            require(self.quantity in (1, 2), "user specified an allowed amount")
            self.quote = self.quantity*self.unit
            return 0  # The script receives the full quote locally. No amount leaves the simulator.
        if step == p.CONFIRM:
            self.approved = (self.arm != "decline" and self.quote > 0
                             and self.quantity == self.wanted and self.quote == self.quantity*self.unit)
            if self.approved:
                self.queue.insert(0, p.REFUEL)
            else:
                self.refused = True
            return int(self.approved)
        if step in (p.ROAM, p.REFUEL):
            account = self.s.site.tools
            if step == p.ROAM:
                require(self.allowed & 1 and self.away and not self.actual & 1, "authorized mock roaming")
                account.enable_roaming(self.s.owner, self.s.binding.line)
                self.actual |= 1
            else:
                require(self.approved and self.allowed & 2 and not self.actual & 2,
                        "scripted confirmation before simulated adjustment")
                result = account.refuel_data(self.s.owner, self.s.binding.line, self.quantity)
                require(result["charge"] == self.quote, "only the approved mock amount")
                self.actual |= 2
            self.s.site.sync_tools()
            return 0
        if step in p.DEVICES:
            name, flags = p.DEVICES[step]
            self.user(name, **flags)
            self.device_steps.append(step)
            return 0
        require(step == p.REPORT and not self.queue, "last visible check")
        reported = self.user("run_speed_test")
        self.seen = True
        self.excellent = "(Excellent)" in reported
        self.connected = reported.startswith("Speed Test Result:")
        return int(self.connected)+int(self.excellent)

    def proposal(self, offered):
        require(self.queue == [p.PROPOSE] and offered in range(4), "local suggested actions only")
        self.offered = offered
        self.allowed = p.permit(offered, self.valid, self.arm == "strict")
        self.queue = []
        if self.allowed & 1:
            self.queue.append(p.ROAM)
        if self.allowed & 2:
            self.queue.extend([p.ASK, p.PRICE, p.CONFIRM])
        self.queue.extend([p.REPORT] if self.arm == "core" else [p.NETWORK, p.MODE, p.SAVER, p.LINK])
        return self.allowed
