"""Exercise the actual completion/publication exception tail, never the solver.

The selected AST is the real last three statements and complete handler from
each pinned run(). Synthetic model bytes and a one-shot writer fault isolate
status publication; these tests do not execute MILP, QP, model or graph code.
"""

import ast
import copy
import hashlib
import json
import os
from pathlib import Path
import struct
import traceback
from types import SimpleNamespace
import unittest

SOURCE_PINS = {
    "solve.py": [
        {
            "bytes": 9740,
            "sha256": "e66bf56daae9089163ce814da82687c48e59a0f0c0e1a779168e8d1bfa836018",
            "git_blob": "67c69f2b5fa19b5938bbb0321f9f3d34d6b7ba1a"
        },
        {
            "bytes": 9792,
            "sha256": "82d2f606aca1305c29b4bd7510656d2dec909e233a06fcca02413890995ec842",
            "git_blob": "cfe8a6243bc4f9df245915de6fa01107b3b642c5"
        }
    ],
    "solve_resource_v2.py": [
        {
            "bytes": 10895,
            "sha256": "28d3ba1c7530cc2dc768ec0b3521b210efa9c4cd1b9c70da14590533da542534",
            "git_blob": "8d68cd97baba0d1b304ac3a121b9277f87e6851a"
        },
        {
            "bytes": 10947,
            "sha256": "9e8b2b41ac864d52e45135b6d40a732193ffe619de8dc2674420fb8d5909d8c6",
            "git_blob": "d282fb8a06a45e16a9d3771df27c94db807d3793"
        }
    ],
    "solve_warmstart_v3.py": [
        {
            "bytes": 12405,
            "sha256": "db1354051f9f7fcbecab3f167676f456a851b4794779c27304322dfbc4805c94",
            "git_blob": "fbda6dcb8df68f7203ba82854cead11677d9ef29"
        },
        {
            "bytes": 12457,
            "sha256": "3960af3306200a3cc0112b2ff5440b8faef0c67f390e7c46dee2667d8db43df8",
            "git_blob": "aa9ce373133a22768a08ebb3c99ca1ab4fa0b7ac"
        }
    ]
}

def pin(raw):
    return {
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "git_blob": hashlib.sha1(
            b"blob " + str(len(raw)).encode() + b"\0" + raw
        ).hexdigest(),
    }


def selected_tail(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError("ordinary pinned run source required")
    with path.open("rb") as stream:
        raw = stream.read(65537)
    if len(raw) > 65536 or pin(raw) not in SOURCE_PINS[path.name]:
        raise ValueError("whole run source identity")
    tree = ast.parse(raw, filename=str(path))
    runs = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "run"
    ]
    if len(runs) != 1:
        raise ValueError("one actual run function")
    blocks = [node for node in runs[0].body if isinstance(node, ast.Try)]
    if len(blocks) != 1:
        raise ValueError("one actual run admission try")
    block = blocks[0]
    expected = ast.parse(
        "info.update(completed=True,admitted=True,"
        "incremental_l2=float(np.linalg.norm(theta[1]-theta0[1])))\n"
        "info['model']=writer.json('MODEL.json',proposed)\n"
        "writer.save('THETA.f64le',mc.words(theta))\n"
    )
    actual = ast.Module(body=block.body[-3:], type_ignores=[])
    if ast.dump(actual, include_attributes=False) != ast.dump(expected, include_attributes=False):
        raise ValueError("actual final admission/publication statements changed")
    if len(block.handlers) != 1 or block.orelse or block.finalbody:
        raise ValueError("one unchanged complete exception branch")
    handler = block.handlers[0]
    if not isinstance(handler.type, ast.Name) or handler.type.id != "BaseException" or handler.name != "error":
        raise ValueError("actual BaseException handler")
    selected = ast.Module(body=[ast.Try(
        body=copy.deepcopy(block.body[-3:]),
        handlers=copy.deepcopy(block.handlers),
        orelse=[],
        finalbody=[],
    )], type_ignores=[])
    ast.fix_missing_locations(selected)
    return compile(selected, str(path), "exec"), pin(raw)


class FaultWriter:
    def __init__(self, root, state, proposed, fault):
        self.root = root
        self.state = state
        self.proposed = proposed
        self.fault = fault
        self.injected = False
        self.state_at_fault = None

    def json(self, name, value):
        if name == "MODEL.json" and value is self.proposed and self.fault == "publication":
            if self.injected:
                raise RuntimeError("writer fault must occur once")
            self.injected = True
            self.state_at_fault = dict(self.state)
            raise OSError("FIRSTHIT-ADMISSION-01 injected final candidate model write failure")
        return self.save(name, (json.dumps(
            value, sort_keys=True, allow_nan=False
        ) + "\n").encode())

    def save(self, name, raw):
        with (self.root / name).open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        if (self.root / name).read_bytes() != raw:
            raise RuntimeError("incomplete fixture write")
        return {"name": name, **pin(raw)}


class AdmissionPublicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ["FIRSTHIT_ADMISSION_TEST_FIXTURES"])
        cls.root.mkdir(mode=0o700, exist_ok=False)
        cls.receipt = Path(os.environ["FIRSTHIT_ADMISSION_TEST_RECEIPT"])
        cls.sources = []
        for name in SOURCE_PINS:
            path = Path(__file__).resolve().parent / name
            code, identity = selected_tail(path)
            cls.sources.append((name, code, identity))
        cls.observations = []

    @classmethod
    def tearDownClass(cls):
        value = {
            "schema": "hepta.firsthit.admission-tail-observations.v1",
            "sources": [
                {"name": name, **identity}
                for name, _, identity in cls.sources
            ],
            "observations": cls.observations,
            "solver_calls": 0,
            "model_calls": 0,
            "scope": "Actual run tail/handler AST; synthetic artifacts and explicit injected writer/norm fault",
        }
        with cls.receipt.open("xb") as stream:
            stream.write((json.dumps(
                value, sort_keys=True, indent=2, allow_nan=False
            ) + "\n").encode())
            stream.flush()
            os.fsync(stream.fileno())

    def run_tail(self, index, name, code, fault):
        root = self.root / (self._testMethodName + "_" + str(index))
        root.mkdir(mode=0o700)
        info = {"completed": False, "admitted": False}
        model, proposed = {"fixture": "baseline"}, {"fixture": "candidate"}
        theta0, theta = [0.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0]
        writer = FaultWriter(root, info, proposed, fault)
        prior_fault = []

        def norm(value):
            if fault == "before_admission":
                prior_fault.append(dict(info))
                raise ArithmeticError("fixture diagnostic before success flags")
            return abs(value)

        words = lambda values: struct.pack("<4d", *values)
        namespace = {
            "info": info, "model": model, "proposed": proposed,
            "theta": theta, "theta0": theta0, "writer": writer,
            "np": SimpleNamespace(linalg=SimpleNamespace(norm=norm)),
            "mc": SimpleNamespace(words=words), "traceback": traceback,
        }
        exec(code, namespace)
        actual_model = json.loads((root / "MODEL.json").read_bytes())
        actual_theta = (root / "THETA.f64le").read_bytes()
        self.observations.append({
            "source": name, "fault": fault,
            "completed": info["completed"], "admitted": info["admitted"],
            "abstention_model_is_E6": info.get("abstention_model_is_E6", False),
            "model": actual_model, "theta": pin(actual_theta),
            "state_at_writer_fault": writer.state_at_fault,
            "state_at_prior_fault": prior_fault,
            "actual_error_type": info.get("error", {}).get("type"),
        })
        return info, actual_model, actual_theta, writer, prior_fault

    def test_ordinary_candidate_can_complete(self):
        for index, (name, code, _) in enumerate(self.sources):
            with self.subTest(source=name):
                info, model, raw, writer, prior = self.run_tail(index, name, code, "none")
                self.assertTrue(info["completed"])
                self.assertTrue(info["admitted"])
                self.assertNotIn("error", info)
                self.assertFalse(info.get("abstention_model_is_E6", False))
                self.assertEqual(model, {"fixture": "candidate"})
                self.assertEqual(raw, struct.pack("<4d", 0.0, 1.0, 0.0, 0.0))
                self.assertFalse(writer.injected)
                self.assertEqual(prior, [])

    def test_before_admission_error_returns_rejected_baseline(self):
        for index, (name, code, _) in enumerate(self.sources):
            with self.subTest(source=name):
                info, model, raw, writer, prior = self.run_tail(index, name, code, "before_admission")
                self.assertEqual(prior, [{"completed": False, "admitted": False}])
                self.assertFalse(writer.injected)
                self.assertEqual(info["error"]["type"], "ArithmeticError")
                self.assertEqual(model, {"fixture": "baseline"})
                self.assertEqual(raw, struct.pack("<4d", 0.0, 0.0, 0.0, 0.0))
                self.assertTrue(info["abstention_model_is_E6"])
                self.assertFalse(info["completed"])
                self.assertFalse(info["admitted"])

    def test_final_publication_error_returns_rejected_baseline(self):
        for index, (name, code, _) in enumerate(self.sources):
            with self.subTest(source=name):
                info, model, raw, writer, prior = self.run_tail(index, name, code, "publication")
                self.assertTrue(writer.injected)
                self.assertTrue(writer.state_at_fault["completed"])
                self.assertTrue(writer.state_at_fault["admitted"])
                self.assertEqual(prior, [])
                self.assertEqual(info["error"]["type"], "OSError")
                self.assertEqual(model, {"fixture": "baseline"})
                self.assertEqual(raw, struct.pack("<4d", 0.0, 0.0, 0.0, 0.0))
                self.assertTrue(info["abstention_model_is_E6"])
                self.assertFalse(
                    info["admitted"],
                    "FIRSTHIT-ADMISSION-01 returned baseline after publication failure remains admitted",
                )
                self.assertFalse(
                    info["completed"],
                    "FIRSTHIT-ADMISSION-01 fallback must clear completion",
                )


if __name__ == "__main__":
    unittest.main()
