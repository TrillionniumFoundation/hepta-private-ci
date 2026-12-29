"""Two-date host for the exact HIA remaining(u32, u32, u32, u32, u32) guard."""
from dataclasses import dataclass
import ctypes
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

PLAN = "6ef31ab897c0577f92c10a382979ccd24f5c1811"
SOURCE = "f9dbaff15d13782ca18761edc581920355f1962ba8c1bec92d3b2f0fcffa4558"
CORE = "539c1904f8a2046d9e8e0ad835743e962fe8d67df19ced2d6d6fba64028738be"
WORK = "cb65e264efd4717793acb4ffb0cdc3cc0f7f55d7e7ab10280e0fd951d27938b3"
MAP = "e53f6e40909f68326c1d9c6926ec0391fa09564c5881ab75030ff3bb6ae754d3"
TOOL = "f33d8da316de8fdf27b504371f1a5310997ff548"
MAX = 4294967295
MODES = (0, 4, 32, 55, 59)
LEVELS = (1, 12, 24, MAX)


def require(ok, label):
    if not ok:
        raise ValueError(label)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def arguments(values):
    require(type(values) is tuple and len(values) == 5 and
            all(type(v) is int and 0 <= v <= MAX for v in values), "u32 vector")
    require(sum(values[1:]) <= values[0], "over budget")


@dataclass(frozen=True)
class Balance:
    units: int
    spent: tuple
    returned: int

    def __post_init__(self):
        arguments((self.units, *self.spent))
        require(type(self.returned) is int and self.returned+sum(self.spent) == self.units,
                "parent conservation")


class Guard:
    def __init__(self, path, pin):
        require(digest(path) == pin, "native image")
        self.image = ctypes.CDLL(str(path.resolve()))
        self.fn = self.image.remaining
        self.fn.argtypes = (ctypes.c_uint32,)*5
        self.fn.restype = ctypes.c_uint32

    def __call__(self, *values):
        arguments(values)
        return self.fn(*values)


def early(fn, budget, charges):
    require(type(charges) is tuple, "early tuple")
    arguments((budget, *charges))
    observed = fn(budget, *charges)
    return Balance(budget, charges, observed)


def late(fn, parent, charges):
    require(type(parent) is Balance and type(charges) is tuple, "late types")
    arguments((parent.returned, *charges))
    observed = fn(parent.returned, *charges)
    return Balance(parent.returned, charges, observed)


def route(fn, budget, first, choices):
    require(type(choices) is tuple and len(choices) == 4, "exactly four alternatives")
    parent = early(fn, budget, first)
    return parent, reveal(fn, parent, choices)


def reveal(fn, parent, choices):
    require(type(choices) is tuple and len(choices) == 4, "alternatives")
    return tuple(late(fn, parent, x) for x in choices)


class Observer:
    def __init__(self, fn):
        self.fn = fn
        self.events = []

    def __call__(self, *args):
        result = self.fn(*args)
        self.events.append([*args, result])
        return result


def build(repo, source, dest):
    require(digest(source) == SOURCE, "unchanged HIA source")
    require(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip() == TOOL, "revision")
    require(not subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=repo),
            "checkout")
    sys.path.insert(0, str(repo))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import build_program_machine
    from hepta.elf_shared_abi import inspect_owned_shared_elf
    dest.mkdir(mode=0o700)
    hashes, build_info = [], []
    for j in range(2):
        core = assemble_program(source.read_bytes())
        require(core.sha256 == CORE, "core identity")
        path = dest/("remaining"+str(j)+".so")
        report = build_program_machine(core.as_dict(), path)
        require(report["ok"] and report["status"] == "native_emitted_not_executed"
                and report["profile"] == "hepta.hia.program.direct-linux-x86_64.v1", "direct generation")
        inspect_owned_shared_elf(path.read_bytes(), ("remaining",))
        hashes.append(digest(path))
        build_info.append({k: v for k,v in report.items() if k.endswith("sha256") and type(v) is str})
    require(len(set(hashes)) == 1 and build_info[0] == build_info[1], "reproducible build")
    return Guard(path, hashes[0]), dict(images=hashes, identities=build_info, source=SOURCE, core=CORE, tool=TOOL)


def cases(source, index):
    require(digest(source) == WORK and digest(index) == MAP, "workload identifiers")
    data, groups = (json.loads(p.read_bytes()) for p in (source, index))
    require(data["schema"] == "hepta.hia.agent.workload.v1" and len(data["cases"]) == 100, "schema")
    require([(m["policy_index"], m["units"]) for m in groups] == [(a,b) for a in MODES for b in LEVELS], "plan")
    for j, row in enumerate(groups):
        require(row["case_start"] == j*5 and row["case_count"] == 5, "slice")
        subset = data["cases"][5*j:5*j+5]
        require(all(c["function"] == "remaining" for c in subset), "entry")
        yield row, subset


def inputs(batch):
    # No late budget, expected result, policy index or mapped balance in the host request.
    return (batch[0]["arguments"][0], tuple(batch[0]["arguments"][1:]),
            tuple(tuple(c["arguments"][1:]) for c in batch[1:]))


def compare(events, group, batch):
    require(len(events) == 5 and events[0][0] == group["units"], "count and initial money")
    for i, (ev, case) in enumerate(zip(events, batch, strict=True)):
        arguments(tuple(ev[:5]))
        require(ev[:5] == case["arguments"] and (i == 0 or ev[0] == events[0][-1]), "actual argument")
        require(ev[-1]+sum(ev[1:5]) == ev[0] and case["expected"] == {"status":"returned", "values":[ev[-1]]},
                "conservation or reference")
    require([e[-1] for e in events] == [group["early_returned_carry"], *group["late_returned"]], "case map")


def replay(fn, source, index):
    records = []
    for group, batch in cases(source, index):
        trace = Observer(fn)
        before, later = route(trace, *inputs(batch))
        require(all(x.units == before.returned for x in later), "parent")
        compare(trace.events, group, batch)
        records.append(dict(policy=group["policy_index"], units=group["units"], events=trace.events))
    return records
