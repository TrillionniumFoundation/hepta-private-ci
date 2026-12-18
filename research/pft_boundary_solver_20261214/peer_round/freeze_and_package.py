"""Create role-specific inputs/transport; never include the other role's seed."""
import argparse
import base64
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

from peer_round import canonical, digest, encode, identity, local_sources


WORKER_TEMPLATE = '''"""Role-specific frozen peer-round worker. No peer raw rows are embedded."""
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import zipfile

PAYLOAD = __PAYLOAD__
COMMAND = __COMMAND__
ROLE = __ROLE__
PHASE = __PHASE__


def main():
    root = Path.cwd().resolve()
    directory = root / "peer_round"
    directory.mkdir(exist_ok=False)
    for name, item in PAYLOAD.items():
        if Path(name).name != name:
            raise RuntimeError("unexpected payload path")
        raw = base64.b64decode(item["base64"], validate=True)
        if len(raw) != item["bytes"] or hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise RuntimeError("frozen input identity")
        with (directory / name).open("xb") as handle:
            handle.write(raw)
    begin = time.perf_counter_ns()
    run = subprocess.run([sys.executable, "-E", "-B"] + COMMAND,
                         cwd=directory, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         timeout=240, check=False)
    elapsed = time.perf_counter_ns() - begin
    (directory / "stdout.txt").write_bytes(run.stdout)
    (directory / "stderr.txt").write_bytes(run.stderr)
    result_file = directory / "output" / "result.json"
    result = json.loads(result_file.read_text()) if result_file.is_file() else None
    files = []
    for path in sorted(directory.rglob("*")):
        if path.is_symlink():
            raise RuntimeError("symlink in outputs")
        if path.is_file():
            raw = path.read_bytes()
            files.append({"path": path.relative_to(root).as_posix(), "bytes": len(raw),
                          "sha256": hashlib.sha256(raw).hexdigest()})
    archive_path = root / "peer_round_package.zip"
    with zipfile.ZipFile(archive_path, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for record in files:
            archive.write(root / record["path"], record["path"])
    raw = archive_path.read_bytes()
    manifest = {"schema": "hepta.peer-round.manifest.v1", "role": ROLE, "phase": PHASE,
                "files": files, "input_files": {k: {p: v[p] for p in ("bytes", "sha256")} for k,v in PAYLOAD.items()},
                "package": {"path": archive_path.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}}
    summary = {"schema": "hepta.peer-round.summary.v1", "role": ROLE, "phase": PHASE,
               "worker_returncode": run.returncode, "passed": run.returncode == 0 and result is not None,
               "worker_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               "wall_ns_including_worker": elapsed, "result": result,
               "scope": "two physical hosts, finite synthetic fixed-feature objective; no model-speed claim"}
    for name, content in (("peer_round_manifest.json", manifest), ("peer_round_summary.json", summary)):
        with (root / name).open("x") as handle:
            json.dump(content, handle, indent=2, sort_keys=True)
            handle.write("\\n")
    print(json.dumps({"passed": summary["passed"], "role": ROLE, "phase": PHASE,
                      "wall_ns_including_worker": elapsed}))
    if not summary["passed"]:
        raise SystemExit(run.returncode or 1)


if __name__ == "__main__":
    main()
'''


def prepare(root):
    inputs = root / "frozen_inputs"
    inputs.mkdir(exist_ok=False)
    configs = {role: {"role": role, "seed": hashlib.sha256(
        f"hepta-pft-peer-round-20261214-27970-{role}-v1".encode()).hexdigest()}
               for role in ("rog", "colab")}
    colab = [list(row) for row in identity(9)]
    colab[0][1], colab[0][8], colab[1][1] = F(1), F(1, 2), F(-1)
    common = {"version": 1, "epoch": "pft-peer-round-20261214-27970-v1", "generation": 17,
              "parent": "pft-research-fixed-synthetic-parent-v1",
              "features": "fixed-eight-rational-synthetic-features-plus-bias-v1",
              "target_units": "synthetic-rational-target-v1", "feature_width": 8,
              "actions": ["call", "put", "continue"], "lambda": "1/16",
              "source_sha256": local_sources(),
              "prior": encode([[F(((i + 2) * (j + 3)) % 7 - 3, 32) for j in range(3)] for i in range(9)]),
              "roles": {role: {"count": 384, "offset": offset,
                                "config_sha256": digest(configs[role]),
                                "local_from_canonical": encode(identity(9) if role == "rog" else colab)}
                        for role, offset in (("rog", 0), ("colab", 384))}}
    for name, value in [("common.json", common)] + [(f"{role}_config.json", config) for role, config in configs.items()]:
        (inputs / name).write_bytes(canonical(value))
    files = [root / name for name in ("peer_round.py", "affine_transport.py", "PROTOCOL.zh-CN.md")]
    files.extend(sorted(inputs.iterdir()))
    manifest = {"version": 1, "frozen_before_first_execution": True,
                "files": [{"path": path.relative_to(root).as_posix(), "bytes": path.stat().st_size,
                           "sha256": hashlib.sha256(path.read_bytes()).hexdigest()} for path in files]}
    (root / "source_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


def package(root, role, phase, output, own_packet=None, peer_packet=None):
    names = {name: root / name for name in ("peer_round.py", "affine_transport.py", "PROTOCOL.zh-CN.md")}
    names["common.json"] = root / "frozen_inputs" / "common.json"
    command = ["peer_round.py", "local" if phase == "generate" else "replica", "--common", "common.json", "--output-dir", "output"]
    if phase == "generate":
        names["own_config.json"] = root / "frozen_inputs" / f"{role}_config.json"
        command += ["--config", "own_config.json"]
    else:
        if own_packet is None:
            raise ValueError("merge needs own original packet")
        names["own_packet.json"] = Path(own_packet)
        command += ["--own-packet", "own_packet.json"]
    if peer_packet:
        names["peer_packet.json"] = Path(peer_packet)
        command += ["--peer-packet", "peer_packet.json"]
    payload = {}
    for name, path in names.items():
        raw = path.read_bytes()
        payload[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(), "base64": base64.b64encode(raw).decode()}
    source = WORKER_TEMPLATE.replace("__PAYLOAD__", repr(payload)).replace("__COMMAND__", repr(command)).replace("__ROLE__", repr(role)).replace("__PHASE__", repr(phase))
    output = Path(output)
    with output.open("x") as handle:
        handle.write(source)
    manifest = {"role": role, "phase": phase, "worker": {"path": output.name, "bytes": output.stat().st_size,
                "sha256": hashlib.sha256(output.read_bytes()).hexdigest()},
                "inputs": {k: {key: v[key] for key in ("bytes", "sha256")} for k, v in payload.items()}}
    output.with_suffix(".manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest["worker"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("freeze", "package"))
    parser.add_argument("--role", choices=("rog", "colab"))
    parser.add_argument("--phase", choices=("generate", "merge"))
    parser.add_argument("--output")
    parser.add_argument("--own-packet")
    parser.add_argument("--peer-packet")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    if args.mode == "freeze":
        prepare(root)
    else:
        package(root, args.role, args.phase, args.output, args.own_packet, args.peer_packet)
