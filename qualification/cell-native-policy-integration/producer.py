"""Budget-admitted native MEM and original PRED from committed owner rows."""

from dataclasses import asdict
import json
from pathlib import Path
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
for sibling in ("cell-system-integration", "cell-policy-evolution", "cell-hia-head-learning"):
    sys.path.insert(0, str(HERE.parent / sibling))

from owner_data import (BUDGET, EPISODES_PER_PARTITION, FAMILY, GROUP, LENGTH, LIMITS, PROFILE,
    ROWS, SEED, TOTAL, TrainingPort, applied, array_digest, committed_data,
    components as original_components, load_models, part, population, save_models, sha, training_view, write_json)
from policy_owner import PolicyCellOwner
from hepta_cells.bundle import validate_local_update
from hepta_cells.component_types import CellError, digest
from hepta_cells.deterministic import ToolCell, ToolReply
from hepta_cells.semantic import LocalHead, SemanticCell
from hepta_cells.semantic_component import SemanticComponent, semantic_components
from hepta_cells.temporal_component import TemporalComponent
from native_update import NativeHead, Q, RATE, require
from experiment import dot, exact, sigmoid, train


def protocol():
    return json.loads((HERE / "PROTOCOL.json").read_text())


def learner():
    """New producer/configuration identity; the 2,048-step rule is unchanged."""
    proof_file = HERE.parent / "cell-hia-head-learning/evidence/run_01/TRAINING_REPORT.json"
    require(sha(proof_file) == "12d7674d0b6e95d0655c81b2972c5b768e2f1a7700e4c1321051bfe791f2db34", "retained arithmetic qualification differs")
    original = json.loads(proof_file.read_text())
    sources = {name: sha(HERE.parent / "cell-hia-head-learning" / name) for name in ("native_update.py", "experiment.py")}
    require(sources == original["learner"]["implementation_sources"], "retained arithmetic implementation differs")
    sources["producer.py"] = sha(Path(__file__))
    config = {key: protocol()[key] for key in ("epochs", "training_rows", "maximum_parameter_updates", "order",
        "feature_coordinates", "feature_absolute_bound", "parameter_absolute_bound", "learning_rate", "probability",
        "objective", "update", "delta_coordinate_cap", "delta_l1_cap", "parameter_projection", "serving_representation")}
    record = {"schema": "hepta.native-head-budgeted-update-rule.v1", "implementation_digest": digest(sources),
              "configuration_digest": digest(config), "native_identity": original["native_identity"]}
    return {"update_rule": digest(record), "record": record, "configuration": config, "implementation_sources": sources}


def producer_contract():
    return {"schema": "hepta.budgeted-native-producer.v1", "learner": learner(),
        "original_pred_source_sha256": sha(HERE.parent / "cell-system-integration/owner_data.py"),
        "owner_budget": asdict(BUDGET), "owner_total_work_units": TOTAL,
        "semantic_step_admission": "all single-row parameter updates count against the original max_train_steps",
        "work_accounting": "native call count; host sigmoid, reference, hashing and I/O are not instruction-metered"}


def envelope():
    return {"evaluator_digest": digest({"implementation": sha(HERE / "decisions.py"), "purpose": "functional bounded native rule admission"}),
        "qualification_profile": sha(HERE / "PROTOCOL.json"), "max_migrations": 1}


def components(config, output, run="train:0"):
    result = original_components(config["artifact_root"], output, run=run)
    contract = producer_contract()
    result["learn"] = ToolCell("integration:budgeted-native-train", digest(contract), NativeProducer(config, output),
                               digest({"native_producer": contract, "source_profile": PROFILE}))
    return result


def retain(config, output):
    """Same observation route, with the new LEARN identity bound at creation."""
    output = Path(output)
    for name, expected in {
        "TRAINING.npz": "94e15f0f6b271a373ebf9d15bbf4182aea3e05e6b196d41194b618884537032f",
        "MODELS.json": "20b309ae96f6605074e4c2fb395ac086bc1ac1b8f8027a6e5bcec76e76e095ce",
        "mem_parent.npz": "b722ed64637106ebae900ca48c3988dff8a1db8e097024c5a0eca32b8541b23f",
    }.items():
        require(sha(Path(config["artifact_root"]) / name) == expected, "fixed original input differs: " + name)
    with np.load(Path(config["artifact_root"]) / "TRAINING.npz", allow_pickle=False) as saved:
        data = {key: saved[key].copy() for key in saved.files}
    view, parents = training_view(data), components(config, output)
    plan = population(parents)
    owner = PolicyCellOwner(output / "owner.sqlite", population=plan, limits=LIMITS, envelope=envelope())
    try:
        for name, component in parents.items():
            owner.create(part(name), component, retrieval_view=view if name in ("perc", "mem", "pred") else None,
                         budget=BUDGET, total_work_units=TOTAL)
        for group in range(1, ROWS // EPISODES_PER_PARTITION):
            run = "train:" + str(group)
            pred = TemporalComponent(parents["pred"].kernel, parents["pred"].bundle, run)
            owner.create(part("pred", run), pred, retrieval_view=view, budget=BUDGET, total_work_units=TOTAL)
        for index in range(ROWS):
            run = "train:" + str(index // EPISODES_PER_PARTITION)
            pred = TemporalComponent(parents["pred"].kernel, parents["pred"].bundle, run)
            if index % EPISODES_PER_PARTITION:
                owner.reset(part("pred", run), pred, pred.identity.digest)
            perceived = applied(owner.step(part("perc"), parents["perc"], f"train:{index:03}", {"inputs": [data["cue"][index].tolist()]}))
            applied(owner.step(part("mem"), parents["mem"], f"train:{index:03}", {"inputs": perceived["output"]["logits"]}))
            for cursor, observation in enumerate(data["history"][index]):
                applied(owner.step(part("pred", run), pred, f"train:{index:03}:observe:{cursor}",
                    {"operation": "observe", "observation": observation.tolist(), "cursor": cursor}))
        write_json(output / "POPULATION_INITIAL.json", plan.record())
        write_json(output / "TEACHER.json", view)
        write_json(output / "RETAINED.json", {"perception": ROWS, "memory": ROWS, "prediction": ROWS * LENGTH,
            "initial_learn_identity": parents["learn"].identity.digest, "producer_contract": producer_contract(),
            "semantic_budget": asdict(parents["mem"]._cell.budget), "owner_limits": asdict(LIMITS)})
    finally:
        owner.close()


def flat_reference(data, settings):
    """Independent closed-loop integer oracle, never reusing native parameters."""
    theta, history = [0] * 5, []
    features = [[round(float(value) * Q) for value in cue] + [Q] for cue in data["cue"]]
    for _ in range(settings["epochs"]):
        for x, label in zip(features, data["goal"]):
            p = max(1, min(Q - 1, round(sigmoid(dot(np.asarray(theta) / Q, np.asarray(x) / Q)) * Q)))
            _, _, theta = exact(theta, x, p, int(label), RATE)
            history.append(theta.copy())
    return theta, {"updates": len(history), "parameter_history_digest": digest(history), "native_calls": 0}


def admit(parent, data, settings):
    total = settings["epochs"] * len(data["cue"])
    require(total == 1024 and total <= settings["maximum_parameter_updates"] <= parent._cell.budget.max_train_steps,
            "native proposal exceeds the original semantic update budget")
    prepared = parent._pool._prepare(parent._invocation_cell(), list(data["cue"]), steps=total)
    parent._cell.objective.targets(data["goal"], len(data["cue"]))
    return total, prepared


class NativeProducer:
    def __init__(self, config, output):
        self.config, self.output = config, Path(output)
        self.invocations = {"mem": 0, "pred": 0}

    def invoke(self, invocation):
        if set(invocation.arguments) != {"cell"} or invocation.arguments["cell"] not in self.invocations:
            raise CellError("unsupported original producer request")
        name = invocation.arguments["cell"]
        self.invocations[name] += 1
        if name == "pred":
            return TrainingPort(self.config["artifact_root"], self.output).invoke(invocation)
        ledger = self.output / "producer-mem"
        ledger.mkdir(exist_ok=False)
        started = time.perf_counter_ns()
        write_json(ledger / "INVOCATION.json", asdict(invocation))
        settings, rule = protocol(), learner()
        parents = components(self.config, self.output)
        parent, parent_identity = parents["mem"], parents["mem"].identity
        data, provenance = committed_data(self.output, parents)
        selected = {key: data[key] for key in ("cue", "goal")}
        with np.load(Path(self.config["artifact_root"]) / "TRAINING.npz", allow_pickle=False) as original:
            require(array_digest(selected) == array_digest({key: original[key] for key in selected}), "committed native inputs differ")
        total_updates, admission = admit(parent, data, settings)
        write_json(ledger / "PROVENANCE.json", provenance)
        kernel = NativeHead(self.config["score_root"], ledger / "native-cache")
        require(kernel.identity == rule["record"]["native_identity"], "native producer machine differs")
        trained = train(kernel, data, settings, ledger)
        reference, reference_record = flat_reference(data, settings)
        with np.load(ledger / "NATIVE_CANDIDATE.npz", allow_pickle=False) as saved:
            require(np.array_equal(reference, saved["parameters_q24"]), "independent reference differs")
            head = LocalHead(saved["weights"], saved["bias"])
        cell = SemanticCell(parent._cell.cell_id, parent._cell.binding, head, parent._cell.objective, parent._cell.budget)
        bundle = parent.bundle.successor("artifact:mem:budgeted-native", semantic_components(cell),
                                        array_digest(selected), rule["update_rule"], PROFILE)
        validate_local_update("shared_semantic", parent.bundle, bundle, "heads")
        candidate = SemanticComponent(parent._pool, cell, bundle)
        require(parent.identity == parent_identity and not np.any(parent._cell.head.first) and not np.any(parent._cell.head.bias), "parent changed")
        save_models(ledger, {"mem_candidate": candidate})
        write_json(ledger / "FLAT_REFERENCE.json", {"parameters_q24": reference, **reference_record})
        write_json(ledger / "TRAINING.json", {"native": trained, "native_identity": kernel.identity,
            "selected_training_inputs_digest": array_digest(selected), "source_bundle": parent.bundle.record(),
            "candidate_bundle": bundle.record(), "parent_unchanged": True, "learner": rule,
            "semantic_budget": asdict(parent._cell.budget), "admitted_updates": total_updates,
            "original_prepare_input_bytes": admission[3], "original_prepare_array_estimate": admission[4],
            "producer_contract": producer_contract(), "full_process_memory_measured": False})
        work = sum(kernel.counts().values())
        require(work == 7168 and trained["updates"] == total_updates, "native producer work differs")
        reply = {"cell": "mem", "candidate_identity": candidate.identity.digest, "native_calls": kernel.counts(),
            "native_checkpoint_sha256": sha(ledger / "NATIVE_CANDIDATE.npz"), "selected_training_inputs_digest": array_digest(selected),
            "training_sha256": sha(ledger / "TRAINING.json"), "provenance_sha256": sha(ledger / "PROVENANCE.json"),
            "original_elapsed_ns": time.perf_counter_ns() - started, "candidate_only": True,
            "work_unit_scope": producer_contract()["work_accounting"]}
        write_json(ledger / "REPLY.json", {"output": reply, "work_units": work})
        return ToolReply(reply, work)

    def readback(self, invocation):
        return TrainingPort(self.config["artifact_root"], self.output).readback(invocation)


def produce(config, output):
    parents = components(config, output)
    owner = PolicyCellOwner(Path(output) / "owner.sqlite")
    try:
        receipts = {name: applied(owner.step(part("learn"), parents["learn"], "produce:" + name, {"cell": name})) for name in ("mem", "pred")}
        for name, receipt in receipts.items():
            require(owner.step(part("learn"), parents["learn"], "produce:" + name, {"cell": name}) == receipt, "producer replay differs")
        require(parents["learn"].port.invocations == {"mem": 1, "pred": 1}, "producer replay repeated learning")
        write_json(Path(output) / "PRODUCER_RECEIPTS.json", {"receipts": receipts, "invocations": parents["learn"].port.invocations})
    finally:
        owner.close()
    return {name: load_models(Path(output) / ("producer-" + name), "train:0")[name + "_candidate"] for name in receipts}
