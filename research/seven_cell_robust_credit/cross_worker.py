"""Execute one isolated arm, save full traces and audit the closed-loop trajectory."""
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np

from cross_inputs import FOLDER, HERE, SEEDS, check, freeze, plant, scenarios, settings
from cross_plan import Controller, STEPS
from tools.hcsn.foundation_20261227.budget_controller import BudgetAwareController, PacedPDController
from tools.hcsn.foundation_20261227.cell_task import KnownController, StemController
from tools.hcsn.foundation_20261227.compact import CompactProgrammableStem


ARMS = ("zero", "observed_pd", "paced_pd", "parent_compact", "budget_constant_horizon",
        "hold", "mean", "split")


def policy(arm, base, protocol):
    if arm == "budget_constant_horizon":
        obj = BudgetAwareController(base,FOLDER/"budget_controller_checkpoint")
        check(obj.model_digest == "808f638bdf8d3dea30753b24e76c85bd3f841a44f20e3ac3282a1ac75a314e95")
        return obj
    if arm == "parent_compact":
        return StemController(base,False)
    if arm == "paced_pd":
        return PacedPDController(protocol)
    check(arm in ("zero","observed_pd"))
    return KnownController(arm,protocol)


def batch_rollout(cases, base, rule, protocol):
    # Scalar original observation, budget and physics. Only independent row
    # arithmetic within the controller is vectorized.
    controller = Controller(base,rule)
    n = len(cases)
    positions = [[s.initial_position] for s in cases]
    velocities = [s.initial_velocity for s in cases]
    balances = [.9]*n
    records = np.empty((n,64,19))
    for t in range(64):
        public = np.array([plant.observe(s,positions[i],t,balances[i],protocol)[0]
                           for i,s in enumerate(cases)])
        command, features = controller.propose(public)
        records[:,t,:4] = public
        records[:,t,4] = command
        records[:,t,5:] = features
        for i,s in enumerate(cases):
            applied,balances[i],_ = plant.apply_budget(float(command[i]),balances[i],.1)
            x,v = plant.plant_step(positions[i][-1],velocities[i],applied,
                                     float(s.forces[t]),protocol["plant"])
            velocities[i] = v
            positions[i].append(x)
    return records


class Replay:
    def __init__(self, trace):
        self.trace = trace
        self.i = 0

    def __call__(self, public):
        record = self.trace[self.i]
        self.i += 1
        check(tuple(record[:4]) == public)
        return float(record[4]), dict(features=record[5:])


def run(arm, directory, smoke):
    check(arm in ARMS)
    protocol = settings()
    check(json.loads((HERE/"cross_freeze.json").read_bytes()) == freeze())
    directory.mkdir()
    seeds = (84269999,) if smoke else SEEDS
    use_plan = arm in ("split","hold","mean")
    base = None
    if use_plan or arm in ("budget_constant_horizon","parent_compact"):
        base = CompactProgrammableStem(FOLDER/"compact_checkpoint")
        check(base.model_digest == "808929563a9cc54d93ab5ede87079a8736955b28c597111f649d37c5488165cc")
    rows, maximum, elapsed = [], 0., 0
    digest = hashlib.sha256()
    try:
        for seed in seeds:
            cases = list(scenarios(protocol,(seed,)))
            start = time.process_time_ns()
            if use_plan:
                records = batch_rollout(cases,base,arm,protocol)
                elapsed += time.process_time_ns()-start
            archives = []
            for i,item in enumerate(cases):
                start = time.process_time_ns()
                obj = Replay(records[i]) if use_plan else policy(arm,base,protocol)
                try:
                    metric,arrays = plant.run_scenario(item,obj,protocol)
                finally:
                    if arm == "budget_constant_horizon":
                        obj.close()
                if not use_plan:
                    elapsed += time.process_time_ns()-start
                audit = plant.audit_trace(item,arrays,protocol)
                maximum = max(maximum,audit["maximum_absolute_error"])
                check(audit["all_passed"] and metric["completed_steps"] == 64)
                archive = np.column_stack((arrays["trace"],arrays["features"],
                                           arrays["feature_present"].astype(float)))
                digest.update(archive.astype("<f8").tobytes())
                archives.append(archive)
                rows.append([seed,i,metric["total_task_cost"],metric["tracking_mse"],
                             metric["impulse_fraction"],metric["safety_cost"],
                             metric["sensor_saturation_steps"],item.identity()])
            # Same disturbances and the same target prefix must imply the
            # same action and observation stream, including for batched plans.
            for i in range(0,len(cases),4):
                for a,b,ticks in [(i,i+1,32),(i+2,i+3,1)]:
                    check(np.array_equal(archives[a][:ticks],archives[b][:ticks]))
            with (directory/f"{seed}.npy").open("xb") as stream:
                np.save(stream,np.stack(archives),allow_pickle=False)
    finally:
        if base is not None:
            base.reader.close()
    result = dict(arm=arm,steps=len(rows)*64,max_error=maximum,
                  archived_sha256=digest.hexdigest(),rollout_cpu_ns=elapsed,
                  planner_iterations=STEPS if use_plan else 0,rows=rows)
    with (directory/"report.json").open("x") as stream:
        json.dump(result,stream,separators=(",",":"),allow_nan=False)
    print(arm,len(rows),maximum,digest.hexdigest(),flush=True)


if __name__ == "__main__":
    _,arm,output,mode = sys.argv
    check(mode in ("smoke","frozen"))
    run(arm,Path(output),mode == "smoke")
