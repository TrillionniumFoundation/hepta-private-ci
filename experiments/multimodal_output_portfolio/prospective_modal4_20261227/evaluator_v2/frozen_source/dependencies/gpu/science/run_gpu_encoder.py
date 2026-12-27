"""Bounded single attempt: seven frozen observed inputs, 28 actual GPU forwards."""
import hashlib
import os
from pathlib import Path
import time
import traceback
import zipfile

from gpu_io import Work, canonical, checked, descriptor, hash_file, need, parse, path, stable, write
from gpu_returns import ReturnStore, read_closed

EPISODES = ("P17_01", "P17_02", "P17_03", "P17_04", "P37_101", "P37_102", "P37_103")
MODES = ("text", "image", "audio", "video")


def inputs(root, binding):
    original = checked(root / "GPU_INPUT_MANIFEST.json", binding["public_manifest"], 256 << 10)
    public = parse(original)
    need(public["schema"] == "ndu.modal4.prospective-gpu-input-seven.v2"
         and tuple(r["episode_id"] for r in public["rows"]) == EPISODES, "Fixed public seven cohort")
    source_raw = checked(root / "SOURCE_PUBLIC_MANIFEST.json", public["source_public_manifest"], 256 << 10)
    source_public = parse(source_raw)
    need(len(source_public['rows'])==7 and len(public['rows'])==7
         and all(type(r['observed']) is list and len(r['observed'])==4 for r in public['rows']),
         'Complete seven by four original public descriptors')
    need(source_public["model_freeze_identity"] == public["model_freeze_identity"]
         and public["expected_encoder_pairs"] == 28
         and public["private_descriptor_or_target_content_or_paths_present"] is False,
         "Original public-manifest and checkpoint binding")
    for current, original in zip(public["rows"], source_public["rows"]):
        need(all(current[k] == original[k] for k in ("episode_id", "participant_id", "source_asset_identity",
             "window_identity", "public_producer_identity", "observed")), "Original public source rows")
    need(len(binding["inputs"]) == 28 and binding["execution_authorized"] is True,
         "Explicit current GPU execution authorization")
    body = []
    for i, row in enumerate(public["rows"]):
        need(row["participant_id"] == ("P17" if i < 4 else "P37"), "Fixed participant order")
        observed = row["observed"]
        for mode, name in enumerate(MODES):
            source = observed[mode] if type(observed) is list else observed[name]
            record = binding["inputs"][i * 4 + mode]
            need(record["ordinal"] == i and record["mode"] == mode and record["source"] == source,
                 "Original public descriptor to flat private-input mapping")
            raw = checked(path(root, record["name"]), source, 1 << 20)
            body.append(raw)
    return public, body


def archive(root, target):
    rows = []
    for file in sorted(root.rglob("*")):
        need(not file.is_symlink(), "No archived symlink")
        if file.is_file():
            rel = file.relative_to(root).as_posix()
            rows.append({"name": rel, **hash_file(file, 128 << 20, lambda: None)})
    need(len(rows) <= 4096 and sum(x["bytes"] for x in rows) <= 99 << 20,
         "Declared complete scientific artifact bound")
    write(root / "FILE_MANIFEST.json", canonical({"schema": "ndu.gpu-science-files.v1", "files": rows}))
    with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_STORED, allowZip64=False) as z:
        for row in rows:
            z.write(root / row["name"], row["name"])
        z.write(root / "FILE_MANIFEST.json", "FILE_MANIFEST.json")
    with target.open("rb") as f:
        os.fsync(f.fileno())
    expected = {r["name"]: r for r in rows}
    expected["FILE_MANIFEST.json"] = hash_file(root / "FILE_MANIFEST.json", 8 << 20, lambda: None)
    with zipfile.ZipFile(target) as z:
        need(len(z.infolist()) == len(expected) and set(z.namelist()) == set(expected), "Complete ZIP namespace")
        for name, row in expected.items():
            h = hashlib.sha256(); size = 0
            with z.open(name) as f:
                while True:
                    chunk = f.read(1 << 20)
                    if not chunk: break
                    h.update(chunk); size += len(chunk)
            need(size == row["bytes"] and h.hexdigest() == row["sha256"], "Streaming archive SHA/CRC/EOF")
    return hash_file(target, 100 << 20, lambda: None)


def main():
    root = Path.cwd().resolve()
    output = root / "encoder"; output.mkdir(mode=0o700, exist_ok=False)
    work = Work(570)
    store = ReturnStore(output / "returns")
    encoder = None; result = None; error = None; finalize = []
    try:
        private = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
        binding_raw = stable(private / "GPU_BINDING.json", 1 << 20)
        binding = parse(binding_raw)
        public, payloads = inputs(private, binding)
        store.capture("gpu_complete_public_inputs", {"manifest": public, "binding": binding,
                                                   "original_observed_payloads": tuple(payloads)})
        from gpu_encode_calls import Encoder
        encoder = Encoder(Path(os.environ["HEPTA_GPU_MODEL_ROOT"]), binding, store=store, check=work.check)
        rows = []
        for index, source in enumerate(public["rows"]):
            exports = {}
            for mode, name in enumerate(MODES):
                work.check()
                raw, detail = encoder.one(mode, payloads[index * 4 + mode])
                filename = "embeddings/%02d_%s.f32" % (index, name)
                file = write(path(output, filename), raw)
                exports[name] = {**detail, "file": {"path": filename, **descriptor(raw)}}
            rows.append({k: source[k] for k in ("episode_id", "participant_id", "window_identity",
                "source_asset_identity", "public_producer_identity", "observation_source_identity")} | {"embeddings": exports})
        final = encoder.finish()
        result = {"schema": "ndu.modal4.prospective-gpu-encoder-seven.v1", "passed": True,
            "public_manifest": binding["public_manifest"], "binding": descriptor(binding_raw),
            "model_revision": binding["model_revision"], "environment": binding["environment"],
            "model_assets": binding["model_assets"], "rows": rows, "final": final,
            "new_target_reads": 0, "new_media_reads": 0, "candidate_updates": 0,
            "words_equal_to_cpu_not_claimed": True}
        store.capture("complete_gpu_encoder_return", result)
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    finally:
        if encoder is not None:
            try: encoder.close()
            except BaseException as exc: finalize.append({"stage": "encoder_close", "error": repr(exc)})
        try: write(output / "CLOSE_RETURN.json", canonical(store.close(error is None and not finalize)))
        except BaseException as exc: finalize.append({"stage": "store_close", "error": repr(exc)})
        if error is None and not finalize:
            try: write(output / "COMPLETE_TYPED_READBACK.json", canonical(read_closed(store.root)))
            except BaseException as exc: finalize.append({"stage": "typed_readback", "error": repr(exc)})
        if result is not None:
            try: write(output / "RESULT.json", canonical(result))
            except BaseException as exc: finalize.append({"stage": "result", "error": repr(exc)})
        process = {"schema": "ndu.gpu-encoder.process.v1", "passed": error is None and not finalize,
            "error": error, "finalization_errors": finalize, "wall_seconds": time.monotonic() - work.start,
            "actual_forwards": 0 if encoder is None else encoder.forward_index,
            "actual_calls": {} if encoder is None else encoder.calls.counts,
            "actual_towers": {} if encoder is None else encoder.towers,
            "returned_tensor_bytes": {} if encoder is None else encoder.calls.return_tensor_bytes}
        write(output / "PROCESS.json", canonical(process))
        try: receipt = archive(output, root / "GPU_ENCODER.original.zip")
        except BaseException as exc:
            process["passed"] = False
            finalize.append({"stage": "archive", "error": repr(exc)})
            receipt = None
        write(root / "GPU_ENCODER_RECEIPT.json", canonical({"process": process, "archive": receipt}))
    if not process["passed"]: raise RuntimeError("GPU encoder did not close successfully")


if __name__ == "__main__":
    main()
