"""Inventory every Git blob in one revision and report exact source anchors.

Run 'python scan_main.py REPO [REF]' from any directory. No checkout needed.
Reads Git objects and metadata only. The lexical search is not an AST or
a run-time reachability proof. Python 3.11+ standard library.
"""
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import PurePosixPath
import json
import re
import subprocess
import sys
import tomllib

BASE = "7f467abbd6d64bf4c939010d2f0863499f3fd09c"
SYMBOLS = """
MultimodalStemProjectionV1 SharedEncoderDriver encode_for_cells
CellCircuitRoutePolicyV1 evaluate_selected infer_cell_with_clock
AgentdNeuronOwner run_neuron_tick_v1 NeuronInferenceControlPort
plan_observed_context evaluate_prepared_plan_with_ndu evaluate_candidates_with_policy
evaluate_recursive_utility estimate_conditional_moments solve_backward_regression
information_pre_spend_v1 evaluate_generation_rollout_v1
FeedbackGenerationSessionV1 run_feedback_generation_protocol
propose_cell_update HeadStatisticsV1 fit_terminal_cell_from_owner_v1
compile_affine_weight_edit_v1 submit_parameter_plasticity_v1
submit_topology_plasticity_v1
""".split()
NAMES = re.compile(r"\b(?:" + "|".join(SYMBOLS) + r")\b")
DEPS = ("codex-hepta-ndu", "codex-hepta-neuron", "codex-hepta-bellman-operator")
TOPICS = re.compile(
    r"\b(?:ndu|hepta[_-](?:ndu|neuron)|multimodal|modality[_-]portfolio|"
    r"feedback[_-]generation|generation[_-]rollout|hcsn|SharedEncoder\w*|CellCircuit\w*)\b",
    re.I | re.ASCII,
)


def test_path(path):
    return (bool({"tests", "test"} & set(path.parts))
            or path.stem.endswith(("_tests", "_test"))
            or path.stem in {"test", "tests"})


def scan(repo, ref):
    git = ["git", "-C", repo]
    rev = subprocess.check_output(git + ["rev-parse", "--verify", ref + "^{commit}"]).decode().strip()
    tree = subprocess.check_output(git + ["ls-tree", "-rz", rev])
    entries = [entry.split(b"\t", 1) for entry in tree.split(b"\0") if entry]
    counts = Counter()
    topics = Counter()
    suffix = Counter()
    roots = Counter()
    refs = {name: defaultdict(list) for name in SYMBOLS}
    binaries = defaultdict(list)
    deps = {name: [] for name in DEPS}
    crates = {}
    with subprocess.Popen(git + ["cat-file", "--batch"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as process:
        for desc, encoded in entries:
            name = encoded.decode("utf-8")
            path = PurePosixPath(name)
            mode, kind, sha = desc.split()
            if kind != b"blob":
                raise ValueError("non-blob: " + name)
            counts["paths"] += 1
            if mode == b"120000":
                counts["symlinks"] += 1
            suffix[path.suffix] += 1
            roots[path.parts[0] if len(path.parts) > 1 else "(root)"] += 1
            process.stdin.write(sha + b"\n")
            process.stdin.flush()
            obj, typ, length = process.stdout.readline().split()
            data = process.stdout.read(int(length))
            if (sha, kind, int(length), b"\n") != (obj, typ, len(data), process.stdout.read(1)):
                raise ValueError("cat-file protocol mismatch")
            counts["blob_bytes_with_repeats"] += len(data)
            try:
                if b"\x00" in data:
                    counts["nul_bytes_present"] += 1
                    continue
                body = data.decode("utf-8")
            except UnicodeDecodeError:
                counts["non_utf8_no_nul"] += 1
                continue
            counts["utf8_no_nul"] += 1
            if TOPICS.search(body):
                topics[path.suffix] += 1
            if path.match("codex-rs/hepta-*/Cargo.toml") and len(path.parts) == 3:
                cfg = tomllib.loads(body)
                crates[path.parts[1]] = cfg["package"]["name"]
                for dep in DEPS:
                    if dep in cfg.get("dependencies", {}):
                        deps[dep].append(path.parts[1])
            for bin_name in ("ndu-modality-portfolio", "ndu-feedback-generation"):
                if bin_name in body:
                    binaries[bin_name].append(name)
            if path.suffix != ".rs" or test_path(path):
                continue
            counts["rust_outside_test_paths"] += 1
            if not NAMES.search(body):
                continue
            for lineno, line in enumerate(body.splitlines(), start=1):
                for token in sorted(set(NAMES.findall(line.partition("//")[0]))):
                    refs[token][name].append(lineno)
        process.stdin.close()
        if process.wait():
            raise RuntimeError("git cat-file failed")
    return dict(revision=rev, git_ls_tree_rz_sha256=sha256(tree).hexdigest(),
                counts=counts, top_level=roots, suffix_top20=suffix.most_common(20),
                topic_hits_utf8_by_suffix=topics, hepta_crate_count=len(crates),
                hepta_direct_dependencies=deps, bin_string_in_text=binaries,
                source_line_hits=refs)


if __name__ == "__main__":
    print(json.dumps(scan(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else BASE),
                     sort_keys=True, indent=2))
