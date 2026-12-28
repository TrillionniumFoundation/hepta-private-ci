"""New V2 invocation namespace, unchanged qualified A2 ABI and measured phase machinery."""
import pathlib
import traceback
from bindings import require, unit, token, put_json, MAX_ACTIVE_NS
from curator_inputs import Window
from invocations import actual_head_sha, caller_clock
from session_runtime import UnitSession
from phase import Phase, interval
from phase_finalize import finish
import runtime_measure as measure
import process_once
import raw_projection

METHOD = "T1_schur_moment_ridge_v1"
GENERATION = 2


def operation_id(stage, ordinal):
    require(stage in ("validation_parent", "validation_candidate")
            and type(ordinal) is int and 0 <= ordinal < 3, "six fixed V2 chunks only")
    code = "vp.p" if stage == "validation_parent" else "vc.c"
    return token(f"a2.msr1.v2.s0.{code}.{ordinal:03d}")


def scope_ids(study_id, operation):
    token(study_id, "new independent V2 study")
    return token(study_id + "." + operation + ".scope"), token(study_id + "." + operation + ".run")


class MomentV2Session(UnitSession):
    def a2(self, *, generation, stage, ordinal, checkpoint_slot, windows, head,
           expected_head_sha, profile_pin, chain=None, training_batch=None):
        require(generation == GENERATION and chain is None and training_batch is None,
                "new V2 evaluation only; no training, E or formal generation closure")
        side = "parent" if stage == "validation_parent" else "candidate"
        require(stage in ("validation_parent", "validation_candidate") and checkpoint_slot == side
                and head == {"kind": "file", "artifact": self.config[side]}
                and expected_head_sha == self.config[side]["sha256"]
                and profile_pin == self.config["profile"], "fixed original source head per side")
        require(type(windows) is list and all(type(w) is Window and w.target is None for w in windows)
                and len(windows) == (64 if ordinal < 2 else 23), "whole V2 label-free chunk")
        phase_id = operation_id(stage, ordinal)
        phase = Phase(self, phase_id, generation, stage, reader_cap=len(windows))
        self.inflight = phase.phase_id
        input_pin = None
        try:
            sample = measure.clock()
            span = self.deadline_ns - sample["monotonic_ns"]
            costs = self.references["cost_ledger"].audit(self.records)["units"][self.identity]
            require(not costs["unresolved_phases"]
                    and all(costs["counts"][k]["exact"] is not None for k in ("reader_calls", "native_calls"))
                    and all(v != "VIOLATION" for v in costs["budget_status"].values()), "settled prior work only")
            used = costs["active_ns"] or 0
            remaining = MAX_ACTIVE_NS - used
            require(0 < span <= remaining <= MAX_ACTIVE_NS, "original decreasing absolute deadline")
            require(actual_head_sha(head) == expected_head_sha, "same complete admitted head bytes")
            operation = phase_id
            destination, transport = self.root / operation, self.transport / operation
            require(not destination.exists() and not transport.exists()
                    and len(str(transport)) <= 72, "new evidence/socket roots; no replacement")
            scope, run = scope_ids(self.config["study_id"], operation)
            value = {
                "schema": "hepta.research.har.a2-invocation.v1", "mode": "owned_chunk",
                "unit_id": unit(self.arm, self.seed), "arm": self.arm, "seed": self.seed,
                "learning_generation": GENERATION, "checkpoint_slot": side, "phase": stage, "ordinal": ordinal,
                "invocation_id": operation, "scope_id": scope, "run_id": run,
                "executable_sha256": self.config["a2_binary"]["sha256"],
                "frozen_source_manifest_sha256": self.config["a2_source_manifest"]["sha256"],
                "profile": profile_pin, "head": head, "windows": [w.a2() for w in windows],
                "clock": caller_clock(sample, remaining, span),
                "output_directory": str(destination), "unit_output_directory": str(self.root),
                "transport_directory": str(transport),
            }
            input_pin = put_json(self.root / (operation + ".INPUT.json"), value, 1048576)
            actual = process_once.execute(directory=phase.root, executable_pin=self.config["a2_binary"],
                args=["--input", input_pin["path"], "--input-sha256", input_pin["sha256"]],
                deadline_ns=self.deadline_ns, context_pin=input_pin)
            phase.receipts.extend(actual["raw_receipts"])
            require(actual["result"]["status"] == "COMPLETE", "actual A2 child failed or late")
            facts = raw_projection.original_invocation(input_pin, self.config["a2_qualification"],
                self.references["a2_retained_checker"], capacity_config=self.config)
            require(facts["invocation"] == value and facts["original_reader_count"] == len(windows),
                    "same actual original scope, clock, head and chunk")
            phase.counts["reader_calls"] = interval(len(windows), len(windows), len(windows), len(windows))
            phase.counts["reader_completed_records"] = len(windows)
        except BaseException:
            finish(self, phase, "FAILED", traceback.format_exc(), input_pin)
            raise
        receipt = finish(self, phase, "COMPLETE", input_pin=input_pin, verified=facts)
        return {"facts": facts, "input": input_pin, "cost": receipt, "training_binding": None}

