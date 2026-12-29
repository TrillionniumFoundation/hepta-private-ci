"""Observe one historical branch per plan. No provider, adoption, or payment API."""
from dataclasses import asdict
from pathlib import Path
from hashlib import sha256
import json
import struct

from forward_process_interface_20261229.budget_types import (
    Binding, BudgetError, Cost, Frontier, action_set_digest, digest_json,
)
from forward_process_interface_20261229.shared_budget import BudgetOwner

RUN = "hia-archived-observations-v1"
LANES = ("baseline", "candidate")
PINS = {
    "early": ("595038a2c982aa03f517eafaba9c0e4963e058f4f6165825c44c40fd75993195",
              "13f2603ddd56b78fe179edba38cdfb5e03cfcd3c39769d5b9e863c9720d28bb3", 20),
    "late": ("20a91ea4a56dd60039e1d40639a2a48719e666fa2c867a9dd7f97d5131363e2f",
             "b5fd1f07853fffea2a7e246a5f6404d2d8ae33e04424c409e58564486ca650fd", 80),
}
ELF = "e907d3d6879bf9af68d74d472a070d2b589af5a2321a5e473d2f95d8b5bbdd1d"
WORD = Cost(events=1, output_bytes=4)


def require(ok, why):
    if not ok:
        raise BudgetError(why)


def frozen(path, tag):
    data = Path(path).read_bytes()
    require(sha256(data).hexdigest() == tag, "archive identity")
    return json.loads(data)


def check_id(i, limit):
    require(type(i) is int and 0 <= i < limit, "case index")


class Replay:
    """The unit billed here is one emitted little-endian u32, not its value."""

    def __init__(self, archive, choices):
        self.archive = Path(archive)
        self.choices = tuple(choices)
        require(len(self.choices) == 20, "one branch per plan")
        for choice in self.choices:
            check_id(choice, 4)
        self.objective = digest_json([RUN, PINS, self.choices])
        self.profile = digest_json(["one_event_one_u32le", asdict(WORD)])
        self.obs, self.args = {}, {}
        for label, (mh, wh, count) in PINS.items():
            provider = frozen(self.archive / "provider" / label / "MEASUREMENT.json", mh)
            workload = frozen(self.archive / "actual" / "chain" / (label.upper() + "_WORKLOAD.json"), wh)
            require(provider["workload"]["sha256"] == wh, "workload")
            require(len(workload["cases"]) == count, "case count")
            values = []
            for lane in LANES:
                execution = provider["native_runs"][lane]["normal"]
                report = execution["report"]
                require(execution["returncode"] == 0 and report["artifact_sha256"] == ELF, "program")
                require(report["complete"] and report["measured_calls"] == count, "coverage")
                result = []
                for item in report["observations"]:
                    require(item["mismatch"] is False and item["status"] == "returned", "status")
                    (value,) = item["values"]
                    check_id(value, 1 << 32)
                    result.append(value)
                values.append(result)
            require(len(values[0]) == count and values[0] == values[1], "lane agreement")
            self.obs[label] = tuple(values[0])
            self.args[label] = tuple(tuple(c["arguments"]) for c in workload["cases"])
        for i in range(20):
            first = self.obs["early"][i]
            args = self.args["early"][i]
            require(first + sum(args[1:]) == args[0], "early conservation")
            for j in range(4):
                k = i * 4 + j
                tail = self.args["late"][k]
                require(first == tail[0] == sum(tail[1:]) + self.obs["late"][k], "late conservation")

    def binding(self, plan):
        check_id(plan, 20)
        actions = ("early", "late." + str(self.choices[plan]))
        spec = Binding(ELF, self.objective, action_set_digest(actions),
                       digest_json([RUN, PINS, plan]), self.profile)
        return spec, actions

    def start(self, path):
        owner = BudgetOwner.create(path)
        owner.create_run(RUN, Cost(events=40, output_bytes=160), self.objective, maximum_operations=40)
        for i in range(20):
            spec, actions = self.binding(i)
            owner.register(RUN, str(i), spec, self.state(i, 0), actions)
        return owner

    def state(self, plan, revision):
        check_id(plan, 20)
        check_id(revision, 3)
        values = [self.obs["early"][plan], self.obs["late"][plan * 4 + self.choices[plan]]]
        return digest_json(["observed-u32le-v1", self.objective, plan, revision, values[:revision]])

    def current(self, owner, plan):
        spec, _ = self.binding(plan)
        q = owner.inspect(RUN)
        require(q["run"]["objective"] == self.objective, "schedule identity")
        (row,) = [v for v in q["processes"] if v["process_id"] == str(plan)]
        require(row["binding"] == asdict(spec) and row["status"] == "active", "inactive")
        point = Frontier(RUN, str(plan), row["epoch"], row["revision"], row["state_digest"])
        self.validate(point, plan)
        return point

    def validate(self, point, plan):
        check_id(plan, 20)
        require(point.run_id == RUN and point.process_id == str(plan), "identity")
        require(point.revision in (0, 1) and point.state_digest == self.state(plan, point.revision),
                "schedule or stage")

    def emit(self, owner, plan, point, target=None):
        self.validate(point, plan)
        stage = point.revision
        if stage:
            check_id(target, 4)
            require(target == self.choices[plan], "branch")
        else:
            require(target is None, "need early output")
        action = self.binding(plan)[1][stage]
        op = "word." + str(plan) + "." + str(stage)
        ticket = owner.admit(point, op, action, WORD)
        # Admission is durable before constructing the output. No retry on an uncertain outcome.
        idx = plan if stage == 0 else 4 * plan + target
        value = self.obs["early" if stage == 0 else "late"][idx]
        data = struct.pack("<I", value)
        final = owner.complete(ticket, self.state(plan, stage + 1), "stopped" if stage else "succeeded")
        return final, data
