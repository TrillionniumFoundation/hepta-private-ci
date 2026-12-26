#!/usr/bin/env python3
"""Produce new immutable images and a private reversible mutation plan.

This command writes only the fixed, previously absent owned candidate directory.
It never installs a wrapper/map, invokes a provider, or reads accounts/credentials.
"""
from __future__ import annotations

import argparse
import ast
import base64
import importlib.util
import json
import os
from pathlib import Path
import sys
import traceback

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE))
from release_common import (STAGED, canonical, digest, ensure_directory,
                            parent_contract, parse, regular, save,
                            source_admission, source_publication, write_new)
from release_routes import (colab_images, colab_routing, compute_images,
                            kaggle_images, wrapper_images)
from release_qualification import admit as admit_qualification


def module_dispatcher(raw):
    # Exact byte-preserved normal validator; no patching or function replacement.
    path = SOURCE / "retained/release_dispatcher.py"
    if regular(path) != raw:
        raise ValueError("Retained validator original mismatch")
    spec = importlib.util.spec_from_file_location("cloud_release_original_dispatcher", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def load_group(contract, evidence):
    root = Path(contract["parent"])
    files = {}
    for name, expected in sorted(contract["files"].items()):
        raw = regular(root / name, expected)
        files[name] = raw
        evidence.append({"path": str(root / name), "bytes": len(raw), "sha256": digest(raw)})
    return files


def store_group(name, target, files, groups):
    if type(files) is not dict or not 1 <= len(files) <= 128:
        raise ValueError("Bounded complete release closure required")
    rows = []
    for relative_name, raw in sorted(files.items()):
        path = STAGED / "releases" / name / relative_name
        write_new(path, raw)
        if path.suffix == ".py":
            compile(ast.parse(raw, filename=str(path)), str(path), "exec", dont_inherit=True)
        rows.append({"path": relative_name, "bytes": len(raw), "sha256": digest(raw)})
    groups.append({"name": name, "target": target, "files": rows,
                   "total_bytes": sum(row["bytes"] for row in rows)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--qualification-controls", type=Path, required=True)
    parser.add_argument("--qualification-controls-sha256", required=True)
    args = parser.parse_args()
    admission = source_admission(SOURCE, args.source_manifest_sha256)
    publication = source_publication(SOURCE, admission)
    parents = parent_contract(SOURCE)
    qualification = admit_qualification(parents, args.qualification_controls,
                                       args.qualification_controls_sha256)
    if any(parents[k].get("source_inventory_pending") for k in ("kaggle_ordinary", "kaggle_sunfo_shadow")):
        raise ValueError("Actual parent inventory must be frozen before staging")
    if STAGED.exists():
        raise FileExistsError("Fixed candidate already exists; no new name or implicit retry")
    ensure_directory(STAGED)
    save(STAGED / "SOURCE_ADMISSION.json", admission)
    save(STAGED / "SOURCE_PUBLICATION.json", publication)
    save(STAGED / "QUALIFICATION_ADMISSION.json", qualification)
    evidence, groups = [], []
    try:
        originals = {key: load_group(parents[key], evidence) for key in
                     ("compute", "colab", "kaggle_ordinary", "kaggle_sunfo_shadow")}
        compute = parents["compute"]
        for name, sha in (("bootstrap_fixed.py", compute["bootstrap_sha256"]),
                          ("runtime-files.json", compute["manifest_sha256"])):
            raw = regular(Path(compute["parent"]) / name, sha)
            originals["compute"][name] = raw
            evidence.append({"path": str(Path(compute["parent"]) / name), "bytes": len(raw), "sha256": digest(raw)})
        overlays = {}
        for name, row in parents["overlays"].items():
            raw = regular(SOURCE / "overlays" / name, row["sha256"])
            if len(raw) != row["bytes"]:
                raise ValueError("Qualified overlay bytes mismatch")
            overlays[name] = raw
        old_wrappers = {}
        for name, row in parents["wrappers"].items():
            raw = regular(Path(row["path"]), row["sha256"])
            old_wrappers[name] = raw
            evidence.append({"path": row["path"], "bytes": len(raw), "sha256": digest(raw)})
        launcher_path = Path(parents["kaggle_ordinary"]["launcher_parent"]) / "account_launcher.py"
        old_launcher = regular(launcher_path, parents["kaggle_ordinary"]["launcher_sha256"])
        evidence.append({"path": str(launcher_path), "bytes": len(old_launcher), "sha256": digest(old_launcher)})
        map_path = Path(parents["colab"]["route_path"])
        old_map = regular(map_path, parents["colab"]["route_sha256"])
        # Private route bytes include old observation identities, never credentials.
        write_new(STAGED / "private_prior/release-map.original.json", old_map)
        dispatcher_raw = regular(Path(parents["colab"]["dispatcher"]),
                                 parents["colab"]["dispatcher_sha256"])
        dispatcher = module_dispatcher(dispatcher_raw)
        dispatcher._routing_envelope(parse(old_map))
        new_compute = compute_images(parents, originals["compute"], overlays["hepta_compute_base.py"])
        new_colab = colab_images(parents, originals["colab"], overlays["colab_manage.py"])
        new_ordinary = kaggle_images(originals["kaggle_ordinary"], overlays["kaggle_ordinary_transport.py"])
        new_sunfo = kaggle_images(originals["kaggle_sunfo_shadow"], overlays["kaggle_sunfo_transport.py"])
        new_wrappers = wrapper_images(parents, old_wrappers["compute"], old_wrappers["kaggle"], old_launcher)
        new_map = colab_routing(parents, old_map, new_colab)
        _, _, _, new_control, _ = dispatcher._routing_envelope(parse(new_map))
        store_group("compute", parents["compute"]["target"], new_compute, groups)
        store_group("colab_control", parents["colab"]["target"], new_colab, groups)
        store_group("kaggle_ordinary", parents["kaggle_ordinary"]["target"], new_ordinary, groups)
        store_group("kaggle_launcher", parents["kaggle_ordinary"]["launcher_target"],
                    {"account_launcher.py": new_wrappers["ordinary_launcher"]}, groups)
        store_group("kaggle_sunfo_shadow", parents["kaggle_sunfo_shadow"]["target"], new_sunfo, groups)
        # Existing validator checks the owned staged bytes/interpreter. The live
        # destination is checked again after create-only publication, before activation.
        staged_control = dict(new_control)
        staged_control["directory"] = str(STAGED / "releases/colab_control")
        dispatcher._verify_release(staged_control)
        images = []
        for label, path, before, after in (
            ("colab_map", str(map_path), old_map, new_map),
            ("kaggle_wrapper", parents["wrappers"]["kaggle"]["path"], old_wrappers["kaggle"], new_wrappers["kaggle"]),
            ("compute_wrapper", parents["wrappers"]["compute"]["path"], old_wrappers["compute"], new_wrappers["compute"])):
            write_new(STAGED / "private_prior" / (label + ".original"), before)
            write_new(STAGED / "activation_images" / label, after)
            images.append({"label": label, "path": path,
                           "before": {"bytes": len(before), "sha256": digest(before),
                                      "base64": base64.b64encode(before).decode()},
                           "after": {"bytes": len(after), "sha256": digest(after),
                                     "base64": base64.b64encode(after).decode()}})
        if sum(group["total_bytes"] for group in groups) > 16 * 1024 * 1024:
            raise ValueError("Complete candidate source cap")
        save(STAGED / "ACTIVATION_IMAGES.private.json",
             {"schema": "cloud-readiness-release.activation-images.v1", "source_admission": admission,
              "qualification_controls_sha256": args.qualification_controls_sha256,
              "images": images, "install_order": [row["label"] for row in images],
              "restore_order": [row["label"] for row in reversed(images)]})
        save(STAGED / "GROUPS.json", {"schema": "cloud-readiness-release.groups.v1", "groups": groups})
        save(STAGED / "PARENT_READBACK.json", {"files": evidence, "parent_files_read": len(evidence)})
        groups_sha = digest(regular(STAGED / "GROUPS.json"))
        activation_sha = digest(regular(STAGED / "ACTIVATION_IMAGES.private.json"))
        result = {"schema": "cloud-readiness-release.candidate.v1", "passed": True,
                  "groups_sha256": groups_sha, "activation_images_sha256": activation_sha,
                  "source_admission": admission, "source_publication": publication, "qualification": qualification,
                  "groups": len(groups),
                  "files": sum(len(g["files"]) for g in groups),
                  "group_bytes": sum(g["total_bytes"] for g in groups),
                  "activation_images": [{k: v for k, v in row.items() if k not in ("before", "after")} |
                                        {"before": {k: v for k, v in row["before"].items() if k != "base64"},
                                         "after": {k: v for k, v in row["after"].items() if k != "base64"}} for row in images],
                  "old_validator_unchanged": True, "normal_validator_staged_closure_passed": True,
                  "sunfo_shadow_activated": False, "production_installs": 0,
                  "accounts_reads": 0, "credentials_reads": 0, "provider_calls": 0}
        save(STAGED / "RESULT.json", result)
    except BaseException as exc:
        save(STAGED / "FAILURE.original.json", {"type": type(exc).__name__, "traceback": traceback.format_exc(),
                                               "completed_parent_reads": evidence, "completed_groups": groups})
        raise
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
