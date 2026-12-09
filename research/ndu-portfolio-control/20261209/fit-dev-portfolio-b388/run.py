"""Prepare, freeze a label-restricted learner, then evaluate and deliver native media."""
from collections import defaultdict
from fractions import Fraction
from pathlib import Path
import csv
import hashlib
import json
import platform
import shutil
import subprocess
import sys
import tarfile
import time
import numpy as np
from allocator import DENOM, sha, write
from data import load_archive, prepare, read, score_vectors, target


def aggregate(rows):
    weights = np.array([r["mass"] for r in rows])
    weights /= weights.sum()
    w = float(weights @ np.array([r["W"] for r in rows]))
    return dict(contexts=len(rows), input_mass=sum(r["mass"] for r in rows),
                W=w, U=1 / w, R=float(weights @ np.array([r["R"] for r in rows])),
                logical_service_credits=140)


def evaluate(parent, gram, native, frozen, output):
    seal = read(frozen / "FREEZE.json")
    for filename, digest in seal["files"].items():
        assert sha(frozen / filename) == digest
    tables = read(frozen / "FROZEN_TABLES.json")
    contexts = read(parent / "fit/CONTEXTS.json")
    groups = {g["group_id"]: g for g in read(parent / "POSTERIOR.json")["groups"]}
    old_predictions = {(r["index"], r["arm"]): r for r in read(parent / "fit/PREDICTIONS.json") if r["codebook"] == "train"}
    refs = read(parent / "TARGETS.json")
    score_rows, deliveries, buckets = [], [], defaultdict(list)
    seed = int.from_bytes(hashlib.sha256(b"ndu-fit-dev-portfolio-b388-v1").digest()[:16], "big")
    rng = np.random.Generator(np.random.PCG64(seed))
    for row in tables:
        i, fold = row["index"], row["fold"]
        context = contexts[i]
        assert row["public_sha256"] == context["public_sha256"]
        group = groups[context["group"]]
        # TEST scoring starts after the separate learner has frozen its tables.
        q = target(group)
        mass = float(Fraction(*map(int, group["input_mass"])))
        coin = int(rng.integers(0, DENOM))
        for name, policy in sorted(row["policies"].items()):
            counts = {int(j): int(n) for j, n in policy["counts"].items()}
            assert min(counts.values()) > 0 and sum(counts.values()) == DENOM
            if name in ("distribution", "atom"):
                assert policy["counts"] == old_predictions[i, "learned_" + name]["counts"]
            p = np.zeros(64)
            for j, n in counts.items():
                p[j] = n / DENOM
            w, risk = score_vectors(p, q, gram)
            score = dict(index=i, fold=fold, mask=row["mask"], policy=name,
                         mass=mass, W=w, R=risk, lambda_value=policy["lambda_value"])
            score_rows.append(score)
            for key in ("all", f"fold-{fold}", f"mask-{row['mask']:02d}"):
                buckets[name, key].append(score)
            cumulative = 0
            chosen = None
            for j, n in sorted(counts.items()):
                cumulative += n
                if coin < cumulative:
                    chosen = j
                    break
            assert chosen is not None
            destination = output / "native" / name / f"context-{i:03d}"
            destination.mkdir(parents=True)
            for digest in refs[chosen].values():
                shutil.copyfile(parent / "media" / digest, destination / digest)
            native.read_output(destination, refs[chosen])
            deliveries.append(dict(index=i, fold=fold, policy=name, coin48=coin,
                                   atom=chosen, media=refs[chosen], directory=str(destination.relative_to(output))))
    assert len(score_rows) == len(deliveries) == 3280
    with (output / "SCORES.csv").open("x", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(score_rows[0]))
        writer.writeheader()
        writer.writerows(score_rows)
    write(output / "DELIVERIES.json", deliveries)
    groups_summary = {f"{policy}/{key}": aggregate(values) for (policy, key), values in sorted(buckets.items())}
    write(output / "BY_FOLD_AND_MASK.json", groups_summary)
    endpoints = {(r["index"], r["policy"]): r for r in score_rows if r["policy"] in ("distribution", "atom")}
    errors = []
    with (parent / "readout/ALL_3280_SCORES.csv").open() as handle:
        for r in csv.DictReader(handle):
            if r["codebook"] == "train" and r["arm"] in ("learned_distribution", "learned_atom"):
                own = endpoints[int(r["index"]), r["arm"].removeprefix("learned_")]
                for metric in ("W", "R"):
                    midpoint = float((Fraction(r[metric]) + Fraction(r[metric + "_upper"])) / 2)
                    errors.append(abs(midpoint - own[metric]))
    assert len(errors) == 1640 and max(errors) < 2e-12
    summary = {name: values for name, values in groups_summary.items() if name.endswith("/all")}
    for name, values in summary.items():
        if "_r" in name:
            cap = int(name.split("_r")[1].split("/")[0]) / 100
            values["risk_cap"] = cap
            values["test_cap_satisfied"] = values["R"] <= cap + 1e-12
    comparisons = {}
    for tag in ("r065", "r070"):
        base = summary[f"constant_{tag}/all"]
        for kind in ("conditional", "union"):
            own = summary[f"{kind}_{tag}/all"]
            comparisons[f"{kind}_{tag}_minus_constant"] = {k: own[k] - base[k] for k in ("R", "W", "U")}
    result = dict(status="complete", policies=8, eligible_contexts=410,
                  eligible_original_mass="2617/6000", outside_scope_contexts=150,
                  native_bundles_written_and_decoded=3280, native_files_written_and_decoded=13120,
                  endpoint_scalar_comparisons=1640, max_endpoint_reproduction_error=max(errors),
                  new_encoder_calls=0, new_core_steps=0, new_optimizer_steps=0,
                  exact_population_scope="Retrospective existing finite catalog, not a prospective natural-data generalization study",
                  arithmetic="float64 numerical values, not directed interval bounds",
                  freeze_sha256=sha(frozen / "FREEZE.json"), all=summary, differences=comparisons)
    write(output / "RESULT.json", result)
    return result


def main(archive, output):
    started = time.time()
    source, output = Path(__file__).resolve().parent, Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    plan = read(source / "PROTOCOL.json")
    source_seal = {p.name: sha(p) for p in sorted(source.iterdir()) if p.is_file()}
    write(output / "SOURCE_MANIFEST.json", source_seal)
    parent = output / "parent"
    gram, native, evidence = load_archive(archive, parent, plan["parent_archive_sha256"])
    inputs, frozen = output / "learner_inputs", output / "frozen"
    prepare(parent, gram, plan, inputs)
    subprocess.run([sys.executable, str(source / "allocator.py"), str(inputs), str(frozen)], check=True, cwd=inputs)
    result = evaluate(parent, gram, native, frozen, output)
    evidence.update(python=sys.version, numpy=np.__version__, platform=platform.platform(),
                    elapsed_seconds=time.time() - started, source_manifest=sha(output / "SOURCE_MANIFEST.json"),
                    protocol_source_sha256=sha(source / "PROTOCOL.json"), learner_inputs=sha(inputs / "MANIFEST.json"))
    write(output / "EXECUTION.json", evidence)
    artifact = output.parent / (output.name + ".tar.xz")
    with tarfile.open(artifact, "x:xz") as tar:
        for path in sorted(output.iterdir()):
            if path.name != "parent":
                tar.add(path, arcname=path.name, recursive=True)
    print(json.dumps(dict(result=result, artifact=str(artifact), artifact_sha256=sha(artifact))), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
