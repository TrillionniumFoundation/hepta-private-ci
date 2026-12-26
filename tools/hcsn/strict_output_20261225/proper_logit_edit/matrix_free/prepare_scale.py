"""Extend pinned SHD support size without reconstructing lost raw feature scales."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np
import torch
from torch.nn import functional as F


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def tensor_digest(value):
    return hashlib.sha256(value.contiguous().numpy().tobytes()).hexdigest()


@torch.no_grad()
def prepare(source_root, mass_path, cache_path, output):
    started = perf_counter()
    source_root, output = Path(source_root), Path(output)
    output.mkdir(parents=True, exist_ok=False)
    def checkpoint(stage):
        row = dict(stage=stage, seconds=perf_counter()-started,
                   peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                   grad_enabled=torch.is_grad_enabled())
        with (output/"progress.jsonl").open("a") as stream:
            stream.write(json.dumps(row)+"\n")
        print(json.dumps(row),flush=True)
    checkpoint("start")
    protocol = json.loads((Path(__file__).parent/"DATA_PROTOCOL.json").read_text())
    manifest = json.loads((source_root/"source_manifest.json").read_text())
    if manifest["commit"] != protocol["preprocessing_commit"] or digest(cache_path) != protocol["original_cache_sha256"]:
        raise ValueError("input pin differs")
    for name, record in manifest["files"].items():
        if digest(source_root/name) != record["sha256"]:
            raise ValueError("pinned source changed: "+name)
    sys.path[:0] = [str(source_root/"active"), str(source_root)]
    # Pinned hearing initialization differentiates one scalar calibration.
    # Its original imports occur before the no-grad prepare function executes.
    with torch.enable_grad():
        from price_targets import direct, equal, physical
        from acoustic_cv import encode
        from acoustic_model import project, readout, transform
        from hear_search import load
        from match_speaker import ridge
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    original = torch.load(cache_path, map_location="cpu", weights_only=True)
    at = perf_counter()
    (x, y, s), (v, w, t) = load(str(mass_path), True)
    checkpoint("raw_loaded")
    raw_train, y_train = x[s != 11], y[s != 11]
    keep = s == 11
    x, y, s = x[keep], y[keep], s[keep]
    for piece in raw_train.split(128):
        piece.copy_(encode(piece, "roll"))
    proj = project(raw_train, y_train)
    checkpoint("projection")
    feature = transform(raw_train, "hybrid", proj)
    checkpoint("train_features")
    del raw_train
    orig, w0 = readout(feature, y_train)
    hold = torch.randperm(len(feature), generator=torch.Generator().manual_seed(20261225))[:160]
    prior = F.normalize(feature[hold]-orig).double()
    del feature
    if not torch.equal(equal(w0.double()), original["w0"]) or not torch.equal(prior, original["prior"]):
        raise ArithmeticError("recomputed baseline/prior identity differs")
    checkpoint("baseline_identity")
    raw_features = {}
    base_arrays = dict(w0=original["w0"].numpy(), prior=prior.numpy())
    for k in protocol["speakers"]:
        raw, labels, index = (x, y, s) if k == 11 else (v, w, t)
        f = transform(encode(raw[index == k], "roll"), "hybrid", proj)
        normalized = F.normalize(f-orig).double()
        if not torch.equal(normalized, original["features"][k][0]) or not torch.equal(labels[index == k], original["features"][k][1]):
            raise ArithmeticError("recomputed feature/label identity differs")
        raw_features[k] = f
        base_arrays["features_"+str(k)] = normalized.numpy()
        base_arrays["labels_"+str(k)] = labels[index == k].numpy()
        checkpoint("speaker_features_"+str(k))
    reconstruction_seconds = perf_counter()-at
    _, singular, right = torch.linalg.svd(prior, full_matrices=False)
    rank = int((singular > singular[0]*max(prior.shape)*torch.finfo(prior.dtype).eps).sum())
    base_arrays["columns"] = right[:rank].T.contiguous().numpy()
    np.savez(output/"base.npz", **base_arrays)
    offsets = {}
    offset = 0
    for row in original["rows"]:
        offsets[(row["k"], row["seed"], row["shots"])] = (row, slice(offset, offset+len(row["support_idx"])))
        offset += len(row["support_idx"])
    records = []
    for k in protocol["speakers"]:
        labels = original["features"][k][1]
        generator = torch.Generator().manual_seed(protocol["seed"])
        permutations = []
        for label in range(20):
            index = torch.where(labels == label)[0]
            if len(index) <= 20:
                raise ValueError("a class lacks disjoint20-shot/query capacity")
            permutations.append(index[torch.randperm(len(index), generator=generator)])
        for shots in protocol["shots"]:
            at = perf_counter()
            support = torch.cat([perm[:shots] for perm in permutations])
            mask = torch.ones(len(labels), dtype=torch.bool)
            mask[support] = False
            query = torch.where(mask)[0]
            if shots == 5:
                row, pick = offsets[(k, protocol["seed"], shots)]
                if not torch.equal(support, row["support_idx"]) or not torch.equal(query, row["query_idx"]):
                    raise ArithmeticError("historical5-shot permutation differs")
                target = original["target"][pick]
                coded = {level: tuple(value[pick] for value in original["coded"][level]) for level in protocol["levels"]}
                teacher_seconds = 0.
                coding = dict(reused_fixed_cache=True)
            else:
                z = raw_features[k][support]
                h = F.normalize(z-z.mean(0))
                teacher = ridge(h, F.one_hot(labels[support], 20).float(), w0)
                target = equal((10*(h@teacher).double()).softmax(-1))
                teacher_seconds = perf_counter()-at
                a, d = ((2**.5)*target).chunk(2,-1)
                coded, coding = {}, {}
                for name, encoder in (("physical12", physical), ("direct12", direct)):
                    lower, upper, info = encoder(a,d,12)
                    coded[name] = lower, upper
                    coding[name] = info
            arrays = dict(support=support.numpy(), query=query.numpy())
            for name, (lower, upper) in coded.items():
                if not bool(((lower <= target) & (target <= upper)).all()):
                    raise ArithmeticError("target interval coverage failed")
                arrays["lo_"+name], arrays["hi_"+name] = lower.numpy(), upper.numpy()
            filename = f"speaker{k}_shots{shots}.npz"
            np.savez(output/filename, **arrays)
            records.append(dict(speaker=k, seed=protocol["seed"], shots=shots,
                                support_n=len(support), query_n=len(query),
                                support_sha256=tensor_digest(support), query_sha256=tensor_digest(query),
                                target_sha256=tensor_digest(target), teacher_seconds=teacher_seconds,
                                preparation_seconds=perf_counter()-at, coding=coding,
                                input_file=filename, input_sha256=digest(output/filename)))
            checkpoint(f"targets_{k}_{shots}")
    receipt = dict(schema="hcsn.matrix-free.data-receipt.v1", original_cache_sha256=digest(cache_path),
                   mass_sha256=digest(mass_path), source_manifest_sha256=digest(source_root/"source_manifest.json"),
                   script_sha256=digest(__file__), protocol_sha256=digest(Path(__file__).parent/"DATA_PROTOCOL.json"),
                   baseline_prior_and_features_exact=True, reconstruction_seconds=reconstruction_seconds,
                   total_seconds=perf_counter()-started, base_sha256=digest(output/"base.npz"),
                   records=records, new20shot_extension=True, original5shot_reused=True,
                   raw_data_committed=False, torch=torch.__version__,
                   source_snapshot=manifest, protocol=protocol)
    (output/"RECEIPT.json").write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\n")
    return receipt


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-root",required=True)
    parser.add_argument("--mass",required=True)
    parser.add_argument("--cache",required=True)
    parser.add_argument("--out",required=True)
    args=parser.parse_args()
    result=prepare(args.source_root,args.mass,args.cache,args.out)
    print(json.dumps(dict(complete=True,groups=len(result["records"]),seconds=result["total_seconds"],
                         baseline_identity=result["baseline_prior_and_features_exact"])))
