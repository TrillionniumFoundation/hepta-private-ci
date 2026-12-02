"""One frozen public-checkpoint replay and one predeclared 12-word edit.

No LLM API, gradient, optimizer step, private Hepta state, or final BabyAI seed.
"""
import ast
from collections import OrderedDict
import copy
import ctypes
from fractions import Fraction
import hashlib
import json
from math import lcm
import os
from pathlib import Path
import platform
import resource
import struct
import sys
import time

CPU0, WALL0 = time.process_time(), time.monotonic()

import numpy as np
import torch
from torch import nn, optim
from torch.nn import functional as F

from transporter_model import ACTIONS, FEATURES, INITIAL, enumerate_graph, exact_values

ROOT = Path(__file__).resolve().parent
OUT = ROOT/"execution_v1"
OWNED = False
COUNTS = {"native_attempts": 0, "native_completed": 0, "exact_neural_calls": 0}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def dump(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
    if path.read_bytes() != raw:
        raise ValueError("output readback")
    return {"bytes": len(raw), "sha256": sha(raw)}


def require_budget():
    if time.monotonic()-WALL0 > 170:
        raise TimeoutError("frozen science deadline")


def verify_frozen_sources(freeze):
    for name, expected in freeze["files"].items():
        path = ROOT/name
        if path.is_symlink() or not path.is_file() or sha(path.read_bytes()) != expected:
            raise ValueError("frozen source/input changed")


def verify_runtime_files():
    """Check the frozen actual runtime file identities, not version names alone."""
    native_raw = (ROOT/"NATIVE_FILES.json").read_bytes()
    if sha(native_raw) != "edac1ab6e71e8e3f9ddc287ab2759bce7b09aed9111c43a24cc621f84a1bb2df":
        raise ValueError("native inventory identity")
    native = json.loads(native_raw)
    if len(native["files"]) != 135:
        raise ValueError("native inventory cardinality")
    rows = list(native["files"])
    initial = json.loads((ROOT/"INITIAL_RUNTIME_INVENTORY.json").read_bytes())
    rows.extend({"path": path, **item} for path, item in initial["pins"].items())
    total = 0
    for item in rows:
        require_budget()
        path = Path(item["path"])
        if "resolved_path" in item and str(path.resolve(strict=True)) != item["resolved_path"]:
            raise ValueError("native resolved path changed")
        if not path.is_file() or path.stat().st_size != item["bytes"]:
            raise ValueError("native file size changed")
        digest = hashlib.sha256()
        size = 0
        with path.open("rb") as handle:
            while block := handle.read(1024*1024):
                digest.update(block)
                size += len(block)
        if size != item["bytes"] or digest.hexdigest() != item["sha256"]:
            raise ValueError("native file content changed")
        total += size
    thread_names = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                    "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS")
    if any(os.environ.get(name) != "1" for name in thread_names):
        raise ValueError("process-local native thread environment changed")
    libc = ctypes.CDLL(None)
    libc.fegetround.restype = ctypes.c_int
    if libc.fegetround() != 0:
        raise ValueError("native round-to-nearest profile changed")
    return {"native_inventory_sha256": sha(native_raw), "native_inventory_files": 135,
            "additional_core_pin_checks": len(initial["pins"]),
            "total_bytes_hashed_including_duplicates": total,
            "fegetround": 0, "thread_environment": {n: os.environ[n] for n in thread_names}}


def word_bytes(layers):
    return b"".join(struct.pack("<f", float(x)) for layer in layers
                    for values in (layer["W"], [layer["b"]]) for row in values for x in row)


def compile_exact(layers):
    compiled = []
    for layer in layers:
        rows = [[Fraction(x) for x in row] for row in layer["W"]]
        biases = [Fraction(x) for x in layer["b"]]
        denominator = lcm(*(x.denominator for row in rows for x in row),
                          *(x.denominator for x in biases))
        if denominator not in (1, 2):
            raise ValueError("source outside the declared dyadic program")
        compiled.append(([
            [(j, int(coefficient*denominator)) for j, coefficient in enumerate(row) if coefficient]
            for row in rows], [int(x*denominator) for x in biases], denominator))
    return compiled


def exact_logits(compiled, state, maxima):
    values, prior_denominator = list(state), 1
    for index, (rows, biases, denominator) in enumerate(compiled):
        output = []
        for row, bias in zip(rows, biases):
            bound = sum(abs(weight*values[j]) for j, weight in row)+abs(bias*prior_denominator)
            maxima[index] = max(maxima[index], bound)
            if bound >= 2**24:
                raise ValueError("dyadic F32 exactness sufficient bound exceeded")
            value = sum(weight*values[j] for j, weight in row)+bias*prior_denominator
            output.append(max(value, 0) if index < len(compiled)-1 else value)
        values, prior_denominator = output, prior_denominator*denominator
    return tuple(Fraction(value, prior_denominator) for value in values)


def edit_candidate(original):
    edited = copy.deepcopy(original)
    patch = []
    for row in (2, 6, 7, 8, 9, 17):
        for column, before, after in ((14, -2, -1), (15, 1, 0)):
            if edited["layers"][1]["W"][row][column] != before:
                raise ValueError("predeclared source edit mismatch")
            edited["layers"][1]["W"][row][column] = after
            patch.append({"layer": 1, "row": row, "column": column,
                          "before_f32_hex": struct.pack("<f", before).hex(),
                          "after_f32_hex": struct.pack("<f", after).hex()})
    original_words, edited_words = word_bytes(original["layers"]), word_bytes(edited["layers"])
    if len(original_words) != 6424 or sum(original_words[i:i+4] != edited_words[i:i+4]
                                        for i in range(0, 6424, 4)) != 12:
        raise ValueError("exact changed-word contract")
    restored = copy.deepcopy(edited)
    for item in patch:
        restored["layers"][item["layer"]]["W"][item["row"]][item["column"]] = \
            struct.unpack("<f", bytes.fromhex(item["before_f32_hex"]))[0]
    if word_bytes(restored["layers"]) != original_words:
        raise ValueError("inverse changed-word restoration")
    return edited, patch, original_words, edited_words, word_bytes(restored["layers"])


def selected_actions(graph, cache, decoder):
    chosen, illegal = {}, 0
    for state, choices in graph.items():
        if not choices:
            continue
        logits = cache[state]
        raw = max(range(6), key=lambda index: logits[index])
        if ACTIONS[raw] not in choices:
            illegal += 1
        if decoder == "official_first_available":
            chosen[state] = ACTIONS[raw] if ACTIONS[raw] in choices else sorted(choices)[0]
        elif decoder == "masked_argmax_control":
            chosen[state] = max((a for a in ACTIONS if a in choices),
                                key=lambda a: logits[ACTIONS.index(a)])
        else:
            raise ValueError("unregistered decoder")
    return chosen, illegal


def rational(value):
    return [value.numerator, value.denominator]


def main():
    global OWNED
    if len(sys.argv) != 2:
        raise ValueError("one externally bound freeze digest is required")
    raw = (ROOT/"SOURCE_FREEZE.json").read_bytes()
    if sha(raw) != sys.argv[1]:
        raise ValueError("source freeze changed")
    freeze = json.loads(raw)
    verify_frozen_sources(freeze)
    if (platform.python_version(), np.__version__, torch.__version__) != \
            ("3.12.3", "2.1.3", "2.11.0+cpu"):
        raise ValueError("frozen actual CPU profile mismatch")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.backends.mkldnn.enabled = False
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(0)
    OUT.mkdir(mode=0o700, exist_ok=False)
    OWNED = True
    dump(OUT/"INTENT.json", {"source_freeze_sha256": sha(raw), "source_commit": freeze["commit"],
                            "gradient_steps": 0, "new_LLM_requests": 0, "new_private_worlds": 0})

    runtime_before = verify_runtime_files()
    source = (ROOT/"upstream/transporter.prism").read_text()
    graphs, compared = {}, {}
    for limit in (2, 3):
        graphs[limit], compared[limit] = enumerate_graph(source, limit)
        require_budget()
    graph_states = set().union(*(graph.keys() for graph in graphs.values()))
    projections = {tuple((*state[:2], 1, *state[3:])) for state in graph_states if state[2] >= 1}
    states = sorted(graph_states | projections)
    if len(states) > 25000:
        raise ValueError("union input budget")
    snapshots = {name: json.loads((ROOT/("upstream/"+name+".json")).read_text())
                 for name in ("step1", "step2", "best")}
    candidate, patch, baseline_bytes, candidate_bytes, inverse_bytes = edit_candidate(snapshots["best"])
    snapshots["candidate"] = candidate
    for name, body in (("baseline.f32", baseline_bytes), ("candidate.f32", candidate_bytes),
                       ("inverse.f32", inverse_bytes)):
        with (OUT/name).open("xb") as handle:
            handle.write(body)
    dump(OUT/"PATCH.json", patch)

    # Compile only the inspected, pinned BCNetwork definition. Its source body is
    # unchanged, including its original ndarray->Torch conversion and Linear order.
    source_ast = ast.parse((ROOT/"upstream/bc_nn_agent.py").read_text())
    definitions = [node for node in source_ast.body if isinstance(node, ast.ClassDef)
                   and node.name == "BCNetwork"]
    if len(definitions) != 1:
        raise ValueError("original network class identity")
    scope = {"torch": torch, "nn": nn, "optim": optim, "F": F, "OrderedDict": OrderedDict,
             "np": np, "List": list, "DEVICE": torch.device("cpu")}
    exec(compile(ast.Module(body=definitions, type_ignores=[]), "<pinned-BCNetwork>", "exec"), scope)
    Network = scope["BCNetwork"]
    caches, exact_models, maxima = {}, {}, {}
    native_calls, exact_calls, signed_word_mismatches = 0, 0, 0
    all_logits = []
    for label, snapshot in snapshots.items():
        layers = snapshot["layers"]
        if [(len(x["W"]), len(x["W"][0]), len(x["b"])) for x in layers] != \
                [(32, 10, 32), (32, 32, 32), (6, 32, 6)]:
            raise ValueError("network shape")
        model = Network(10, [32, 32], 6, lr=1e-3).eval()
        with torch.no_grad():
            for layer, saved in zip(model.layers, layers):
                layer.weight.copy_(torch.tensor(saved["W"], dtype=torch.float32))
                layer.bias.copy_(torch.tensor(saved["b"], dtype=torch.float32))
        for parameter in model.parameters():
            parameter.requires_grad_(False)
        compiled, maxima[label], cache, words = compile_exact(layers), [0, 0, 0], {}, []
        exact_models[label] = compiled
        with torch.inference_mode():
            for state in states:
                require_budget()
                COUNTS["native_attempts"] += 1
                value = model.forward(np.asarray(state, dtype=np.float32)).detach().cpu().numpy()
                COUNTS["native_completed"] += 1
                native_calls += 1
                expected = exact_logits(compiled, state, maxima[label])
                exact_calls += 1
                COUNTS["exact_neural_calls"] += 1
                target = np.asarray([float(x) for x in expected], dtype=np.float32)
                if value.shape != (6,) or not np.isfinite(value).all():
                    raise ValueError("actual native forward failure")
                mismatches = int(np.count_nonzero(value.view(np.uint32) != target.view(np.uint32)))
                signed_word_mismatches += mismatches
                if mismatches:
                    raise ValueError("native/exact word mismatch")
                cache[state] = tuple(float(x) for x in value)
                words.append(value.copy())
        caches[label] = cache
        all_logits.append(np.asarray(words, dtype=np.float32))
    if native_calls > 100000:
        raise ValueError("native forward budget")

    old_domain, recurrent_domain = 0, 0
    for state in states:
        if state[2] in (0, 1):
            if struct.pack("<6f", *caches["candidate"][state]) != \
                    struct.pack("<6f", *caches["best"][state]):
                raise ValueError("original task logit retention failed")
            old_domain += 1
        if state[2] >= 1:
            projected = list(state)
            projected[2] = 1
            if struct.pack("<6f", *caches["candidate"][state]) != \
                    struct.pack("<6f", *caches["best"][tuple(projected)]):
                raise ValueError("bounded recurrent policy identity failed")
            recurrent_domain += 1

    records, certificates, values_cache = [], {}, {}
    for limit, graph in graphs.items():
        order = sorted(graph)
        certificates[str(limit)] = {"states": order, "values": {}}
        for label, cache in caches.items():
            for decoder in ("official_first_available", "masked_argmax_control"):
                selected, unavailable = selected_actions(graph, cache, decoder)
                for reserve in (0, 4):
                    require_budget()
                    values, cycles = exact_values(graph, selected, limit, reserve)
                    key = "/".join(map(str, (label, decoder, limit, reserve)))
                    values_cache[(label, decoder, limit, reserve)] = values
                    certificates[str(limit)]["values"][key] = [rational(values[s]) for s in order]
                    records.append({"label": label, "decoder": decoder, "jobs": limit,
                                    "reserve": reserve, "initial_probability": rational(values[INITIAL]),
                                    "states": len(graph), "unavailable_raw_action_states": unavailable,
                                    "zero_cycle_components": cycles})
    dominance = []
    for decoder in ("official_first_available", "masked_argmax_control"):
        for limit in (2, 3):
            for reserve in (0, 4):
                old = values_cache[("best", decoder, limit, reserve)]
                new = values_cache[("candidate", decoder, limit, reserve)]
                differences = [new[s]-old[s] for s in old]
                dominance.append({"decoder": decoder, "jobs": limit, "reserve": reserve,
                                  "positive_states": sum(d > 0 for d in differences),
                                  "negative_states": sum(d < 0 for d in differences),
                                  "zero_states": sum(d == 0 for d in differences),
                                  "minimum_delta": rational(min(differences)),
                                  "maximum_delta": rational(max(differences))})
    values_receipt = dump(OUT/"VALUE_CERTIFICATES.json", certificates)
    np.savez_compressed(OUT/"NATIVE_LOGITS.npz", states=np.asarray(states, dtype=np.int64),
                        logits=np.asarray(all_logits, dtype=np.float32))
    runtime_after = verify_runtime_files()
    verify_frozen_sources(freeze)
    require_budget()
    result = {"schema": "hepta.coolmc.exact-public-replay.v1", "status": "COMPLETE",
              "source_freeze_sha256": sha(raw), "upstream_tree": "4788369830edb55a2bed65ca9126dab53d3b4139",
              "scope": "Public fixed transporter program and four fixed checkpoints; no real market claim",
              "upstream_seed": 2, "upstream_log_and_paper_seed_consistent": True,
              "changed_F32_words": 12, "total_F32_words": 1606,
              "baseline_sha256": sha(baseline_bytes), "candidate_sha256": sha(candidate_bytes),
              "inverse_full_bytes_equal": (OUT/"inverse.f32").read_bytes() == (OUT/"baseline.f32").read_bytes(), "source_transition_pairs_compared": compared,
              "native_calls": native_calls, "exact_neural_calls": exact_calls, "actual_counters": COUNTS,
              "native_exact_word_mismatches": signed_word_mismatches,
              "maximum_scaled_absolute_partial_sums": maxima,
              "old_domain_word_equal_states": old_domain, "bounded_recurrence_equal_states": recurrent_domain,
              "projected_states_added_before_evaluation": len(projections-graph_states),
              "all_recurrence_comparisons_use_actual_native_words": True,
              "initial_results": records, "complete_state_dominance": dominance,
              "value_certificates": values_receipt, "new_optimizer_steps": 0, "new_LLM_calls": 0,
              "runtime_file_verification": {"before": runtime_before, "after": runtime_after},
              "forward_profile": {"python": platform.python_version(), "numpy": np.__version__,
                                  "torch": torch.__version__, "threads": 1, "mkldnn": False,
                                  "deterministic_algorithms": True, "dtype": "F32"},
              "CPU_seconds": time.process_time()-CPU0, "wall_seconds": time.monotonic()-WALL0,
              "timing_scope": "After stdlib imports; includes NumPy/Torch import and whole study; interpreter startup is in outer H timing.",
              "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
              "no_infinite_F32_counter_claim": True, "no_serving_pointer_was_modified": True}
    dump(OUT/"RESULT.json", result)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        failure = {"status": "FAILED_PREFIX_RETAINED", "exception_type": type(exc).__name__,
                   "message": str(exc)[:2000], "automatic_retry": False, "actual_counters": COUNTS,
                   "CPU_seconds": time.process_time()-CPU0, "wall_seconds": time.monotonic()-WALL0}
        if OWNED:
            dump(OUT/"FAILURE.json", failure)
        print(json.dumps(failure, sort_keys=True))
        raise SystemExit(2)
