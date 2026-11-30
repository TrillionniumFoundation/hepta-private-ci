"""One fixed all-state recorded-oracle audit over already retained originals."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import signal
import sys
import time
import traceback


def main():
    begun = time.monotonic()
    protocol_path, protocol_sha, config_path, output_path = sys.argv[1:]
    source, out = Path(protocol_path).resolve().parent, Path(output_path)
    out.mkdir(mode=0o700, exist_ok=False)
    work, summaries, reports = {}, {}, {}
    result = dict(schema="hepta-recorded-oracle-full-alias-actual-v1", status="FAILED",
        error=None, fits=summaries, work=work, model_forwards=0, hidden_forwards=0,
        DP_calls=0, gradients=0, optimizers=0, new_worlds=0, entropy_calls=0,
        parameter_edits=0, global_optimum_claim=False, initial_NDU_bound=False)
    active = None

    def budget():
        if time.process_time() > 110 or time.monotonic() - begun > 130:
            raise TimeoutError("complete readonly-science110CPU/130wall reserve")

    def alarm(_sig, _frame):
        raise TimeoutError("fixed135wall science alarm")

    def encoded(value):
        return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()

    def room(size, final=False):
        if sum(p.stat().st_size for p in out.iterdir() if p.is_file()) + size > (28 if final else 26) << 20:
            raise OverflowError("complete original audit28MiB output bound; no sampling fallback")

    def put(name, value):
        raw = encoded(value); room(len(raw), name == "RESULT.json")
        with (out/name).open("xb") as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

    def event(phase, detail):
        raw = encoded(dict(phase=phase, detail=detail, work=work)); room(len(raw))
        with (out/"PREFIX.jsonl").open("ab") as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())

    def no_science_spawn(event_name, _args):
        if (event_name in {"subprocess.Popen", "os.system", "os.posix_spawn", "os.fork", "os.forkpty", "pty.spawn"}
                or event_name.startswith("socket.")):
            raise RuntimeError("fixed no-network no-spawn readonly audit")

    signal.signal(signal.SIGALRM, alarm); signal.alarm(135)
    try:
        raw = Path(protocol_path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != protocol_sha:
            raise ValueError("complete protocol pin")
        p = json.loads(raw)
        if p["status"] != "FROZEN_FOR_ONE_LOCAL_STUDY":
            raise ValueError("unfrozen readonly audit")
        for name, pin in p["source_files"].items():
            if Path(name).is_absolute() or ".." in Path(name).parts:
                raise ValueError("relative source closure")
            data = (source/name).read_bytes()
            if dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest()) != pin:
                raise ValueError("complete source closure")
        if any(n in sys.modules for n in ("alias_inputs", "recorded_alias")):
            raise ValueError("fresh curated namespace")
        import alias_inputs as I
        import recorded_alias as C
        if any(Path(m.__file__).resolve().parent != source for m in (I, C)):
            raise ValueError("curated source origin")
        sys.addaudithook(no_science_spawn)
        config = I.parsed(Path(config_path).read_bytes())
        if set(config) != {"original_root", "calibration_owner"} or any(type(x) is not str for x in config.values()):
            raise ValueError("only two fixed private input roots")
        root = Path(config["original_root"])
        # Raw file authentication precedes decoding any real H, score or graph array.
        original, members = I.originals(root, p, work, budget)
        reader = root/"numerical/mxcsr.so"
        I.checked(reader, p["mxcsr_reader"], work, budget)
        control = ctypes.CDLL(str(reader)); control.hepta_read_mxcsr.argtypes = []
        control.hepta_read_mxcsr.restype = ctypes.c_uint
        def mode():
            csr = int(control.hepta_read_mxcsr())
            if csr & 0xe040:
                raise ValueError("RN/gradual-underflow mode required for original JSON/NPY parsing")
            return csr
        before_csr = mode()
        import numpy as np
        from numpy._core import _multiarray_umath
        if (platform.python_implementation() != "CPython" or platform.python_version() != "3.12.14"
                or np.__version__ != "2.3.5" or sys.byteorder != "little" or not sys.dont_write_bytecode
                or len(os.sched_getaffinity(0)) != 1
                or any(os.environ.get(k) != "1" for k in p["threadpool_variables"])):
            raise ValueError("declared readonly parsing environment")
        def file_pin(path):
            b = Path(path).read_bytes()
            return dict(bytes=len(b), sha256=hashlib.sha256(b).hexdigest())
        numeric = dict(python_version=platform.python_version(), numpy_version=np.__version__,
            byteorder=sys.byteorder, python_executable=file_pin(Path(sys.executable).resolve()),
            numpy_extension=file_pin(_multiarray_umath.__file__), mxcsr_before=hex(before_csr),
            mxcsr_mode_bits=before_csr & 0xe040, affinity=sorted(os.sched_getaffinity(0)),
            scope="Parsing and raw-word grouping; all gap arithmetic uses exact integer-decoded dyadics; no model/BLAS/Bellman execution")
        result["numeric_before"] = put("NUMERIC_BEFORE.json", numeric)
        keep, custody = I.calibration(config["calibration_owner"], p, np, work, budget)
        if set(keep) != {(fit, g["world_index"]) for fit in C.FITS for g in original["fits"][str(fit)]["graphs"]}:
            raise ValueError("complete matching original32-world KEEP coverage")
        result["prior_custody"] = put("PRIOR_CUSTODY.json", custody)
        event("COMPLETE_INPUT_CLOSURE", dict(original_members=170, KEEP_frames=160))
        for fit in C.FITS:
            budget(); spec = original["fits"][str(fit)]; census = C.Census(fit)
            hidden = I.hidden(members[spec["hidden"]["path"]], np, work, budget)
            world_pins = []
            for ordinal, item in enumerate(spec["graphs"]):
                I.count(work, "original_world_scans_attempted")
                budget(); graph = I.gzip_json(members[item["graph"]["path"]])
                n = len(graph["states"])
                keys = [I.canonical(s).decode() for s in graph["states"]]
                if (graph["keys"] != keys or I.sha(I.canonical(keys)) != item["state_order_sha256"]
                        or graph["state_order_sha256"] != item["state_order_sha256"]):
                    raise ValueError("full original graph state order")
                start, end = item["row_start"], item["row_end"]
                if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(hidden) or end - start != n:
                    raise ValueError("complete original H49 slice")
                if any(type(graph[k]) is not list or len(graph[k]) != n for k in ("masks", "qstar", "optimal_values")):
                    raise ValueError("complete original recorded oracle arrays")
                cached = keep[(fit, item["world_index"])]; scores = cached["scores"]
                if scores.shape != (n, 6):
                    raise ValueError("original full score/state layout")
                h = hidden[start:end]
                terminal = np.ascontiguousarray(scores[:, [0, 4, 5]], dtype="<f8")
                for node in range(n):
                    if node % 128 == 0:
                        budget()
                    I.count(work, "recorded_oracle_rows_attempted")
                    census.add((ordinal, item["world_index"], node, start+node),
                        h[node].tobytes(), terminal[node].tobytes(), graph["masks"][node],
                        graph["qstar"][node], graph["optimal_values"][node])
                    I.count(work, "recorded_oracle_rows_verified")
                I.count(work, "complete_original_worlds_scanned")
                world_pins.append(dict(ordinal=ordinal, world_index=item["world_index"], rows=n,
                    graph={k:item["graph"][k] for k in ("bytes", "sha256")},
                    state_order_sha256=item["state_order_sha256"], hidden_start=start, hidden_end=end,
                    H49_words_sha256=I.sha(h.tobytes()), fixed_terminal_words_sha256=I.sha(terminal.tobytes()),
                    original_six_score_words=cached["pin"], original_KEEP_frame=cached["frame"]))
                event("WORLD_READ_AND_GROUPED", dict(fit=fit, ordinal=ordinal, world_index=item["world_index"], rows=n))
            active = (out/("FIT_"+str(fit)+".groups.jsonl")).open("xb", buffering=0)
            emitted = 0
            def emit(record):
                nonlocal emitted
                budget(); raw = encoded(record); room(len(raw))
                if active.write(raw) != len(raw):
                    raise IOError("partial group record")
                emitted += 1; I.count(work, "group_records_written")
                if emitted % 64 == 0:
                    os.fsync(active.fileno())
            summary = census.finish(emit, budget)
            os.fsync(active.fileno()); active.close(); active = None
            if summary["H49"] != p["prior_H49_census"][str(fit)]:
                raise ValueError("all-row H49 census must match already pinned original rows")
            summary["original_worlds"] = world_pins
            summary["recorded_oracle_source"] = "original graph.qstar and graph.optimal_values, all legal actions; not old fixed-B necessary-support Bellman recomputation"
            summary["old_full417_census_reference"] = p["prior_full417_census"][str(fit)]
            path = out/("FIT_"+str(fit)+".groups.jsonl")
            summary["complete_group_records"] = file_pin(path)
            reports[str(fit)] = put("FIT_"+str(fit)+".json", summary)
            summaries[str(fit)] = {k:v for k,v in summary.items() if k != "original_worlds"}
            event("PARENT_COMPLETE", dict(fit=fit, conflicts=summary["conflicting_groups"]))
        if work["recorded_oracle_rows_verified"] != 72374 or work["complete_original_worlds_scanned"] != 160:
            raise ValueError("complete predeclared original family")
        mode(); numeric_after = dict(numeric, mxcsr_after=hex(int(control.hepta_read_mxcsr())))
        result["numeric_after"] = put("NUMERIC_AFTER.json", numeric_after)
        for name, pin in p["source_files"].items():
            if file_pin(source/name) != pin:
                raise ValueError("source changed during readonly audit")
        result.update(status="COMPLETE", complete_parent_reports=reports)
    except BaseException:
        result["error"] = traceback.format_exc()
    finally:
        signal.alarm(0)
        if active is not None:
            try:
                os.fsync(active.fileno()); active.close()
            except BaseException:
                result["group_prefix_close_error"] = traceback.format_exc()
        result.update(process_cpu_seconds=time.process_time(), wall_seconds=time.monotonic()-begun,
            cost_scope="Whole scientific process before final write; original external wait4 additionally includes final persistence and exit")
        put("RESULT.json", result)
    return 0 if result["status"] == "COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
