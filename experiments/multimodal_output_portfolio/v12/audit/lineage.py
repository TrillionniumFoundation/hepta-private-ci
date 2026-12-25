"""Offline branch-tip filename census and object-level comparison. Git SHA-1 only."""
from collections import defaultdict
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

GIT = ["git", "--no-lazy-fetch", "--no-replace-objects", "-C"]
PORTFOLIO = "experiments/multimodal_output_portfolio/"
SOURCE = (".rs", ".py", ".hepta", ".hia", ".hiaasm")
FOCUS = re.compile(r"multimodal|multi[_-]modal|omni[_-]|modality[_-]portfolio|output[_-]portfolio|"
                   r"generation[_-](rollout|control)|controlled[_-]generation|feedback[_-]generation|"
                   r"joint[_-](output|decoder|generator)|shared[_-](encoder|stem)|merton", re.I)


def verify(oid, kind, data):
    if hashlib.sha1(kind + b" %d\0" % len(data) + data).hexdigest() != oid:
        raise ValueError(f"incorrect Git object {oid}")


def index(repo):
    lines = subprocess.check_output(GIT + [repo, "for-each-ref", "--sort=refname",
                                    "--format=%(refname) %(objectname) %(tree)", "refs/heads"])
    refs = [x.split() for x in lines.decode().splitlines()]
    frontier = defaultdict(int)
    for idx, (_, _, tree) in enumerate(refs):
        frontier["", tree] |= 1 << idx
    files = defaultdict(dict)
    args = GIT + [repo, "cat-file", "--batch"]
    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as reader:
        @lru_cache(None)
        def children(tree):
            reader.stdin.write(tree.encode() + b"\n")
            reader.stdin.flush()
            oid, kind, size = reader.stdout.readline().split()
            if kind != b"tree" or oid.decode() != tree:
                raise ValueError("incomplete tree inventory")
            body = reader.stdout.read(int(size))
            if reader.stdout.read(1) != b"\n":
                raise ValueError("truncated tree")
            verify(tree, kind, body)
            result = []
            offset = 0
            while offset < len(body):
                end = body.index(b"\0", offset)
                mode, name = body[offset:end].split(b" ", 1)
                result.append((mode, name.decode(errors="surrogateescape"),
                               body[end + 1:end + 21].hex()))
                offset = end + 21
            return result

        while frontier:
            level = defaultdict(int)
            for (prefix, tree), bits in frontier.items():
                for mode, name, oid in children(tree):
                    path = prefix + name
                    if mode == b"40000":
                        level[path + "/", oid] |= bits
                    else:
                        entry = files[path]
                        entry[oid] = entry.get(oid, 0) | bits
            frontier = level
        reader.stdin.close()
        if reader.wait():
            raise ValueError("tree enumeration failed")
    n = children.cache_info().misses
    children.cache_clear()
    return files, refs, dict(heads=len(refs), trees=n, paths=len(files),
            path_instances=sum(b.bit_count() for versions in files.values() for b in versions.values()),
            path_object_pairs=sum(map(len, files.values())),
            ref_manifest_sha256=hashlib.sha256(lines).hexdigest())


KEYS = {f"codex-rs/hepta-{crate}/src/{name}.rs" for crate, names in {
    "neuron": "multimodal_stem shared_encoder cell_generation_control continuous_time hcsn_qvi hcsn_pen_phase "
              "hcsn_shadow_readout cell_head runtime cell_update inference_control weight_edit",
    "ndu": "bin/ndu-modality-portfolio modality_portfolio modality_portfolio_protocol "
           "output_portfolio output_portfolio_digest output_portfolio_types bin/ndu-generation-rollout "
           "feedback_generation generation_rollout information_action recursive "
           "conditional_moments covariance evaluator group",
    "intelligence": "cell_circuit_route",
    "agentd": "neuron_runtime",
}.items() for name in names.split()}
KEYS.update(PORTFOLIO + name for name in (
    "control.py", "controlled_model.py", "generation_control.py", "v6/continuation_native.rs",
    "v7/runtime/cloud.py", "v9/mp1.py", "v11/routing/native.py", "control/finite_control.py",
    "control/portfolio_qp.py", "control/neural/v2/run_control_v2.py",
    "control/real_backbone/muni_flow_cursor/hia_flow_budget.py",
))
KEYS.update(("experiments/shared_stem_cell/multimodal_real_encoder.py",
             "qualification/hcsn_training/joint_outputs.py",
             "qualification/stem-cell-v1/shared_encoder_batch.py",
             "qualification/stem-cell-v1/multimodal_stem_v1.py",
             "research/ndu-portfolio-control/20261209/joint-generator-common-primal-f5db/generator_owner.py"))
SAMPLES = ("7f467abbd6d64bf4c939010d2f0863499f3fd09c",
           "7926896ab2d42d2070abda1d01a15ce7090387d6",
           "c1f0887245c73d51f92aa9dc87160964f3ca27ad",
           "e9baf6fcbb332b3cfdbb7db47e6e487de31d2637")
SYMBOLS = (b"MultimodalStemProjectionV1", b"SharedEncoderDriver", b"encode_for_cells",
           b"FeedbackGenerationSessionV1", b"evaluate_generation_rollout_v1",
           b"evaluate_recursive_utility", b"ndu-modality-portfolio", b"REFINE_video",
           b"HCSNQ001", b"HiaFlowBudgetGate", b"ResidualGenerator", b"run_control_v2")


def scan(repo, blobs):
    files, refs, meta = index(repo)
    main = refs.index(next(x for x in refs if x[0] == "refs/heads/main"))
    if refs[main][1] != SAMPLES[0]:
        raise ValueError("unexpected main")
    sample = sum(1 << i for i, row in enumerate(refs) if row[1] in SAMPLES)
    mainbit = 1 << main
    source = {k:v for k, v in files.items() if k.lower().endswith(SOURCE)}
    all_main = {oid for versions in files.values() for oid,bits in versions.items() if bits & mainbit}
    pathmap = defaultdict(set)
    selected = set()
    for path, versions in source.items():
        for oid, bits in versions.items():
            pathmap[oid].add(path)
            if bits & sample:
                selected.add(oid)

    seen, hits = set(), defaultdict(list)
    with subprocess.Popen(GIT + [blobs, "cat-file", "--batch"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as pipe:
        for oid in sorted(selected):
            pipe.stdin.write(oid.encode() + b"\n")
            pipe.stdin.flush()
            header = pipe.stdout.readline().split()
            if header[-1] == b"missing":
                continue
            if header[1] != b"blob":
                raise ValueError("unexpected source type")
            data = pipe.stdout.read(int(header[2]))
            verify(oid, b"blob", data)
            if pipe.stdout.read(1) != b"\n":
                raise ValueError("truncated source")
            seen.add(oid)
            for token in SYMBOLS:
                if token in data:
                    hits[token.decode()].append(oid)
        pipe.stdin.close()
        if pipe.wait():
            raise ValueError("source scan failed")

    def example(bits):
        index = (bits & -bits).bit_length()-1
        ref, commit, _ = refs[index]
        return [ref.removeprefix("refs/heads/"), commit]

    def summary(paths):
        obj, bits, variants, new = set(), 0, 0, 0
        for name in paths:
            versions = source[name]
            variants += len(versions) > 1
            here = 0
            for oid, present in versions.items():
                here |= present
                obj.add(oid)
            bits |= here
            new += not (here & mainbit)
        return dict(paths=len(paths), variable_paths=variants, paths_missing_main=new,
                    unique_blobs=len(obj), blobs_absent_main=len(obj-all_main),
                    scanned_blobs=len(obj & seen), heads=bits.bit_count(),
                    example=example(bits) if bits else None)

    def details(path):
        versions = source.get(path, {})
        obj = next((k for k, b in versions.items() if b & mainbit), None)
        return dict(main=obj, heads=sum(b.bit_count() for b in versions.values()),
                    same=versions.get(obj, 0).bit_count(), variants={
                        oid:dict(heads=bits.bit_count(), scanned=oid in seen,
                                 elsewhere_on_main=oid in all_main and oid != obj,
                                 example=example(bits)) for oid,bits in sorted(versions.items())})

    topics = {}
    for name, test in {
        "portfolio": lambda p: p.startswith(PORTFOLIO),
        "portfolio_control": lambda p: p.startswith("research/ndu-portfolio-control/"),
        "hcsn": lambda p: "hcsn" in p.lower(),
        "ndu_src": lambda p: p.startswith("codex-rs/hepta-ndu/src/"),
        "neuron_src": lambda p: p.startswith("codex-rs/hepta-neuron/src/"),
        "other_focus": lambda p: not p.startswith(PORTFOLIO) and FOCUS.search(p),
    }.items():
        topics[name] = summary([p for p in source if test(p)])
    groups = defaultdict(list)
    for path in source:
        if path.startswith(PORTFOLIO):
            group = path[len(PORTFOLIO):].split("/")[0]
            if not group.endswith(SOURCE):
                groups[group].append(path)
    other = sorted({p for p in source if not p.startswith(PORTFOLIO)
                    and FOCUS.search(p.rsplit("/",1)[-1]) and "test" not in p.lower()})
    symbols = {token.decode():dict(blobs=len(hits[token.decode()]),
              off_main=sorted({p for oid in hits[token.decode()] if oid not in all_main
                               for p in pathmap[oid]})) for token in SYMBOLS}
    return dict(snapshot=meta, sources=summary(list(source)), samples=SAMPLES,
                sample_sources=len(selected), topics=topics, symbols=symbols,
                tracked={path:details(path) for path in sorted(KEYS)},
                portfolio_groups={k:summary(paths) for k, paths in sorted(groups.items())},
                other_filenames=other)


if __name__ == "__main__":
    print(json.dumps(scan(*sys.argv[1:]), sort_keys=True, indent=2))
