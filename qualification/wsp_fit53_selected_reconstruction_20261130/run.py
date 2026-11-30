"""One source-sealed selected-head reconstruction; no model-quality rerun."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import signal
import sys
import time
import traceback


def load_original_writer(source, pins):
    """Bind the original gzip module and its same-version private dependency."""
    for name in ("_compression", "original_gzip312"):
        if name in sys.modules:
            raise ValueError("foreign preloaded original writer module")
        path = source/(name+".py")
        body = path.read_bytes()
        if path.is_symlink() or dict(bytes=len(body), sha256=hashlib.sha256(body).hexdigest()) != pins[name+".py"]:
            raise ValueError("original writer complete dependency source")
    saved_path = list(sys.path)
    sys.path.insert(0, str(source))
    try:
        import _compression
        import original_gzip312
        for module in (_compression, original_gzip312):
            if Path(module.__file__).resolve() != source/(module.__name__+".py"):
                raise ValueError("original writer dependency import origin")
        return original_gzip312
    finally:
        sys.path[:] = saved_path


def main():
    begun = time.monotonic()
    protocol_path, protocol_sha, inputs_path, output_path = sys.argv[1:]
    source = Path(protocol_path).resolve().parent
    output = Path(output_path)
    output.mkdir(mode=0o700, exist_ok=False)
    result = dict(schema="hepta-fit53-selected-reconstruction-v1", status="FAILED", error=None,
        work={}, source_work=None, scientific_attempt_limit=1, production_adoption=False,
        fresh_seal_replaced=False, new_worlds=0, entropy_calls=0,
        reconstruction_not_byte_copy=True, original_runtime_reproduced=False)
    work, vg, store, numeric_before = result["work"], None, None, None

    def budget():
        if time.process_time() > 110 or time.monotonic()-begun > 130:
            raise TimeoutError("fixed reconstruction body reserve")

    def alarm(_signum, _frame):
        raise TimeoutError("fixed reconstruction wall alarm")

    signal.signal(signal.SIGALRM, alarm); signal.alarm(135)
    try:
        raw = Path(protocol_path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != protocol_sha:
            raise ValueError("frozen protocol bytes")
        p = json.loads(raw)
        if p["status"] != "FROZEN_FOR_ONE_LOCAL_STUDY":
            raise ValueError("DRAFT is not executable")
        for name, pin in p["source_files"].items():
            rel = Path(name)
            if rel.name != name or rel.is_absolute() or (source/rel).is_symlink():
                raise ValueError("flat authenticated source closure")
            body = (source/rel).read_bytes()
            if dict(bytes=len(body), sha256=hashlib.sha256(body).hexdigest()) != pin:
                raise ValueError("whole source changed")
        names = ("rebuild", "rebuild_inputs", "records", "calibration", "ball_quadratic",
                 "ray_interval", "fixed_b_targets", "exact_dag_certificate", "data_contract",
                 "value_graph", "fresh_io", "_compression", "original_gzip312", "numpy")
        if any(name in sys.modules for name in names):
            raise ValueError("foreign preloaded scientific module")
        if (not sys.dont_write_bytecode or sys.byteorder != "little"
                or len(os.sched_getaffinity(0)) != 1
                or any(os.environ.get(k) != "1" for k in p["threadpool_variables"])):
            raise ValueError("owned -B / little endian / single CPU / four pool contract")
        sys.path.insert(0, str(source))
        original_gzip312 = load_original_writer(source, p["source_files"])
        import numpy as np
        import numpy.linalg._umath_linalg as linalg_extension
        import records
        import rebuild_inputs
        import rebuild
        import ball_quadratic as Q
        import calibration
        import ray_interval
        import fixed_b_targets
        import exact_dag_certificate
        import data_contract as dc
        import value_graph as vg
        import fresh_io
        for name in names[:-1]:
            module = sys.modules[name]
            if Path(module.__file__).resolve() != source/(name+".py"):
                raise ValueError("authenticated scientific module origin")
        store = records.Records(output, np)
        config = records.parsed(Path(inputs_path).read_bytes())
        original, members, hidden_raw, member_pins = rebuild_inputs.read_objects(config, p, work, budget)
        store.put("INPUT_AUTHENTICATION.json", dict(objects=p["objects"], original_members=member_pins,
            original_protocol=p["extras"]["ORIGINAL_PROTOCOL.json"], all173_verified=True))
        reader_pin = rebuild.put_bytes(store, "MXCSR_READER.so", members["numeric/mxcsr.so"])
        def capsule():
            observed = fresh_io.runtime_record(output/"MXCSR_READER.so", reader_pin["sha256"])
            if np.__version__ != "2.3.5" or len(list(Path("/proc/self/task").iterdir())) != 1:
                raise ValueError("fixed NumPy2.3.5 and no hidden science threads")
            stream = io.StringIO()
            with contextlib.redirect_stdout(stream):
                np.__config__.show()
            def file_pin(path):
                body = Path(path).read_bytes()
                return dict(bytes=len(body), sha256=records.sha(body))
            libraries = {}
            for line in Path("/proc/self/maps").read_text().splitlines():
                pieces = line.split(maxsplit=5)
                if len(pieces) != 6 or not pieces[5].startswith("/"):
                    continue
                path = Path(pieces[5])
                if any(k in path.name.lower() for k in ("openblas", "libblas", "lapack", "gfortran", "quadmath")):
                    libraries[path.name] = file_pin(path)
            import zlib
            return dict(numeric=observed, linalg_extension=file_pin(linalg_extension.__file__),
                blas_libraries=libraries, numpy_configuration=stream.getvalue(),
                zlib_compile_version=zlib.ZLIB_VERSION, zlib_runtime_version=zlib.ZLIB_RUNTIME_VERSION,
                zlib_extension=file_pin(zlib.__file__),
                gzip_writer_source_sha256=p["source_files"]["original_gzip312.py"]["sha256"],
                writer_scope="Original CPython3.12.14 gzip.py source under this current interpreter/zlib; not the old runtime")
        numeric_before = capsule()
        store.put("NUMERIC_BEFORE.json", numeric_before)
        if {k:v for k,v in numeric_before["numeric"].items() if k != "mxcsr_hex"} != p["expected_current_numeric"]:
            raise ValueError("predeclared available ROG numeric capsule mismatch; no alternative runtime")
        budget()
        base, worlds = rebuild_inputs.decode_fit(original, members, hidden_raw, np, dc, work, budget)
        if len(worlds) != 32 or sum(len(w["h"]) for w in worlds) != 14413:
            raise ValueError("fixed original53 32-world/14413-row identity")
        rebuild.reconstruct(base, worlds, dc, vg, original_gzip312, store, work, budget, p, result)
        after = capsule(); store.put("NUMERIC_AFTER.json", after)
        before_clean = dict(numeric_before, numeric={k:v for k,v in numeric_before["numeric"].items() if k != "mxcsr_hex"})
        after_clean = dict(after, numeric={k:v for k,v in after["numeric"].items() if k != "mxcsr_hex"})
        if before_clean != after_clean:
            raise ValueError("numeric/writer capsule changed during the one attempt")
        expected = {k:0 for k in vg.WORK}
        expected.update(readout_forward_calls=32, readout_forward_rows=14413)
        if (vg.WORK != expected or work.get("new_fixed_b_exact_DPs_completed") != 32
                or work.get("gram_completed") != 3 or work.get("eigh_completed") != 3
                or work.get("target_cross_completed") != 3 or work.get("raw_direct_completed") != 1
                or work.get("exact_affine_words_completed") != 147
                or work.get("original_gzip_compress_completed") != 1
                or work.get("original_six_score_bit_parity_passes") != 32
                or work.get("projected_updates_completed", 0) != 0):
            raise ArithmeticError("frozen operation counts differ")
        for name in ("other_archive", "hidden"):
            budget(); rebuild_inputs.checked(Path(config[name]).read_bytes(), p["objects"][name])
        result["frame_index"] = store.finish()
        budget()
        result["status"] = "COMPLETE"
    except BaseException:
        result["error"] = traceback.format_exc()
    finally:
        signal.alarm(0)
        if store is not None and "frame_index" not in result:
            try:
                result["failed_prefix_index"] = store.put("FRAME_PREFIX_INDEX.json",
                    dict(frames=store.frames, frame_write_unknown=store.blocked,
                        complete_final_verification=False, scientific_resume=False), final=True)
            except BaseException:
                result["prefix_index_error"] = traceback.format_exc()
        result.update(source_work=dict(vg.WORK) if vg is not None else None,
            phase_costs=store.phase_costs if store is not None else None,
            acknowledged_frames=len(store.frames) if store is not None else None,
            frame_write_unknown=store.blocked if store is not None else None,
            process_cpu_seconds=time.process_time(), wall_seconds=time.monotonic()-begun,
            cost_scope="Inclusive scientific process before this final save. Original owner wait4 plus external exit required; inclusive stages must not be summed twice.",
            interrupted_internal_results="Source counters retain completed opaque primitives; unreturned internal arrays are not claimed captured.")
        if store is None:
            body = (json.dumps(result, sort_keys=True, allow_nan=False)+"\n").encode()
            with (output/"RESULT.json").open("xb") as stream:
                stream.write(body); stream.flush(); os.fsync(stream.fileno())
        else:
            store.put("RESULT.json", result, final=True)
    if result["status"] == "COMPLETE":
        budget()  # A late failure still exits nonzero; inner RESULT never grants authority.
    return 0 if result["status"] == "COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
