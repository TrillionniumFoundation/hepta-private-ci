"""Package pinned offline inputs and v2 comparison with the fixed R17 wrapper."""
import argparse
import base64
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import zipfile

HERE = Path(__file__).resolve().parent
TEMPLATE_SHA = "db7780b18d5e9f130e49af5be48a21a14f8efcac2c17e8b9c1e750ac8d1a7569"
DIRECT_SHA = "ed73d142b31cbc882d639dbeabc4e4ebe7a0f18e3b6f054df92e777386298cd4"
COMPARE_SHA = "2d864652a59d00d799e8cce05cc4bbd3b513c86a8a94addd2a79fba32bc2b9a0"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def checked(path, expected):
    raw = path.read_bytes()
    require(digest(raw) == expected, "source identity: " + str(path))
    return raw


def main(args):
    require(not args.output.exists(), "create-only cloud output directory")
    checked(args.template, TEMPLATE_SHA)
    spec = importlib.util.spec_from_file_location("r18_cloud_template", args.template)
    template = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(template)
    raw = checked(HERE / "DIRECT_FROZEN.json", COMPARE_SHA)
    comparison = json.loads(raw)
    payload = {"sparse/vector_v2/DIRECT_FROZEN.json": raw}
    candidates = dict(comparison["files"])
    nested = json.loads(checked(HERE / "FROZEN_IMPLEMENTATION.json", candidates["FROZEN_IMPLEMENTATION.json"]))
    candidates.update(nested["files"])
    for name, expected in candidates.items():
        path = (HERE / name).resolve()
        require(path.is_relative_to(HERE.parent), "candidate package path")
        payload["sparse/" + str(path.relative_to(HERE.parent))] = checked(path, expected)
    direct_raw = checked(args.inputs / "direct/FROZEN_DIRECT.json", DIRECT_SHA)
    direct = json.loads(direct_raw)
    for name, expected in direct["files"].items():
        parts = Path(name).parts
        require(not Path(name).is_absolute() and ".." not in parts, "input package path")
        payload[name] = checked(args.inputs / name, expected)
    payload["direct/FROZEN_DIRECT.json"] = direct_raw
    payload["FROZEN_DIRECT.json"] = direct_raw
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, content in sorted(payload.items()):
            entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, content, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    raw = buffer.getvalue()
    text = template.TEMPLATE
    old_command = ('process = subprocess.run([sys.executable, "-B", str(root / "run.py"), "--mode", "full",\n'
                   '                                      "--output", str(result_dir)], cwd=root,')
    command = ('process = subprocess.run([sys.executable, "-B", str(root / "sparse/vector_v2/direct_compare.py"),\n'
               '                                      "--fast", str(root / "fast"), "--direct", str(root / "direct"),\n'
               '                                      "--output", str(result_dir / "experiment")], cwd=root,')
    replacements = {
        'prefix="hepta-r17-fast-"': 'prefix="hepta-r18-sparse-direct-"',
        old_command: command,
        'timeout=1750': 'timeout=550',
        'exceeded 1750 seconds': 'exceeded 550 seconds',
        'summary_path = result_dir / "results.json"': 'summary_path = result_dir / "experiment" / "results.json"',
        'fast_artifacts.zip': 'sparse_direct_artifacts.zip',
        'fast_execution.json': 'sparse_direct_execution.json',
        'hepta.r17.cloud-fast-experiment.v1': 'hepta.r18.cloud-sparse-direct.v1',
        'summary.get("completed_mode") == "full"': 'summary.get("complete") is True',
        'semantic_runs=len(summary.get("semantic_replays", [])),': 'expected_timing_runs=12,',
        'timing_runs=len(summary.get("timing_runs", [])),': 'timing_runs=len(summary.get("runs", [])),',
    }
    for old, new in replacements.items():
        require(text.count(old) >= 1, "template element absent: " + old)
        text = text.replace(old, new)
    task = "BUNDLE_SHA = " + repr(digest(raw)) + "\nPAYLOAD = " + repr(base64.b64encode(raw).decode()) + "\n" + text
    compile(task, "sparse_direct_cloud_task.py", "exec")
    receipt = dict(schema="hepta-r18-sparse-direct-cloud-package-v1", direct_comparison_manifest_sha256=COMPARE_SHA,
        template_sha256=TEMPLATE_SHA, builder_sha256=digest(Path(__file__).read_bytes()),
        task_sha256=digest(task.encode()), task_bytes=len(task.encode()), bundle_sha256=digest(raw), bundle_bytes=len(raw),
        files={name: dict(bytes=len(content), sha256=digest(content)) for name, content in sorted(payload.items())},
        experiment_executed=False)
    args.output.mkdir(parents=True)
    for name, content in (("inputs.zip", raw), ("task.py", task.encode()),
                          ("PACKAGE.json", (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode())):
        with (args.output / name).open("xb") as out:
            out.write(content)
    print(json.dumps({key: receipt[key] for key in ("task_sha256", "task_bytes", "bundle_sha256", "bundle_bytes")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--template", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args())
