"""A zero-additional-parameter intervention before the temporal mixing and allocation layers."""
from pathlib import Path
import torch
from torch import nn
import restart_native as fast
import restart_wire
import restart_log
import restart
import nominal
from av_data import digest
from exchange import Program
from resource_opt import require
from roll_bank import pinned

COMMIT = "c8a3083e094e259708655f904976b17ca18d6b80"
CONTRACT = {
    "nominal.py": "b6eb6db88a2ba988577b76e87471603adfca59260786549c7cf72c6cc4f91e81",
    "restart.py": "ddc641d911a9d63738ce2e9389ce7cbae4b3fda599110c52dcac99cdbcbd81b6",
    "restart_wire.py": "96e1adc63f36d0fed0b2a1bcf493781edd41a2b66f832272c5a978fbfbe3e438",
    "restart_log.py": "9da7524bb8a6c78ae161e775024a09c2ebb1044d82b27edf70b0b76d51cbc366",
    "restart_native.py": "e553f280eedff5b10f552efd72869b992f252f1f3545c3183f53cf9dcf787226",
    "restart_native.cpp": "83ec110f43b3e614e5192b9e04353b3b2272953298fa575185333afad579ac45",
    "restart_table.json": "160df753a9b6055bbdeef12b59de4b0ef118367eceb6d93939356d3e42178733",
}
CODES = ("q", "qlocal", "qstatic", "z", "tanh")
PRECISION = {"fp32": torch.float32, "fp16": torch.float16, "bf16": torch.bfloat16}


def installed():
    files = {}
    for module in (nominal, restart, restart_wire, restart_log, fast):
        source = Path(module.__file__)
        files[source.name] = digest(source)
    for name in ("restart_native.cpp", "restart_table.json"):
        files[name] = digest(Path(fast.__file__).with_name(name))
    require(files == CONTRACT, "fixed restart source")
    return dict(commit=COMMIT, files=files, base=pinned())


def process(x, name):
    code = "q" if name.startswith("q") else name
    rates = x.new_tensor((0., 0., .875)) if name == "qstatic" else None
    return fast.logflow(x, code, rates, simple=name in ("tanh", "qlocal"))


class Project(nn.Module):
    def __init__(self, affine, code):
        super().__init__()
        self.weight, self.bias = affine.weight, affine.bias
        self.code, self.precision = code, None

    def forward(self, x):
        message = process(nn.functional.linear(x, self.weight, self.bias), self.code)
        if self.precision is not None:
            require(not torch.is_grad_enabled(), "inference-only measurement")
            message = message.to(PRECISION[self.precision]).double()
        return message


def network(code, seed, fit):
    require(code in CODES, "price code")
    model = Program("leak", seed, fit["stats"], fit["design"])
    model.encoder = Project(model.encoder, code)
    return model
