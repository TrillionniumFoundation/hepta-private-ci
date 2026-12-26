"""Approved mock only. No general action names, values or arbitrary arguments on the pipe."""
from ..observation.model import BIND, DETAILS

LOCATION, NETWORK, MODE, SAVER, LINK = range(21, 26)
ASK, PRICE, CONFIRM, ROAM, REFUEL = range(31, 36)
AIR, DATA, FAST, AWAY, UNSAVE, NORMAL = range(41, 47)
REPORT, PROPOSE, SEAL = 51, 61, 62
ARMS = ("ur", "raw", "R", "U", "joint", "none", "hand", "both", "strict", "core",
        "device", "one", "decline", "deny")
DEVICES = {
    AIR: ("toggle_airplane_mode", {}),
    DATA: ("toggle_data", {}),
    FAST: ("set_network_mode_preference", {"mode": "4g_5g_preferred"}),
    AWAY: ("toggle_roaming", {}),
    UNSAVE: ("toggle_data_saver_mode", {}),
    NORMAL: ("disconnect_vpn", {}),
}
N = 64


def kind(arm):
    return dict(strict="none", core="ur", one="ur", decline="ur").get(arm, arm)


def permit(proposal, valid, strict):
    if strict and proposal & ~valid:
        return 0
    return proposal & valid


def needed(away, u, roaming):
    return int(away and not roaming)+2*int(u)


def decide(learner, arm, x, away):
    k = kind(arm)
    if k == "hand":
        return needed(away, x & 1, x & 2)
    if k in ("both", "device"):
        return 3 if k == "both" else 0
    return learner.receive(k, 2, x)[0][0]


def actions(away, values):
    bits = values[NETWORK]
    tests = (bool(bits & 1), bool(bits & 2), bool(values[MODE]),
             away and bool(bits & 4), bool(values[SAVER]), bool(values[LINK]))
    return [k for k, enable in zip(DEVICES, tests, strict=True) if enable]
