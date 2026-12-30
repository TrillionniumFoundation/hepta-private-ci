"""Read-only evidence audit helpers; never import a model or implicit solver."""
import hashlib
import json
import math
import os
from pathlib import Path

QUAL_SHA = "f353c465399270c6466348a18eb3d23d6b2f5fd6516d7ffd5155e5ffc49c5dc9"
RUN_SHA = "a7d8f4e98ad393cfa5c55276eb7eadaf9c7ab4aa9aeb46080a294bd6121e9d13"
FREEZE_SHA = "c1f49eea407b7da4b44d3ce1bf57f8ca247a9c938f3b00a1762178b73ae86761"
GROUPS = ("input_encoder", "recurrent_or_mlp_body", "output_decoder")
INACTIVE = {"stem.blocks.1.gate.weight", "stem.blocks.1.gate.bias",
            "stem.blocks.1.out.weight", "stem.blocks.1.out.bias"}
COUNTS = dict(full_forward_entries=28, full_forward_completed=28, stem_entries=28,
              decoder_entries=28, completed_block_events=10304,
              completed_dense_macs=69357568, completed_output_tensor_bytes=2186240)
STEPS = (2. ** -10, 2. ** -12)
KINDS = {"image": dict(allocated=68592, active=66480, groups=(928,6336,59216), tokens=28,
                       seeds=(3101,3102,3103), shape=(4,28,28), scale=1.),
         "speech": dict(allocated=285024, active=282912, groups=(2080,6336,274496), tokens=64,
                        seeds=(3111,3112,3113), shape=(4,4096), scale=.5)}


def group(name):
    if name.startswith("stem.input_projection."):
        return GROUPS[0]
    return GROUPS[2] if name.startswith("decoder.") else GROUPS[1]


def identity(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 8 * 1024 ** 2:
        raise ValueError("bounded regular evidence file")
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


class Audit:
    def __init__(self, root, output):
        self.root, self.output = Path(root).resolve(), Path(output).resolve()
        if self.root == self.output or self.root in self.output.parents:
            raise ValueError("audit output must be outside original evidence")
        self.output.mkdir(parents=True, exist_ok=False)
        self.records, self.inputs = [], {}
        self.report = dict(schema="hepta.content-gradient-independent-actual-review.v1",
            status="STARTED", passed=False, records=self.records, pinned_inputs=self.inputs,
            new_model_calls=0, new_implicit_root_calls=0, new_backwards=0, new_training_updates=0,
            independent_model_replay=False, independent_gradient_reexecution=False)

    def check(self, name, value, detail=None):
        if len(self.records) >= 20000:
            raise ValueError("audit record bound")
        row = dict(name=name, passed=bool(value))
        if detail is not None:
            row["detail"] = detail
        self.records.append(row)
        if not value:
            raise AssertionError(name)

    def path(self, relative):
        p = Path(relative)
        if p.is_absolute() or ".." in p.parts:
            raise ValueError("bounded relative evidence path")
        path = self.root / p
        current = self.root
        for part in p.parts:
            current /= part
            if current.is_symlink():
                raise ValueError("symlink evidence rejected")
        return path

    def pin(self, relative, expected=None):
        path = self.path(relative)
        actual = identity(path)
        if expected is not None:
            self.check("identity:" + relative, actual == expected)
        previous = self.inputs.setdefault(relative, actual)
        self.check("stable:" + relative, previous == actual)
        return path

    def read(self, relative, digest=None):
        path = self.pin(relative)
        if digest is not None:
            self.check("sha:" + relative, self.inputs[relative]["sha256"] == digest)
        return json.loads(path.read_bytes())

    def near(self, name, observed, expected, atol=1e-18, rtol=5e-12):
        self.check(name, math.isfinite(float(observed)) and math.isfinite(float(expected)) and
                   abs(float(observed)-float(expected)) <= atol+rtol*abs(float(expected)))

    def finish(self):
        for relative, expected in list(self.inputs.items()):
            self.check("final_identity:" + relative, identity(self.path(relative)) == expected)
        self.report.update(status="PASSED", passed=True, checks=len(self.records))

    def write(self):
        raw = (json.dumps(self.report, indent=2, sort_keys=True, allow_nan=False)+"\n").encode()
        with (self.output/"REVIEW.json").open("xb") as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        return identity(self.output/"REVIEW.json")
