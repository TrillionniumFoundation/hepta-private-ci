"""Bind the retained sources, original model inputs and declared runtime bytes."""
import os
from pathlib import Path
import stat
from retained_io import need, same, local, pin

BASE = Path("/home/qian-qi/.cache/ndu-hard-mac-strict-endpoint-runtime-282018167c22-v2")
FROZEN = BASE/"frozen_v1"
RUN = BASE/"science_run_v1"
PARENT = Path("/home/qian-qi/.cache/ndu-image-head-weight-proposal-282018167c22-v1/frozen_v1")
SITE = Path("/home/qian-qi/hepta-ndu-coupled-282018167c22/runtime_v2/venv/lib/python3.14/site-packages")
STDLIB = Path("/usr/lib/python3.14")
LEGACY_NLINK = {str(SITE/"numpy-2.3.5.dist-info/METADATA"): 10, str(SITE/"torch/lib/libc10.so"): 3}
RNG = ("bit_generator", "_bounded_integers", "_common", "_generator", "_mt19937",
       "_pcg64", "_philox", "_sfc64", "mtrand")


def links(rows):
    need(type(rows) is list and len(rows) <= 8, "finite_explicit_runtime_links")
    for row in rows:
        need(set(row) == {"path", "target"} and type(row["target"]) is str,
             "explicit_runtime_link_fields")
        path = Path(row["path"])
        need(path.is_absolute() and path.parent.resolve(strict=True) == path.parent
             and path.is_symlink() and os.readlink(path) == row["target"], "runtime_link_target")


def bound_runtime(io, row, scope, nlink):
    links(row.get("links", []))
    path, resolved = Path(row["path"]), Path(row["resolved"])
    need(path.is_absolute() and str(path.resolve(strict=True)) == str(resolved),
         "same_runtime_resolution")
    result = io.read(resolved, {k: row[k] for k in ("bytes", "sha256")}, scope, nlink=nlink)
    links(row.get("links", []))
    need(path.resolve(strict=True) == resolved, "runtime_resolution_after")
    return result


def current_extra_names(io):
    need(STDLIB.resolve(strict=True) == STDLIB and SITE.resolve(strict=True) == SITE
         and (SITE/"numpy/random").resolve(strict=True) == SITE/"numpy/random",
         "canonical_original_runtime_directories")
    found, seen = set(), 0
    pending = [STDLIB]
    while pending:
        directory = pending.pop()
        for path in directory.iterdir():
            io.check()
            seen += 1
            need(seen <= 10000, "finite_stdlib_inventory")
            if path.is_dir():
                need(not path.is_symlink(), "no_stdlib_directory_symlink")
                pending.append(path)
            elif path.is_file() and path.suffix in {".py", ".so"}:
                found.add(str(path))
    found.update(str(SITE/"numpy/random"/(n+".cpython-314-x86_64-linux-gnu.so")) for n in RNG)
    found.update(str(SITE/"numpy/random"/n) for n in ("__init__.py", "_pickle.py"))
    z = Path("/usr/lib/python314.zip")
    need(not z.exists() and not z.is_symlink(), "original_stdlib_zip_absent")
    need(len(found) == 703, "same_declared_703_stdlib_RNG_paths")
    return found


def verify(io, bindings, outer, phase):
    identity = outer["identity_before"]
    freeze = io.json(FROZEN/"SOURCE_FREEZE.json", bindings["source_freeze"], phase+"/freeze")
    need(freeze["schema"] == "hepta.root-law-bias.freeze.v1"
         and freeze["locations"]["frozen_root"] == str(FROZEN), "original_source_freeze_contract")
    expected = freeze["files"] | {"SOURCE_FREEZE.json": bindings["source_freeze"]}
    need(len(expected) == 118 and same(expected, identity["source"]["files"]),
         "complete_original_118_source_identity")
    io.tree(FROZEN, expected, phase+"/source")
    receipt = io.json(BASE/"source_publication_v1/PUBLICATION.json",
                      bindings["source_publication_receipt"], phase+"/publication")
    need(receipt["schema"] == "hepta.root-law-bias.publication.v1"
         and receipt["commit"] == bindings["source_publication"]
         and receipt["source_freeze_sha256"] == bindings["source_freeze"]["sha256"]
         and same(receipt["files"], expected) and receipt["all_content_and_blob_equal"] is True
         and type(receipt["actual_ref"]["exit_code"]) is int and receipt["actual_ref"]["exit_code"] == 0
         and receipt["actual_ref"]["observed_commit"] == bindings["source_publication"]
         and identity["source"]["publication"] == bindings["source_publication"]
         and same(identity["source"]["receipt"], bindings["source_publication_receipt"]),
         "original_real_source_publication_receipt")
    parent = io.json(PARENT/"SOURCE_FREEZE.json", bindings["parent_freeze"], phase+"/parent_freeze")
    need(parent["schema"] == "hepta.image-bias-proposal.freeze.v1", "original_parent_freeze_schema")
    parents = parent["files"] | {"SOURCE_FREEZE.json": bindings["parent_freeze"]}
    need(len(parents) == 48 and same(identity["previous"]["parent_source_freeze"], bindings["parent_freeze"]),
         "complete_original_parent_identity")
    io.tree(PARENT, parents, phase+"/parent_source")
    mapping = io.json(FROZEN/"MECHANICAL_REFERENCES.json",
                      expected["MECHANICAL_REFERENCES.json"], phase+"/mechanical_map")
    need(mapping["schema"] == "hepta.root-law-bias.mechanical.v1"
         and mapping["parent_commit"] == "82a5a6a41519e2356634ab5581c535e49716730f"
         and mapping["parent_freeze_sha256"] == bindings["parent_freeze"]["sha256"]
         and len(mapping["files"]) == 24, "retained_24_mechanical_sources")
    observed = {}
    for name, row in mapping["files"].items():
        path = Path(row["path"])
        need(path.is_relative_to(PARENT), "mechanical_original_scope")
        p = {k: row[k] for k in ("bytes", "sha256")}
        need(same(expected[name], p) and same(parents[str(path.relative_to(PARENT))], p),
             "mechanical_original_and_current_bytes")
        observed[name] = dict(original=row, actual=p)
    need(same(observed, identity["previous"]["mechanical_sources"]), "saved_mechanical_mapping")
    sources = io.json(FROZEN/"SOURCE_BINDINGS.json", expected["SOURCE_BINDINGS.json"], phase+"/model_bindings")
    need(same(expected["SOURCE_BINDINGS.json"], parent["files"]["SOURCE_BINDINGS.json"])
         and sources["schema"] == "hepta.image-bias-proposal.sources.v1"
         and sources["scope"]["actor_role"] == "original_STEP600_no_scalar_c"
         and sources["scope"]["unexposed_holdout_pins"] == [], "original_training_only_roles")
    inputs = {"data": sources["data"]}
    need(set(sources["models"]) == {"7103", "8207", "9301"}, "three_original_models")
    for seed, rows in sources["models"].items():
        need(set(rows) == {"actor", "generator", "checkpoint"}, "original_three_model_roles")
        inputs.update({seed+"/"+name: row for name, row in rows.items()})
    inputs = {name: {k: row[k] for k in ("path", "bytes", "sha256")} for name, row in inputs.items()}
    need(len(inputs) == 10 and same(inputs, identity["previous"]["actual_training_inputs"])
         and identity["previous"]["phase"] == "science"
         and identity["previous"]["training_inputs_consumed"] is True, "ten_retained_training_inputs")
    for name, row in inputs.items():
        io.read(Path(row["path"]), {k: row[k] for k in ("bytes", "sha256")}, phase+"/input/"+name)
    runtime = io.json(FROZEN/"execution/RUNTIME.json", expected["execution/RUNTIME.json"], phase+"/runtime_plan")
    rows = [runtime["python_binary"], runtime["venv_config"], runtime["libpython"]]
    rows += [row for package in runtime["packages"].values() for row in package["files"]]
    need(len(rows) == 14 and len({r["path"] for r in rows}) == 14, "fourteen_runtime_pins")
    links(runtime["link_chain"])
    runtime_actual = {r["path"]: bound_runtime(io, r, phase+"/runtime",
                      LEGACY_NLINK.get(r["resolved"], 1)) for r in rows}
    need(same(runtime_actual, identity["runtime"]), "original_selected_runtime_bytes")
    extra = io.json(FROZEN/"execution/RUNTIME_EXTRA.json",
                    expected["execution/RUNTIME_EXTRA.json"], phase+"/runtime_extra_plan")
    need(extra["schema"] == "hepta.selected-qplus-path.runtime-extra.v1"
         and same(extra["files"], identity["extra"]["files"])
         and same(extra["startup_sys_path"], identity["extra"]["startup_sys_path"])
         and current_extra_names(io) == set(extra["files"]), "exact_original_extra_runtime_paths")
    for path, row in extra["files"].items():
        need(path == row["path"] and type(row["nlink"]) is int and row["nlink"] > 0,
             "declared_extra_file_and_links")
        bound_runtime(io, row, phase+"/runtime_extra", row["nlink"])
    need(current_extra_names(io) == set(extra["files"]), "extra_inventory_after")
    need(identity["phase"] == "science", "saved_identity_phase")
    # These are original saved empty-cache contracts, not newly started interpreters.
    for name in ("outer_cache", "child_cache"):
        cache = Path(freeze["locations"]["science"][name])
        need(cache.is_dir() and not cache.is_symlink() and cache.resolve(strict=True) == cache
             and not any(cache.iterdir()), "retained_original_empty_cache")
    for field in ("saved_module_locations",):
        for name, path in outer[field].items():
            p = Path(path)
            need(p.is_relative_to(FROZEN) and str(p.relative_to(FROZEN)) in expected,
                 "saved_module_within_frozen_source")
    need(same(identity["directions"], {name: expected[name] for name in identity["directions"]}),
         "original_direction_bytes_retained")
    return dict(source_files=118, source_bytes=sum(p["bytes"] for p in expected.values()),
                parent_files=48, parent_bytes=sum(p["bytes"] for p in parents.values()),
                model_input_files=10, model_input_bytes=sum(p["bytes"] for p in inputs.values()),
                runtime_files=14, runtime_bytes=sum(p["bytes"] for p in runtime_actual.values()),
                extra_runtime_files=703, extra_runtime_bytes=sum(p["bytes"] for p in extra["files"].values()),
                phase=phase, runtime_scope=identity["extra"]["scope"],
                original_imports_reexecuted=False, model_files_decoded=False)
