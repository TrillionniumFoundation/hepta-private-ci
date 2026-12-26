"""Build a bounded cloud entry from the frozen direct-candidate input bundle."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import zipfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = Path(__file__).with_name("build_cloud_fast.py")
    spec = importlib.util.spec_from_file_location("r17_cloud_template", source)
    template = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(template)
    text = template.TEMPLATE
    replacements = {
        'prefix="hepta-r17-fast-"': 'prefix="hepta-r17-direct-"',
        'str(root / "run.py")': 'str(root / "direct" / "run.py")',
        'timeout=1750': 'timeout=550',
        'exceeded 1750 seconds': 'exceeded 550 seconds',
        'fast_artifacts.zip': 'direct_artifacts.zip',
        'fast_execution.json': 'direct_execution.json',
        'hepta.r17.cloud-fast-experiment.v1': 'hepta.r17.cloud-direct-experiment.v1',
        'semantic_runs=len(summary.get("semantic_replays", [])),':
            'unit_summary=summary.get("unit", {}),',
        'timing_runs=len(summary.get("timing_runs", [])),':
            'timing_runs=len(summary.get("runs", [])),',
    }
    for old, new in replacements.items():
        if old not in text:
            raise ValueError("expected template element absent: " + old)
        text = text.replace(old, new)
    import base64
    raw = args.bundle.read_bytes()
    # Container timestamps may change on reproduction. Pin every executed byte,
    # while recording the actual container hash in the generated task.
    with zipfile.ZipFile(args.bundle) as archive:
        manifest = archive.read("FROZEN_DIRECT.json")
        if hashlib.sha256(manifest).hexdigest() != "ed73d142b31cbc882d639dbeabc4e4ebe7a0f18e3b6f054df92e777386298cd4":
            raise ValueError("frozen direct manifest identity")
        expected_files = json.loads(manifest)["files"]
        names = archive.namelist()
        if len(names) != len(set(names)) or set(names) != set(expected_files) | {"FROZEN_DIRECT.json"}:
            raise ValueError("unexpected bundle members")
        for name, digest in expected_files.items():
            if hashlib.sha256(archive.read(name)).hexdigest() != digest:
                raise ValueError("frozen member identity: " + name)
    expected = hashlib.sha256(raw).hexdigest()
    task = ("BUNDLE_SHA = " + repr(expected) + "\n"
            + "PAYLOAD = " + repr(base64.b64encode(raw).decode()) + "\n" + text)
    compile(task, "r17_direct_cloud_task.py", "exec")
    with args.output.open("x") as stream:
        stream.write(task)
    print(json.dumps(dict(source=str(args.output), bytes=len(task.encode()),
                          sha256=hashlib.sha256(task.encode()).hexdigest(),
                          bundle_sha256=expected)))


if __name__ == "__main__":
    main()
