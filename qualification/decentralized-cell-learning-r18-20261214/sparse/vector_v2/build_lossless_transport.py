"""Use the unchanged R17 nested-ZIP transport for the frozen R18 package."""
import argparse
import base64
import importlib.util
import json
import lzma
from pathlib import Path
import sys
import time

SOURCE_HASHES = {
    "build_transport.py": "98cc29856b11988762a77ede401fa39494e28dc8b097d34d7a2d71e31bc1dd3a",
    "transport_decode.py": "f3151921fdd06c9ea251a9b877f48af2f0155edf1822836ff139c9b326de3da1",
    "wrapper_tail.py": "7fdef6632413be4542a0368bd0efea21d64a361cfff7555f18ec2258f1f1eda8",
}
BUNDLE_SHA = "b1ddd2f13a69aa8721ca901aa0ac42b2302e62097d89430d738b5bc6e8c588da"
ENTRY_SHA = "69bb20741f87431d9ee9ddd9f8334dcd83ca9555eb8dd8f892d92934806cebe0"


def main(args):
    import hashlib
    def sha(raw):
        return hashlib.sha256(raw).hexdigest()
    if args.output.exists():
        raise ValueError("create-only transport output")
    for name, digest in SOURCE_HASHES.items():
        if sha((args.transport / name).read_bytes()) != digest:
            raise ValueError("pinned R17 transport source: " + name)
    sys.path.insert(0, str(args.transport.resolve()))
    import transport_decode as decoder
    spec = importlib.util.spec_from_file_location("r18_original_zip_encoder", args.transport / "build_transport.py")
    encoder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(encoder)
    started, cpu = time.perf_counter(), time.process_time()
    bundle, entry = (args.package / "inputs.zip").read_bytes(), (args.package / "task.py").read_bytes()
    decoder.transport_checked(bundle, 319158, BUNDLE_SHA, "frozen R18 bundle")
    decoder.transport_checked(entry, 429390, ENTRY_SHA, "frozen R18 entry")
    payload = base64.b64encode(bundle)
    decoder.transport_require(entry.count(payload) == 1, "one literal payload")
    before, after = entry.split(payload)
    decoder.transport_require(before.endswith(b"PAYLOAD = '") and after.startswith(b"'\n"), "payload framing")
    rows = []
    model = dict(schema="hepta.r17.lossless-nested-zip.v1", zlib_runtime_version=encoder.zlib.ZLIB_RUNTIME_VERSION,
        bundle=encoder.zip_model(bundle, rows), entry=dict(size=len(entry), sha256=ENTRY_SHA,
        before_payload=encoder.b64(before), after_payload=encoder.b64(after)))
    raw_model = json.dumps(model, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode()
    packed = lzma.compress(raw_model, format=lzma.FORMAT_XZ, check=lzma.CHECK_SHA256, preset=9)
    restored_bundle, restored_entry, checks = decoder.transport_restore(
        packed, sha(packed), len(raw_model), sha(raw_model), BUNDLE_SHA, ENTRY_SHA)
    decoder.transport_require(restored_bundle == bundle and restored_entry == entry, "full byte equality")
    source = ("import time as _transport_clock\n_transport_wall_start = _transport_clock.perf_counter()\n"
              "_transport_cpu_start = _transport_clock.process_time()\n")
    constants = dict(TRANSPORT_MODEL_B85=base64.b85encode(packed).decode("ascii"), TRANSPORT_PACKED_SHA=sha(packed),
        TRANSPORT_MODEL_SIZE=len(raw_model), TRANSPORT_MODEL_SHA=sha(raw_model),
        TRANSPORT_BUNDLE_SHA=BUNDLE_SHA, TRANSPORT_ENTRY_SHA=ENTRY_SHA)
    source += "".join(name + " = " + repr(value) + "\n" for name, value in constants.items())
    source += (args.transport / "transport_decode.py").read_text() + "\n" + (args.transport / "wrapper_tail.py").read_text()
    compile(source, "sparse_direct_transport_task.py", "exec")
    decoder.transport_require(len(source.encode()) <= 262144, "Colab source size limit")
    report = dict(schema="hepta-r18-sparse-lossless-transport-build-v1", source_ancestry=SOURCE_HASHES,
        input_bundle_sha256=BUNDLE_SHA, input_entry_sha256=ENTRY_SHA, input_bundle_bytes=len(bundle), input_entry_bytes=len(entry),
        generated_entry_sha256=sha(source.encode()), generated_entry_bytes=len(source.encode()),
        packed_sha256=sha(packed), packed_bytes=len(packed), model_json_sha256=sha(raw_model), model_json_bytes=len(raw_model),
        original_bundle_exactly_equal=True, original_entry_exactly_equal=True,
        checked_members=checks["checked_members"], member_checks=checks["member_checks"],
        build_cpu_seconds=time.process_time()-cpu, build_wall_seconds=time.perf_counter()-started,
        builder_sha256=sha(Path(__file__).read_bytes()), experiment_executed=False, remote_task_started=False)
    args.output.mkdir(parents=True)
    for name, raw in (("model.json.xz", packed), ("sparse_direct_transport_task.py", source.encode()),
                      ("build_report.json", (json.dumps(report, sort_keys=True, indent=2) + "\n").encode())):
        with (args.output / name).open("xb") as out:
            out.write(raw)
    print(json.dumps({key: value for key, value in report.items() if key != "member_checks"}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--transport", type=Path, required=True)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args())
