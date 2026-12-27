"""Regroup the byte-pinned evaluation configurations into same-runtime pairs."""
import argparse
import base64
import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import zlib

GROUPS = ([0, 1000, 2000, 3000], [4000, 5000, 6000, 7000], [8000, 9000])
BASE_SHA = "65bd29a1d8efbd2da94089ba6484942d17b84547a7261262629c2a3950bb72d2"
HELPER_SHA = "6260aebe82f5183e6e4a3052b4faecafed0787552c68ff77e6124371f472fc6c"
DIAGNOSTICS = {"output_diagnostics.py": "fae3658c2d5ebf1bd58ecdb24f0d2eceb0cf5c1f69afec2d2557ea41323fa5e9",
               "DIAGNOSTICS_PROTOCOL.json": "ea2c8ec91446bf4db9e2be23aa5017ed8fa465a348962792047269028097fb98"}

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value

def build(args):
    base_path, helper_path = [args.eval_source / name for name in ("build_evaluation_workers.py", "evaluation_worker_template.py")]
    if digest(base_path) != BASE_SHA or digest(helper_path) != HELPER_SHA:
        raise ValueError("Published base operations changed")
    base = module(base_path, "base_builder")
    path = args.eval_source / "paired_evaluation_worker_template.py"
    paired, template = module(path, "paired_template"), path.read_text()
    if template.count("CONFIG = None") != 1 or template.count("@HELPER@") != 1:
        raise ValueError("Paired template slots changed")
    helper = base64.b85encode(zlib.compress(helper_path.read_bytes(), 9)).decode()
    with tempfile.TemporaryDirectory(dir=args.output.parent) as temporary:
        options = SimpleNamespace(**vars(args))
        options.phase, options.output = "evaluate", Path(temporary) / "unexecuted_configurations"
        options.resume_receipt = options.resume_artifact = None
        with contextlib.redirect_stdout(io.StringIO()):
            base.build(options)
        original = json.loads((options.output / "EVALUATION_WORKER_INDEX.json").read_text())
    resume = json.loads(args.resume_receipt.read_text()) if args.resume_receipt else None
    if resume is not None and (resume["schema"] != "hepta.ndu.same-runtime-paired-evaluation.v1"
            or resume["status"] not in ("failed", "partial") or resume["group_starts"] not in GROUPS
            or args.resume_artifact is None or digest(args.resume_artifact) != resume["artifact"]["sha256"]):
        raise ValueError("Only a verified incomplete paired group may be resumed")
    args.output.mkdir(parents=True, exist_ok=False)
    index = {}
    for seed in (1103, 2207, 3301):
        source = original["evaluate_r2_seed" + str(seed) + ".py"]["configuration"]
        source["files"] = {**source["files"], **{"diagnostics_source/" + name: base.contract(
            "d73711e5c6c7a344a46c781e00ab933f89dc1233",
            "experiments/multimodal_output_portfolio/continuation_20261227/" + name,
            args.diagnostics_source / name, expected) for name, expected in DIAGNOSTICS.items()}}
        for group in GROUPS:
            if resume is not None and (resume["seed"] != seed or resume["group_starts"] != group):
                continue
            previous = [] if resume is None else resume.get("previously_completed_pairs", []) + resume["completed_pairs"]
            if len(previous) != len(set(previous)) or not set(previous).issubset(group):
                raise ValueError("Invalid completion ledger")
            if resume is not None and (resume["publication_record_sha256"] != source["files"]["PUBLICATION.json"]["sha256"]
                    or resume["expected_data_identity_sha256"] != source["files"]["EXPECTED_DATA_IDENTITY.json"]["sha256"]):
                raise ValueError("Resume publication/input identities changed")
            starts = [first for first in group if first not in previous]
            if not starts:
                raise ValueError("No unfinished pairs remain")
            label = "paired_seed" + str(seed) + "_rows" + str(group[0]).zfill(5) + "_" + str(group[-1] + 1000).zfill(5)
            if resume is not None:
                label += "_resume_" + digest(args.resume_receipt)[:8]
            config = {**source, "study": "paired", "group_starts": group, "shard_starts": starts,
                      "previously_completed_pairs": sorted(previous), "work_name": "ndu_eval_work_" + label,
                      "artifact_name": "ndu_eval_" + label + "_artifacts.zip", "receipt_name": "ndu_eval_" + label + "_receipt.json",
                      "budget": paired.artifact_budget(len(starts)), "grouping_rule": "fixed_same_seed_pairs_4_4_2",
                      "paired_builder_sha256": digest(__file__), "paired_template_sha256": digest(path),
                      "base_operations_commit": "97a738a244b7ff727bf79206e6a5d74c324481b3",
                      "resume_receipt_sha256": digest(args.resume_receipt) if resume else None}
            blob = template.replace("CONFIG = None", "CONFIG = " + repr(config)).replace("@HELPER@", helper)
            filename = "evaluate_" + label + ".py"
            target = args.output / filename
            target.write_text(blob)
            compile(blob, str(target), "exec")
            index[filename] = {"bytes": target.stat().st_size, "sha256": digest(target), "seed": seed,
                               "group_starts": group, "task_pairs": starts, "configuration": config,
                               "expected_artifacts": [config["receipt_name"], config["artifact_name"]]}
    if not index:
        raise ValueError("No registered task generated")
    (args.output / "PAIRED_WORKER_INDEX.json").write_text(json.dumps(index, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"workers": len(index), "max_source_bytes": max(v["bytes"] for v in index.values()), "output": str(args.output)}), flush=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("release-index", "r2-source", "r2-method", "joint-source", "restored-root", "legacy-source", "old-cloud-index", "diagnostics-source", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--eval-source", type=Path, default=Path(__file__).parent)
    parser.add_argument("--resume-receipt", type=Path)
    parser.add_argument("--resume-artifact", type=Path)
    build(parser.parse_args())
