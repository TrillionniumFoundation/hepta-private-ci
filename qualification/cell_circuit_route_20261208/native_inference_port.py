"""Actual numerical Circuit calls for the frozen semantic experiment.

This port does not confer original-owner, publication or effect authority. Each
call records and recovers an actual native parent/child Circuit before returning
the action logits. The public tool controller separately owns tool execution.
"""

import copy
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import time

Q = 1 << 24


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"


def action_contract_schema(actions, native_route_rule="minimum_margin", minimum_margin_q24=1):
    """Bind separate expert-routing and child-action rules to the native schema."""
    actions = tuple(actions)
    if (not actions or any(type(action) is not str or not action for action in actions)
            or len(actions) != len(set(actions))):
        raise ValueError("unique nonempty action labels are required")
    if (native_route_rule not in ("minimum_margin", "first_maximum")
            or type(minimum_margin_q24) is not int
            or (native_route_rule == "first_maximum" and minimum_margin_q24 != 0)
            or (native_route_rule == "minimum_margin" and minimum_margin_q24 < 1)):
        raise ValueError("invalid native route rule or margin")
    return canonical({"schema": "hepta.native.cell-action-contract.v2",
                      "ordered_actions": actions,
                      "native_route_rule": {"selection": native_route_rule,
                                            "minimum_margin_q24": minimum_margin_q24,
                                            "uncertainty": "native_router_U"},
                      "semantic_action_rule": {"selection": "strict_unique_maximum",
                                               "uncertainty": "native_child_U"}}).rstrip("\n")


def write_new(path, value):
    with Path(path).open("x") as stream:
        stream.write(canonical(value))
        stream.flush()
        os.fsync(stream.fileno())


def strict_action(logits, uncertainty_abstain, actions):
    if uncertainty_abstain:
        return None
    best = max(logits)
    winners = [index for index, value in enumerate(logits) if value == best]
    return actions[winners[0]] if len(winners) == 1 else None


class NativeInferencePort:
    def __init__(self, binary, expected_binary_sha256, profile, output, actions):
        self.binary = Path(binary).absolute()
        self.profile = copy.deepcopy(profile)
        self.output = Path(output).absolute()
        self.actions = tuple(actions)
        if self.profile.get("profile") != "hepta.native.cell-circuit.v2" or self.profile.get("cases"):
            raise ValueError("a v2 frozen profile with no prefilled cases is required")
        if "selection_rule" not in self.profile:
            native_rule = "minimum_margin"
        elif self.profile["selection_rule"] == "first_maximum":
            native_rule = "first_maximum"
        else:
            raise ValueError("unknown native route selection rule")
        expected_schema = action_contract_schema(
            self.actions, native_rule, self.profile.get("minimum_margin_q24"))
        if self.profile.get("output_schema") != expected_schema:
            raise ValueError("ordered actions or native route differ from the native output schema")
        if any(branch["head"]["action_width"] != len(self.actions) for branch in profile["branches"]):
            raise ValueError("action contract and actual head width differ")
        self._frozen_profile = canonical(self.profile)
        self._frozen_actions = self.actions
        self.binary_version = self._version()
        start = time.perf_counter_ns()
        hasher = hashlib.sha256()
        with self.binary.open("rb") as stream:
            for block in iter(lambda: stream.read(1 << 20), b""):
                hasher.update(block)
        if self._version() != self.binary_version or hasher.hexdigest() != expected_binary_sha256:
            raise ValueError("native executable changed or has the wrong digest")
        self.output.mkdir(parents=True, exist_ok=False)
        write_new(self.output / "PORT_FREEZE.json", {
            "profile": self.profile, "profile_sha256": hashlib.sha256(canonical(self.profile).encode()).hexdigest(),
            "binary": str(self.binary), "binary_sha256": expected_binary_sha256,
            "binary_verification_wall_ns": time.perf_counter_ns() - start,
            "actions": self.actions, "action_rule": "strict_unique_maximum_and_native_U",
            "production_authority_claimed": False, "fresh_encoder_forwards": 0,
        })
        self.sequence = 0
        self.requests = set()

    def _version(self):
        value = self.binary.lstat()
        if not stat.S_ISREG(value.st_mode):
            raise ValueError("native executable must be a regular file")
        return (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns)

    def evaluate(self, features_q24, request_id):
        if canonical(self.profile) != self._frozen_profile or self.actions != self._frozen_actions:
            raise ValueError("frozen semantic contract changed before dispatch")
        features = list(features_q24)
        if (not isinstance(request_id, str) or request_id in self.requests
                or len(features) != self.profile["router"]["input_width"]
                or any(type(value) is not int or abs(value) > Q for value in features)):
            raise ValueError("invalid or duplicate exact semantic input")
        if self._version() != self.binary_version:
            raise ValueError("native executable version changed")
        self.requests.add(request_id)
        index = self.sequence
        self.sequence += 1
        root = self.output / f"call-{index:06d}"
        root.mkdir(exist_ok=False)
        value = copy.deepcopy(self.profile)
        value["cases"] = [{"request_id": request_id, "features_q24": features}]
        profile = root / "profile.json"
        write_new(profile, value)
        started = time.perf_counter_ns()
        processes = []
        result = {"sequence": index, "request_id": request_id, "status": "started",
                  "profile_sha256": hashlib.sha256(profile.read_bytes()).hexdigest(),
                  "production_authority_claimed": False}
        try:
            for phase in ("prepare", "resume"):
                command = [str(self.binary), phase, str(profile), str(root / "native")]
                before = os.times()
                clock = time.perf_counter_ns()
                with (root / (phase + ".stdout")).open("xb") as out, (root / (phase + ".stderr")).open("xb") as err:
                    try:
                        process = subprocess.run(command, stdout=out, stderr=err, timeout=120)
                    except subprocess.TimeoutExpired:
                        processes.append({"phase": phase, "command": command, "exit": None,
                            "timed_out": True, "wall_ns": time.perf_counter_ns() - clock,
                            "children_cpu_seconds": None})
                        write_new(root / (phase + ".process.json"), processes[-1])
                        raise
                after = os.times()
                processes.append({"phase": phase, "command": command, "exit": process.returncode,
                    "wall_ns": time.perf_counter_ns() - clock,
                    "children_cpu_seconds": after.children_user + after.children_system
                        - before.children_user - before.children_system})
                write_new(root / (phase + ".process.json"), processes[-1])
                if process.returncode:
                    raise RuntimeError(f"native {phase} failed; original logs and incomplete state retained at {root}")
            rows = [json.loads(line) for line in (root / "native/resume.jsonl").read_text().splitlines()]
            if len(rows) != 1 or not rows[0]["recovered_exact_decision"]:
                raise ValueError("native completion count or binding changed")
            row = rows[0]
            selected = [i for i, branch in enumerate(self.profile["branches"])
                        if branch["edge_id"] == row["selected_edge"]]
            if row["child_evaluations"] == 0:
                if selected or row["selected_edge"] != self.profile["abstain_edge"]:
                    raise ValueError("invalid actual abstention edge")
                logits, action, chosen = None, None, None
            elif row["child_evaluations"] == 1 and len(selected) == 1:
                chosen = selected[0]
                head = self.profile["branches"][chosen]["head"]
                logits = row["child_logits_q24"]
                if (row["child_head_digest"] != head["expected_head_digest"]
                        or row["child_cell_id"] != head["cell_id"]
                        or len(logits) != len(self.actions)):
                    raise ValueError("native completion refers to a different head")
                action = strict_action(logits, row["child_abstain"], self.actions)
            else:
                raise ValueError("unexpected actual child evaluation count")
            if self._version() != self.binary_version:
                raise ValueError("native executable changed during actual execution")
            result.update(status="completed", selected_index=chosen, action=action,
                          logits_q24=logits, native=row, semantic_abstain=action is None)
            return result
        except Exception as error:
            result.update(status="failed", error_type=type(error).__name__, error=str(error))
            raise
        finally:
            result.update(wall_ns=time.perf_counter_ns() - started, processes=processes)
            write_new(root / "CALL_RESULT.json", result)
            with (self.output / "CALLS.jsonl").open("a") as stream:
                stream.write(canonical(result))
                stream.flush()
                os.fsync(stream.fileno())
