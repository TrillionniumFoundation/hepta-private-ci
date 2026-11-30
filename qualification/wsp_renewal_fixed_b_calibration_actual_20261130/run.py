"""One frozen historical fixed-B calibration comparison, no retries or adoption."""
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import signal
import sys
import time
import traceback
import zipfile

FITS = (11, 23, 37, 53, 71)


def main():
    begun = time.monotonic()
    protocol_path, protocol_sha, config_path, output_path = sys.argv[1:]
    source, output = Path(protocol_path).resolve().parent, Path(output_path)
    output.mkdir(mode=0o700, exist_ok=False)
    result = dict(schema="hepta-fixed-b-calibration-actual-v1", status="FAILED", error=None,
        fits={}, work={}, source_work=None, production_adoption=False, fresh_generalization=False,
        entropy_calls=0, new_worlds=0, expected_hidden_forwards=0)
    work, vg, store = result["work"], None, None

    def budget():
        if time.process_time() > 110 or time.monotonic()-begun > 130:
            raise TimeoutError("fixed scientific body reserve")

    def alarm(_signal, _frame):
        raise TimeoutError("fixed scientific wall alarm")

    signal.signal(signal.SIGALRM, alarm); signal.alarm(135)
    try:
        raw = Path(protocol_path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != protocol_sha:
            raise ValueError("complete frozen protocol")
        p = json.loads(raw)
        if p["status"] != "FROZEN_FOR_ONE_LOCAL_STUDY" or p["fit53_reconstruction"] is None or p["expected_numeric_capsule"] is None:
            raise ValueError("unfrozen actual study")
        for name, pin in p["source_files"].items():
            relative = Path(name)
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("relative source closure")
            body = (source / relative).read_bytes()
            if dict(bytes=len(body), sha256=hashlib.sha256(body).hexdigest()) != pin:
                raise ValueError("whole source closure changed")
        for name in ("records", "teacher_reuse", "historical_trial", "ball_quadratic", "calibration", "data_contract", "value_graph", "exact_dag_certificate", "fixed_b_targets", "fresh_io"):
            if name in sys.modules:
                raise ValueError("foreign preloaded study module")
        sys.path.insert(0, str(source / "reference"))
        import numpy as np
        import records as io_records
        import teacher_reuse
        import historical_trial as trial
        import ball_quadratic as quadratic
        import calibration
        import data_contract as dc
        import value_graph as vg
        import exact_dag_certificate as exact
        import fixed_b_targets
        import fresh_io
        for module in (io_records, teacher_reuse, trial, quadratic, calibration):
            if Path(module.__file__).resolve().parent != source:
                raise ValueError("local module origin")
        for module in (dc, vg, exact, fixed_b_targets, fresh_io):
            if Path(module.__file__).resolve().parent != source / "reference":
                raise ValueError("reference module origin")
        store = io_records.Records(output, np)
        config = io_records.parsed(Path(config_path).read_bytes())
        if set(config) != {"original_root", "fit53_reconstruction"}:
            raise ValueError("fixed private input locations only")
        root = Path(config["original_root"])
        checked = teacher_reuse.checked
        original_raw = checked(root / "ORIGINAL_PROTOCOL.json", p["original_protocol"])
        original = io_records.parsed(original_raw)
        if original["fit_ids"] != list(FITS) or set(original["fits"]) != set(map(str, FITS)):
            raise ValueError("fixed original five parents")
        pins = []
        for fit in FITS:
            spec = original["fits"][str(fit)]
            if len(spec["graphs"]) != 32 or len({r["world_index"] for r in spec["graphs"]}) != 32:
                raise ValueError("all fixed original32")
            pins += [spec["model"], spec["hidden"]] + [x["graph"] for x in spec["graphs"]]
        if len(pins) != 170 or len({x["path"] for x in pins}) != 170:
            raise ValueError("complete original170 membership")
        for item in pins:
            budget(); relative = Path(item["path"])
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("original relative input path")
            checked(root/relative, {k: item[k] for k in ("bytes", "sha256")})
        store.put("INPUTS.json", dict(original_protocol=p["original_protocol"],
            members=[{k: x[k] for k in ("path", "bytes", "sha256")} for x in pins]))
        if np.__version__ != "2.3.5" or sys.version_info[:2] != (3, 12) or sys.byteorder != "little":
            raise ValueError("new declared numerical versions")
        if len(os.sched_getaffinity(0)) != 1 or any(os.environ.get(k) != "1" for k in p["threadpool_variables"]):
            raise ValueError("single CPU/four threadpool contract")
        numeric = fresh_io.runtime_record(root/"numerical/mxcsr.so", p["numeric_reader_sha256"])
        if {k:v for k,v in numeric.items() if k != "mxcsr_hex"} != p["expected_numeric_capsule"]:
            raise ValueError("observed declared numerical capsule")
        if len(list(Path("/proc/self/task").iterdir())) != 1:
            raise ValueError("unexpected science threads")
        store.put("NUMERIC_BEFORE.json", numeric)
        cached, custody = teacher_reuse.load(config["fit53_reconstruction"], p["fit53_reconstruction"], original, np)
        store.put("REUSED_TEACHER.json", custody)
        def decode(raw):
            body = gzip.decompress(raw)
            if len(body) > 32 << 20:
                raise OverflowError("decoded original JSON cap")
            return io_records.parsed(body)
        for fit in FITS:
            budget(); spec = original["fits"][str(fit)]
            base = decode(checked(root/spec["model"]["path"], {k:spec["model"][k] for k in ("bytes", "sha256")}))
            hidden_raw = checked(root/spec["hidden"]["path"], {k:spec["hidden"][k] for k in ("bytes", "sha256")})
            with zipfile.ZipFile(io.BytesIO(hidden_raw)) as archive:
                if archive.namelist() != ["H.npy"] or archive.getinfo("H.npy").file_size > 32 << 20 or archive.testzip() is not None:
                    raise ValueError("whole original hidden archive")
            with np.load(io.BytesIO(hidden_raw), allow_pickle=False) as archive:
                hidden = archive["H"]
            if hidden.ndim != 2 or hidden.dtype != np.dtype("<f8") or hidden.shape[1] != 49 or not np.isfinite(hidden).all():
                raise ValueError("original complete H49")
            worlds = []
            for item in spec["graphs"]:
                graph = decode(checked(root/item["graph"]["path"], {k:item["graph"][k] for k in ("bytes", "sha256")}))
                keys = [dc.canonical(s) for s in graph["states"]]
                if graph["keys"] != keys or dc.digest(dc.canonical(keys).encode()) != item["state_order_sha256"] or graph["state_order_sha256"] != item["state_order_sha256"]:
                    raise ValueError("complete original state ordering")
                start, end = item["row_start"], item["row_end"]
                if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(hidden):
                    raise ValueError("original complete hidden slice")
                worlds.append(dict(graph=graph, h=hidden[start:end], world_index=item["world_index"]))
            record = {}; result["fits"][str(fit)] = record
            trial.fit_parent(fit, base, worlds, (dc, vg, exact), store, work, budget, record, cached if fit == 53 else None)
            record["summary"] = trial.summarize(record["worlds"])
        after = fresh_io.runtime_record(root/"numerical/mxcsr.so", p["numeric_reader_sha256"])
        store.put("NUMERIC_AFTER.json", after)
        if {k:v for k,v in after.items() if k != "mxcsr_hex"} != {k:v for k,v in numeric.items() if k != "mxcsr_hex"}:
            raise ValueError("numerical capsule changed")
        expected = {k:0 for k in vg.WORK}
        expected.update(readout_forward_calls=800, readout_forward_rows=361870, complete_policy_DPs=800)
        if (vg.WORK != expected or work["new_fixed_b_exact_DPs_completed"] != 128
                or work["exact_policy_certificate_completed"] != 640 or work["projected_updates_completed"] != 1280
                or work["gram_completed"] != 15 or work["eigh_completed"] != 15):
            raise ArithmeticError("complete fixed-study algorithmic count mismatch")
        for item in pins:
            budget(); checked(root/item["path"], {k:item[k] for k in ("bytes", "sha256")})
        result["all_world_summary"] = trial.summarize([w for r in result["fits"].values() for w in r["worlds"]])
        result["frame_index"] = store.finish()
        budget(); result["status"] = "COMPLETE"
    except BaseException:
        result["error"] = traceback.format_exc()
    finally:
        signal.alarm(0)
        if store is not None and "frame_index" not in result:
            try:
                result["failed_prefix_index"] = store.put("FRAME_PREFIX_INDEX.json",
                    dict(schema="hepta-fixed-b-calibration-failed-frame-prefix-v1",
                        frames=store.frames, frame_write_unknown=store.blocked,
                        final_complete_frame_verification=False, resume_science=False), final=True)
            except BaseException:
                result["prefix_index_error"] = traceback.format_exc()
        result.update(source_work=dict(vg.WORK) if vg is not None else None,
            phase_costs=store.phase_costs if store is not None else None,
            acknowledged_frame_count=len(store.frames) if store is not None else None,
            frame_write_unknown=store.blocked if store is not None else None,
            process_cpu_seconds=time.process_time(), wall_seconds=time.monotonic()-begun,
            cost_scope="Complete science process before final save; official owner wait4 includes imports and all saves/exit. Kernel phase times exclude event I/O and are not additive to process CPU.")
        if store is None:
            raw = (json.dumps(result, sort_keys=True, allow_nan=False)+"\n").encode()
            with (output/"RESULT.json").open("xb") as stream:
                stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        else:
            store.put("RESULT.json", result, final=True)
    return 0 if result["status"] == "COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
