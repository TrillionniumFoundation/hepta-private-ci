"""Finite IO qualification only. No model construction, input dataset or old run replay."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import struct
import sys
import time
import traceback
import zipfile

PLAN = dict(cases=3, checks=27, literal_arrays=4, literal_payload_bytes=144,
            savez_attempts=2, savez_returns=1, np_load_attempts=2, np_load_returns=1,
            npy_members_read=4, sink_read_attempts=1, sink_read_rejections=1,
            quota_allowance_bytes=64)


def need(ok, name):
    if not ok:
        raise ValueError(name)


def identity(path, pin=None):
    path = Path(path)
    real = path.resolve(strict=True)
    if pin is not None:
        need(str(real) == pin.get("resolved", str(path)), "resolved_identity:" + str(path))
        for link in pin.get("links", []):
            need(os.readlink(link["path"]) == link["target"], "link_identity")
    before = real.stat()
    need(stat.S_ISREG(before.st_mode) and not real.is_symlink(), "ordinary_file")
    digest = hashlib.sha256()
    with real.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    after = real.stat()
    signature = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(signature(before) == signature(after), "stable_identity")
    result = dict(bytes=after.st_size, sha256=digest.hexdigest(), resolved=str(real))
    if pin is not None:
        need(all(result[k] == pin[k] for k in ("bytes", "sha256")), "file_identity:" + str(path))
    return result


def selected_identities(binding, base, deadline):
    seen, facts = {}, {}
    for relative, pin in binding["source_files"].items():
        path = base / relative
        facts[str(path)] = identity(path, pin)
    for source in binding["runtime_manifests"]:
        path = Path(source["path"])
        facts[str(path)] = identity(path, source)
        document = json.loads(path.read_bytes())
        def walk(value):
            if isinstance(value, dict):
                if all(k in value for k in ("path", "resolved", "bytes", "sha256")):
                    old = seen.setdefault(value["path"], value)
                    need((old["bytes"], old["sha256"], old["resolved"]) ==
                         (value["bytes"], value["sha256"], value["resolved"]), "consistent_runtime_pin")
                else:
                    for child in value.values():
                        walk(child)
            elif isinstance(value, list):
                for child in value:
                    walk(child)
        walk(document)
    for pin in binding["additional_runtime_files"]:
        old = seen.setdefault(pin["path"], pin)
        need((old["bytes"], old["sha256"]) == (pin["bytes"], pin["sha256"]), "consistent_extra_pin")
    for path, pin in sorted(seen.items()):
        need(time.monotonic() < deadline, "identity_deadline")
        facts[path] = identity(path, pin)
    return facts


def write_json(path, value):
    data = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    need(len(data) <= 1 << 20, "qualification_json_cap")
    with path.open("xb") as handle:
        need(handle.write(data) == len(data), "complete_evidence_write")
        handle.flush()
        os.fsync(handle.fileno())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bindings", type=Path, required=True)
    parser.add_argument("--bindings-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.monotonic()
    deadline = started + 60
    out = args.output
    need(out.is_absolute() and not out.exists() and out.parent.resolve(strict=True) == out.parent,
         "create_only_owned_output")
    out.mkdir(mode=0o700)
    record = dict(schema="hepta.rowwise-sink.io-qualification.v1", passed=False, plan=PLAN,
                  cases=[], checks=[], work=dict.fromkeys(PLAN, 0), first_error=None,
                  identity_before=None, identity_after=None, model_calls=0,
                  source_rng_calls=0, old_batch_or_label_inputs=0,
                  scope="Actual NumPy compressed writer/reader and original Output/Sink. "
                        "Unchanged forward_ledger imports Torch; no model or tensor forward is called. "
                        "Library initialization may use internal RNG/native code.")
    binding = None
    journal = (out / "CHECKS.jsonl").open("xb")
    def check(name, condition):
        need(time.monotonic() < deadline, "qualification_deadline")
        row = dict(name=name, passed=bool(condition))
        record["checks"].append(row)
        record["work"]["checks"] += 1
        data = (json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode()
        need(journal.write(data) == len(data), "complete_check_write")
        journal.flush()
        os.fsync(journal.fileno())
        need(row["passed"], "check_failed:" + name)
    def case(name):
        row = dict(name=name, complete=False)
        record["cases"].append(row)
        record["work"]["cases"] += 1
        return row
    try:
        raw = args.bindings.read_bytes()
        need(hashlib.sha256(raw).hexdigest() == args.bindings_sha256, "bindings_identity")
        binding = json.loads(raw)
        base = args.bindings.parent.parent
        need(binding["schema"] == "hepta.rowwise-sink.io-binding.v1", "bindings_schema")
        need(sys.flags.isolated == 1 and sys.flags.no_site == 1
             and sys.flags.dont_write_bytecode == 1 and sys.flags.optimize == 0, "isolated_flags")
        need(sys.version == binding["python_version"], "python_version")
        need(Path(sys.executable).resolve(strict=True) == Path(binding["python_resolved"]), "python_executable")
        cache = Path(sys.pycache_prefix)
        need(cache.is_absolute() and not cache.exists() and cache.parent == out.parent, "new_owned_pycache")
        cache.mkdir(mode=0o700)
        need({p.name for p in (base / "source").iterdir()} == {"bridge_io.py", "forward_ledger.py"},
             "exact_source_directory")
        record["identity_before"] = selected_identities(binding, base, deadline)
        sys.path[:0] = [str(base / "source"), binding["site_packages"]]
        import bridge_io
        import numpy as np
        import torch
        need(np.__version__ == "2.3.5" and torch.__version__ == "2.14.0+cpu", "library_versions")
        need(Path(bridge_io.__file__).resolve() == base / "source/bridge_io.py", "actual_sink_module")
        record["module_files"] = {m.__name__: str(Path(m.__file__).resolve())
                                  for m in (bridge_io, np, torch, zipfile)}
        work = record["work"]
        literal = {
            "f64": ("<f8", (2, 4), [0.0, -0.0, 1.0, -1.0, 0.1, 2.0**-1074, 2.0**-1022, 2.0**52], "8d"),
            "f32": ("<f4", (2, 2), [-0.0, 0.5, 1.0, -2.0], "4f"),
            "i64": ("<i8", (4,), [-2**63, -1, 0, 2**63-1], "4q"),
            "u64": ("<u8", (4,), [0, 2**52, 2**63, 2**64-1], "4Q")}
        arrays, expected = {}, {}
        for name, (dtype, shape, values, packing) in literal.items():
            arrays[name] = np.array(values, dtype=dtype).reshape(shape)
            expected[name] = struct.pack("<" + packing, *values)
            work["literal_arrays"] += 1
            work["literal_payload_bytes"] += arrays[name].nbytes
        row = case("numpy_compressed_roundtrip")
        writer = bridge_io.Output(out)
        work["savez_attempts"] += 1
        writer.arrays("ROUNDTRIP.npz", arrays)
        work["savez_returns"] += 1
        archive = out / "ROUNDTRIP.npz"
        check("roundtrip_no_io_error", writer.errors == [])
        check("roundtrip_accounted_bytes", writer.written == archive.stat().st_size > 0)
        with zipfile.ZipFile(archive) as zipped:
            entries = zipped.infolist()
            check("deflated_exact_members", len(entries) == 4
                  and {e.filename for e in entries} == {k + ".npy" for k in literal}
                  and all(e.compress_type == zipfile.ZIP_DEFLATED for e in entries))
            check("nonseekable_data_descriptors", all(e.flag_bits & 8 for e in entries))
        work["np_load_attempts"] += 1
        with np.load(archive, allow_pickle=False) as decoded:
            work["np_load_returns"] += 1
            check("decoded_exact_array_names", len(decoded.files) == 4 and set(decoded.files) == set(literal))
            for name, (dtype, shape, _, _) in literal.items():
                value = decoded[name]
                work["npy_members_read"] += 1
                check(name + "_dtype", value.dtype.str == dtype)
                check(name + "_shape", value.shape == shape)
                check(name + "_all_bytes", value.tobytes(order="C") == expected[name])
        check("literal_arrays_unchanged", all(a.tobytes(order="C") == expected[k] for k, a in arrays.items()))
        row.update(complete=True, writer=writer.report(), artifact=identity(archive))
        row = case("explicit_read_rejection")
        reader = bridge_io.Output(out)
        error = None
        work["sink_read_attempts"] += 1
        try:
            reader.one("READ_REJECTION.bin", lambda sink: sink.read(1))
        except io.UnsupportedOperation:
            work["sink_read_rejections"] += 1
            error = traceback.format_exc()
        check("read_raises_unsupported", error is not None)
        check("read_empty_file_preserved", (out / "READ_REJECTION.bin").stat().st_size == 0)
        check("read_no_fabricated_bytes", reader.written == 0)
        check("read_failure_latched", bool(reader.errors) and "UnsupportedOperation" in reader.errors[0])
        row.update(complete=True, expected_error=error, writer=reader.report())
        row = case("numpy_writer_quota_rejection")
        limited = bridge_io.Output(out)
        allowance = 64
        start_charge = bridge_io.TOTAL_BYTES - allowance
        limited.written = start_charge
        work["quota_allowance_bytes"] = allowance
        error = None
        work["savez_attempts"] += 1
        try:
            limited.arrays("QUOTA_PARTIAL.npz", arrays)
        except ValueError as failure:
            need(str(failure) == "compressed_output_cap", "exact_quota_failure")
            error = traceback.format_exc()
        check("quota_raises_cap", error is not None)
        partial = out / "QUOTA_PARTIAL.npz"
        size = partial.stat().st_size
        check("quota_nonempty_partial_preserved", 0 < size <= allowance)
        check("quota_actual_bytes_accounted", limited.written - start_charge == size)
        check("quota_failure_latched", bool(limited.errors)
              and any("compressed_output_cap" in text for text in limited.errors))
        refused = False
        work["np_load_attempts"] += 1
        try:
            with np.load(partial, allow_pickle=False):
                pass
        except zipfile.BadZipFile:
            refused = True
        check("partial_archive_refused", refused)
        row.update(complete=True, expected_error=error, writer=limited.report(),
                   synthetic_preexisting_charge=start_charge, actual_partial=identity(partial))
        work["cases"], work["checks"] = len(record["cases"]), len(record["checks"])
        need(work == PLAN and all(c["complete"] for c in record["cases"]), "exact_finite_plan")
        need(all(c["passed"] for c in record["checks"]), "all_checks_passed")
        need(not any(n in sys.modules for n in ("run_bridge", "pinned_inputs", "saved_anchor", "model")),
             "no_model_input_modules")
        need(list(cache.iterdir()) == [], "pycache_stayed_empty")
    except BaseException:
        record["first_error"] = traceback.format_exc()
    finally:
        if binding is not None:
            try:
                record["identity_after"] = selected_identities(binding, args.bindings.parent.parent, deadline)
                need(record["identity_after"] == record["identity_before"], "first_last_identity")
            except BaseException:
                record["identity_error"] = traceback.format_exc()
        try:
            journal.flush()
            os.fsync(journal.fileno())
            journal.close()
        except BaseException:
            record["journal_error"] = traceback.format_exc()
        record["passed"] = (record["first_error"] is None and "identity_error" not in record
                            and "journal_error" not in record and record["work"] == PLAN)
        record["wall_before_final_artifacts"] = time.monotonic() - started
        write_json(out / "RESULT.json", record)
        manifest = {str(p.relative_to(out)): identity(p) for p in sorted(out.rglob("*")) if p.is_file()}
        need(sum(v["bytes"] for v in manifest.values()) <= 2 << 20, "qualification_output_cap")
        write_json(out / "MANIFEST.json", manifest)
    print(json.dumps(dict(passed=record["passed"], cases=len(record["cases"]),
                          checks=len(record["checks"]), model_calls=0), sort_keys=True))
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
