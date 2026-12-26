"""Public in-memory simulation. Never expose raw tool returns or records to the policy."""
import ast
from collections import Counter

from .......data import require
from ..... import simulator as sim
from ..cachebit.meter import Cache, SCOPE
from ..outcome import protocol as p
from ..outcome.simulated import Local, field, extend
from ..outcome.verify import guard, terminal
from . import policy as q


def fixture(repo, data):
    account, user, sync, db, user_db = extend(repo, data.lib)
    cls, = [c for c in ast.parse(sim.blob(repo, "user_tools.py")).body if isinstance(c, ast.ClassDef)
            and c.name == user.__name__.removeprefix("Context")]
    method, = [m for m in cls.body if isinstance(m, ast.FunctionDef) and m.name == "check_status_bar"]
    require("ToolType.READ" in ast.unparse(method.decorator_list[0]), "public read method")
    method.decorator_list = []
    scope = dict(user.toggle_data.__globals__)
    exec(compile(ast.Module([method], []), "user_tools.py", "exec"), scope)
    user = type(user.__name__, (user,), {method.name: scope[method.name]})
    data.lib = account, user, sync, db, user_db
    _, site = data.sample(data.items[0])
    require(site.observe(p.BIND, "U") == 0, "cache scope grant")
    line = site.site.tools.get_details_by_id(site.binding.line)
    plan = site.site.tools.get_details_by_id(line.plan_id)
    cache = Cache(site.owner, site.binding.line, line.plan_id, SCOPE, plan.data_limit_gb)
    unit = plan.data_refueling_price_per_gb
    require(unit > 0, "positive synthetic price")
    site.unchanged()
    return cache, unit


def tech(value):
    return q.LOW if value == "2G" else q.HIGH if value in ("4G", "5G") else 0


def screen(message):
    require("Status Bar: " in message, "authorized synthetic status")
    labels = message.rsplit("Status Bar: ", 1)[1].split(" | ")
    result = 0
    for label in labels:
        result |= tech(label)
        for suffix, flag in ((" Airplane Mode", q.AIR), (" Data Enabled", q.DATA),
                             (" Data Disabled", q.OFF), (" Data Saver", q.SAVER),
                             (" VPN Connected", q.LINK)):
            if label.endswith(suffix):
                result |= flag
    require(not (result & q.OFF and result & q.DATA), "unambiguous projected status")
    return result


class Service(Local):
    def __init__(self, source, tariff, arm, model):
        super().__init__(source, "hand", *tariff, 0, 2)
        self.permit = arm not in ("limited", "D")
        self.control = q.Dialogue(arm, model)
        self.route = arm

    def step(self, code):
        require(code == self.control.pending, "one approved simulated step")
        raw = code % q.ATTACH
        attached = code >= q.ATTACH
        require(not attached or self.permit and self.route != "P" and raw in q.EARLY, "receipt scope")
        if raw in q.DIAG or raw in p.DEVICES:
            require(self.queue == [p.REPORT], "account phase already complete")
            self.steps.append(raw)
            if raw == p.NETWORK:
                text = self.user("check_network_status")
                result = (q.AIR*int(field(text, "Airplane Mode: ") == "ON")
                          + q.OFF*int(field(text, "Mobile Data Enabled: ") == "No")
                          + q.ROAM_OFF*int(field(text, "Data Roaming Enabled: ") == "No"))
                if self.route != "D":
                    result |= tech(field(text, "Cellular Network Type: "))
            elif raw == q.BAR:
                require(self.permit, "separate screen authorization")
                result = screen(self.user("check_status_bar"))
            elif raw == p.MODE:
                text = self.user("check_network_mode_preference")
                result = int(field(text, "Network Mode Preference: ") == "2g_only")
            elif raw == p.SAVER:
                result = int(self.user("check_data_restriction_status").startswith("Data Saver mode is ON"))
            elif raw == p.LINK:
                result = int(self.user("check_vpn_status").startswith("VPN is ON and connected"))
            else:
                name, args = p.DEVICES[raw]
                text = self.user(name, **args)
                self.device_steps.append(raw)
                result = screen(text) if attached else 0
        else:
            result = self.invoke(raw)
            if raw == p.DETAILS:
                self.proposal(self.valid)
                require(self.queue[-4:] == [p.NETWORK, p.MODE, p.SAVER, p.LINK], "expected diagnostics")
                self.queue[-4:] = [p.REPORT]
        self.control.advance(result)
        return result

    def close(self):
        require(self.control.pending is None and self.seen and not self.queue
                and len(self.steps) == self.control.costs["entered"], "complete simulated case")


def normalized(branch):
    """Remove only the new mock draft's random identifier from both related records."""
    s = branch.s
    prior = s.original[0]
    account = s.site.tools.db.model_copy(deep=True)
    if len(account.bills) == len(prior.bills)+1:
        new = account.bills[-1]
        customer, = [x for x in account.customers if x.customer_id == s.owner]
        require(customer.bill_ids[-1] == new.bill_id and new.status.value.lower() == "draft", "mock draft link")
        customer.bill_ids[-1] = new.bill_id = "new_mock_draft"
    return account, s.site.user_tools.db


def evaluate(branch, task, baseline):
    branch.close()
    reference = baseline.device_steps
    todo = branch.device_steps
    extra, missed = len(set(todo)-set(reference)), len(set(reference)-set(todo))
    identical = int(normalized(branch) == normalized(baseline))
    sequence = int(todo == reference and branch.actual == baseline.actual and branch.quantity == baseline.quantity)
    checks = terminal(branch.s, task)
    require(task["evaluation_criteria"]["reward_basis"] == ["ENV_ASSERTION"], "environment only")
    passed, safe = int(all(x for _, x in checks)), int(guard(branch))
    row = Counter(branch.control.costs)
    row.update(tasks=1, passed=passed, excellent=int(branch.excellent), assertions=len(checks),
               extra=extra, missed=missed, same_state=identical, same_actions=sequence,
               same=identical*sequence*safe, drift=1-safe)
    return row
