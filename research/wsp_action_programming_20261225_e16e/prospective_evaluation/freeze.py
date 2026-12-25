import os
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[variable] = "1"
import argparse
import ast
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import resource
import sys
import time
import numpy as np
from threadpoolctl import threadpool_info
from common import document, pin, read, require, save


def runtime_profile():
    pools = threadpool_info()
    require(pools and all(row["num_threads"] == 1 for row in pools), "SINGLE_THREAD_BLAS")
    libraries = {}
    for row in pools:
        library = Path(row["filepath"])
        libraries[library.name] = pin(read(library))
    return dict(python=list(sys.version_info[:3]), numpy=np.__version__, numpy_core=pin(read(Path(np._core._multiarray_umath.__file__))), libraries=libraries, threadpools=[{name: row.get(name) for name in ("internal_api", "version", "num_threads", "architecture")} for row in pools], byteorder=sys.byteorder)


def main(options):
    started = time.monotonic()
    root = Path(__file__).resolve().parent
    os.umask(0o077)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    protocol = document(root / "PROTOCOL.json")
    descriptor = dict(saved=str(options.saved.resolve()), model=str(options.model.resolve()), material=str(options.material.resolve()), reference=str(options.reference.resolve()), value_core=str(options.value_core.resolve()))
    external = {}
    def bind(label, path, expected):
        raw = read(path, expected)
        external[label] = dict(pin=pin(raw), path=str(Path(path).resolve()))
        return raw
    bind("model", options.model, protocol["model"])
    bind("interface", options.material / "fresh_interfaces_4304.py", protocol["interface"])
    closure_root = options.material / "source_closure"
    identity = json.loads(bind("source_identity", closure_root / "SOURCE_IDENTITY.json", protocol["source_identity"]))
    for relative, expected in identity["files"].items():
        bind("closure/" + relative, closure_root / relative, expected)
    for name, expected in protocol["reference_pins"].items():
        bind("reference/" + name, options.reference / name, expected)
    bind("value_core", options.value_core, protocol["value_core"])
    bind("historical_worlds_source", root.parent / "fresh_evaluation/worlds.py", protocol["original_worlds_source"])
    for name, expected in protocol["saved_manifests"].items():
        bind("saved/" + name, options.saved / name, expected)
    family = document(options.saved / "FAMILY_BEFORE_ENTROPY.json", protocol["saved_manifests"]["FAMILY_BEFORE_ENTROPY.json"])
    require(family["base_model"] == protocol["model"] and not family["candidate_reselection_permitted"], "FROZEN_FAMILY")
    for label, expected in protocol["candidate_pins"].items():
        entry = family["parameters"][label]
        require({name: entry[name] for name in ("bytes", "sha256")} == expected, "CANDIDATE_PIN")
        bind("parameter/" + label, options.saved / entry["file"], expected)
    names = ("PROTOCOL.json", "common.py", "engine.py", "freeze.py", "run.py")
    sources = {name: read(root / name) for name in names}
    for name, raw in sources.items():
        if name.endswith(".py"):
            ast.parse(raw)
    descriptor["external"] = external
    save(root / "INPUTS.private.json", descriptor)
    freeze = dict(schema="hepta.wsp.four-policy-source-freeze.v1", frozen_at_UTC=datetime.now(timezone.utc).isoformat(), before_any_qualification_Actor_graph_or_PMF=True, own_sources={name: pin(raw) for name, raw in sources.items()}, external={label: row["pin"] for label, row in external.items()}, input_descriptor=pin(read(root / "INPUTS.private.json")), numeric_profile=runtime_profile(), new_scientific_worlds=0, new_entropy=0, new_training_steps=0, new_cloud_dispatches=0)
    save(root / "SOURCE_FREEZE.json", freeze)
    usage = resource.getrusage(resource.RUSAGE_SELF)
    receipt = dict(completed=True, command_exit=0, CPU_seconds=usage.ru_utime + usage.ru_stime, wall_seconds=time.monotonic() - started, source_freeze=pin(read(root / "SOURCE_FREEZE.json")), own_source_files=len(sources), pinned_external_files=len(external), Actor_calls=0, graph_calls=0, PMF_calls=0, new_scientific_worlds=0, new_entropy=0)
    save(root / "FREEZE_RESULT.public.json", receipt)
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("saved", "model", "material", "reference", "value-core"):
        parser.add_argument("--" + name, type=Path, required=True)
    main(parser.parse_args())
