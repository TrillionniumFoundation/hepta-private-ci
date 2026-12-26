"""Run one scripted conversation, inspecting unrelated state only on the audit side."""
from dataclasses import dataclass
from typing import Optional

from ....data import require
from ..fit import HEALTHY
from ..simulator import READS,boolean
from .policy import FIVE,plan,recovery,cautious


def protected(user):
    """Allow just the active faults, their derived connection state and temporary reset."""
    data = user.world.user_tools.db.model_dump()
    device = data["device"]
    for key in ("airplane_mode","sim_card_missing","data_enabled","network_mode_preference",
                "wifi_calling_enabled","network_connection_status","network_signal_strength",
                "network_technology_connected"):
        device.pop(key)
    settings = device["active_apn_settings"]
    settings.pop("mmsc_url")
    settings.pop("reset_at_reboot")
    permissions = device["app_statuses"]["messaging"]["permissions"]
    permissions.pop("sms")
    permissions.pop("storage")
    return data


def reply(user,g):
    """Exactly one public inquiry on the mock. No free inquiries to other groups."""
    require(g in FIVE,"public question")
    if g==4:
        out = user._call(READS[g],app_name="messaging")
        if "has permission for: " in out:
            values = out.split("has permission for: ")[1].rstrip(".").split(", ")
        else:
            require("currently has no permissions granted" in out,"permission answer")
            values = []
        return ("sms" in values,"storage" in values)
    out = user._call(READS[g])
    def field(key):
        [value] = [s[len(key):] for s in out.splitlines() if s.startswith(key)]
        return value
    if g==0:
        return (boolean(field("Airplane Mode: "),"ON","OFF"),
                boolean(field("SIM Card Status: "),"active","missing"),
                boolean(field("Mobile Data Enabled: "),"Yes","No"))
    if g==1:
        return (field("Network Mode Preference: ")=="2g_only",)
    if g==2:
        return (boolean(out,"Wi-Fi Calling is currently turned ON.",
                        "Wi-Fi Calling is currently turned OFF."),)
    return (field("MMSC URL (for picture messages): ")!="Not Set",)


@dataclass(frozen=True)
class Row:
    passed: bool
    questions: int
    writes: int
    checks: int
    first: tuple
    retried: tuple
    pending_before: bool
    audits: int
    differences: tuple

    @property
    def calls(self):
        return self.questions+self.writes+self.checks


def run(initial,model,groups=FIVE,skip:Optional[int]=None,strategy=None,reference=None):
    """Both the omission index and oracle state are kept outside the policy."""
    user = initial.copy()
    frame = protected(user)
    account = user.world.tools.db.model_dump()
    questions = checks = audits = 0

    def guard():
        nonlocal audits
        require(protected(user)==frame and user.world.tools.db.model_dump()==account,
                "unrelated device or account state changed")
        audits += 1

    def ask(g):
        nonlocal questions
        questions += 1
        answer = reply(user,g)
        guard()
        return answer

    def check():
        nonlocal checks
        checks += 1
        ok = user.available()
        guard()
        return ok

    if groups in ("adaptive","adaptive_permissions"):
        replies = cautious(ask,groups=="adaptive_permissions")
    else:
        replies = {g:ask(g) for g in groups}
    sent = plan(model,replies)
    require(skip is None or (groups==FIVE and 0<=skip<len(sent)),"single omission")
    for i,a in enumerate(sent):
        if i!=skip:
            user.request(a)
        guard()
    reported = check()
    pending = user.world.user_tools.device.active_apn_settings.reset_at_reboot
    again = ()
    if not reported and strategy is not None:
        stream = recovery(model,sent,strategy)
        try:
            group = next(stream)
            while True:
                group = stream.send(ask(group))
        except StopIteration as result:
            again = result.value
        for a in again:
            user.request(a)
            guard()
        reported = check()
    result = user.terminal()
    guard()
    require(result==reported,"terminal assertion")
    require(not user.world.user_tools.device.active_apn_settings.reset_at_reboot,
            "unresolved pending state")
    before = initial.copy().read()
    after = user.copy().read()
    require(not any(a==c and b!=c for a,b,c in zip(before,after,HEALTHY)),
            "initially healthy setting worsened")
    differences = ()
    if reference is not None and user.world.user_tools.db!=reference.world.user_tools.db:
        out = user.world.user_tools.db.model_dump()
        expected = reference.world.user_tools.db.model_dump()
        require(out["surroundings"]==expected["surroundings"],"changed surroundings")
        differences = tuple(k for k,v in out["device"].items() if v!=expected["device"][k])
        require(bool(differences),"unclassified state difference")
    row = Row(result,questions,len(sent)+len(again),checks,sent,again,pending,audits,differences)
    require(audits==1+row.calls,"stepwise guard")
    return row,user
