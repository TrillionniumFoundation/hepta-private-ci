"""Execute a source-bound benchmark preparation or one fixed ten-shard group."""

import concurrent.futures
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path, PurePosixPath
import resource
import subprocess
import sys
import time
import traceback
from types import SimpleNamespace
import urllib.request
import zipfile

CONFIG = {'phase': 'prepare', 'study': 'r2', 'seed': 1103, 'registered_shard_starts': [0, 1000, 2000, 3000, 4000, 5000, 6000, 7000, 8000, 9000], 'shard_starts': [0, 1000, 2000, 3000, 4000, 5000, 6000, 7000, 8000, 9000], 'previously_completed_shards': [], 'files': {'r2/PROTOCOL.json': {'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/277bc4187d18008498b11e3df8ff4458b1024699/experiments/multimodal_output_portfolio/root_moment_improvement_20261227/PROTOCOL.json', 'bytes': 14660, 'sha256': '3c2c8a5e17dc800e0aa72466ce0cb80b688bfd083ecb0ffc66f043eacebfce76'}, 'r2/generator_adapter.py': {'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/277bc4187d18008498b11e3df8ff4458b1024699/experiments/multimodal_output_portfolio/root_moment_improvement_20261227/generator_adapter.py', 'bytes': 14668, 'sha256': '1845105e11d7e336b5b8d7ec0d9f448fda05cec7e2ff7ce34caf7fbc44535a04'}, 'r2/run_experiment.py': {'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/277bc4187d18008498b11e3df8ff4458b1024699/experiments/multimodal_output_portfolio/root_moment_improvement_20261227/run_experiment.py', 'bytes': 25018, 'sha256': '7c6f7c80cb04953b1b6bc5d296f301618c170e52b044e4586de02158e8101986'}, 'r2/method.py': {'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/277bc4187d18008498b11e3df8ff4458b1024699/experiments/multimodal_output_portfolio/root_moment_improvement_20261227/method.py', 'bytes': 14617, 'sha256': 'd47c1f4646b042b9517a0607a37f0b0b9137a6d331eb98e4fb7057c921d83586'}, 'r3/PROTOCOL.json': {'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/8a617596112898a23aaeba0fdc8ff7aa511c61d7/experiments/multimodal_output_portfolio/joint_training_20261227/PROTOCOL.json', 'bytes': 8941, 'sha256': '798b6d4e1b11dc8a128a1157c136cb95a4ba31718a447a741955416a90a41a8b'}, 'r3/reverse_array.py': {'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/8a617596112898a23aaeba0fdc8ff7aa511c61d7/experiments/multimodal_output_portfolio/joint_training_20261227/reverse_array.py', 'bytes': 6748, 'sha256': 'ff91c627651bc98940ec615bda94137deb87ea07e3e6260d1f9f8ecec1951629'}, 'r3/joint_model.py': {'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/8a617596112898a23aaeba0fdc8ff7aa511c61d7/experiments/multimodal_output_portfolio/joint_training_20261227/joint_model.py', 'bytes': 8950, 'sha256': '49649caa0901b747f260cdb2858c2ac65325b838f01b2c57843de9c434361d91'}, 'r3/execution.py': {'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/8a617596112898a23aaeba0fdc8ff7aa511c61d7/experiments/multimodal_output_portfolio/joint_training_20261227/execution.py', 'bytes': 3385, 'sha256': '6d23026c959ac92394038655d6fa605f64765fff2a54c831a74b01e2a0c07af9'}, 'r3/train_joint.py': {'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/8a617596112898a23aaeba0fdc8ff7aa511c61d7/experiments/multimodal_output_portfolio/joint_training_20261227/train_joint.py', 'bytes': 13071, 'sha256': 'fa1b1b25960b7b3a95a700b899c1fd2cdebbe83b096871ce9da15a6258eecdaa'}, 'joint_eval/evaluate_joint.py': {'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/d73711e5c6c7a344a46c781e00ab933f89dc1233/experiments/multimodal_output_portfolio/joint_evaluation_20261227/evaluate_joint.py', 'bytes': 30887, 'sha256': '2e8772434b8a810d85e0f18d82062f8cfc8c71aa6bde58153686b62f76f98c31'}, 'joint_eval/scalar_reference.py': {'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/d73711e5c6c7a344a46c781e00ab933f89dc1233/experiments/multimodal_output_portfolio/joint_evaluation_20261227/scalar_reference.py', 'bytes': 3467, 'sha256': 'b1e9a81b21632c4ef35844685d04bd5c4de89306716acb51a62322c1c3f6bd76'}, 'joint_eval/SOURCE_PINS.json': {'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/d73711e5c6c7a344a46c781e00ab933f89dc1233/experiments/multimodal_output_portfolio/joint_evaluation_20261227/SOURCE_PINS.json', 'bytes': 1004, 'sha256': 'feecabf520c309068b040066e4f046b5530d436fdd348f39542a2a24d4e67527'}, 'PUBLICATION.json': {'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/80b18aec5995ca2414f5cf3666a76db5622ae9af/experiments/multimodal_output_portfolio/continuation_20261227/PUBLICATION_GATE.json', 'bytes': 5036, 'sha256': '118e695e28d18c9f4adb42b246649c03ff4102c4151e2a58e56d81426e85d806'}, 'R2_CANDIDATES.json': {'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/97a738a244b7ff727bf79206e6a5d74c324481b3/experiments/multimodal_output_portfolio/root_moment_improvement_20261227/results/seed_1103/CANDIDATES.json', 'bytes': 975409, 'sha256': 'a81d783f5348054ec579c14854d3401a15896305cb4f6b52542efebaf4f4d6ea'}, 'r3_candidates/CANDIDATE_SEAL.json': {'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/97a738a244b7ff727bf79206e6a5d74c324481b3/experiments/multimodal_output_portfolio/joint_training_20261227/results/seed_1103/CANDIDATE_SEAL.json', 'bytes': 4282, 'sha256': 'a67a42f1316feacf29b2e0f0d2766f5a65eb76cb7b27e3d64d756d1af79d5c3c'}, 'r3_candidates/initial_soft.npz': {'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/97a738a244b7ff727bf79206e6a5d74c324481b3/experiments/multimodal_output_portfolio/joint_training_20261227/results/seed_1103/initial_soft.npz', 'bytes': 97761, 'sha256': 'ee17a91e3b232fed3633ee3fb2a86b9af8c00d6feede42c6a9f832170d8028e5'}, 'r3_candidates/joint_expected_net.npz': {'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/97a738a244b7ff727bf79206e6a5d74c324481b3/experiments/multimodal_output_portfolio/joint_training_20261227/results/seed_1103/joint_expected_net.npz', 'bytes': 142376, 'sha256': '25e9ba06e7d7ff9bf64ea5015f4c91936832e4e3f58b3460000369d9a944939f'}, 'r3_candidates/joint_moment.npz': {'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/97a738a244b7ff727bf79206e6a5d74c324481b3/experiments/multimodal_output_portfolio/joint_training_20261227/results/seed_1103/joint_moment.npz', 'bytes': 142375, 'sha256': '2263d1a12adf555d390d69f9884c58ad94cd081427fa6adb4ea454c6d78e58d9'}, 'CANDIDATE_PATH_QUALIFICATION.json': {'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/d73711e5c6c7a344a46c781e00ab933f89dc1233/experiments/multimodal_output_portfolio/joint_evaluation_20261227/qualification/seed_1103.json', 'bytes': 3659, 'sha256': 'd53cad389765aa0127d711dab553a9d8fb9ed67764ae17d38d7f8d463a1f4280'}}, 'old_downloads': {'legacy_source': {'bytes': 18438, 'sha256': '154df6603c724a17dbf5844c08784d3c2468ac3ea2f9f91897728416eb91be33', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/6e802aa9b714ecb400f4489b619693816728859d/research/ndu_portfolio_20261226/frozen_digits_entropic/run_01/SOURCE.zip'}, 'restored_parts': [{'bytes': 480000, 'sha256': '49f7d8b1428d975f8bfdc3b19a708f8054658167a02428fe77d7079d3364e17d', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/6e802aa9b714ecb400f4489b619693816728859d/research/ndu_portfolio_20261226/evidence_parts/frozen_digits_entropic_run_01/RESTORED_INPUTS.zip.identity.part000'}, {'bytes': 480000, 'sha256': 'fc5e03c4ded160a03466a23abeafe8c26a32e8a154fd8198d675c09fb072e5d2', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/6e802aa9b714ecb400f4489b619693816728859d/research/ndu_portfolio_20261226/evidence_parts/frozen_digits_entropic_run_01/RESTORED_INPUTS.zip.identity.part001'}, {'bytes': 480000, 'sha256': '383bd4224630d7f340301f6e46f7a93b4ac5872af024969cfbd9a3b7b341a8b5', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/6e802aa9b714ecb400f4489b619693816728859d/research/ndu_portfolio_20261226/evidence_parts/frozen_digits_entropic_run_01/RESTORED_INPUTS.zip.identity.part002'}, {'bytes': 226288, 'sha256': '33b63a32289946a22e9708fffd18f9ec9560ad1a6cec3570049607d6748522bd', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/6e802aa9b714ecb400f4489b619693816728859d/research/ndu_portfolio_20261226/evidence_parts/frozen_digits_entropic_run_01/RESTORED_INPUTS.zip.identity.part003'}], 'restored_sha256': '8a442f04a64c857d8fc73f288a0a9c4b812ac18ce0f09dc58d453db4ff9cab78'}, 'old_members': {'inputs/source/numpy_model.py': {'bytes': 10589, 'sha256': 'fa688d20e359122d236275f44f74b67e4ad4d9846a65c66287c9fcda5ce4c921'}, 'inputs/source/fit_policy.py': {'bytes': 10069, 'sha256': '4bbbabf3e97983bdae624cbda18b99cb8aa8200c5aed49ef767a649340d26905'}, 'inputs/old_bundle/src/data.py': {'bytes': 6356, 'sha256': '9c949c117fd3a860b5baef521c9dd9e520acc10b5c2366d4628dcfec7b5d53db'}, 'inputs/old_bundle/data/train.npz': {'bytes': 211074, 'sha256': '912e9076b874cba4bf28ee19c6642eff317d40956fe85c5ef4f965dd9fd835f5'}, 'inputs/v2_selection/policies.json': {'bytes': 1575509, 'sha256': 'a1ccf6576e3d567011dc6e548fb4a6363bbba66de840072103fa2c5b12416b8b'}, 'inputs/old_bundle/run/training/seed_1103/joint.npz': {'bytes': 63135, 'sha256': 'f3b15862b52245dc0483b4d1f1ff4cc854903200dc81e76ae24290d84dc814b5'}, 'inputs/old_bundle/data/validation_inputs.npz': {'bytes': 56461, 'sha256': '700fe7d274b8edbe973e4877106bc6b26f20476142ce50901d79a06f3da1eeb0'}, 'inputs/old_bundle/data/validation_targets.npz': {'bytes': 15613, 'sha256': 'dbcc2b795b939b1521b0dd7d5d2b6b4d796614d84129873fac6bdeb57fb49942'}, 'inputs/old_bundle/data/test_inputs.npz': {'bytes': 57173, 'sha256': 'ac532a4762e0f831b630e8d38462f7aacdbeed14f907d3724cea6624fbbac3bf'}, 'inputs/old_bundle/data/test_targets.npz': {'bytes': 15535, 'sha256': 'db01b75891df567b4b074e06beff3ca26fae4ac356a47614c26c33d1f66dbf73'}, 'inputs/confirmation_inputs.npz': {'bytes': 838145, 'sha256': 'b1bbee8aee9037d44af2e2453114779b51fef793dbfbfd6a5579130fcd92f9aa'}, 'legacy/canonical_generator.py': {'bytes': 6933, 'sha256': '0702503d7f6b86715f133b93dc4d706d28cbe04f3d629ad490b72c9b8d876a67'}, 'legacy/qualification.py': {'bytes': 6065, 'sha256': '17c7aa0dc5c7dcd312136541da6ee14006cfd4b7ee38ea3f30f38ccde0467f8b'}}, 'work_name': 'ndu_eval_work_prepare', 'artifact_name': 'ndu_eval_prepare_artifacts.zip', 'receipt_name': 'ndu_eval_prepare_receipt.json', 'internal_wall_seconds': 540, 'max_artifact_bytes': 33554432, 'resume_receipt_sha256': None, 'builder_source_sha256': '65bd29a1d8efbd2da94089ba6484942d17b84547a7261262629c2a3950bb72d2', 'template_source_sha256': '6260aebe82f5183e6e4a3052b4faecafed0787552c68ff77e6124371f472fc6c', 'release_index_sha256': '30bdc10b24070f229919ff542e56b524cd1e467677002b4413221379612a4db2'}


def sha256(blob):
    return hashlib.sha256(blob).hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def safe_name(name):
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or not path.parts or "\\" in name:
        raise ValueError("Unsafe registered member name")
    return path


def fetch(contract):
    request = urllib.request.Request(contract["url"], headers={"User-Agent": "hepta-ndu-frozen-evaluation"})
    with urllib.request.urlopen(request, timeout=30) as response:
        blob = response.read(contract["bytes"] + 1)
    if len(blob) != contract["bytes"] or sha256(blob) != contract["sha256"]:
        raise ValueError("Immutable download contract mismatch: " + contract["url"])
    return blob


def materialize(work):
    contracts = CONFIG["files"]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        futures = {name: executor.submit(fetch, contract) for name, contract in contracts.items()}
        for name, future in futures.items():
            target = work / safe_name(name)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(future.result())
    downloads = CONFIG["old_downloads"]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        pieces = list(executor.map(fetch, downloads["restored_parts"]))
    restored = b"".join(pieces)
    if sha256(restored) != downloads["restored_sha256"]:
        raise ValueError("Original restored archive identity mismatch")
    legacy = fetch(downloads["legacy_source"])
    for blob, prefix in ((restored, "inputs/"), (legacy, "legacy/")):
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            for name, expected in CONFIG["old_members"].items():
                if not name.startswith(prefix):
                    continue
                value = archive.read(name[len(prefix):])
                if len(value) != expected["bytes"] or sha256(value) != expected["sha256"]:
                    raise ValueError("Original archive member mismatch: " + name)
                path = work / safe_name(name)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(value)


def frozen_context(work):
    sys.path.insert(0, str(work / "joint_eval"))
    spec = importlib.util.spec_from_file_location("frozen_joint_evaluation", work / "joint_eval/evaluate_joint.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    args = SimpleNamespace(r2_source=work / "r2", r2_method=work / "r2/method.py",
                           joint_source=work / "r3", input_root=work / "inputs",
                           legacy_source=work / "legacy", seed=CONFIG["seed"],
                           candidate_dir=work / "r3_candidates", publication_record=work / "PUBLICATION.json",
                           qualification_file=work / "CANDIDATE_PATH_QUALIFICATION.json")
    context = module.load_context(args)
    _, seal, _ = module.load_candidates(args, context)
    module.publication_gate(args, context, seal)
    r2_args = SimpleNamespace(publication_record=args.publication_record,
                              protocol=work / "r2/PROTOCOL.json", method=work / "r2/method.py",
                              candidate_file=work / "R2_CANDIDATES.json", seed=CONFIG["seed"])
    context.r2.verify_publication(r2_args, context.protocol)
    return context


def scientific_command(work, output, first=None):
    common = ["--input-root", str(work / "inputs"), "--legacy-source", str(work / "legacy"),
              "--publication-record", str(work / "PUBLICATION.json"), "--seed", str(CONFIG["seed"]),
              "--mnist-dir", str(work / "mnist"), "--output", str(output)]
    if CONFIG["phase"] == "prepare":
        return [sys.executable, str(work / "r2/run_experiment.py"), "--phase", "prepare-mnist",
                "--method", str(work / "r2/method.py")] + common
    tail = ["--dataset", "mnist_test", "--row-start", str(first), "--row-stop", str(first + 1000)]
    if CONFIG["study"] == "r2":
        return [sys.executable, str(work / "r2/run_experiment.py"), "--phase", "evaluate",
                "--method", str(work / "r2/method.py"), "--candidate-file", str(work / "R2_CANDIDATES.json")] + common + tail
    return [sys.executable, str(work / "joint_eval/evaluate_joint.py"), "--phase", "evaluate",
            "--r2-source", str(work / "r2"), "--r2-method", str(work / "r2/method.py"),
            "--joint-source", str(work / "r3"), "--candidate-dir", str(work / "r3_candidates"),
            "--qualification-file", str(work / "CANDIDATE_PATH_QUALIFICATION.json"),
            "--expected-data-identity", str(work / "EXPECTED_DATA_IDENTITY.json")] + common + tail


def checked_result(directory, rows=None, first=None):
    manifest = json.loads((directory / "FILE_MANIFEST.json").read_text())
    for name, expected in manifest["files"].items():
        path = directory / safe_name(name)
        if path.stat().st_size != expected["bytes"] or sha256(path.read_bytes()) != expected["sha256"]:
            raise ValueError("Scientific output manifest mismatch")
    if rows is not None:
        import numpy as np
        summary_name = "EVALUATION_SUMMARY.json" if CONFIG["study"] == "r2" else "JOINT_SUMMARY.json"
        law_name = "EVALUATION_LAW.npz" if CONFIG["study"] == "r2" else "JOINT_LAW.npz"
        summary = json.loads((directory / summary_name).read_text())
        if (summary["rows"] != rows or summary["seed"] != CONFIG["seed"]
                or summary["dataset"] != "mnist_test"):
            raise ValueError("Scientific shard population mismatch")
        for name in (law_name, "ACTUAL_OUTPUTS.npz"):
            with np.load(directory / name, allow_pickle=False) as archive:
                if not np.array_equal(archive["id"], np.arange(first, first + rows)):
                    raise ValueError("Scientific law/actual shard row IDs changed")
    return {"manifest_sha256": sha256((directory / "FILE_MANIFEST.json").read_bytes()),
            "files": len(manifest["files"])}


def checkpoint(work, state, started):
    artifact = Path(CONFIG["artifact_name"])
    temporary = artifact.with_suffix(".partial.zip")
    with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for prefix in ("evidence", "outputs", "logs"):
            directory = work / prefix
            if directory.exists():
                for path in sorted(directory.rglob("*")):
                    if path.is_file():
                        archive.write(path, str(path.relative_to(work)))
    oversized = temporary.stat().st_size > CONFIG["max_artifact_bytes"] - 128 * 1024
    if oversized:
        temporary.replace(work / "UNCOLLECTED_ARTIFACT.zip")
        state["artifact_quota_reached"] = True
        state["uncollected_artifact_bytes"] = (work / "UNCOLLECTED_ARTIFACT.zip").stat().st_size
        state["uncollected_work_retained"] = True
        previous = json.loads(Path(CONFIG["receipt_name"]).read_text())
        state["uncollected_completed_shards"] = [first for first in state["completed_shards"]
                                                  if first not in previous["completed_shards"]]
        state["completed_shards"] = previous["completed_shards"]
    else:
        temporary.replace(artifact)
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    state.update({"wall_seconds": time.monotonic() - started,
                  "worker_process_cpu_seconds": time.process_time(),
                  "worker_peak_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  "child_cpu_seconds": child.ru_utime + child.ru_stime,
                  "child_peak_rss_platform_units": child.ru_maxrss,
                  "artifact": {"name": artifact.name, "bytes": artifact.stat().st_size,
                               "sha256": sha256(artifact.read_bytes())}})
    receipt = Path(CONFIG["receipt_name"])
    temporary_receipt = receipt.with_suffix(".pending.json")
    temporary_receipt.write_text(json.dumps(state, indent=2, sort_keys=True, allow_nan=False) + "\n")
    temporary_receipt.replace(receipt)
    print(json.dumps({"phase": state["phase"], "status": state["status"],
                      "completed_shards": state["completed_shards"], "artifact_bytes": artifact.stat().st_size}), flush=True)
    if oversized:
        raise RuntimeError("Artifact quota reached; previous complete ZIP preserved and remaining work retained")


def run_child(command, log_base, remaining):
    log_base.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    with log_base.with_suffix(".stdout.log").open("xb") as stdout, log_base.with_suffix(".stderr.log").open("xb") as stderr:
        try:
            result = subprocess.run(command, stdout=stdout, stderr=stderr, check=False, timeout=max(0.01, remaining))
            status = result.returncode
        except subprocess.TimeoutExpired:
            status = 124
    return {"exit_code": status, "wall_seconds": time.monotonic() - started,
            "stdout": str(log_base.with_suffix(".stdout.log")), "stderr": str(log_base.with_suffix(".stderr.log"))}


def main():
    if CONFIG is None:
        raise ValueError("Use the release builder; this unbound template cannot execute")
    if (CONFIG["seed"] not in (1103, 2207, 3301) or CONFIG["phase"] not in ("prepare", "evaluate")
            or CONFIG["study"] not in ("r2", "r3") or CONFIG["registered_shard_starts"] != list(range(0, 10000, 1000))
            or not set(CONFIG["shard_starts"]).issubset(CONFIG["registered_shard_starts"])):
        raise ValueError("Unregistered task")
    started = time.monotonic()
    work = Path(CONFIG["work_name"])
    work.mkdir(exist_ok=False)
    state = {"schema": "hepta.ndu.frozen-evaluation-worker.v1", "phase": "materializing",
             "study": CONFIG["study"], "seed": CONFIG["seed"], "mode": CONFIG["phase"],
             "registered_shard_starts": CONFIG["registered_shard_starts"],
             "task_shard_starts": CONFIG["shard_starts"], "completed_shards": [], "shard_receipts": [],
             "previously_completed_shards": CONFIG.get("previously_completed_shards", []),
             "status": "running", "exit_code": None, "worker_sha256": sha256(Path(__file__).read_bytes()),
             "configuration_sha256": sha256(json.dumps(CONFIG, sort_keys=True).encode()),
             "publication_record_sha256": CONFIG["files"]["PUBLICATION.json"]["sha256"],
             "expected_data_identity_sha256": CONFIG["files"].get("EXPECTED_DATA_IDENTITY.json", {}).get("sha256"),
             "mnist_download_attempted": False, "mnist_parse_success": False,
             "scientific_sources_modified": False, "raw_mnist_redistributed": False,
             "resume_receipt_sha256": CONFIG.get("resume_receipt_sha256")}
    write_json(work / "evidence/RUN_CONFIG.json", CONFIG)
    checkpoint(work, state, started)
    try:
        materialize(work)
        context = frozen_context(work)
        state["environment"] = context.r2.environment()
        state["input_preparation_wall_seconds"] = time.monotonic() - started
        write_json(work / "evidence/PRE_DATA_GATE.json", {
            "passed": True, "publication_record_sha256": sha256((work / "PUBLICATION.json").read_bytes()),
            "both_scientific_gates_passed": True, "mnist_accessed": False,
            "materialized_files": CONFIG["files"], "original_members": CONFIG["old_members"]})
        state["phase"] = "published_gate_passed"
        checkpoint(work, state, started)
        state["mnist_download_attempted"] = True
        if CONFIG["phase"] == "prepare":
            output = work / "outputs/prepare"
            result = run_child(scientific_command(work, output), work / "logs/prepare",
                               CONFIG["internal_wall_seconds"] - (time.monotonic() - started))
            state["preparation_science"] = result
            if result["exit_code"]:
                raise RuntimeError("Frozen MNIST preparation exited " + str(result["exit_code"]))
            state["preparation_manifest"] = checked_result(output)
            state["mnist_parse_success"] = True
        else:
            downloads = context.adapter.fetch_mnist_files(work / "mnist", context.protocol)
            _, identity = context.adapter.mnist_test_from_verified_files(work / "mnist", context.protocol)
            expected = json.loads((work / "EXPECTED_DATA_IDENTITY.json").read_text())
            expected = expected.get("identity", expected)
            if identity["arrays"] != expected["arrays"]:
                raise ValueError("Shared five-array identity differs before evaluation")
            state["mnist_parse_success"] = True
            write_json(work / "evidence/DATA_ACQUISITION.json", {"downloads": downloads, "identity": identity,
                       "expected_identity_file_sha256": sha256((work / "EXPECTED_DATA_IDENTITY.json").read_bytes())})
            state["phase"] = "evaluating"
            checkpoint(work, state, started)
            for first in CONFIG["shard_starts"]:
                remaining = CONFIG["internal_wall_seconds"] - (time.monotonic() - started)
                if remaining < 5:
                    raise TimeoutError("Internal wall budget before next registered shard")
                name = "shard_" + str(first).zfill(5) + "_" + str(first + 1000).zfill(5)
                output = work / "outputs" / name
                result = run_child(scientific_command(work, output, first), work / "logs" / name, remaining)
                state["shard_receipts"].append({"row_start": first, "row_stop": first + 1000, **result})
                if result["exit_code"]:
                    raise RuntimeError("Frozen shard " + name + " exited " + str(result["exit_code"]))
                state["shard_receipts"][-1]["result"] = checked_result(output, 1000, first)
                state["completed_shards"].append(first)
                checkpoint(work, state, started)
        state.update({"phase": "finished", "status": "complete", "exit_code": 0})
    except BaseException as error:
        state.update({"phase": "failed", "status": "partial" if state["completed_shards"] else "failed",
                      "exit_code": 1, "failure_type": type(error).__name__, "failure_message": str(error)})
        write_json(work / "evidence/FAILED_RUN.json", {"type": type(error).__name__, "message": str(error),
                   "traceback": traceback.format_exc(), "completed_shards": state["completed_shards"],
                   "mnist_download_attempted": state["mnist_download_attempted"],
                   "mnist_parse_success": state["mnist_parse_success"], "partial_files_retained": True})
    checkpoint(work, state, started)
    return state["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
