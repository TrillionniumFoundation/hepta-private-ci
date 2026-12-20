"""Actual native candidate -> existing Python owner -> cold pinned requests."""

import argparse
import json
import os
import random
import subprocess
import sys
import time
import traceback
from dataclasses import asdict
from pathlib import Path

import numpy as np
from build import SOURCES, require, sha
from check import Native, write
from generate_source import Q, S
from hepta_cells.bundle import Bundle, validate_local_update
from hepta_cells.component_types import (
    Budget,
    CellError,
    Partition,
    Qualification,
    digest,
)
from hepta_cells.deterministic import NumericAlgorithm
from hepta_cells.lifecycle import CellOwner
from hepta_cells.population import LINEAGES, CellSpec, PopulationPlan
from hepta_cells.population_session import PopulationSessions
from semantic_owner_adapter import (
    component,
    profile,
    propose_native,
    update_rule,
    weights,
)
from semantic_owner_oracle import oracle

BUDGET = Budget(max_work_units=1000000, max_elapsed_ms=60000)
TOTAL = 10000000


def sources():
    root = Path(__file__).resolve().parent
    scripts = root.parents[2] / "scripts"
    files = [
        root / n
        for n in (
            *SOURCES,
            "semantic_owner_adapter.py",
            "check_semantic_owner.py",
            "semantic_owner_oracle.py",
        )
    ]
    files += [
        p
        for package in ("hepta_cells", "hepta_pred1")
        for p in sorted((scripts / package).glob("*.py"))
    ]
    return {str(p): sha(p) for p in files}


def plan(library_sha256):
    teacher, rng = [6, -4, 2, -6, 0, 4, 1, -1], random.Random(82531)
    rows = []
    for index in range(64):
        xs = [rng.choice((-Q, -Q // 2, Q // 2, Q)) for _ in teacher]
        rows.append(
            {
                "request": f"train:{index}",
                "xq": xs,
                "yq": [a * x // 8 for a, x in zip(teacher, xs, strict=True)],
                "k": 2,
            }
        )
    xs, gate = (-7 * Q // 8, -3 * Q // 8, 3 * Q // 8, 7 * Q // 8), []
    for i in range(4):
        values = [xs[(i + j) % 4] for j in range(8)]
        gate.append(
            {
                "xq": values,
                "yq": [a * x // 8 for a, x in zip(teacher, values, strict=True)],
            }
        )
    return {
        "schema": "hepta.hia-diagonal-owner-fixture.v1",
        "dimensions": 8,
        "library_sha256": library_sha256,
        "rows": rows,
        "gate": gate,
        "serving_xq": [
            7 * Q // 8,
            -3 * Q // 8,
            Q // 8,
            -5 * Q // 8,
            3 * Q // 8,
            -7 * Q // 8,
            5 * Q // 8,
            -Q // 8,
        ],
        "acceptance": "strictly lower mean coordinate MSE on the frozen finite gate",
        "scope": "functional diagonal fixture; no independent statistical generalization",
    }


def evaluation_profile(p):
    return digest(
        {
            "profile": profile(p["dimensions"], p["library_sha256"]),
            "gate": p["gate"],
            "acceptance": p["acceptance"],
        }
    )


class Artifacts:
    def __init__(self, root, expected_index, p):
        require(
            sha(root / "MODEL_INDEX.json") == expected_index, "external model-index pin"
        )
        self.root, self.p = root, p
        self.index = json.loads((root / "MODEL_INDEX.json").read_bytes())
        require(
            set(self.index) == {"source", "candidate"}, "complete model artifact pair"
        )

    def load(self, role):
        row = self.index[role]
        require(
            row["file"] == role + ".json"
            and sha(self.root / row["file"]) == row["sha256"],
            "exact retained model file",
        )
        record = json.loads((self.root / row["file"]).read_bytes())
        require(
            record["profile"]
            == profile(self.p["dimensions"], self.p["library_sha256"]),
            "fixed artifact profile",
        )
        model = component(
            record["weights_q24"], self.p["library_sha256"], Bundle(**record["bundle"])
        )
        require(
            model.identity.digest == row["identity"] == record["identity"],
            "restored identity",
        )
        weights(model, self.p["library_sha256"])
        return model

    def __call__(self, partition, binding):
        if partition.cell_id != "mem":
            return NumericAlgorithm("dot", binding["identity"]["bundle_digest"])
        for role, row in self.index.items():
            if row["identity"] == binding["identity_digest"]:
                return self.load(role)
        raise CellError("the pinned historical diagonal model is unavailable")


def save(root, role, model, library):
    path = root / (role + ".json")
    write(
        path,
        {
            "weights_q24": weights(model, library),
            "bundle": model.bundle.record(),
            "identity": model.identity.digest,
            "profile": profile(model._cell.objective.output_dim, library),
        },
    )
    return {"file": path.name, "sha256": sha(path), "identity": model.identity.digest}


def child(output, stage, index_pin, plan_pin):
    argv = [
        sys.executable,
        "-B",
        str(Path(__file__).resolve()),
        stage,
        "--output",
        str(output),
        "--index-sha256",
        index_pin,
        "--plan-sha256",
        plan_pin,
    ]
    write(
        output / (stage + "-COMMAND.json"), {"argv": argv, "automatic_restart": False}
    )
    completed = subprocess.run(argv, check=False, capture_output=True, timeout=30)
    (output / (stage + "-STDOUT")).write_bytes(completed.stdout)
    (output / (stage + "-STDERR")).write_bytes(completed.stderr)
    write(output / (stage + "-PROCESS.json"), {"exit_code": completed.returncode})
    require(completed.returncode == 0, stage + " original child failed")


def evaluate(output, artifacts, p):
    source, candidate = artifacts.load("source"), artifacts.load("candidate")
    validate_local_update("shared_semantic", source.bundle, candidate.bundle)
    require(source._cell.binding == candidate._cell.binding, "frozen shared encoder")
    features = [np.asarray(r["xq"]) / Q for r in p["gate"]]
    targets = np.asarray([r["yq"] for r in p["gate"]]) / Q
    values = []
    for model in (source, candidate):
        prediction, _ = model._pool.predict_batch(
            [(model._invocation_cell(), features)]
        )
        mse, _ = model._cell.objective.loss_and_gradient(prediction[0], targets)
        require(
            abs(mse - float(np.mean((prediction[0] - targets) ** 2))) <= 1e-15,
            "actual mean-MSE scale",
        )
        values.append(mse)
    write(
        output / "EVALUATION.json",
        {
            "source_identity": source.identity.digest,
            "candidate_identity": candidate.identity.digest,
            "evaluation_profile": evaluation_profile(p),
            "source_mse": values[0],
            "candidate_mse": values[1],
            "accepted": values[1] < values[0],
            "evaluator_pid": os.getpid(),
            "scope": "separate process, same trusted host; finite functional gate",
        },
    )


def serve(output, artifacts, p):
    owner = CellOwner(output / "owner.sqlite")
    result = {"pid": os.getpid(), "requests": {}}
    try:
        sessions = PopulationSessions(owner, artifacts)
        payload = {"inputs": [[v / Q for v in p["serving_xq"]]]}
        for request, role in (
            ("before-adoption", "source"),
            ("after-adoption", "candidate"),
        ):
            session = sessions.resume(request)
            receipt = session.step("mem", "predict:0", payload)
            require(
                receipt["status"] == "committed" and receipt["state_applied"],
                "actual cold request committed",
            )
            model = artifacts.load(role)
            expected = [
                w * x / (S * Q)
                for w, x in zip(
                    weights(model, p["library_sha256"]), p["serving_xq"], strict=True
                )
            ]
            require(
                receipt["identity_digest"] == model.identity.digest
                and receipt["output"]["logits"] == [expected],
                "pinned exact diagonal output",
            )
            require(
                session.step("mem", "predict:0", payload) == receipt,
                "exact request replay",
            )
            result["requests"][request] = receipt
        require(
            result["requests"]["before-adoption"]["output"]["logits"]
            != result["requests"]["after-adoption"]["output"]["logits"],
            "new request uses adopted weights",
        )
    finally:
        owner.close()
    write(output / "COLD_REQUESTS.json", result)


def run(build, output):
    output.mkdir(parents=True, exist_ok=False)
    native, owner, started = None, None, time.perf_counter_ns()
    report = {
        "schema": "hepta.hia-diagonal-owner-check.v1",
        "status": "FAIL",
        "native_training": False,
        "python_owner_adoption": False,
        "native_agentd_adoption": False,
        "native_inference": False,
        "seven_learned_competencies": False,
        "statistical_generalization": False,
    }
    frozen = sources()
    try:
        native = Native(build, output)
        p = plan(native.library_sha256)
        write(output / "FROZEN_PLAN.json", p)
        write(output / "SOURCE_MANIFEST.json", frozen)
        source = component([0] * p["dimensions"], native.library_sha256)
        rule, evaluation_id = (
            update_rule(p["dimensions"], native.library_sha256, p["rows"]),
            evaluation_profile(p),
        )
        components = {
            n.lower(): NumericAlgorithm("dot", digest(["hia-diag-scaffold", n]))
            for n in LINEAGES
        }
        components["mem"] = source
        specs = []
        for lineage in LINEAGES:
            name, plastic = lineage.lower(), lineage == "MEM"
            specs.append(
                CellSpec(
                    name,
                    lineage,
                    "shared_semantic" if plastic else "deterministic",
                    "shared_head" if plastic else "numerical",
                    components[name].identity.digest,
                    "diagonal-regression" if plastic else "frozen-scaffold",
                    trainable="heads" if plastic else "frozen",
                    update_rule=rule if plastic else None,
                    evaluation_profile=evaluation_id if plastic else None,
                    min_observations=len(p["rows"]) if plastic else 1,
                    budget=BUDGET,
                    total_work_units=TOTAL,
                )
            )
        population = PopulationPlan(
            "principal:hia-diag", "agent:hia-diag", tuple(specs)
        )
        owner = CellOwner(output / "owner.sqlite", population=population)
        partition = Partition(
            population.principal_id, population.agent_id, "mem", "training"
        )
        for name, model in components.items():
            owner.create(
                Partition(
                    population.principal_id, population.agent_id, name, "training"
                ),
                model,
                budget=BUDGET,
                total_work_units=TOTAL,
            )
        for row in p["rows"]:
            receipt = owner.step(
                partition,
                source,
                row["request"],
                {"inputs": [[v / Q for v in row["xq"]]]},
            )
            require(
                receipt["status"] == "committed" and receipt["state_applied"],
                "original observation applied",
            )
        candidate, training = propose_native(
            owner, partition, source, p["rows"], native, evaluation_id
        )
        write(output / "TRAINING.json", training)
        report["oracle"] = oracle(
            output / "NATIVE_CALLS.jsonl",
            p["rows"],
            weights(candidate, native.library_sha256),
        )
        model_root = output / "models"
        model_root.mkdir()
        write(
            model_root / "MODEL_INDEX.json",
            {
                role: save(model_root, role, model, native.library_sha256)
                for role, model in (("source", source), ("candidate", candidate))
            },
        )
        index_pin, plan_pin = (
            sha(model_root / "MODEL_INDEX.json"),
            sha(output / "FROZEN_PLAN.json"),
        )
        artifacts = Artifacts(model_root, index_pin, p)
        sessions = PopulationSessions(owner, artifacts)
        old = sessions.open("before-adoption", {"task": "same bounded diagonal probe"})
        child(output, "evaluate", index_pin, plan_pin)
        evaluation = json.loads((output / "EVALUATION.json").read_bytes())
        require(
            evaluation["accepted"] is True
            and evaluation["evaluation_profile"] == evaluation_id
            and evaluation["evaluator_pid"] != os.getpid(),
            "actual independent-process qualification",
        )
        qualification = Qualification(
            source.identity.digest, candidate.identity.digest, digest(evaluation)
        )
        before = owner.population_snapshot()
        try:
            owner.adopt(partition, candidate, qualification)
        except CellError:
            require(
                owner.population_snapshot() == before,
                "unqualified adoption changed owner",
            )
        else:
            raise ValueError("existing owner accepted without a qualification callback")
        owner.qualify = lambda value: (
            value == qualification and evaluation["accepted"] is True
        )
        adopted = owner.adopt(partition, candidate, qualification)
        current = sessions.open(
            "after-adoption", {"task": "same bounded diagonal probe"}
        )
        consumed = owner.db.execute(
            "SELECT count(*) FROM population_consumed"
        ).fetchone()[0]
        require(
            consumed == len(p["rows"]), "original observations consumed exactly once"
        )
        require(
            old.snapshot["bindings"]["mem"]["identity_digest"] == source.identity.digest
            and current.snapshot["bindings"]["mem"]["identity_digest"]
            == candidate.identity.digest,
            "old and new request versions",
        )
        write(
            output / "ADOPTION.json",
            {
                "receipt": adopted,
                "qualification": asdict(qualification),
                "consumed_observations": consumed,
                "population": owner.population_snapshot(),
                "old_request": old.snapshot,
                "new_request": current.snapshot,
            },
        )
        owner.close()
        owner = None
        child(output, "serve", index_pin, plan_pin)
        cold = json.loads((output / "COLD_REQUESTS.json").read_bytes())
        require(
            cold["pid"] not in (os.getpid(), evaluation["evaluator_pid"]),
            "actual fresh serving process",
        )
        require(sources() == frozen, "adapter or owner source changed during run")
        report.update(
            status="PASS",
            native_training=True,
            python_owner_adoption=True,
            consumed_observations=consumed,
            cold_requests=2,
            exact_replays=2,
            source_identity=source.identity.digest,
            candidate_identity=candidate.identity.digest,
            gate_mse={
                "source": evaluation["source_mse"],
                "candidate": evaluation["candidate_mse"],
            },
            model_index_sha256=index_pin,
            plan_sha256=plan_pin,
            library_sha256=native.library_sha256,
            scope="native diagonal parameter update -> trusted Python owner -> dense float64 semantic inference",
        )
    except BaseException as error:
        if getattr(error, "receipt", None) is not None:
            write(output / "TRAINING_FAILURE.json", error.receipt)
        report["error"] = traceback.format_exc()
        raise
    finally:
        if owner is not None:
            owner.close()
        if native is not None:
            native.trace.close()
            report.update(
                native_calls=native.calls,
                native_coordinates=native.coordinates,
                native_span_ns=native.native_ns,
                trace_sha256=sha(output / "NATIVE_CALLS.jsonl"),
            )
        report["wall_ns"] = time.perf_counter_ns() - started
        write(output / "RESULT.json", report)
        print(json.dumps(report), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("run", "evaluate", "serve"))
    parser.add_argument("--build", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--index-sha256")
    parser.add_argument("--plan-sha256")
    args = parser.parse_args()
    output = args.output.resolve()
    if args.stage == "run":
        require(args.build is not None, "a qualified native build is required")
        run(args.build.resolve(), output)
    else:
        require(
            sha(output / "FROZEN_PLAN.json") == args.plan_sha256, "external plan pin"
        )
        p = json.loads((output / "FROZEN_PLAN.json").read_bytes())
        artifacts = Artifacts(output / "models", args.index_sha256, p)
        (evaluate if args.stage == "evaluate" else serve)(output, artifacts, p)


if __name__ == "__main__":
    main()
