"""Single-path candidate; ROOT must supply the independent hard supervisor."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import stat
import struct
import sys
import time
import traceback
import types

START = time.monotonic()
CAP = 256 * 1024
MODULES = ("neural_media_codecs", "neural_media_model", "neural_media_tree", "online_interpreter")
FROZEN = {
    "neural_media_codecs.py": "434853f1eee07fc0e66006516c7370045c3c4de9a62600c099bacefb773e744f",
    "neural_media_model.py": "54501976bc57e7fa046dc2f57297f57abee4628d1e1d06222a467f1fe04df48c",
    "neural_media_tree.py": "ebd7b5d8df3e2daac3e181d63a7bb745ea4aa40d35597388a81890daf4025179",
    "online_interpreter.py": "26bad40d4317a77fe6990c2444470d113d51289b531b31145a7fe55df6c822e7",
}
REPORT = {"schema": "neural-media-online-reception-v1", "completed": False,
          "path": [], "rng_calls_returned": 0, "entropy_request_bytes": 2,
          "training_performed": False, "complete_tree_replayed": False,
          "quality": None, "CE": None, "population_improvement_established": False,
          "deployment_accepted": False, "provenance_authority_created_here": False}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def no_duplicates(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, "duplicate JSON key")
        out[key] = value
    return out


def parse(raw):
    return json.loads(raw, object_pairs_hook=no_duplicates,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def read(path, cap):
    need(path.is_absolute() and path.parent.resolve() == path.parent and not path.is_symlink(),
         "canonical regular input path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap, "bounded regular input")
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    stamp = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns)
    need(stamp(before) == stamp(after) and len(raw) == before.st_size <= cap, "stable input bytes")
    return raw


class Output:
    def __init__(self, root, seconds):
        need(root.is_absolute() and root.parent.resolve() == root.parent
             and math.isfinite(seconds) and 0 < seconds <= 576, "fresh root / phase duration")
        root.mkdir(mode=0o700, exist_ok=False)
        self.root, self.deadline = root, START + seconds
        self.bytes, self.files, self.events = 0, [], 0
        (root/"events.jsonl").open("xb").close()

    def check(self):
        need(time.monotonic() < self.deadline, "cooperative phase deadline")

    def event(self, value):
        self.check()
        raw = canonical(value)
        need(self.events + len(raw) <= 16384 and self.bytes + len(raw) <= CAP, "event / total cap")
        with (self.root/"events.jsonl").open("ab") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        self.events += len(raw)
        self.bytes += len(raw)

    def write(self, name, raw, cap, final=False):
        if not final:
            self.check()
        need(type(name) is str and name and not name.startswith("/")
             and all(p not in ("", ".", "..") for p in name.split("/")), "owned relative output")
        need(type(raw) is bytes and len(raw) <= cap and self.bytes + len(raw) <= CAP, "output cap")
        path = self.root/name
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        self.bytes += len(raw)
        item = {"name": name, "bytes": len(raw), "sha256": sha(raw)}
        self.files.append(item)
        return item

    def payload(self, name, raw):
        return self.write(name, raw, 32768)


def load_sources(base, expected):
    raw = read(base/"SOURCE_MANIFEST.json", 32768)
    need(sha(raw) == expected, "externally fixed source manifest")
    manifest = parse(raw)
    need(set(manifest) == {"schema", "files"}
         and manifest["schema"] == "neural-media-online-source-manifest-v1", "manifest schema")
    records = manifest["files"]
    need(type(records) is dict and set(records) == {m+".py" for m in MODULES} | {"run_online.py"},
         "exact five-source closure")
    sources = {}
    for name, record in records.items():
        need(type(record) is dict and set(record) == {"bytes", "sha256", "git_blob"}
             and type(record["bytes"]) is int and 0 < record["bytes"] <= 65536, "source record")
        text = read(base/name, 65536)
        git_sha = hashlib.sha1(b"blob "+str(len(text)).encode()+b"\0"+text).hexdigest()
        need(len(text) == record["bytes"] and sha(text) == record["sha256"]
             and git_sha == record["git_blob"], "source byte identity")
        if name in FROZEN:
            need(sha(text) == FROZEN[name], "frozen dependency")
        sources[name] = text
    loaded = {}
    for name in MODULES:
        need(name not in sys.modules, "no reused candidate module")
        module = types.ModuleType(name)
        module.__file__ = str(base/(name+".py"))
        sys.modules[name] = module
        exec(compile(sources[name+".py"], module.__file__, "exec"), module.__dict__)
        loaded[name] = module
    return loaded, sources, raw, records

def run(args, output):
    need(sys.platform == "linux" and len(os.sched_getaffinity(0)) == 1, "single Linux CPU")
    need(sys.flags.isolated == 1 and sys.dont_write_bytecode and sys.flags.optimize == 0,
         "python -I -B without optimization")
    cpu = resource.getrlimit(resource.RLIMIT_CPU)
    need(0 < cpu[0] <= 480 and 0 < cpu[1] <= 481, "inherited bounded CPU limits")
    base = Path(__file__).parent
    need(base.is_absolute() and base.resolve() == base, "canonical source directory")
    modules, sources, source_manifest, source_records = load_sources(base, args.source_manifest_sha256)
    import torch
    need(torch.__version__ == "2.14.1+cpu", "frozen CPU Torch")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    core = modules["online_interpreter"]
    model_api = modules["neural_media_model"]
    inputs = {}
    for field, cap in (("checkpoint", 3308492), ("layout", 16384), ("embedding", 12288)):
        path = Path(getattr(args, field))
        raw = read(path, cap)
        need(sha(raw) == getattr(args, field+"_sha256"), "externally fixed "+field)
        inputs[field] = (path, raw, cap)
    checkpoint, layout_raw, embedding_raw = (inputs[k][1] for k in ("checkpoint", "layout", "embedding"))
    need(len(checkpoint) == 3308492 and len(embedding_raw) == 12288, "exact F32 input sizes")
    need(len(args.mask) == 4 and set(args.mask) <= {"0", "1"} and "1" in args.mask, "actual input mask")
    model = core.restore_checkpoint(checkpoint, parse(layout_raw))
    values = struct.unpack("<3072f", embedding_raw)
    need(all(math.isfinite(v) and abs(v) <= 1.000001 for v in values), "bounded embedding words")
    present = [int(v) for v in args.mask]
    norms = [sum(float(v)*float(v) for v in values[768*m:768*(m+1)]) for m in range(4)]
    need(all(not present[m] or abs(norms[m]-1) <= 1e-5 for m in range(4)), "present unit-vector rows")
    embedding = torch.tensor(values, dtype=torch.float32, device="cpu").reshape(4, 768)
    mask = torch.tensor(present, dtype=torch.float32, device="cpu")
    REPORT.update({"source_manifest_sha256": sha(source_manifest), "sources": source_records,
                   "inputs": {k: {"path": str(p), "bytes": len(r), "sha256": sha(r)}
                              for k, (p, r, _) in inputs.items()},
                   "input_mask": args.mask, "represented_norm_squared": norms,
                   "python_version": sys.version, "torch_version": torch.__version__,
                   "torch_git_version": torch.version.git_version,
                   "torch_num_threads": torch.get_num_threads(),
                   "torch_num_interop_threads": torch.get_num_interop_threads(),
                   "torch_deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
                   "checkpoint_static_flag": model.static,
                   "encoder_producer_authentication_performed": False,
                   "cross_host_bit_equivalence_established": False})
    output.check()
    REPORT["rng_calls_attempted"] = 1
    entropy = os.urandom(2)
    REPORT["rng_calls_returned"] = 1
    core.interpret(model, embedding, mask, entropy, output, REPORT)
    after, after_layout = model.checkpoint()
    need(after == checkpoint and after_layout == parse(layout_raw), "checkpoint unchanged")
    for path, raw, cap in inputs.values():
        need(read(path, cap) == raw, "input bytes unchanged")
    for name, raw in sources.items():
        need(read(base/name, 65536) == raw, "source bytes unchanged")
    need(read(base/"SOURCE_MANIFEST.json", 32768) == source_manifest, "source manifest unchanged")
    output.check()
    REPORT["input_and_source_postcheck_passed"] = True
    REPORT["completed"] = True


def cost():
    usage = resource.getrusage(resource.RUSAGE_SELF)
    return {"wall_seconds": time.monotonic()-START, "user_cpu_seconds": usage.ru_utime,
            "system_cpu_seconds": usage.ru_stime, "cpu_seconds": usage.ru_utime+usage.ru_stime,
            "reported_process_peak_rss_bytes": usage.ru_maxrss*(1024 if sys.platform == "linux" else 1),
            "cpu_limits": list(resource.getrlimit(resource.RLIMIT_CPU)),
            "fsize_limits": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            "affinity": sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None,
            "outer_hard_wall_memory_and_group_receipt_required": True,
            "cooperative_timeout_is_not_preemptive": True}

def main():
    parser = argparse.ArgumentParser()
    for name in ("source-manifest-sha256", "checkpoint", "checkpoint-sha256", "layout",
                 "layout-sha256", "embedding", "embedding-sha256", "mask", "output"):
        parser.add_argument("--"+name, required=True)
    parser.add_argument("--remaining-seconds", required=True, type=float)
    args = parser.parse_args()
    output, failure = None, None
    try:
        for name in ("source_manifest_sha256", "checkpoint_sha256", "layout_sha256", "embedding_sha256"):
            pin = getattr(args, name)
            need(len(pin) == 64 and all(c in "0123456789abcdef" for c in pin), "external SHA256")
        output = Output(Path(args.output), args.remaining_seconds)
        run(args, output)
    except BaseException as error:
        failure = error
        REPORT["completed"] = False
        REPORT["failure"] = {"type": type(error).__name__, "message": str(error)[:2048],
                             "traceback": traceback.format_exc()[-8192:]}
    finally:
        REPORT["actual_cost_before_final_publication"] = cost()
        if output is not None:
            try:
                event_raw = read(output.root/"events.jsonl", 16384)
                need(len(event_raw) == output.events, "event byte accounting")
                output.files.append({"name": "events.jsonl", "bytes": len(event_raw), "sha256": sha(event_raw)})
                REPORT["artifact_prefix"] = list(output.files)
                REPORT["artifact_bytes_before_final"] = output.bytes
                result = output.write("verification.json", canonical(REPORT), 32768, final=True)
                manifest = {"schema": "neural-media-online-artifacts-v1", "files": list(output.files),
                            "verification_sha256": result["sha256"],
                            "total_before_manifest": output.bytes, "output_cap": CAP,
                            "inputs_and_sources_counted_separately": True}
                output.write("ARTIFACT_MANIFEST.json", canonical(manifest), 8192, final=True)
            except BaseException as publication_error:
                failure = failure or publication_error
                print(json.dumps({"publication_failed": type(publication_error).__name__,
                                  "completed": False}), file=sys.stderr)
        else:
            print(json.dumps({"completed": False, "failure": REPORT.get("failure")}), file=sys.stderr)
    print(json.dumps({"completed": failure is None and REPORT["completed"],
                      "rng_calls_returned": REPORT["rng_calls_returned"]}, sort_keys=True))
    if failure is not None:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
