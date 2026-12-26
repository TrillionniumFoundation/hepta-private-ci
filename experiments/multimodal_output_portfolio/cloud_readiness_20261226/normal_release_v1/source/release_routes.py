"""Pure manifest production; no current file is written by these functions."""
from __future__ import annotations

import copy
from release_common import canonical, digest, identity_digest, one_replace, parse


def compute_images(parents, originals, base_overlay):
    contract = parents["compute"]
    files = dict(originals)
    if digest(files["hepta_compute_base.py"]) != contract["files"]["hepta_compute_base.py"]:
        raise ValueError("Retained compute parent")
    files["hepta_compute_base.py"] = base_overlay
    old_relative = contract["parent"].removeprefix(parents["home"] + "/")
    new_relative = contract["target"].removeprefix(parents["home"] + "/")
    files["bootstrap_fixed.py"] = one_replace(files["bootstrap_fixed.py"], old_relative, new_relative)
    old = parse(files["runtime-files.json"])
    if old != {"schema": "hepta-kaggle-adoption-runtime-files-v1", "files": contract["files"]}:
        raise ValueError("Retained runtime manifest")
    new_manifest = {"schema": old["schema"], "files": dict(old["files"])}
    new_manifest["files"]["hepta_compute_base.py"] = digest(base_overlay)
    files["runtime-files.json"] = canonical(new_manifest)
    return files


def colab_images(parents, originals, manage_overlay):
    files = dict(originals)
    if digest(files["manage_colab.py"]) != parents["colab"]["files"]["manage_colab.py"]:
        raise ValueError("Retained Colab parent")
    files["manage_colab.py"] = manage_overlay
    return files


def colab_routing(parents, original_map_raw, new_files):
    old = parse(original_map_raw)
    if old.get("schema") != 3 or set(old) != {"schema", "original_routing", "observation"}:
        raise ValueError("Exact retained schema-3 route required")
    if digest(original_map_raw) != parents["colab"]["route_sha256"]:
        raise ValueError("Retained routing bytes changed")
    new = copy.deepcopy(old)
    original = new["original_routing"]
    if original.get("schema") != 2 or set(original) != {"schema", "job_registry", "control"}:
        raise ValueError("Retained control envelope required")
    control = original["control"]
    if control["directory"] != parents["colab"]["parent"] or control["files"] != parents["colab"]["files"]:
        raise ValueError("Retained control identity")
    control["label"] = parents["colab"]["label"]
    control["directory"] = parents["colab"]["target"]
    control["files"] = {name: digest(raw) for name, raw in new_files.items()}
    control["sha256"] = identity_digest("hepta.colab.control-closure.v1",
                                       {k: v for k, v in control.items() if k != "sha256"})
    # The existing observation envelope binds original_routing. Regenerate
    # only that derived digest and its enclosing identity; no job/runner/source
    # list is replaced, removed or extended.
    observation = new["observation"]
    observation["base_routing_sha256"] = identity_digest("hepta.colab.original-routing.v1", original)
    observation["sha256"] = identity_digest("hepta.colab.observation-closure.v1",
                                           {k: v for k, v in observation.items() if k != "sha256"})
    if old["original_routing"]["job_registry"] != new["original_routing"]["job_registry"]:
        raise ValueError("Scientific registry must remain unchanged")
    before = {k: v for k, v in old["observation"].items() if k not in ("base_routing_sha256", "sha256")}
    after = {k: v for k, v in observation.items() if k not in ("base_routing_sha256", "sha256")}
    if before != after:
        raise ValueError("Observation content must remain unchanged")
    return canonical(new)


def kaggle_images(originals, overlay):
    files = dict(originals)
    files["kaggle_transport.py"] = overlay
    return files


def wrapper_images(parents, compute_wrapper, kaggle_wrapper, ordinary_launcher):
    compute = one_replace(compute_wrapper, parents["compute"]["parent"] + "/bootstrap_fixed.py",
                          parents["compute"]["target"] + "/bootstrap_fixed.py")
    launcher = one_replace(ordinary_launcher, parents["kaggle_ordinary"]["parent"],
                           parents["kaggle_ordinary"]["target"])
    old_marker = 'case "$1:$2" in\n'
    sdk = parents["compute"]["sdk"]
    path = parents["kaggle_ordinary"]["launcher_target"] + "/account_launcher.py"
    added = ('case "$1:$2" in\n qiqian:batch) exec "' + sdk + '" -I -B "' + path + '" "$@" ;;\n')
    kaggle = one_replace(kaggle_wrapper, old_marker, added)
    # The earlier qiqian:batch:input-diagnose branch is intentionally retained.
    return {"compute": compute, "kaggle": kaggle, "ordinary_launcher": launcher}
