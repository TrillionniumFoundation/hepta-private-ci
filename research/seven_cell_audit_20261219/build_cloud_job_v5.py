"""Build two public shard wrappers around one dependency-closed source image.

Only repository Python sources and the frozen protocol enter the payload.
Scientific inputs/checkpoints/results are never embedded as a substitute for
provider private-input capabilities. Full job SHAs differ by JOB_SHARD only.
"""

import argparse
import ast
import base64
import hashlib
import io
import json
import lzma
from pathlib import Path
import re
import zipfile


PACKAGES = ("hepta_cells", "hepta_pred1")
# Dynamic path/importlib loads in the cold entry are explicit roots, in addition
# to AST-resolved imports (including imports inside functions).
ROOT_MODULES = (
    "hepta_cells.joint_continual_sealed_v2",
    "hepta_cells.joint_continual_verify_v2",
    "hepta_cells.joint_continual_verify_owner_v2",
    "hepta_cells.joint_continual_verify",
    "hepta_cells.joint_continual_study_v2",
    "hepta_cells.test_joint_continual_selection_v2",
    "hepta_cells.test_joint_continual_evidence_v2",
    "hepta_cells.test_joint_continual_sealed_v2",
)
LIMIT = 262144


def sha(data):
    return hashlib.sha256(data).hexdigest()


def module_path(root, name):
    if name.split(".")[0] not in PACKAGES:
        return None
    stem = root / "scripts" / Path(*name.split("."))
    candidates = (stem.with_suffix(".py"), stem / "__init__.py")
    return next((path for path in candidates if path.is_file()), None)


def dependency_closure(root):
    pending, found = list(ROOT_MODULES) + list(PACKAGES), {}
    while pending:
        name = pending.pop()
        if name in found:
            continue
        path = module_path(root, name)
        if (
            path is None
            or path.is_symlink()
            or not path.resolve().is_relative_to(root.resolve())
        ):
            raise ValueError("unresolved or nonlocal explicit dependency: " + name)
        data = path.read_bytes()
        found[name] = (path, data)
        package = name if path.name == "__init__.py" else name.rpartition(".")[0]
        for node in ast.walk(ast.parse(data, filename=str(path))):
            candidates = []
            if isinstance(node, ast.Import):
                candidates = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    parts = package.split(".")
                    base = ".".join(parts[: len(parts) - node.level + 1])
                    target = ".".join(x for x in (base, node.module) if x)
                else:
                    target = node.module or ""
                candidates = [target] + [
                    target + "." + alias.name for alias in node.names
                ]
            for candidate in candidates:
                if module_path(root, candidate) is not None:
                    pending.append(candidate)
    return found


def build(output, shard, base_commit, extract_to=None):
    if (
        type(shard) is not int
        or shard not in (0, 1)
        or not re.fullmatch("[0-9a-f]{40}", base_commit)
    ):
        raise ValueError("fixed shard and full declared base commit required")
    here = Path(__file__).resolve().parent
    root = here.parent.parent
    dependencies = dependency_closure(root)
    contents = {
        str(path.relative_to(root)): data for path, data in dependencies.values()
    }
    for path in (
        here / "joint_continual_protocol_v2.json",
        here / "cloud_runner_v5.py",
        Path(__file__).resolve(),
    ):
        contents[str(path.relative_to(root))] = path.read_bytes()
    protocol_name = (
        "research/seven_cell_audit_20261219/joint_continual_protocol_v2.json"
    )
    protocol = json.loads(contents[protocol_name])
    if (
        protocol["schema"] != "hepta.joint-continual-protocol.v2"
        or protocol["confirmation_seeds"] != list(range(2026121941, 2026121949))
        or protocol["primary_comparison"] != "joint_minus_enumeration"
    ):
        raise ValueError("unexpected frozen scientific protocol")
    manifest = dict(
        schema="hepta.seven-cell-source-image.v5",
        base_commit=base_commit,
        entry_roots=list(ROOT_MODULES),
        closure="transitive local Python AST imports plus declared dynamic loader roots",
        modules=sorted(dependencies),
        files={name: sha(data) for name, data in sorted(contents.items())},
        protocol_sha256=sha(contents[protocol_name]),
        private_inputs_embedded=False,
    )
    contents["SOURCE_MANIFEST.json"] = (
        json.dumps(manifest, sort_keys=True, indent=2) + "\n"
    ).encode()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive:
        for name, data in sorted(contents.items()):
            archive.writestr(
                zipfile.ZipInfo(name, date_time=(2026, 12, 19, 0, 0, 0)), data
            )
    payload = lzma.compress(buffer.getvalue(), preset=9)
    template = contents["research/seven_cell_audit_20261219/cloud_runner_v5.py"]
    common = (
        template.decode()
        .replace("__FROZEN_SOURCE_BASE64__", base64.b64encode(payload).decode())
        .replace("__FROZEN_SOURCE_SHA256__", sha(payload))
        .replace("__RUNNER_TEMPLATE_SHA256__", sha(template))
    )
    # This public integer is the only difference between the two complete jobs.
    job = (f"JOB_SHARD = {shard}\n" + common).encode()
    if len(job) > LIMIT:
        raise ValueError(
            f"dependency-closed job exceeds source limit: {len(job)} > {LIMIT}"
        )
    for name, data in contents.items():
        if name.endswith(".py"):
            compile(data, name, "exec")
    compile(job, str(output), "exec")
    for name, checksum in manifest["files"].items():
        if sha((root / name).read_bytes()) != checksum:
            raise ValueError("source changed during image construction: " + name)
    with output.open("xb") as stream:
        stream.write(job)
    if extract_to is not None:
        extract_to.mkdir(parents=True, exist_ok=False)
        for name, data in contents.items():
            target = extract_to / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    report = dict(
        schema="hepta.seven-cell-cloud-job-build.v5",
        output=str(output),
        job_shard=shard,
        bytes=len(job),
        limit_bytes=LIMIT,
        file_count=len(manifest["files"]),
        module_count=len(dependencies),
        source_payload_sha256=sha(payload),
        source_zip_sha256=sha(buffer.getvalue()),
        source_manifest_sha256=sha(contents["SOURCE_MANIFEST.json"]),
        common_runner_sha256=sha(common.encode()),
        runner_template_sha256=sha(template),
        full_job_sha256=sha(job),
        source_manifest=manifest,
    )
    with output.with_suffix(output.suffix + ".manifest.json").open("x") as stream:
        json.dump(report, stream, sort_keys=True, indent=2)
        stream.write("\n")
    return {key: value for key, value in report.items() if key != "source_manifest"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--shard", type=int, choices=(0, 1), required=True)
    parser.add_argument("--base-commit", required=True)
    parser.add_argument("--extract-to", type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.output, args.shard, args.base_commit, args.extract_to)))
