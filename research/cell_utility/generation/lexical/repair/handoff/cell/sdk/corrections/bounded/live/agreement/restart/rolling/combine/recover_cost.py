"""Bound the additional request and returned payload for a single interrupted final receipt."""
from .summary import read
from ...durable import WIDTH
from ...engine import REPORT


def proposal(count):
    return 6+count+(3*count+7)//8


def results(count):
    return 7+(1+(7**count-1).bit_length()+7)//8


def end():
    return 6+REPORT.size


def exposure(data):
    exposure = {}
    for key, summary in data.items():
        old, new = summary["separate"], summary["combined"]
        assert old["sender"]["acks"] == new["sender"]["acks"]
        commands = sum(v["count"] for name, v in new["groups"].items() if name[1] != "0")
        early = new["groups"]["M2"]["count"]
        rpcs = new["reader"]["transactions"]
        assert rpcs == commands+early
        nominal = new["sender"]["acks"]+5*rpcs
        total = nominal-8*early
        saved = summary["saved"]["db_wchar"]
        exposure[key] = dict(transmitted=nominal, commands=commands, first_of_two=early,
                             single_retry_bound=total, bytes_per_retry_byte=saved/total)
    return dict(largest_single=dict(proposal=proposal(65535), feedback=results(65535*WIDTH), end=end()),
                service=exposure)


if __name__ == "__main__":
    import json
    print(json.dumps(exposure(read("summary.json")), sort_keys=True, indent=2))
