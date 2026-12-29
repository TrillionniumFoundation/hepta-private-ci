"""Trusted finite research dispatcher; the existing owner reserves every action."""
from dataclasses import asdict
from pathlib import Path
import time

from experiments.multimodal_output_portfolio.forward_process_interface_20261229.budget_types import (
    Binding, Cost, action_set_digest)
from experiments.multimodal_output_portfolio.forward_process_interface_20261229.shared_budget import BudgetOwner
from owner_bridge import OwnerProcess
from state_codec import tree_digest

from baselines import BASELINE_NAMES, choose
from contract import (AXES, CLEANUP_TICKS, HORIZON, INPUT_MANIFEST_SHA256, KINDS,
    MAXIMUM_OWNER_OPERATIONS, MAX_PROGRESS, MODEL_GENERATION, NATIVE_MAX_OPERATIONS,
    NATIVE_OPERATION_TICKS, NEXT_COST, SETUP_TICKS, canonical, cleanup_operations,
    cost_schema, digest, legal_actions, limits, objective, slot_fee_ticks, terminal_loss_ticks)
from native_codec import action_rows
from native_runner import write
from phase_graph import build, find_state
from runtime_checks import observe, physical_step, purity_mark, require_pure

CONTROL_ACTIONS = ("setup", "dispatch", "close")


class ControllerRun:
    def __init__(self, store, inputs, meter, mac_budget, policy, run_id,
                 private_directory, public_directory, source_digest, native):
        if policy not in ("native_ndu", *BASELINE_NAMES):
            raise ValueError("undeclared deployment policy")
        if store.generation != MODEL_GENERATION or store.manifest_sha256 != INPUT_MANIFEST_SHA256:
            raise ValueError("model generation or raw request identity differs from frozen profile")
        self.store, self.inputs, self.meter = store, inputs, meter
        self.budget, self.policy, self.run_id = mac_budget, policy, run_id
        self.public, self.private = Path(public_directory), Path(private_directory)
        self.public.mkdir(mode=0o700, exist_ok=False)
        self.private.mkdir(mode=0o700, exist_ok=False)
        self.native, self.source_digest = native, source_digest
        self.owner = BudgetOwner.create(self.private/"owner.sqlite")
        self.objective = digest(objective(mac_budget))
        self.owner.create_run(run_id, Cost(**dict(zip(AXES,limits(mac_budget)))), self.objective,
                              maximum_operations=MAXIMUM_OWNER_OPERATIONS)
        self.processes = {}
        for kind in KINDS:
            adapter, binding = store.adapter(kind,tree_digest(inputs[kind]),self.objective)
            self.processes[kind] = OwnerProcess.register(self.owner,run_id,kind,adapter,binding)
        self.binding = Binding(store.generation,self.objective,action_set_digest(CONTROL_ACTIONS),
            digest(dict(input_manifest=store.manifest_sha256,controller_source=source_digest,policy=policy,
                        native_binary_sha256=native.expected,abstract_graph_contract=self.objective)),
            digest(dict(physical_reservation=[0,0,0,0],declared_pricing=cost_schema(),
                        native_work_cap=NATIVE_MAX_OPERATIONS)))
        self.control_state = dict(schema="hepta.completion-controller-state.v1", phase="NEW",
            slot=0, progress=[0,0,0], policy=policy, objective_digest=self.objective,
            controller_source=source_digest, model_generation=store.generation)
        self.frontier = self.owner.register(run_id,"controller",self.binding,digest(self.control_state),CONTROL_ACTIONS)
        self.pending = None
        self.graph = self.solution = self.native_receipt = None
        self.work = 0 if policy != "native_ndu" else None
        self.setup_fee = SETUP_TICKS + (NATIVE_MAX_OPERATIONS if self.work is None else 0)
        self.slots, self.cleanup, self.emissions = [], [], {kind:[] for kind in KINDS}
        self.progress = (0,0,0)
        self.graph_seconds = self.setup_seconds = 0.0

    def _admit(self, action, operation_id):
        if self.pending is not None or digest(self.control_state) != self.frontier.state_digest:
            raise ValueError("controller cannot overlap or repeat a pending decision")
        self.pending = self.owner.admit(self.frontier,operation_id,action,Cost(0,0,0,0))

    def _complete(self, new_state, outcome="succeeded"):
        if self.pending is None:
            raise ValueError("controller completion lacks admission")
        completed = self.owner.complete(self.pending,digest(new_state),outcome)
        self.control_state, self.frontier, self.pending = new_state, completed, None

    def setup(self):
        self._admit("setup","controller:setup")
        began = time.perf_counter()
        before = purity_mark(self.store,self.inputs,self.processes,self.meter)
        started_graph = time.perf_counter()
        self.graph = build(self.budget)
        self.graph_seconds = time.perf_counter()-started_graph
        if self.policy == "native_ndu":
            write(self.public/"GRAPH.json",canonical(self.graph)+b"\n")
            self.solution, self.native_receipt = self.native.solve(self.graph,self.public/"native_plan")
            self.work = self.solution["completed_operations"]
            self.setup_fee = SETUP_TICKS + NATIVE_OPERATION_TICKS*self.work
            if not self.solution["numerical_gate_passed"]:
                raise ValueError("native result failed the fixed finite policy-gap admission")
        pure = require_pure(before,self.store,self.inputs,self.processes,self.meter)
        state = dict(self.control_state,phase="READY",graph_digest=self.graph["semantic_graph_digest"],
            native_result_digest=None if self.solution is None else self.solution["output_sha256"],
            deployment_completed_operations=self.work,setup_fee_ticks=self.setup_fee,setup_purity=pure)
        self._complete(state)
        self.setup_seconds = time.perf_counter()-began

    def dispatch(self, slot):
        if slot != len(self.slots) or self.control_state["phase"] != "READY":
            raise ValueError("controller slot is stale or closed")
        current = observe(self.owner,self.run_id,self.processes,self.frontier,self.binding,
                          slot,self.progress,self.budget)
        node = find_state(self.graph,slot,self.progress)
        if current["remaining"] != node["resources_remaining"]:
            raise ValueError("native state does not match actual balance")
        self._admit("dispatch",f"controller:slot:{slot:02d}")
        before = purity_mark(self.store,self.inputs,self.processes,self.meter)
        choosing = time.perf_counter()
        if self.solution is None:
            action = choose(self.policy,slot,self.progress,self.budget)
        else:
            choice = self.solution["states"][node["id"]]["choice"]
            edges = action_rows(self.graph)[node["id"]]
            action = edges[choice]["action"]
        decision_seconds = time.perf_counter()-choosing
        pure = require_pure(before,self.store,self.inputs,self.processes,self.meter)
        legal = dict(legal_actions(slot,self.progress,self.budget))
        if action not in legal or current["legal_actions"] != list(legal):
            raise ValueError("selected numerical action is unavailable in the actual process")
        observe(self.owner,self.run_id,self.processes,self.pending.frontier,self.binding,
                slot,self.progress,self.budget,controller_pending=True,extra_operations=1)
        record = None
        if action != "wait":
            kind, local = action.split(".")
            raw = self.inputs[kind] if local == "initialize" else None
            committed = physical_step(self.processes[kind],local,raw,f"model:{kind}:{slot:02d}")
            record = committed.record
            expected = dict(zip(AXES,NEXT_COST[action]))
            if record["quoted_cost"] != expected or record["observed_cost"] != expected:
                raise ValueError("admitted physical operation differs from quotient cost")
            if committed.emission is not None:
                self.emissions[kind].append(committed.emission)
        following = legal[action]
        after = observe(self.owner,self.run_id,self.processes,self.pending.frontier,self.binding,
            slot+1,following,self.budget,controller_pending=True)
        row = dict(slot=slot,state_id=node["id"],progress_before=list(self.progress),
            action=action,progress_after=list(following),fee_ticks=slot_fee_ticks(action,self.progress),
            legal_actions=current["legal_actions"],shared_before=current,shared_after=after,
            decision_purity=pure,decision_seconds=decision_seconds,physical_record=record)
        state = dict(self.control_state,slot=slot+1,progress=list(following),
                     last_slot_digest=digest(row),actual_model_states=after["state_digest_by_process"])
        self._complete(state)
        self.progress = following
        self.slots.append(row)

    def finish(self):
        if len(self.slots) != HORIZON:
            raise ValueError("no early terminal reward or shortened baseline horizon")
        observe(self.owner,self.run_id,self.processes,self.frontier,self.binding,
                HORIZON,self.progress,self.budget)
        for kind,value,maximum in zip(KINDS,self.progress,MAX_PROGRESS):
            if value < maximum:
                committed = physical_step(self.processes[kind],"stop",None,f"cleanup:{kind}")
                self.cleanup.append(committed.record)
        self._admit("close","controller:close")
        self._complete(dict(self.control_state,phase="TERMINAL",cleanup_digest=digest(self.cleanup)),"stopped")
        final = self.owner.inspect(self.run_id)
        expected_operations = 1+HORIZON+sum(self.progress)+cleanup_operations(self.progress)
        if (final["run"]["used_operations"] != expected_operations
                or any(row["status"] != "stopped" for row in final["processes"])):
            raise ValueError("actual cleanup or final shared-owner quota differs from terminal contract")

    def execute(self):
        started = time.perf_counter()
        error = None
        before_counters = {kind:row.copy() for kind,row in self.meter.rows.items()}
        try:
            setup_started = time.perf_counter()
            try:
                self.setup()
            finally:
                self.setup_seconds = time.perf_counter()-setup_started
            for slot in range(HORIZON):
                self.dispatch(slot)
            self.finish()
        except Exception as exc:
            error = dict(type=type(exc).__name__,message=str(exc)[:512])
            if getattr(exc,"receipt",None) is not None:
                self.native_receipt = exc.receipt
            if self.pending is not None:
                try:
                    self._complete(dict(self.control_state,phase="FAILED",error=error),"failed")
                except Exception as commit_error:
                    error["owner_commit_unconfirmed"] = type(commit_error).__name__
        snapshot = self.owner.inspect(self.run_id)
        counters = {kind:{axis:value-before_counters[kind][axis] for axis,value in row.items()}
                    for kind,row in self.meter.rows.items()}
        report = dict(schema="hepta.holding-completion-controller-execution.v1",run_id=self.run_id,
            policy=self.policy,mac_budget=self.budget,passed=error is None,error=error,
            graph_bindings=None if self.graph is None else self.graph["bindings"],
            graph_digest=None if self.graph is None else self.graph["semantic_graph_digest"],
            setup_fee_ticks=self.setup_fee,setup_fee_is_reserved_upper_bound=self.work is None,
            deployment_completed_operations=self.work,graph_compile_seconds=self.graph_seconds,
            setup_seconds=self.setup_seconds,wall_seconds=time.perf_counter()-started,
            native_policy_interval=None if self.solution is None else self.solution["policy"],
            native_optimal_interval=None if self.solution is None else self.solution["optimal"],
            native_gap_upper=None if self.solution is None else self.solution["gap_upper"],
            native_receipt=self.native_receipt,slots=self.slots,final_progress=list(self.progress),
            completed={kind:value == maximum for kind,value,maximum in zip(KINDS,self.progress,MAX_PROGRESS)},
            terminal_value_ticks=-terminal_loss_ticks(self.progress) if error is None else None,
            cleanup_records=self.cleanup,owner=snapshot,observed_model_counters=counters,
            physical_history={kind:process.physical_history for kind,process in self.processes.items()},
            actual_state_digests={kind:tree_digest(process.payload) for kind,process in self.processes.items()},
            output_tensor_digests={kind:[tree_digest(value) for value in values] for kind,values in self.emissions.items()},
            raw_inputs_or_tensor_values_published=False,conditional_success_model=error is None,
            arbitrary_semantic_output_or_mp1_claim=False,external_delivery_acknowledgement=False,
            post_commit_tensor_snapshot_crash_recovery_proved=False)
        write(self.public/"EXECUTION.json",canonical(report)+b"\n")
        return report
