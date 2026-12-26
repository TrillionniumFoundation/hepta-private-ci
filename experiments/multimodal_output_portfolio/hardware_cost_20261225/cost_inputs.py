"""Copy pinned model/source words and observed-only requests; never import a model."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import random
import struct
import zipfile

PINS = {
    "native": "7aee1f0fa0e556c8043e81364b2ea35cafa66c4a82ec3fb25d3dc69ab07dc4c1",
    "all8": "355d583cf94c0393d159fd954c6f4953447f171c92f234c52d082bd63d16f9b5",
    "direct": "48653462fa0046324ce5d8673b4d501ac963a69f891e36319dd4b63ae2bc5bd6",
    "reference": "30c32ea876de0ba57f07cb1c0d347bee033d72ba0ba09acc9ddf4f3ecf48eb09",
}
SEGMENTS = {
    "cold": ("83a4c7b4d79d06e0d06ef23d864f4956cecdca773c629d5ca15406eb84eea688",
             "e22b6f6a65561324fc5db0d4be7222b9010f5fc3aefe8d123f4faeb25d4cc2db"),
    "warm": ("8a698accabfeb8ac901d029961209fe9d40d41c83c1f2204f3717c663b47cd27",
             "6e37ea6c65dd24cc286c61a40ee50cb54e6157802745ebe6cdce095a3ad71d71"),
}
MODES = (2, 3, 5, 0, 1)
PANELS = ("direct240", "direct480", "cold_emit", "warm_emit", "cold_a", "warm_a",
          "cold_aa", "warm_aa", "cold_sampled", "warm_sampled", "cold_greedy", "warm_greedy")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def pinned(path, expected):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("One original regular file is required")
    data = path.read_bytes()
    if sha(data) != expected:
        raise ValueError("An original archive/source identity differs")
    return data


def assemble(args):
    root = Path(args.output)
    root.mkdir(parents=True, exist_ok=False)
    members = {}

    def add(name, data):
        if name in members and members[name] != data:
            raise ValueError("Conflicting original member: " + name)
        members[name] = data

    with zipfile.ZipFile(io.BytesIO(pinned(args.native, PINS["native"]))) as native:
        for name in native.namelist():
            if name.startswith("models/") or name == "PAYLOAD.json":
                add(name, native.read(name))
        for row in range(256):
            sampled = native.read(f"requests/case{row:03}_mode0.hcsni")
            greedy = native.read(f"requests/case{row:03}_mode1.hcsni")
            if (len(sampled) != 580 or sampled[:8] != b"HCSNI002"
                    or sampled[:8] + sampled[12:564] != greedy[:8] + greedy[12:564]):
                raise ValueError("Original observed request words differ")
            for mode in MODES:
                data = sampled if mode == 0 else greedy if mode == 1 else (
                    sampled[:8] + struct.pack(">I", mode) + sampled[12:564] + bytes(16))
                add(f"requests/case{row:03}_mode{mode}.hcsni", data)

    with zipfile.ZipFile(io.BytesIO(pinned(args.all8, PINS["all8"]))) as mother:
        for panel, pins in SEGMENTS.items():
            for segment, digest in enumerate(pins, 1):
                name = f"cloud_training/{panel}_joint_seed17_segment{segment}/{panel}_joint_seed17_segment{segment}.original.zip"
                data = mother.read(name)
                if sha(data) != digest:
                    raise ValueError("Original all8 segment differs")
                with zipfile.ZipFile(io.BytesIO(data)) as child:
                    for item in ("checkpoint.npz", "run_summary.json", "training_history.json"):
                        add(f"lineage/{panel}/segment{segment}/{item}", child.read("results/training/" + item))
                    if segment == 2:
                        for item in child.namelist():
                            if item.startswith("sources/hepta_"):
                                add(item, child.read(item))

    with zipfile.ZipFile(io.BytesIO(pinned(args.direct, PINS["direct"]))) as mother:
        data = mother.read("seed17/artifacts/direct_restart_training_bundle.zip")
        if sha(data) != "6f9a4566790d5a63b97cc51229c8cd84b20e0ea668255ccfbb1b23a644a242a5":
            raise ValueError("Original direct restart bundle differs")
        with zipfile.ZipFile(io.BytesIO(data)) as child:
            for item in child.namelist():
                if item.startswith(("sources/direct_restart_20261225/", "sources/hepta_initial_state_20261225/")):
                    add(item, child.read(item))
            for source, destination in (
                ("inputs/original_checkpoint.npz", "lineage/direct240/checkpoint.npz"),
                ("inputs/original_summary.json", "lineage/direct240/run_summary.json"),
                ("results/training/checkpoint.npz", "lineage/direct480/checkpoint.npz"),
                ("results/training/run_summary.json", "lineage/direct480/run_summary.json"),
            ):
                add(destination, child.read(source))
            # Only output/reference arrays are copied. No reward, label, target or CE array is read.
            for arm, label in (("direct240", "original240"), ("direct480", "explicit_restart240")):
                with zipfile.ZipFile(io.BytesIO(child.read(f"results/fixed_validation/{label}.law.npz"))) as law:
                    for field in ("outputs", "image_u8", "probability", "encoded", "features", "indices"):
                        add(f"reference/{arm}/{field}.npy", law.read(field + ".npy"))
    add("sources/reference/native_compare_support.py", pinned(args.reference, PINS["reference"]))
    rng = random.Random(202612256)

    def orders(count):
        result = []
        for _ in range(22):
            order = list(range(count))
            rng.shuffle(order)
            result.append(order)
        return result

    add("SCHEDULE.json", canonical({"seed": 202612256, "native_sweeps": orders(2560),
                                   "python_panels": {name: orders(256) for name in PANELS},
                                   "python_panel_order": PANELS}))
    for name, data in sorted(members.items()):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
    manifest = {"schema": "hepta.cost.inputs.v2", "originals": PINS, "models": ["cold", "warm"],
                "rows": 256, "native_modes": MODES, "native_cases": 2560, "python_panels": PANELS,
                "model_calls_during_assembly": 0, "dataset_archive_accessed": False,
                "label_target_reward_arrays_deserialized": False,
                "files": {name: {"bytes": len(data), "sha256": sha(data)}
                          for name, data in sorted(members.items())}}
    (root / "MANIFEST.json").write_bytes(canonical(manifest))
    print(json.dumps({"files": len(members), "manifest_sha256": sha(canonical(manifest)),
                      "model_calls": 0}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for option in ("native", "all8", "direct", "reference", "output"):
        parser.add_argument("--" + option, required=True)
    assemble(parser.parse_args())
