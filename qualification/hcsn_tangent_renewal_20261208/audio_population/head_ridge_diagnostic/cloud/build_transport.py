"""Prepare three bounded head-ridge wrappers without executing them.

The embedded overlay and generated sources remain outside the Git repository.
Original data are reused only after checking their old content-addressed parts.
"""

import argparse
import ast
import base64
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import stat
import zipfile


HERE = Path(__file__).resolve().parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save_immutable(path, data):
    if path.exists():
        if path.read_bytes() != data:
            raise FileExistsError("Prepared transport file already has different bytes: " + path.name)
        return
    with path.open("xb") as output:
        output.write(data)


def files_in_zip(blob):
    files = {}
    seen = set()
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        for member in archive.infolist():
            name = PurePosixPath(member.filename)
            canonical = name.as_posix() + ("/" if member.is_dir() else "")
            if (name.is_absolute() or ".." in name.parts or "\\" in member.filename
                    or member.filename != canonical or member.filename in seen
                    or stat.S_ISLNK(member.external_attr >> 16)):
                raise ValueError("Unsafe, duplicate or noncanonical archive member.")
            seen.add(member.filename)
            if not member.is_dir():
                files[member.filename] = archive.read(member)
    return files


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--overlay", type=Path, required=True)
    parser.add_argument("--original-bundle", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    if arguments.output.resolve().is_relative_to(HERE.parents[4].resolve()):
        raise ValueError("Base64-bearing temporary sources must remain outside the Git repository.")
    protocol_bytes = (HERE / "EXECUTION_PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_bytes)
    original = arguments.original_bundle.read_bytes()
    if (len(original) != protocol["original_bundle_bytes"]
            or sha(original) != protocol["original_bundle_sha256"]):
        raise ArithmeticError("Original mother archive identity mismatch.")
    original_files = files_in_zip(original)
    for path_key, hash_key in (
        ("audio_population/SOURCE_MANIFEST.json", "original_source_manifest_sha256"),
        ("audio_population/TRAINING_PROTOCOL.json", "original_training_protocol_sha256"),
    ):
        if sha(original_files[path_key]) != protocol[hash_key]:
            raise ArithmeticError("Original frozen scientific identity mismatch.")
    old_manifest_bytes = (HERE.parents[1] / "cloud/TRANSPORT_MANIFEST.json").read_bytes()
    if sha(old_manifest_bytes) != protocol["original_transport_manifest_sha256"]:
        raise ArithmeticError("Original four-part transport manifest identity mismatch.")
    old_transport = json.loads(old_manifest_bytes)
    original_chunks = [{key: row[key] for key in ("name", "bytes", "sha256")}
                       for row in old_transport["transfer_sources"]]
    if len(original_chunks) != 4:
        raise ArithmeticError("The frozen original package must have exactly four parts.")
    offset = 0
    for chunk in original_chunks:
        part = original[offset:offset + chunk["bytes"]]
        if sha(part) != chunk["sha256"]:
            raise ArithmeticError("Original part differs from its published identity.")
        offset += chunk["bytes"]
    if offset != len(original):
        raise ArithmeticError("Original chunk lengths do not cover the complete mother archive.")
    overlay = arguments.overlay.read_bytes()
    if len(overlay) != protocol["overlay_bytes"] or sha(overlay) != protocol["overlay_sha256"]:
        raise ArithmeticError("Diagnostic overlay identity mismatch.")
    overlay_files = files_in_zip(overlay)
    if original_files.keys() & overlay_files.keys():
        raise ValueError("The overlay must add files without replacing any original member.")
    for path_key, hash_key in (
        ("diagnostic_source_manifest_path", "diagnostic_source_manifest_sha256"),
        ("diagnostic_protocol_path", "diagnostic_protocol_sha256"),
    ):
        if sha(overlay_files[protocol[path_key]]) != protocol[hash_key]:
            raise ArithmeticError("Diagnostic manifest or protocol differs from the frozen plan.")
    if protocol["entrypoint"] not in overlay_files:
        raise ValueError("The exact diagnostic entrypoint must be contained in the frozen overlay.")
    specification = {key: protocol[key] for key in (
        "original_bundle_sha256", "original_bundle_bytes", "original_source_manifest_sha256",
        "original_training_protocol_sha256", "overlay_sha256", "overlay_bytes",
        "diagnostic_source_manifest_path", "diagnostic_source_manifest_sha256",
        "diagnostic_protocol_path", "diagnostic_protocol_sha256", "entrypoint",
    )}
    scientific = protocol["scientific_runs"]
    specification.update({key: scientific[key] for key in (
        "seeds_in_order", "child_wall_timeout_seconds", "interrupt_grace_seconds",
        "terminate_grace_seconds", "kill_grace_seconds",
    )})
    specification["original_chunks"] = original_chunks
    specification["overlay_file_sha256"] = {name: sha(data) for name, data in overlay_files.items()}
    base_runner = (HERE / "seed_runner.py").read_text()
    specification["wrapper_template_sha256"] = sha(base_runner.encode())
    specification["execution_protocol_sha256"] = sha(protocol_bytes)
    encoded = base64.b64encode(overlay).decode("ascii")
    arguments.output.mkdir(parents=True, exist_ok=True)
    rows = []
    for seed in scientific["seeds_in_order"]:
        source = (base_runner + "\n\nrun_seed(" + str(seed) + ", " + repr(specification)
                  + ", " + repr(encoded) + ")\n").encode()
        ast.parse(source)
        if len(source) > protocol["official_source_bytes_max"]:
            raise ArithmeticError("Embedded overlay and wrapper exceed the official source limit.")
        name = f"head_ridge_seed_{seed}.py"
        save_immutable(arguments.output / name, source)
        rows.append({"role": f"head_ridge_seed_{seed}", "seed": seed,
                     "source_name": name, "source_bytes": len(source),
                     "source_sha256": sha(source),
                     "artifact": f"audio_population_head_ridge_seed_{seed}.zip",
                     "official_wall_cap_seconds": scientific["official_wall_cap_seconds"]})
    manifest = {
        "scope": "Prepared immutable wrapper identities; preparation executes no compilation, fitting, or cloud dispatch.",
        "original_bundle_sha256": protocol["original_bundle_sha256"],
        "original_transport_manifest_sha256": sha(old_manifest_bytes),
        "overlay_sha256": protocol["overlay_sha256"],
        "overlay_bytes": len(overlay),
        "overlay_file_sha256": specification["overlay_file_sha256"],
        "execution_protocol_sha256": sha(protocol_bytes),
        "builder_sha256": sha(Path(__file__).read_bytes()),
        "seed_runner_sha256": sha((HERE / "seed_runner.py").read_bytes()),
        "scientific_sources": rows,
        "provider_identities_omitted": True,
        "temporary_sources_not_git_blobs": True,
    }
    data = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    save_immutable(arguments.output / "TRANSPORT_MANIFEST.json", data)
    save_immutable(HERE / "TRANSPORT_MANIFEST.json", data)
    print(json.dumps({"prepared_sources": len(rows), "scientific_execution_started": False,
                      "manifest_sha256": sha(data),
                      "maximum_source_bytes": max(row["source_bytes"] for row in rows)}, indent=2))


if __name__ == "__main__":
    main()
