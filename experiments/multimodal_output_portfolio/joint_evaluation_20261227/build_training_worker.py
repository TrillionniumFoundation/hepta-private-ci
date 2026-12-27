"""Package the pinned R3 training source using the qualified public download wrapper."""

import argparse
import base64
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import zipfile


def main(args):
    spec = importlib.util.spec_from_file_location("r2_wrapper_builder", args.r2_builder)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    template = module.WORKER.replace("R2", "R3").replace("r2", "r3")
    old = '''    command = [sys.executable, str(work / "r3/run_experiment.py"), "--phase", "train",
               "--input-root", str(work / "inputs"), "--legacy-source", str(work / "legacy"),
               "--method", str(work / "r3/method.py"), "--seed", str(SEED), "--output", str(output)]'''
    new = '''    command = [sys.executable, str(work / "r3/train_joint.py"),
               "--root", str(work / "inputs"), "--seed", str(SEED), "--output", str(output)]'''
    if template.count(old) != 1:
        raise ValueError("Wrapper command template changed")
    template = template.replace(old, new)
    old = '''    source = fetch(DOWNLOADS["legacy_source"])
    for blob, prefix in ((restored, "inputs/"), (source, "legacy/")):'''
    if template.count(old) != 1:
        raise ValueError("Wrapper download template changed")
    template = template.replace(old, '''    for blob, prefix in ((restored, "inputs/"),):''')
    old_index = json.loads(args.r2_index.read_text())
    downloads = old_index["train_seed1103.py"]["download_contracts"].copy()
    downloads.pop("legacy_source")
    source_names = ("reverse_array.py", "joint_model.py", "execution.py", "train_joint.py", "PROTOCOL.json")
    core_members = {"r3/" + name: (args.joint / name).read_bytes() for name in source_names}
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, blob in sorted(core_members.items()):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, blob)
    core = stream.getvalue()
    args.output.mkdir(parents=True, exist_ok=False)
    index = {}
    for seed in (1103, 2207, 3301):
        inputs = ("inputs/old_bundle/data/train.npz", "inputs/v2_selection/policies.json",
                  f"inputs/old_bundle/run/training/seed_{seed}/joint.npz")
        manifest = {name: {"bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest()}
                    for name, blob in core_members.items()}
        manifest.update({name: old_index[f"train_seed{seed}.py"]["input_members"][name] for name in inputs})
        source = template.replace("@SEED@", str(seed)).replace("@SHA@", hashlib.sha256(core).hexdigest())
        source = source.replace("@PAYLOAD@", base64.b85encode(core).decode())
        source = source.replace("@DOWNLOADS@", repr(downloads)).replace("@MANIFEST@", repr(manifest))
        name = f"train_joint_seed{seed}.py"
        path = args.output / name
        path.write_text(source)
        index[name] = {"bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                       "core_bytes": len(core), "source_commit": "8a617596112898a23aaeba0fdc8ff7aa511c61d7",
                       "input_members": manifest, "download_contracts": downloads,
                       "wrapper_template_sha256": hashlib.sha256(args.r2_builder.read_bytes()).hexdigest(),
                       "expected_artifacts": [f"r3_seed{seed}_receipt.json", f"r3_seed{seed}_artifacts.zip"]}
    (args.output / "CLOUD_SOURCE_INDEX.json").write_text(json.dumps(index, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--joint", type=Path, required=True)
    parser.add_argument("--r2-builder", type=Path, required=True)
    parser.add_argument("--r2-index", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args())
