"""Independent predeclared time-profile comparison on the same natural source."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import traceback

import torch

from corpus import SPLITS, bigram_metrics, fit_bigram, load_book
from memory_profiles import PROFILES, create_profile
from text_models import hcsn_types
from train_text import train_arm, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "source-sha256", "repo", "output"):
        parser.add_argument("--"+name, required=True)
    parser.add_argument("--steps", type=int, required=True, help="freeze after pilot wall-time observation")
    parser.add_argument("--eval-every", type=int, required=True)
    parser.add_argument("--seeds", default="2931")
    parser.add_argument("--width", type=int, default=32)
    parser.add_argument("--layers", type=int, default=2)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--length", type=int, default=64)
    parser.add_argument("--beta", type=float, default=2.)
    parser.add_argument("--lr", type=float, default=.003)
    parser.add_argument("--generate-bytes", type=int, default=64)
    parser.add_argument("--probe-timeout", type=int, default=60)
    args = parser.parse_args()
    seeds = [int(value) for value in args.seeds.split(",")]
    if not seeds or len(set(seeds)) != len(seeds):
        raise ValueError("nonempty unique seeds required")
    if any(getattr(args, name) < 1 for name in ("steps", "eval_every", "width", "layers", "batch", "length", "generate_bytes", "probe_timeout")):
        raise ValueError("positive run sizes required")
    if not 0 < args.lr < float("inf") or not 0 < args.beta < float("inf"):
        raise ValueError("positive finite learning rate and evaluation beta required")
    output, repo = Path(args.output).resolve(), Path(args.repo).resolve()
    if output == repo or repo in output.parents:
        raise ValueError("private run artifacts must stay outside repository")
    output.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    chapters, manifest = load_book(args.source, args.source_sha256)
    classes = hcsn_types(repo)
    started = time.perf_counter()
    result = dict(schema="hepta.natural-text-time-comparison.v1", source=manifest,
        configuration={key:value for key,value in vars(args).items() if key not in ("source", "repo", "output")},
        profiles=list(PROFILES), runs=[], execution_passed=False,
        same_seed_window_stream_across_profiles=True, objective="teacher-forced mean next-byte NLL",
        original_E64_recovered=False, four_modality_closure=False,
        source_sha256={path.name:hashlib.sha256(path.read_bytes()).hexdigest()
                       for path in sorted(Path(__file__).parent.glob("*.py"))})
    for seed in seeds:
        for profile in PROFILES:
            record = dict(profile=profile, seed=seed, execution_passed=False)
            result["runs"].append(record)
            profile_metadata = {}
            def factory():
                model, identity = create_profile(classes, profile, seed, args.width, args.layers)
                profile_metadata.update(identity)
                return model
            try:
                arm = profile + "_mean"
                training = train_arm(factory, arm, seed, chapters, args, output)
                record["training"] = training
                profile_metadata["checkpoint_sha256"] = training["checkpoint_sha256"]
                config_path = output / f"{arm}_{seed}_config.json"
                write_json(config_path, profile_metadata)
                config_sha = hashlib.sha256(config_path.read_bytes()).hexdigest()
                record["config_file_sha256"] = config_sha
                record["profile_configuration"] = profile_metadata
                probe_output = output / f"{arm}_{seed}_probe"
                command = [sys.executable, str(Path(__file__).with_name("probe_memory.py")),
                    "--source", str(Path(args.source).resolve()), "--source-sha256", args.source_sha256,
                    "--repo", str(repo), "--checkpoint", str(output / f"{arm}_{seed}.pt"),
                    "--checkpoint-sha256", training["checkpoint_sha256"], "--config", str(config_path),
                    "--config-sha256", config_sha, "--output", str(probe_output)]
                begin = time.perf_counter()
                completed = subprocess.run(command, capture_output=True, timeout=args.probe_timeout, check=False)
                (output / f"{arm}_{seed}_probe.stdout.log").write_bytes(completed.stdout)
                (output / f"{arm}_{seed}_probe.stderr.log").write_bytes(completed.stderr)
                record["independent_probe_exit_code"] = completed.returncode
                record["independent_probe_seconds"] = time.perf_counter() - begin
                if completed.returncode == 0:
                    record["probe"] = json.loads((probe_output / "MEMORY_PROBE.json").read_text())
                    record["execution_passed"] = True
            except Exception:
                record["failure"] = traceback.format_exc()
            result["elapsed_seconds"] = time.perf_counter() - started
            write_json(output / "MEMORY_AGGREGATE.partial.json", result)
            print(json.dumps(dict(event="time_profile_complete", profile=profile, seed=seed,
                                  execution_passed=record["execution_passed"])), flush=True)
    probabilities = fit_bigram(chapters)
    result["baseline_bigram"] = {name:bigram_metrics(chapters, ids, probabilities)
                                 for name,ids in SPLITS.items() if name != "train"}
    result["execution_passed"] = all(row["execution_passed"] for row in result["runs"])
    result["selected_trained_checkpoint_in_every_arm"] = all(
        row.get("training", {}).get("selected_checkpoint_has_trained_all_three_groups", False)
        for row in result["runs"])
    result["elapsed_seconds"] = time.perf_counter() - started
    write_json(output / "MEMORY_AGGREGATE.json", result)
    if not result["execution_passed"]:
        raise AssertionError("one or more time profiles failed; all outcomes retained")


if __name__ == "__main__":
    main()
