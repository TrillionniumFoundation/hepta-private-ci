"""Actual request consumer, persistent artifacts and independent CLI processes."""

import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from .component_types import CellError, RequestConflict
from .lifecycle import CellOwner
from .population_closure import partition, run
from .population_request import PopulationRequestPort, REQUEST_SCHEMA
from .test_group_adoption import fixture, request
from .test_population_session import ArtifactRegistry, expected_prediction


def command(operation, request_id="request:one", **fields):
    return dict(
        schema=REQUEST_SCHEMA, operation=operation, request_id=request_id, **fields
    )


def cli(root, commands, allow_errors=False):
    env = dict(
        os.environ,
        PYTHONPATH=os.pathsep.join(
            filter(
                None,
                (
                    str(Path(__file__).resolve().parents[1]),
                    os.environ.get("PYTHONPATH", ""),
                ),
            )
        ),
    )
    process = subprocess.Popen(
        [
            sys.executable,
            "-B",
            "-c",
            "import runpy,sys,numpy; assert numpy.__version__ == sys.argv[1]; "
            "sys.argv=['population_request','--numeric-reference-root',sys.argv[2]]; "
            "runpy.run_module('hepta_cells.population_request',run_name='__main__')",
            np.__version__,
            str(root),
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
        text=True,
    )
    try:
        out, err = process.communicate(
            "".join(json.dumps(c) + "\n" for c in commands), timeout=60
        )
    except BaseException:
        process.kill()
        process.communicate()
        raise
    if process.returncode:
        raise AssertionError((process.returncode, out, err))
    replies = [json.loads(line) for line in out.splitlines()]
    if len(replies) != len(commands) or (
        not allow_errors and not all(item["ok"] for item in replies)
    ):
        raise AssertionError((replies, err))
    return process.pid, replies if allow_errors else [
        item["result"] for item in replies
    ]


class PopulationRequestTests(unittest.TestCase):
    def test_requests_keep_their_actual_models_across_adoption_and_group_rollback(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            owner, sources, candidates = fixture(root)
            registry = ArtifactRegistry(root / "artifacts", sources, candidates)
            port = PopulationRequestPort(owner, registry)
            first = port.handle(
                command("open", input={"cue": 1.0}, retrieval_views=None)
            )
            mem_request = command(
                "step",
                cell_id="mem",
                step_id="classify",
                payload={"inputs": [[1.0, 0.0]]},
            )
            old_mem = port.handle(mem_request)
            members, qualified = request(owner, sources, candidates)
            owner.qualify_group = lambda value: value == qualified
            adoption = owner.adopt_group(members, qualified)
            second = port.handle(
                command("open", "request:two", input={"cue": 1.0}, retrieval_views=None)
            )
            new_mem = port.handle(dict(mem_request, request_id="request:two"))
            self.assertEqual(
                old_mem["receipt"]["identity_digest"], sources["mem"].identity.digest
            )
            self.assertEqual(
                new_mem["receipt"]["identity_digest"], candidates["mem"].identity.digest
            )
            self.assertNotEqual(
                old_mem["receipt"]["output"], new_mem["receipt"]["output"]
            )
            targets = tuple(
                (partition(name), sources[name]) for name in ("mem", "pred")
            )
            owner.rollback_group(
                targets, adoption["group_digest"], owner.population_snapshot()["digest"]
            )
            owner.close()
            owner = CellOwner(root / "owner.sqlite")
            try:
                port = PopulationRequestPort(
                    owner, ArtifactRegistry(root / "artifacts")
                )
                self.assertEqual(port.handle(mem_request), old_mem)
                for opened, components in ((first, sources), (second, candidates)):
                    request_id = opened["request_id"]
                    self.assertEqual(
                        port.handle(command("resume", request_id))["snapshot"],
                        opened["snapshot"],
                    )
                    for cursor, values in enumerate(([1.0, 0.0], [0.0, 1.0])):
                        port.handle(
                            command(
                                "step",
                                request_id,
                                cell_id="pred",
                                step_id=f"observe:{cursor}",
                                payload=dict(
                                    operation="observe",
                                    cursor=cursor,
                                    observation=values,
                                ),
                            )
                        )
                    prediction = port.handle(
                        command(
                            "step",
                            request_id,
                            cell_id="pred",
                            step_id="predict",
                            payload=dict(operation="predict", action=[0.0]),
                        )
                    )["receipt"]
                    self.assertEqual(
                        prediction["identity_digest"],
                        components["pred"].identity.digest,
                    )
                    self.assertEqual(
                        prediction["output"]["logits"],
                        expected_prediction(
                            components["pred"], opened["snapshot"]["run_id"]
                        ),
                    )
                with self.assertRaises(RequestConflict):
                    port.handle(
                        command("open", input={"cue": -1.0}, retrieval_views=None)
                    )
                with self.assertRaises(CellError):
                    port.handle(command([]))
            finally:
                owner.close()

    def test_jsonl_cli_recovers_real_circuit_and_replays_action_without_reinvocation(
        self,
    ):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "numeric"
            run(root)
            opening = command("open", input={"cue": 0.8}, retrieval_views=None)
            mem_request = command(
                "step",
                cell_id="mem",
                step_id="classify",
                payload={"inputs": [[0.8, 0.0]]},
            )
            pid1, first = cli(root, [opening, mem_request])
            pred_requests = [
                command(
                    "step",
                    cell_id="pred",
                    step_id=f"observe:{cursor}",
                    payload=dict(operation="observe", cursor=cursor, observation=value),
                )
                for cursor, value in enumerate(([0.8, 0.0], [0.0, 1.0]))
            ]
            pred_requests.append(
                command(
                    "step",
                    cell_id="pred",
                    step_id="predict",
                    payload=dict(operation="predict", action=[0.0]),
                )
            )
            pid2, second = cli(root, [command("resume"), mem_request, *pred_requests])
            self.assertNotEqual(pid1, pid2)
            self.assertEqual(first[0]["snapshot"], second[0]["snapshot"])
            self.assertEqual(first[1], second[1])
            margins = [
                first[1]["receipt"]["output"]["logits"][0],
                second[-1]["receipt"]["output"]["logits"],
            ]
            values = [row[1] - row[0] for row in margins]
            action = int(sum(values) > 0)
            run_id = first[0]["snapshot"]["run_id"]
            verify_part, act_part = (
                partition("verify", run_id),
                partition("act", run_id),
            )
            act = command(
                "step",
                cell_id="act",
                step_id="act:one",
                payload=dict(
                    action=action,
                    verify_partition=verify_part.digest,
                    verify_request="verify:one",
                ),
            )
            invalid = [
                command("step", cell_id=value, step_id="invalid", payload={})
                for value in ([], 0, None, True)
            ]
            invalid.append(command("reconcile", cell_id="act", step_id=[]))
            pid3, raw_third = cli(
                root,
                [
                    *invalid,
                    command(
                        "step",
                        cell_id="ctrl",
                        step_id="sum",
                        payload=dict(left=values, right=[1.0, 1.0]),
                    ),
                    command(
                        "step",
                        cell_id="verify",
                        step_id="verify:one",
                        payload=dict(
                            action=action,
                            action_partition=act_part.digest,
                            action_request="act:one",
                        ),
                    ),
                    act,
                ],
                allow_errors=True,
            )
            self.assertTrue(
                all(
                    not item["ok"] and item["error"]["type"] == "CellError"
                    for item in raw_third[: len(invalid)]
                )
            )
            self.assertTrue(all(item["ok"] for item in raw_third[len(invalid) :]))
            third = [item["result"] for item in raw_third[len(invalid) :]]
            self.assertEqual(third[0]["receipt"]["output"]["value"], sum(values))
            self.assertTrue(third[1]["receipt"]["output"]["passed"])
            self.assertEqual(
                third[2]["receipt"]["output"]["recorded_local_action"], action
            )
            with sqlite3.connect(root / "tools.sqlite") as db:
                count = db.execute("SELECT count(*) FROM operations").fetchone()[0]
            pid4, fourth = cli(root, [act])
            self.assertEqual(len({pid1, pid2, pid3, pid4}), 4)
            self.assertEqual(fourth[0], third[-1])
            with sqlite3.connect(root / "tools.sqlite") as db:
                self.assertEqual(
                    db.execute("SELECT count(*) FROM operations").fetchone()[0], count
                )


if __name__ == "__main__":
    unittest.main()
