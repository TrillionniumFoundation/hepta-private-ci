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
from reference_data import load_module, load_reference, pinned


def identity(content):
    return {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}


def save(path, value):
    content = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(content)
    return identity(content)


def decode(root, entry):
    relative = Path(entry["file"])
    assert not relative.is_absolute() and ".." not in relative.parts
    content = pinned(root / relative, entry)
    return json.loads(gzip.decompress(content) if content[:2] == b"\x1f\x8b" else content)


class CompareEvidence:
    def __init__(self, root, expected):
        self.root, self.expected = root, expected
        self.compared, self.total_bytes = {}, 0

    def save(self, path, value, binary=False):
        assert not binary
        relative = str(path.relative_to(self.root))
        assert relative in self.expected and relative not in self.compared
        content = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        if path.suffix == ".gz":
            content = gzip.compress(content, mtime=0)
        expected = self.expected[relative]
        original = pinned(path, expected)
        if content != original:
            raise ValueError(json.dumps({"mismatched_record": relative, "expected": identity(original), "observed": identity(content)}))
        self.compared[relative] = identity(content)
        self.total_bytes += len(content)
        return {"file": relative, **identity(content)}

    def load(self, root, entry):
        assert root == self.root
        return decode(root, entry)


def interrupted(signum, frame):
    raise TimeoutError("explicit-source fresh2 replay resource limit")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--fresh", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    options.output.mkdir(parents=True, exist_ok=False)
    protocol_raw = (ROOT / "PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_raw)
    contract = protocol["resource_contract"]
    intent = {"protocol": protocol, "protocol_identity": identity(protocol_raw), "source": identity((ROOT / "run.py").read_bytes()),
              "input_descriptor": identity(options.inputs.read_bytes()), "new_entropy": False, "before_replay": True}
    save(options.output / "INTENT.json", intent)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU, (contract["CPU_soft_seconds"], contract["CPU_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS, (contract["address_space_bytes"], contract["address_space_bytes"]))
    signal.signal(signal.SIGXCPU, interrupted)
    signal.signal(signal.SIGALRM, interrupted)
    signal.alarm(contract["wall_seconds"])
    started, wall_started, counts = time.process_time(), time.monotonic(), Counter()
    result = {"completed": False, "new_worlds": 0, "new_entropy": 0, "new_parameter_selection": 0,
              "new_training_steps": 0, "new_statistical_analysis": 0, "production_adoption": False}
    phase, evidence = "binding_sources_and_inputs", None
    try:
        assert np.__version__ == "2.3.5"
        descriptor = {name: Path(value) for name, value in json.loads(options.inputs.read_bytes()).items()}
        original_raw = (options.fresh / "RESULT.json").read_bytes()
        assert identity(original_raw)["sha256"] == protocol["source_execution_result_sha256"]
        original_result = json.loads(original_raw)
        assert original_result["completed"] and original_result["new_worlds"] == 512
        original_intent = json.loads((options.fresh / "INTENT.json").read_bytes())
        fresh_protocol = original_intent["protocol"]
        ray_path = ROOT.parent / "ndu_ray_search" / "PROTOCOL.json"
        ray_raw = ray_path.read_bytes()
        assert identity(ray_raw)["sha256"] == protocol["ray_protocol_sha256"]
        ray_protocol = json.loads(ray_raw)
        for name in ("scientific_protocol_sha256", "prior_evaluation_protocol_sha256"):
            assert ray_protocol[name] == protocol[name]
        for filename, expected in original_intent["source_identities"].items():
            pinned(ROOT.parent / filename, expected)
        reference = load_reference(descriptor["reference"], ray_protocol)
        assert str(reference["eta"]) == fresh_protocol["risk_threshold"]
        model = json.loads(gzip.decompress(pinned(descriptor["model"], fresh_protocol["base_model"])))
        material = descriptor["materials"]
        pinned(material / "fresh_interfaces_4304.py", fresh_protocol["source_interface"])
        pinned(material / "source_closure" / "SOURCE_IDENTITY.json", fresh_protocol["original_source_identity"])
        wrapper = load_module(material / "fresh_interfaces_4304.py", "replay_fresh_original_interface")
        interfaces = wrapper.load_interfaces(np, material / "source_closure")
        family = decode(options.fresh, original_result["family"])
        parameters = {label: np.frombuffer(pinned(options.fresh / entry["file"], entry), dtype="<f8").reshape(3, 53)
                      for label, entry in family["parameters"].items()}
        assert sorted(parameters) == sorted(fresh_protocol["parameter_family"]["labels"])
        manifests = {name: json.loads(pinned(options.fresh / name, expected))
                     for name, expected in original_result["saved_manifests"].items()}
        graph_cases = manifests["ALL_GRAPHS_BEFORE_EDITED_POLICY.json"]["cases"]
        action_cases = manifests["ALL_ACTIONS_BEFORE_INDEPENDENT_PMFS.json"]["cases"]
        pmfs = manifests["ALL_PMFS.json"]["records"]
        assert len(graph_cases) == len(action_cases) == len(pmfs) == 512
        expected = {entry["file"]: entry for entry in pmfs}
        expected.update({case["action"]["file"]: case["action"] for case in action_cases})
        for name in ("ALL_ACTIONS_BEFORE_INDEPENDENT_PMFS.json", "ALL_PMFS.json"):
            expected[name] = {"file": name, **original_result["saved_manifests"][name]}
        sources = {name: identity(Path(reference[name].__file__).read_bytes())
                   for name in ("storage", "risk", "teacher", "summary", "policy", "original")}
        binding = {"source_result": identity(original_raw), "ray_protocol": identity(ray_raw),
                   "original_frozen_sources": original_intent["source_identities"], "loaded_reference_sources": sources,
                   "original_scientific_protocol": identity((reference["reference"] / "PROTOCOL.json").read_bytes()),
                   "original_evaluation_protocol": identity((reference["reference"] / "EVALUATION_PROTOCOL.json").read_bytes()),
                   "model": fresh_protocol["base_model"], "interface": fresh_protocol["source_interface"],
                   "source_closure": fresh_protocol["original_source_identity"], "family": original_result["family"],
                   "all_manifests": original_result["saved_manifests"], "parameter_count": 12,
                   "comparison_members": len(expected), "before_replay": True}
        result["input_binding"] = save(options.output / "BOUND_INPUTS_BEFORE_REPLAY.json", binding)
        evidence = CompareEvidence(options.fresh, expected)
        worlds = load_module(ROOT.parent / "fresh_evaluation" / "worlds.py", "explicit_source_replay_worlds")
        actor = interfaces.Actor(model)
        phase = "same_512_worlds_all_15_actual_actions"
        cases = worlds.actions(reference, actor, parameters, graph_cases, options.fresh, evidence.save, evidence.load, counts)
        phase = "same_512_worlds_both_law_complete_PMFS"
        worlds.pmfs(reference, cases, options.fresh, evidence.save, evidence.load, counts)
        assert set(evidence.compared) == set(expected) and len(evidence.compared) == 1026
        assert counts["fresh_original_Actor_predict_calls"] == original_result["counts"]["fresh_original_Actor_predict_calls"]
        assert counts["fresh_single_state_residual_forwards"] == original_result["counts"]["fresh_single_state_residual_forwards"]
        result.update(completed=True, all_records_byte_equal=True, compared_records=len(evidence.compared),
                      compared_bytes=evidence.total_bytes, compared_member_digest=identity(json.dumps(evidence.compared, sort_keys=True).encode()),
                      same_existing_graphs=True, original_missing_pin_history_preserved=True)
    except BaseException as error:
        result.update(error=repr(error), phase=phase, traceback=traceback.format_exc())
    finally:
        signal.alarm(0)
    result.update(CPU_seconds=time.process_time() - started, wall_seconds=time.monotonic() - wall_started,
                  counts=dict(counts), compared_before_failure=0 if evidence is None else len(evidence.compared),
                  numpy_version=np.__version__, peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    save(options.output / "RESULT.private.json", result)
    print(json.dumps({name: value for name, value in result.items() if name in ("completed", "error", "phase", "CPU_seconds", "wall_seconds", "counts", "compared_records")}))
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
