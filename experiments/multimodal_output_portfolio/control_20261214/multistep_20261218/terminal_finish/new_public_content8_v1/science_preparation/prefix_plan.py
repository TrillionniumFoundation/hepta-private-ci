"""One paid master prefix, three independent original FINISH branches."""
import time

import torch

from common import finite, save_npz, sha, write_json
from prefix_cursor import PrefixCursor, array_sha
from terminal_action import TerminalAction


class FieldCapture:
    """Observe one real original field; never cache or rerun it."""

    def __init__(self, cursor, meter, completed, label, arrays):
        self.cursor, self.meter, self.completed = cursor, meter, completed
        self.label, self.arrays = label, arrays
        self.record = {"label": label, "complete": False}
        self.velocity = None

    def __enter__(self):
        self.original = self.cursor.sampler._predict_velocity
        self.cursor.sampler._predict_velocity = self.observe
        return self

    def __exit__(self, *error):
        self.cursor.sampler._predict_velocity = self.original

    def observe(self, z, positions, u, model, y, y_null, z_cond=None):
        if self.velocity is not None:
            raise ValueError("A registered original Euler step has only one field")
        c, m, r = self.cursor, self.meter, self.record
        before = m.calls, self.completed(), m.macs
        tick, cpu = time.perf_counter(), time.process_time()
        r.update(input_sha256=array_sha(z), u=float(u), trace_offset=m.calls)
        try:
            velocity = self.original(z, positions, u, model, y, y_null, z_cond=z_cond)
        finally:
            r.update(entered_batch_nfe=m.calls - before[0],
                     completed_batch_nfe=self.completed() - before[1],
                     linear_mac=m.macs - before[2],
                     instrumented_wall_seconds=time.perf_counter() - tick,
                     instrumented_cpu_seconds=time.process_time() - cpu)
        if isinstance(velocity, torch.Tensor):
            self.arrays[self.label + "__velocity"] = velocity.detach().cpu().numpy().copy()
        finite(velocity, (8, 1, 768))
        self.velocity = velocity.detach().clone()
        r["velocity_sha256"] = array_sha(velocity)
        if array_sha(z) != r["input_sha256"]:
            raise AssertionError("The true field mutated its input")
        if (r["entered_batch_nfe"], r["completed_batch_nfe"], r["linear_mac"]) != (2, 2, 1097859072):
            raise AssertionError("Actual CFG field cost differs")
        alpha, sigma = c.sampler.scheduler.alpha_sigma(u.expand(8))
        raw_sha = array_sha(z * (alpha + sigma).reshape(8, 1, 1))
        clock = c.sampler.scheduler.denoising_state(u.expand(8)).tolist()
        for event, kind, context_sha in zip(
                m.trace[before[0]:m.calls], ("conditional", "unconditional_context_none"),
                (array_sha(c.context), None), strict=True):
            if (event["context"] != kind or event["raw_shape"] != [8, 1, 768]
                    or event["raw_sha256"] != raw_sha or event["time"] != clock
                    or event["class_labels"] != [0] * 8 or event["context_sha256"] != context_sha):
                raise AssertionError("The real field trace differs from the owned state")
        r["complete"] = True
        return velocity


def expected_euler(cursor, state, u, u_next, velocity):
    ac, sc = cursor.sampler.scheduler.alpha_sigma(u.expand(8))
    an, sn = cursor.sampler.scheduler.alpha_sigma(u_next.expand(8))
    return state + (an / (an + sn) - ac / (ac + sc)).reshape(8, 1, 1) * velocity


def run_tree(ctx, model, meter, completed, context, noise, binding, identity,
             output, arrays, endpoints, cases, receipts):
    c = PrefixCursor(model, ctx["space"], context, noise, binding, nfe_budget=16)
    master = {"path_id": identity, "complete": False, "steps": [], "nodes": []}
    receipts.append(master)
    entry = meter.calls, completed(), meter.macs
    checkpoint_dir = output / "acquisition_audit/checkpoints"
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    observation_dir = output / "policy_observations" / identity
    observation_dir.mkdir(parents=True, exist_ok=False)
    first_velocity_sha = None

    def checkpoint_and_finish(k):
        nonlocal first_velocity_sha
        if c.k != k:
            raise AssertionError("One master must reach this checkpoint without replay")
        checkpoint = checkpoint_dir / (identity + "_k" + str(k) + ".npz")
        checkpoint_receipt = c.save(checkpoint)
        master_events = [r["field"] for r in master["steps"]]
        prefix_entered = sum(r["entered_batch_nfe"] for r in master_events)
        prefix_completed = sum(r["completed_batch_nfe"] for r in master_events)
        if (prefix_entered, prefix_completed) != (2 * k, 2 * k):
            raise AssertionError("Checkpoint prefix cost must include only the one paid master")
        node = {
            "schema": "muni-new8-current-node-observation-v1", "path_id": identity,
            "snapshot_revision": {0: 0, 1: 1, 7: 2}[k], "node": k, "u": float(c.grid[k]),
            "shared_owner_begin_commit_executed": False,
            "snapshot_can_restore_spendable_owner_budget": False,
            "state_sha256": array_sha(c.state), "binding": c.binding,
            "prefix_entered_batch_nfe": prefix_entered,
            "prefix_completed_batch_nfe": prefix_completed,
            "total_path_cap": 16, "remaining_path_cap": 16 - 2 * k,
            "terminal_reserve": 2, "remaining_control_decisions": {0: 3, 1: 2, 7: 1}[k],
            "effective_eta_supplied_by_policy_state": True,
            "master_trace_ranges": [[r["trace_offset"], r["trace_offset"] + 2] for r in master_events],
        }
        node_path = observation_dir / ("node" + str(k) + ".npz")
        save_npz(ctx, node_path, {"state_x": c.state.detach().cpu().numpy().copy()})
        node["state_file_sha256"] = sha(node_path)
        write_json(observation_dir / ("node" + str(k) + ".json"), node)
        master["nodes"].append({"node": k, "checkpoint": checkpoint_receipt,
                                "observation_file": str(node_path.relative_to(output)),
                                "observation_sha256": node["state_file_sha256"]})
        branch = PrefixCursor(model, ctx["space"], context, noise, binding, nfe_budget=16)
        restore_before = meter.calls, completed(), meter.macs
        branch.restore(checkpoint, checkpoint_receipt["sha256"])
        if restore_before != (meter.calls, completed(), meter.macs):
            raise AssertionError("Restoring a paid prefix must not call the model")
        action = TerminalAction(branch, meter, completed, nfe_cap=2 * k + 2)
        label = identity + "__finish" + str(k)
        row = cases[label]
        row["status"] = "running"
        capture = FieldCapture(branch, meter, completed, label, arrays)
        row["field"] = capture.record
        before_state = branch.state.detach().clone()
        try:
            with capture:
                value = action.finish()
            expected = expected_euler(branch, before_state, branch.grid[k], branch.grid[25], capture.velocity)
            if array_sha(value) != array_sha(expected):
                raise AssertionError("Original FINISH differs from its exact source operations")
            arrays[label + "__accepted"] = value.unsqueeze(1).detach().cpu().numpy().copy()
            endpoints[label] = value.detach().cpu().numpy().copy()
            if sha(checkpoint) != checkpoint_receipt["sha256"]:
                raise AssertionError("A FINISH branch modified the preserved checkpoint bytes")
            c._validate()
            if array_sha(c.state) != node["state_sha256"]:
                raise AssertionError("A FINISH branch modified the continuing master")
            row.update(status="complete", source_float_operations_byte_equal=True,
                       inherited_prefix_reexecuted=False)
            if k == 0:
                first_velocity_sha = capture.record["velocity_sha256"]
        except BaseException:
            row["status"] = "failed"
            raise
        finally:
            row["execution"] = action.receipt

    try:
        checkpoint_and_finish(0)
        for k in range(7):
            label = identity + "__master" + str(k) + "_to" + str(k + 1)
            capture = FieldCapture(c, meter, completed, label, arrays)
            before_state = c.state.detach().clone()
            row = {"from_node": k, "to_node": k + 1, "field": capture.record, "complete": False}
            master["steps"].append(row)
            with capture:
                c.advance_to(k + 1)
            expected = expected_euler(c, before_state, c.grid[k], c.grid[k + 1], capture.velocity)
            if array_sha(c.state) != array_sha(expected):
                raise AssertionError("Master step differs from original source float operations")
            arrays[label + "__accepted"] = c.state.detach().cpu().numpy().copy()
            row.update(complete=True, accepted_sha256=array_sha(c.state), source_float_operations_byte_equal=True)
            if k == 0 and capture.record["velocity_sha256"] != first_velocity_sha:
                raise AssertionError("Same initial context/noise produced unequal first fields")
            if c.k in (1, 7):
                checkpoint_and_finish(c.k)
        if (meter.calls - entry[0], completed() - entry[1], meter.macs - entry[2]) != (20, 20, 10978590720):
            raise AssertionError("Shared tree must cost master14 + FINISH6, without prefix replay")
        master["complete"] = True
        return first_velocity_sha
    finally:
        master.update(actual_acquisition_batch_nfe=meter.calls - entry[0],
                      actual_completed_batch_nfe=completed() - entry[1],
                      actual_new_linear_mac=meter.macs - entry[2])
