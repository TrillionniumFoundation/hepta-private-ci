"""Direct deterministic assignment of every actual upstream HCSNStem parameter.

No model forward, labels, gradients, optimizer, random weights or GPU are used.
The result is a bounded programmed event stem, not a pretrained language model.
"""

import argparse
from copy import deepcopy
from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from ..foundation_20261227.artifacts import TensorSpec, write_checkpoint
from .upstream.config import CORE_PRESETS, HCSNConfig, parameter_manifest

SCHEMA = "hepta.hcsn.direct-orthonormal-programmed-stem.v1"
FAMILIES = ("PERC", "MEM", "PRED", "CTRL", "VERIFY", "ACT", "LEARN")
HEADS = {name: {"kind": "mse", "dim": 4} for name in FAMILIES}
PRESETS = {"smoke": (2, 64), **CORE_PRESETS}
LEGACY_COMPILER_SHA256 = "3561face7e8c69e268644b49630a9be29f78e08be2c00c01da5627823ba7a562"
LEGACY_UPSTREAM = {
    "repository": "TrillionniumFoundation/hepta-private-ci",
    "branch": "research/hcsn-rsi-stem-20261227-49878",
    "commit": "143a05e75e0c2bc3bb2b7d23196316dff5968eb0",
    "source_directory": "tools/hcsn/rsi_stem_20261227",
    "original_git_blobs": {
        "config.py": "2d8cece354840fc1aa952d3d54ea67e97fe9d892",
        "model.py": "978240b3aeb21d5bc2149ae051bc70ab84251bb5",
    },
    "normalized_sha256": {
        "config.py": "82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e",
        "model.py": "ae37b71c544e7159ed83d7cf728e53e60badd4c351184ad3b82fc3fbbe52cb26",
    },
    "normalization": "config.py unchanged; model.py only removes the future annotations import",
}
# The stabilized integral is a new execution profile. Keep the historical
# descriptor intact so its checkpoints can only replay on the matching source.
UPSTREAM = {
    "repository": "TrillionniumFoundation/hepta-private-ci",
    "branch": "main",
    "commit": "1466940fc26191200410096cf40a2a9f9c02e963",
    "source_directory": "tools/hcsn/direct_stem_20261227/upstream",
    "original_git_blobs": {
        "config.py": "2d8cece354840fc1aa952d3d54ea67e97fe9d892",
        "model.py": "36f6c71d0b01cfab16bb28f2d6e22041587444cd",
    },
    "normalized_sha256": {
        "config.py": "82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e",
        "model.py": "3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3",
    },
    "normalization": "exact Git bytes including the stabilized cross-decay integral",
}
INTERPRETATION = ("Fully materialized F32, no padding. Scalar count does not measure independent "
                  "knowledge; analytic initialization and coordinate probes do not establish "
                  "foundation-model semantics or task generalization.")
METADATA_KEYS = {"schema", "preset", "config", "source", "compiler_source_sha256", "typed_contract",
                 "ideal_bounds", "assigned_f32_rownorm_bound_before_execution_roundoff",
                 "construction", "interpretation"}


def compiler_source_hash():
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def construction_contract():
    return {"gradients": False, "optimizer": False, "labels": False,
            "random_weight_values": False, "gpu": False, "model_forward_calls": 0,
            "basis": "orthonormal DCT-II synthesis, float64 then explicit F32 assignment",
            "input_scale": "sqrt(D)/8", "drive_scale": .25,
            "time_scale": .125, "gate_scale": .125, "out_scale": .001,
            "drive_permutation": "C[(row+17*l+1)%D,(col+31*l+3)%D]",
            "time_permutation": "C[(row+29*l+5)%D,(D-1-col+11*l)%D]",
            "gate_permutation": "C[(row+37*l+7)%D,(col+23*l+9)%D]",
            "bias_only_time_duration_range": [.075, .9]}


def config_for(preset):
    if preset not in PRESETS:
        raise ValueError("unknown direct-stem preset")
    layers, width = PRESETS[preset]
    return HCSNConfig(width=width, layers=layers, input_dim=32,
                      heads={name: dict(HEADS[name]) for name in FAMILIES},
                      scan_mode="sequential", bias=True)


def checked_profile(hashes):
    """Select a complete pinned pair, never independent per-file alternatives."""
    for profile in (UPSTREAM, LEGACY_UPSTREAM):
        if hashes == profile["normalized_sha256"]:
            return deepcopy(profile)
    raise ValueError("frozen upstream source changed: config.py or model.py")


def check_upstream_source():
    root = Path(__file__).parent / "upstream"
    hashes = {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
              for name in ("config.py", "model.py")}
    checked_profile(hashes)
    return hashes


def dct_basis(width):
    """Orthonormal DCT-II synthesis basis in float64, including exact zeros."""
    if type(width) is not int or width < 32:
        raise ValueError("DCT width must be an integer >= 32")
    result = np.empty((width, width), dtype=np.float64)
    columns = np.arange(width, dtype=np.int64)[None, :]
    for start in range(0, width, 64):
        rows = np.arange(start, min(start + 64, width), dtype=np.int64)[:, None]
        block = np.cos((math.pi / width) * (rows + .5) * columns)
        block *= math.sqrt(2. / width)
        # cos(pi*n/(2D)) = 0 exactly for n = D (mod 2D).
        block[((2 * rows + 1) * columns) % (2 * width) == width] = 0.
        block[:, 0] = 1. / math.sqrt(width)
        result[start:start + len(rows)] = block
    return result


def probe_matrix(family):
    """Four dimensionless coordinate probes, not semantic task labels."""
    if family not in FAMILIES:
        raise ValueError("unknown head family")
    first = 4 * FAMILIES.index(family)
    result = np.zeros((4, 32), dtype=np.float64)
    result[0, first], result[0, 28] = .75, .25
    result[1, first + 1], result[1, first + 2] = .5, -.5
    result[2, first + 2], result[2, 29], result[2, 30] = .5, .25, .25
    result[3, first + 3], result[3, 31] = .5, .5
    return result


def head_contract():
    return {
        "input": {"shape": ["batch", "time", 32], "dtype": "float32",
                  "domain": [-1., 1.], "units": "dimensionless caller-supplied coordinates",
                  "family_coordinate_slices": {name: [4 * i, 4 * i + 4]
                                                for i, name in enumerate(FAMILIES)},
                  "shared_coordinate_indices": [28, 29, 30, 31]},
        "heads": {name: {"shape": ["batch", "time", 4], "dtype": "float32",
                          "units": "dimensionless coordinate probes",
                          "input_probe_matrix": probe_matrix(name).tolist()}
                  for name in FAMILIES},
        "time_units": "model time units, not seconds",
        "semantics": "Names identify requested interfaces only. Outputs are explicit numeric probes; "
                     "no calibrated probability, forecast, utility, action or general semantic claim.",
    }


def tensor_specs(config):
    result = []
    for row in parameter_manifest(config, "event_stem"):
        name = row["name"]
        owner = int(name.split(".")[1]) if name.startswith("blocks.") else 0
        result.append(TensorSpec(name, tuple(row["shape"]), owner=owner,
                                 category="parameter", assignment="analytic_dct_renewal_stem_v1"))
    return result


def ideal_bounds(config):
    hidden_delta = .00375 * math.sqrt(config.layers * config.width)
    head_delta = .03 * math.sqrt(config.layers) * math.sqrt(.625)
    return {
        "assumptions": ["ideal real arithmetic", "input coordinates in [-1,1]",
                        "all initial b/ready in [0,1]", "default residual scale 1/sqrt(layers)",
                        "zero output and head biases"],
        "boundary_state": [0., 1.], "ready_state": [0., 1.],
        "physical_boundary": [-2.25, 3.75],
        "initial_hidden_abs": math.sqrt(32.),
        "residual_hidden_abs_increment": hidden_delta,
        "final_hidden_abs": math.sqrt(32.) + hidden_delta,
        "head_abs_deviation_from_input_probe": head_delta,
        "head_abs": 1. + head_delta,
        "floating_point_status": "requires separately measured F32 execution qualification",
    }


class DirectProgram:
    def __init__(self, preset):
        self.source = checked_profile(check_upstream_source())
        self.compiler_hash = compiler_source_hash()
        self.preset = preset
        self.config = config_for(preset)
        self.specs = tensor_specs(self.config)
        self.basis = dct_basis(self.config.width)
        d = self.config.width
        self.head_weights = {name: (8. / math.sqrt(d)) *
                            (probe_matrix(name) @ self.basis[:, :32].T)
                            for name in FAMILIES}

    def fill(self, spec, offset, count):
        """Emit an exact flat F32 slice; independent of chunk boundaries."""
        if type(offset) is not int or type(count) is not int or offset < 0 or count < 0:
            raise ValueError("nonnegative integer slice required")
        known = next((x for x in self.specs if x.name == spec.name), None)
        if known != spec or offset + count > spec.numel:
            raise ValueError("unknown tensor or out-of-range slice")
        d = self.config.width
        flat = np.arange(offset, offset + count, dtype=np.int64)
        name = spec.name
        if name == "input_projection.weight":
            values = (math.sqrt(d) / 8.) * self.basis[flat // 32, flat % 32]
        elif name == "input_projection.bias":
            values = np.zeros(count, dtype=np.float64)
        elif name.startswith("heads."):
            _, family, field = name.split(".")
            values = self.head_weights[family].reshape(-1)[offset:offset + count] \
                if field == "weight" else np.zeros(count, dtype=np.float64)
        else:
            _, layer_text, site, field = name.split(".")
            layer = int(layer_text)
            if field == "weight":
                row, column = flat // d, flat % d
                if site == "out":
                    values = .001 * self.basis[column, row]
                elif site == "drive":
                    values = .25 * self.basis[(row + 17 * layer + 1) % d,
                                              (column + 31 * layer + 3) % d]
                elif site == "time":
                    values = .125 * self.basis[(row + 29 * layer + 5) % d,
                                               (d - 1 - column + 11 * layer) % d]
                else:
                    values = .125 * self.basis[(row + 37 * layer + 7) % d,
                                               (column + 23 * layer + 9) % d]
            elif site == "out":
                values = np.zeros(count, dtype=np.float64)
            elif site == "drive":
                values = .25 * np.sin(2. * math.pi * (flat + .5 + 13 * layer) / d)
            elif site == "time":
                location = (((flat + 37 * layer) % d) + .5) / d
                duration = np.exp(math.log(.075) + math.log(.9 / .075) * location)
                probability = (duration - self.config.dt_min) / (self.config.dt_max - self.config.dt_min)
                values = np.log(probability / (1. - probability))
            else:
                values = -2. + .5 * np.cos(2. * math.pi * (flat + 17 * layer) / d)
        return np.asarray(values, dtype="<f4").reshape(count)

    def metadata(self):
        d = self.config.width
        input_rows = np.asarray((math.sqrt(d) / 8.) * self.basis[:, :32], dtype=np.float32)
        input_bound = float(np.max(np.sum(np.abs(input_rows.astype(np.float64)), axis=1)))
        out_bound = 0.
        for start in range(0, d, 64):
            rows = np.asarray(.001 * self.basis.T[start:start + 64], dtype=np.float32)
            out_bound = max(out_bound, float(np.max(np.sum(np.abs(rows.astype(np.float64)), axis=1))))
        return {
            "schema": SCHEMA, "preset": self.preset, "config": asdict(self.config),
            "compiler_source_sha256": self.compiler_hash,
            "source": deepcopy(self.source), "typed_contract": head_contract(), "ideal_bounds": ideal_bounds(self.config),
            "assigned_f32_rownorm_bound_before_execution_roundoff": {
                "input_max_row_l1": input_bound, "out_max_row_l1": out_bound,
                "hidden_abs": input_bound + 3.75 * math.sqrt(self.config.layers) * out_bound,
            },
            "construction": construction_contract(), "interpretation": INTERPRETATION,
        }


def build(preset, directory, chunk_mib=8):
    if type(chunk_mib) is not int or not 1 <= chunk_mib <= 64:
        raise ValueError("chunk_mib must be 1..64")
    directory = Path(directory)
    directory.parent.mkdir(parents=True, exist_ok=True)
    program = DirectProgram(preset)
    return write_checkpoint(directory, program.specs, program.fill,
                            metadata=program.metadata(), max_chunk_bytes=chunk_mib << 20)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preset", required=True, choices=tuple(PRESETS))
    parser.add_argument("--output", required=True)
    parser.add_argument("--chunk-mib", type=int, default=8)
    args = parser.parse_args()
    manifest = build(args.preset, args.output, args.chunk_mib)
    print(json.dumps({"output": str(Path(args.output).resolve()), "counts": manifest["counts"],
                      "ideal_bounds": manifest["metadata"]["ideal_bounds"]}, indent=2))


if __name__ == "__main__":
    main()
