"""Fixed-protocol prefix costs and exact historical-output compatibility.

No neural model is executed. The scripted profile reruns the real repository
verifier; the historical profile replays original frozen generation bytes.
"""

import argparse
import copy
import hashlib
import json
from pathlib import Path
import resource
import sys
import time
import zipfile

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from cell_experiments import data, paired_source
from cell_experiments.online_v4 import (
    circuit_bundle,
    circuit_router,
    circuit_router_online,
)
from cell_experiments.online_v4.circuit_contract import Budget, Graph, digest, write_new
from cell_experiments.online_v4.test_circuit_runtime import ScriptedCells, cells, task


def measured(action):
    wall, cpu = time.perf_counter(), time.process_time()
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    answer = action()
    end = resource.getrusage(resource.RUSAGE_CHILDREN)
    return answer, {
        "wall_seconds": time.perf_counter() - wall,
        "self_cpu_seconds": time.process_time() - cpu,
        "waited_child_cpu_seconds": end.ru_utime
        + end.ru_stime
        - children.ru_utime
        - children.ru_stime,
    }


def compare(records, graphs, registry, budget, plan, provider, out, profile):
    state, observations = None, []
    totals = {
        name: {
            "wall_seconds": 0.0,
            "self_cpu_seconds": 0.0,
            "waited_child_cpu_seconds": 0.0,
            "callback_calls": 0,
        }
        for name in ("incremental", "refit")
    }
    for index, row in enumerate(records):
        returned = {}
        for name in (
            ("refit", "incremental") if index % 2 == 0 else ("incremental", "refit")
        ):
            generate, calls = provider()
            if name == "refit":
                answer, cost = measured(
                    lambda: circuit_router.fit_router(
                        records[: index + 1],
                        graphs,
                        registry,
                        budget,
                        generate,
                        data.verify_answer,
                        out / f"refit-{index}",
                        plan=plan,
                        execution_profile=profile,
                    )
                )
            else:
                answer, cost = measured(
                    lambda: circuit_router_online.fit_incremental_router(
                        [row],
                        graphs,
                        registry,
                        budget,
                        generate,
                        data.verify_answer,
                        out / f"incremental-{index}",
                        plan=plan,
                        previous_state=state,
                        expected_state_digest=None if state is None else digest(state),
                        execution_profile=profile,
                    )
                )
                state = json.loads(
                    (out / f"incremental-{index}/STATE.json").read_bytes()
                )
                assert digest(state) == answer[1]["state_digest"]
            cost["callback_calls"] = len(calls)
            for key, value in cost.items():
                totals[name][key] += value
            returned[name] = answer
            observations.append(
                {
                    "round": index + 1,
                    "method": name,
                    "cost": cost,
                    "router_digest": answer[0].expected_digest,
                }
            )
        left, right = (returned[name][0] for name in ("incremental", "refit"))
        difference = float(
            np.max(np.abs(np.asarray(left.record["weights"]) - right.record["weights"]))
        )
        np.testing.assert_allclose(
            left.record["weights"], right.record["weights"], rtol=1e-11, atol=1e-12
        )
        for original in records:
            lg, lp = left.route(original)
            rg, rp = right.route(original)
            assert lg == rg
            np.testing.assert_allclose(
                lp["scores"], rp["scores"], rtol=1e-11, atol=1e-12
            )
        observations[-1]["coefficient_max_absolute_difference"] = difference
    return {
        "totals": totals,
        "observations": observations,
        "state_digest": digest(state),
    }, state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--archive-root", type=Path, default=ROOT)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    archive_path = (
        args.archive_root
        / "qualification/paired-router-source-20261123/ROUTER_CONTROL.zip"
    )
    archive_sha = "9b68d105fcba0d8c55283e8bce27457928acbb851c595535633b9eadca3e447f"
    assert hashlib.sha256(archive_path.read_bytes()).hexdigest() == archive_sha
    source_paths = [
        Path(__file__),
        Path(circuit_router.__file__),
        Path(circuit_router_online.__file__),
    ]
    plan_record = {
        "schema": "hepta.router-prefix-benchmark.v1",
        "source_sha256": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in source_paths
        },
        "scripted_rows": 4,
        "scripted_graphs": 2,
        "slots_per_graph": 2,
        "expected_scripted_calls": {"incremental": 16, "refit": 40},
        "historical_archive_sha256": archive_sha,
        "historical_profiles": ["source", "reader"],
        "historical_append": "same task ID is retained and must be refused without calls",
        "coefficient_comparison": {"rtol": 1e-11, "atol": 1e-12},
        "retuning": False,
        "new_model_forward_calls": 0,
    }
    write_new(args.output / "PROTOCOL.json", plan_record)
    registry = cells()
    rows = [
        task(i + 1, color * 10 + "Check counter.")
        for i, color in enumerate(("blue ", "red ", "blue ", "red "))
    ]
    graphs = [
        Graph("blue-route", ("first", "first")),
        Graph("red-route", ("second", "second")),
    ]
    budget = Budget(max_output_tokens_per_call=1024)
    plan = circuit_router.RouterPlan("e" * 64, 8, 0.375, 0.125, 0.25)

    def scripted_provider():
        obj = ScriptedCells(registry, mode="context")
        return obj, obj.requests

    scripted, _ = compare(
        rows,
        graphs,
        registry,
        budget,
        plan,
        scripted_provider,
        args.output / "scripted",
        "verified_v4",
    )
    assert {
        key: value["callback_calls"] for key, value in scripted["totals"].items()
    } == plan_record["expected_scripted_calls"]
    historical, records, states, mapping = {}, {}, {}, {}
    with zipfile.ZipFile(archive_path) as archive:
        parent = json.loads(archive.read("reader/materials/parent.json"))
        for case in plan_record["historical_profiles"]:
            originals = args.output / case / "originals"
            originals.mkdir(parents=True)
            prefix = case + "/materials/originals/"
            for name in archive.namelist():
                if name.startswith(prefix) and not name.endswith("/"):
                    relative = Path(name.removeprefix(prefix))
                    assert len(relative.parts) == 1
                    (originals / relative).write_bytes(archive.read(name))
            failure, correction = [
                json.loads(archive.read(case + "/materials/" + name + ".json"))
                for name in ("failure", "correction")
            ]
            records[case] = paired_source.derive(failure, correction, originals)
            search_path = next(
                name
                for name in archive.namelist()
                if name.startswith(case + "/")
                and name.endswith("/router-search/SEARCH.json")
            )
            search = json.loads(archive.read(search_path))
            for observation in search["observations"]:
                result = json.loads(
                    archive.read(
                        search_path.removesuffix("SEARCH.json")
                        + observation["result_path"]
                    )
                )
                assert digest(result) == observation["result_digest"]
                for node in result["nodes"]:
                    key = (node["cell_id"], digest(node["request"]))
                    mapping.setdefault(key, node["output"])
    registry = circuit_bundle._registry(parent["models"], Budget(**parent["budget"]))
    graphs = [circuit_bundle._graph(row) for row in parent["router"]["graphs"]]
    budget = Budget(**parent["budget"])
    plan = circuit_router.RouterPlan(
        digest({"replay_archive": archive_sha, "source": plan_record["source_sha256"]}),
        8,
        0.375,
        0.125,
        0.25,
    )

    def historical_provider():
        calls = []

        def generate(cell, request):
            key = (cell, digest(request))
            value = copy.deepcopy(mapping[key])
            assert value["loaded_model_digest"] == registry[cell].model_digest
            calls.append(
                {"cell": cell, "request_digest": key[1], "output_digest": digest(value)}
            )
            return value

        return generate, calls

    for case in plan_record["historical_profiles"]:
        historical[case], states[case] = compare(
            [records[case]],
            graphs,
            registry,
            budget,
            plan,
            historical_provider,
            args.output / case / "fit",
            circuit_bundle.PROFILE,
        )
    generate, calls = historical_provider()
    try:
        circuit_router_online.fit_incremental_router(
            [records["reader"]],
            graphs,
            registry,
            budget,
            generate,
            data.verify_answer,
            args.output / "invalid-historical-append",
            plan=plan,
            previous_state=states["source"],
            expected_state_digest=digest(states["source"]),
            execution_profile=circuit_bundle.PROFILE,
        )
        raise AssertionError("same original task identity was counted twice")
    except ValueError as error:
        assert "duplicate or replaced" in str(error) and not calls
    result = {
        "protocol_digest": digest(plan_record),
        "scripted": scripted,
        "historical": historical,
        "historical_duplicate_refused_without_calls": True,
        "new_model_forward_calls": 0,
        "scope": "Scripted callbacks and new repository checks; historical generation bytes replayed exactly. Timings exclude Python import/startup and do not measure new neural inference or cross-user improvement.",
    }
    write_new(args.output / "RESULT.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
