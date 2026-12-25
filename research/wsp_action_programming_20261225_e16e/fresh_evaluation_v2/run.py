import os
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[variable] = "1"
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "ndu_ray_search"))
from reference_data import pinned, load_module
from search import identity
inputs = load_module(ROOT / "inputs.py", "wsp_fresh_inputs")
worlds = load_module(ROOT.parent / "fresh_evaluation" / "worlds.py", "wsp_fresh2_worlds")
fresh_statistics = load_module(ROOT.parent / "fresh_evaluation" / "statistics.py", "wsp_fresh2_statistics")


class Evidence:
    def __init__(self, root, maximum_bytes):
        self.root, self.used, self.maximum_bytes = root, 0, maximum_bytes

    def save(self, path, value, binary=False):
        content = value if binary else (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        if path.suffix == ".gz":
            content = gzip.compress(content, mtime=0)
        assert len(content) <= 4 << 20 and self.used + len(content) <= self.maximum_bytes
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        directory = os.open(path.parent, os.O_RDONLY)
        os.fsync(directory)
        os.close(directory)
        self.used += len(content)
        return {"file": str(path.relative_to(self.root)), **identity(content)}

    def load(self, root, entry):
        content = pinned(root / entry["file"], entry)
        return json.loads(gzip.decompress(content) if content[:2] == b"\x1f\x8b" else content)


def interrupted(signum, frame):
    raise TimeoutError("fixed fresh512 resource boundary")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    options.output.mkdir(parents=True, exist_ok=False)
    protocol_raw = (ROOT / "PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_raw)
    contract = protocol["execution"]
    evidence = Evidence(options.output, contract["total_output_bytes"])
    sources = {str(path.relative_to(ROOT.parent)): identity(path.read_bytes()) for path in [
        ROOT / "run.py", ROOT / "inputs.py", ROOT / "PROTOCOL.json",
        ROOT.parent / "fresh_evaluation" / "worlds.py", ROOT.parent / "fresh_evaluation" / "statistics.py",
        ROOT.parent / "ndu_ray_search" / "reference_data.py", ROOT.parent / "ndu_ray_search" / "ray_math.py",
        ROOT.parent / "ndu_ray_search" / "search.py", ROOT.parent / "ndu_ray_search" / "evaluate.py"]}
    evidence.save(options.output / "INTENT.json", {"protocol": protocol, "protocol_identity": identity(protocol_raw),
        "source_identities": sources, "input_descriptor": identity(options.inputs.read_bytes()),
        "provider": "local single-thread CPU after documented HeptaRuntime Colab staging failure", "entropy_acquired": False})
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU, (contract["CPU_soft_seconds"], contract["CPU_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS, (contract["address_space_bytes"], contract["address_space_bytes"]))
    resource.setrlimit(resource.RLIMIT_FSIZE, (contract["per_file_bytes"], contract["per_file_bytes"]))
    signal.signal(signal.SIGXCPU, interrupted)
    signal.signal(signal.SIGALRM, interrupted)
    signal.alarm(contract["wall_seconds"])
    counts, started, cpu_started = Counter(), time.monotonic(), time.process_time()
    progress = {"phase": "source_and_family_validation"}
    try:
        assert np.__version__ == "2.3.5"
        descriptor = inputs.resolve_inputs(options.inputs)
        prepared = inputs.prepare(descriptor, protocol, options.output, evidence.save)
        reference, parameters, model, known, interfaces, wrapper, family, qualification = prepared
        counts["qualification_Actor_predict_calls"] = 76984
        progress["phase"] = "one_tape_sampling"
        rows = worlds.sample(protocol, known, interfaces, wrapper, options.output, evidence.save, counts)
        progress["phase"] = "all_graphs_before_edited_policies"
        cases, actor = worlds.generate(interfaces, model, rows, options.output, evidence.save, counts)
        progress["phase"] = "full_Actor_and_frozen_actions"
        prepared_cases = worlds.actions(reference, actor, parameters, cases, options.output, evidence.save, evidence.load, counts)
        progress["phase"] = "complete_PMFS_both_laws"
        records = worlds.pmfs(reference, prepared_cases, options.output, evidence.save, evidence.load, counts)
        progress["phase"] = "fixed_statistics"
        values = [evidence.load(options.output, entry) for entry in records]
        statistics, draws = fresh_statistics.summarize(values, protocol, reference["summary"], reference["eta"])
        statistics_pin = evidence.save(options.output / "STATISTICS_RESULT.json", statistics)
        draws_pin = evidence.save(options.output / "BOOTSTRAP_DRAWS.f64le.gz", draws.astype("<f8").tobytes(), binary=True)
        result = {"completed": True, "statistics": statistics_pin, "bootstrap_draws": draws_pin, "family": family,
                  "original_Actor_qualification": qualification, "new_worlds": len(rows), "candidate_reselection": False,
                  "production_adoption": False, "new_gradient_steps": 0}
    except BaseException as error:
        result = {"completed": False, "progress": progress, "error": repr(error), "traceback": traceback.format_exc(),
                  "new_worlds": counts["accepted_worlds"], "candidate_reselection": False, "production_adoption": False}
    finally:
        signal.alarm(0)
    result.update(CPU_seconds=time.process_time() - cpu_started, wall_seconds=time.monotonic() - started,
                  counts=dict(counts), peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  recorded_bytes=evidence.used, numpy_version=np.__version__, python_version=sys.version)
    result["saved_manifests"] = {name: identity((options.output / name).read_bytes()) for name in (
        "ALL_PUBLICS_BEFORE_GRAPHS.json", "ALL_GRAPHS_BEFORE_EDITED_POLICY.json",
        "ALL_ACTIONS_BEFORE_INDEPENDENT_PMFS.json", "ALL_PMFS.json") if (options.output / name).is_file()}
    try:
        evidence.save(options.output / "RESULT.json", result)
    except BaseException as receipt_error:
        emergency = {"completed": False, "primary_completion": result["completed"], "result_receipt_error": repr(receipt_error),
                     "progress": progress, "counts": dict(counts), "new_entropy_calls_permitted": 0}
        with (options.output / "RESULT_WRITE_FAILURE.json").open("x") as stream:
            json.dump(emergency, stream, sort_keys=True)
        raise
    print(json.dumps({name: value for name, value in result.items() if name in ("completed", "error", "progress", "new_worlds", "CPU_seconds", "wall_seconds", "counts")}), flush=True)
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
