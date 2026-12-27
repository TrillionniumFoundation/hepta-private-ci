"""Build one bounded R5 worker from published scientific sources and fixed input locators."""

import argparse
import base64
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import zipfile
import zlib

PREFIX = "https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"
OLD_COMMIT = "6e802aa9b714ecb400f4489b619693816728859d"
R5_NAMES = ("portfolio_method.py", "run_training_portfolio.py", "PROTOCOL.json")


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def contract(blob):
    return {"bytes": len(blob), "sha256": digest(blob)}


def build(args):
    root = Path(__file__).parent
    source = {name: (root / name).read_bytes() for name in R5_NAMES}
    protocol = json.loads(source["PROTOCOL.json"])
    qualification = json.loads((root / "QUALIFICATION.json").read_text())
    if (qualification["all_passed"] is not True
            or any(qualification["source_sha256"][name] != digest(blob) for name, blob in source.items())
            or qualification["source_sha256"]["qualify_portfolio.py"] != digest((root / "qualify_portfolio.py").read_bytes())):
        raise ValueError("Scientific source differs from its completed qualification")
    if not re.fullmatch(r"[0-9a-f]{40}", args.source_commit):
        raise ValueError("Pass the actual published R5 scientific source commit")
    template = (root / "portfolio_worker_template.py").read_text()
    worker_qualification = json.loads((root / "WORKER_QUALIFICATION.json").read_text())
    if (template.count("CONFIG = None") != 1 or worker_qualification["all_passed"] is not True
            or worker_qualification["template_sha256"] != digest(template.encode())
            or worker_qualification["qualifier_sha256"] != digest((root / "qualify_portfolio_worker.py").read_bytes())):
        raise ValueError("Worker differs from its completed isolated qualification")
    index = json.loads(args.release_index.read_text())
    old = json.loads(args.old_cloud_index.read_text())["train_seed1103.py"]["download_contracts"]
    if any(not item["url"].startswith(PREFIX + OLD_COMMIT + "/") for item in old["restored_parts"]):
        raise ValueError("Original-data shards are not pinned to the original source commit")
    core = {"src/" + name: blob for name, blob in source.items()}
    downloads = {}
    for seed in sorted({item["seed"] for item in protocol["candidates"]}):
        collection = args.collections / ("r3_seed" + str(seed))
        location = index["r3_result"][str(seed)]
        git_path = PurePosixPath(location["git_path"])
        if (location["commit"] != protocol["frozen_r3_candidate_commit"] or git_path.is_absolute()
                or ".." in git_path.parts or "\\" in str(git_path) or any(char.isspace() for char in str(git_path))):
            raise ValueError("R3 published candidate locator changed or is unsafe")
        prefix = "collections/r3_seed" + str(seed)
        for name, expected in protocol["frozen_r3_sources"].items():
            blob = (collection / "r3" / name).read_bytes()
            if digest(blob) != expected:
                raise ValueError("Frozen R3 source changed: " + name)
            core[prefix + "/r3/" + name] = blob
        result = {}
        for item in protocol["candidates"]:
            if item["seed"] == seed:
                result[item["model"] + ".npz"] = item["parameters_sha256"]
                result[item["model"] + "_training_law.npz"] = item["training_law_sha256"]
                result["CANDIDATE_SEAL.json"] = item["candidate_seal_sha256"]
        for name, expected in result.items():
            blob = (collection / "result" / name).read_bytes()
            if digest(blob) != expected or (Path(location["local_path"]) / name).read_bytes() != blob:
                raise ValueError("Frozen candidate differs from its publication mapping: " + name)
            downloads[prefix + "/result/" + name] = {**contract(blob),
                "url": PREFIX + location["commit"] + "/" + str(git_path) + "/" + name}
    inputs = {name: contract(blob) for name, blob in core.items()}
    inputs.update({name: {key: entry[key] for key in ("bytes", "sha256")} for name, entry in downloads.items()})
    for name, path, expected in (("train.npz", args.train, protocol["original_training"]["sha256"]),
                                  ("numpy_model.py", args.numpy_model, protocol["reference_numpy_model"]["sha256"])):
        blob = path.read_bytes()
        if digest(blob) != expected:
            raise ValueError("Original input/source identity changed: " + name)
        inputs[name] = contract(blob)
    if len(inputs) != 41 or len(downloads) != 21:
        raise ValueError("Expected exactly41 source/input bindings and21 R3 result members")
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, blob in sorted(core.items()):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, blob)
    payload = stream.getvalue()
    config = {"core_b85": base64.b85encode(payload).decode(), "core_sha256": digest(payload),
              "core_members": {name: contract(blob) for name, blob in core.items()}, "input_manifest": inputs,
              "candidate_downloads": downloads, "restored_parts": old["restored_parts"],
              "restored_sha256": old["restored_sha256"], "r5_source_commit_declared": args.source_commit,
              "source_binding": "Embedded exact SHA; published scientific commit supplied after parent review/readback",
              "builder_sha256": digest(Path(__file__).read_bytes()),
              "scientific_qualification_sha256": digest((root / "QUALIFICATION.json").read_bytes()),
              "worker_qualification_sha256": digest((root / "WORKER_QUALIFICATION.json").read_bytes()),
              "release_index_sha256": digest(args.release_index.read_bytes()), "new_evaluation_data_read": False}
    encoded = base64.b85encode(zlib.compress(json.dumps(config, sort_keys=True, separators=(",", ":")).encode(), 9)).decode()
    bound = template.replace("CONFIG = None", "CONFIG = json.loads(zlib.decompress(base64.b85decode(" + repr(encoded) + ")))")
    name = "portfolio_original_training.py"
    compile(bound, name, "exec")
    if len(bound.encode()) >= 64 * 1024:
        raise ValueError("Bound worker exceeds the registered64KiB small-source limit")
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / name).write_text(bound)
    record = {**contract(bound.encode()), "expected_artifacts": ["portfolio_receipt.json", "portfolio_artifacts.zip"],
              "template_sha256": digest(template.encode()), "builder_sha256": config["builder_sha256"],
              "r5_source_commit_declared": args.source_commit, "input_manifest": inputs, "candidate_downloads": downloads,
              "scientific_qualification_sha256": config["scientific_qualification_sha256"],
              "worker_qualification_sha256": config["worker_qualification_sha256"],
              "release_index_sha256": config["release_index_sha256"], "scope": "Original1078 training rows only; no model fitting or new evaluation"}
    (args.output / "PORTFOLIO_WORKER_INDEX.json").write_text(json.dumps({name: record}, indent=2, sort_keys=True) + "\n")
    print(json.dumps({name: {key: record[key] for key in ("bytes", "sha256", "r5_source_commit_declared")}}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collections", type=Path, required=True)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--numpy-model", type=Path, required=True)
    parser.add_argument("--release-index", type=Path, required=True)
    parser.add_argument("--old-cloud-index", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    build(parser.parse_args())
