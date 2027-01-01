"""Copied V5 setup helpers; no main, model imports, construction, or dispatch at import."""
import argparse
import encodings.cp437
import io
import os
from pathlib import Path
import resource
import sys
import time
import zipfile

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE))
import gated_native_inputs as I


def lower(kind, soft, hard):
    a, b = resource.getrlimit(kind)
    cap = lambda old, new: new if old == resource.RLIM_INFINITY else min(old, new)
    hard = cap(b, hard)
    resource.setrlimit(kind, (min(cap(a, soft), hard), hard))
    return list(resource.getrlimit(kind))


def limits():
    out = {"CPU": lower(resource.RLIMIT_CPU, 450, 460),
           "AS": lower(resource.RLIMIT_AS, 8 << 30, 8 << 30),
           "FSIZE": lower(resource.RLIMIT_FSIZE, 32 << 20, 32 << 20),
           "CORE": lower(resource.RLIMIT_CORE, 0, 0),
           "NOFILE": lower(resource.RLIMIT_NOFILE, 128, 128)}
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.nice(0) < 15:
        os.nice(15 - os.nice(0))
    I.require(len(os.sched_getaffinity(0)) == 1 and os.nice(0) >= 15, "ACTUAL_AFFINITY_NICE")
    return {"rlimits": out, "affinity": sorted(os.sched_getaffinity(0)),
            "nice": os.nice(0), "AS_is_not_RSS_limit": True}


def install_guard(source, paths, out, result):
    cache = out / "empty_hf_cache"
    cache.mkdir(mode=0o700, exist_ok=False)
    os.environ.update(HF_HOME=str(cache), HF_HUB_CACHE=str(cache / "hub"), HF_HUB_OFFLINE="1",
                      TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", CUDA_VISIBLE_DEVICES="")
    for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS",
                 "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS", "RAYON_NUM_THREADS"):
        os.environ[name] = "1"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    inputs = set(paths.values())
    weights = {paths[k] for k in ("model", "gate_body", "patch_bundle")}
    counts = {"network_attempts": 0, "process_attempts": 0,
              "unexpected_weight_attempts": 0, "input_write_attempts": 0,
              "allowed_weight_read_open_events": 0}

    def audit(event, args):
        if event in ("socket.connect", "socket.connect_ex", "socket.getaddrinfo", "socket.bind"):
            counts["network_attempts"] += 1
            raise RuntimeError("OFFLINE_NETWORK_FORBIDDEN")
        if event in ("subprocess.Popen", "os.system", "os.posix_spawn", "os.posix_spawnp",
                     "os.fork", "os.forkpty") or event.startswith("os.exec"):
            counts["process_attempts"] += 1
            raise RuntimeError("OFFLINE_CHILD_PROCESS_FORBIDDEN")
        if event == "open" and args and isinstance(args[0], (str, bytes)):
            path = Path(os.fsdecode(args[0])).resolve()
            mode = args[1] if len(args) > 1 else None
            flags = args[2] if len(args) > 2 and type(args[2]) is int else 0
            writing = (isinstance(mode, str) and any(x in mode for x in ("w", "a", "+", "x"))) or \
                      bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
            if writing and (path in inputs or path == source or source in path.parents):
                counts["input_write_attempts"] += 1
                raise RuntimeError("BOUND_INPUT_WRITE_FORBIDDEN")
            if path.suffix.lower() in (".safetensors", ".bin", ".pt", ".pth"):
                if path not in weights:
                    counts["unexpected_weight_attempts"] += 1
                    raise RuntimeError("UNEXPECTED_WEIGHT_PATH")
                if writing:
                    counts["input_write_attempts"] += 1
                    raise RuntimeError("BOUND_WEIGHT_WRITE_FORBIDDEN")
                counts["allowed_weight_read_open_events"] += 1
    sys.addaudithook(audit)
    result["offline_guard"] = {"installed": True, "counts": counts,
        "scope": "Python audit events and fixed reviewed code; not native-library or OS isolation"}
    return counts



def prepare_gold(np, raw, admitted, result):
    gold = {}
    for name in ("teacher_gold", "free_gold", "parent_a", "parent_b", "candidate_a", "candidate_b"):
        body, info = raw[name], admitted["captures"][name]
        count = 12 if name.endswith("_gold") else 32
        I.bump(result["setup_counts"], "prior_npz_layouts_attempted")
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            members = z.infolist()
            I.require(len(members) == 3 and {m.filename for m in members} ==
                      {"call_ids.npy", "hidden.npy", "logits.npy"} and
                      all(m.compress_type == zipfile.ZIP_STORED and not m.flag_bits & 1 and
                          not m.extra and m.file_size <= 6456106 for m in members),
                      "GOLD_NPZ_LAYOUT")
        I.bump(result["setup_counts"], "prior_npz_layouts_validated")
        I.bump(result["setup_counts"], "prior_npz_opens_attempted")
        arrays = {}
        with np.load(io.BytesIO(body), allow_pickle=False, max_header_size=256) as z:
            I.bump(result["setup_counts"], "prior_npz_opens_returned")
            I.require(set(z.files) == {"call_ids", "hidden", "logits"}, "GOLD_NPZ_ARRAY_ROSTER")
            for key, shape, dtype in (("call_ids", (count,), np.int64),
                                      ("hidden", (count, I.D), np.float32),
                                      ("logits", (count, I.V), np.float32)):
                I.bump(result["setup_counts"], "prior_npz_arrays_attempted")
                value = z[key]
                I.bump(result["setup_counts"], "prior_npz_arrays_returned")
                I.require(value.shape == shape and value.dtype == dtype and value.flags.c_contiguous,
                          "GOLD_ARRAY_FORMAT")
                I.require({"shape": list(value.shape), "dtype": str(value.dtype),
                           **I.identity(value.tobytes(order="C"))} ==
                          info["artifact"]["arrays"][key], "GOLD_ARRAY_IDENTITY")
                I.require(np.isfinite(value).all(), "GOLD_ARRAY_FINITE")
                I.bump(result["setup_counts"], "prior_npz_values_finite_checked", int(value.size))
                I.bump(result["setup_counts"], "prior_npz_arrays_validated")
                arrays[key] = value
        I.require(arrays["call_ids"].tolist() == [r["call_id"] for r in info["records"]],
                  "GOLD_CALL_ID_BINDING")
        for index, rec in enumerate(info["records"]):
            I.require(I.identity(arrays["hidden"][index].tobytes())["sha256"] == rec["hidden_sha256"] and
                      I.identity(arrays["logits"][index].tobytes())["sha256"] == rec["logits_sha256"],
                      "GOLD_ROW_EVENT_BINDING")
            I.bump(result["setup_counts"], "prior_rows_validated")
        I.bump(result["setup_counts"], "prior_npz_decodes_completed")
        gold[name] = arrays
    for suffix in ("a", "b"):
        I.require(gold["parent_" + suffix]["hidden"].tobytes() ==
                  gold["candidate_" + suffix]["hidden"].tobytes(),
                  "PRIOR_PARENT_CANDIDATE_HIDDEN_BYTES")
    result["prior_capture_identities"] = {
        name: {"file": I.identity(raw[name]), "arrays": info["artifact"]["arrays"],
               "row_count": len(info["records"])}
        for name, info in admitted["captures"].items()}
    return gold

