"""Independent all-layer drive check, using literals, integer sums and DCTs."""
import argparse
import ast
from collections import Counter, defaultdict
from hashlib import sha1, sha256
import json
import math
import os
from pathlib import Path
import re

for _flag in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[_flag] = "1"

import numpy as np
from scipy.fft import dct, idct


ROOT = Path(__file__).resolve().parents[3]
HERE = ROOT / "research/hcsn_drive_audit_20261228"
COMMIT = "6db4b2ff4202a78b87b4d40409c0e9dd2633bce3"
BLOB = "0c3c5cb78c22bd3ac91315dae1d7190f2fbf0ffa"
FROZEN = "cf632776bbc860cd47a7c5a59ca8b56a170b1fb38891e2d4ac262cfb8c37d91d"
SIZES = {"0.1B": (1024, 24), "0.5B": (2048, 30), "1B": (2560, 38)}
DOMAINS = ("BANK", "FOOD", "AUTO", "TRAVEL")
ROWS = 64


def require(ok, label):
    if not ok:
        raise ValueError(label)


def sha(raw):
    return sha256(raw).hexdigest()


def table(source):
    """Recover the phrase totals as integer half units. Never execute source."""
    raw = source.read_bytes()
    require(sha(raw) == FROZEN, "lexicon changed")
    git_id = sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
    require(git_id == BLOB, "frozen blob")
    parsed = ast.parse(raw)
    fields = {n.targets[0].id: ast.literal_eval(n.value) for n in parsed.body
              if isinstance(n, ast.Assign) and n.targets[0].id in ("SEED", *DOMAINS)}
    counts = Counter()
    total = defaultdict(lambda: [0]*4)
    for lane, name in enumerate(DOMAINS):
        require(len(fields[name]) == 15, "domain size")
        for entry in [("seed", fields["SEED"][lane], "", ""), *fields[name]]:
            for weighted, text in zip((2, 1, -6), entry[1:], strict=True):
                for part in text.split("|"):
                    if not part:
                        continue
                    key = re.sub("[^a-z0-9]+", " ", part.lower()).strip()
                    require(bool(key), "empty key")
                    counts[key, lane] += 1
                    total[key][lane] += weighted
    keys = sorted(total)
    units = np.array([total[k] for k in keys], dtype=np.int16)
    require(len(keys) == 733 and set(np.unique(units)) == {-12, -6, 0, 1, 2, 3, 4}, "coefficient support")
    y = np.ascontiguousarray(units / 2, dtype="<f4")
    # Negative half units contribute -1/30 and positive units contribute 1/10.
    target = (units / np.where(units < 0, 30., 10.)).astype("<f4")
    information = dict(commit=COMMIT, blob=BLOB, frozen_sha256=FROZEN, terms=len(keys), assignments=sum(counts.values()),
                       repeated_term_lane_pairs=sum(n > 1 for n in counts.values()),
                       nonzero_coefficients=int(np.count_nonzero(y)), scalars=int(y.size),
                       table_sha256=sha(y), signed_half_units=dict(sorted(Counter(map(int, units.flat)).items())))
    return keys, target.T, information


def read_records(dirpath, tensor):
    """Check chunk provenance and yield C-order slices with at most ROWS rows."""
    width = tensor["shape"][1]
    require(tensor["numel"] == width*width and tensor["dtype"] == "<f4", "drive size")
    h = sha256()
    buf = np.empty(ROWS*width, "<f4")
    pos = offset = 0
    for chunk in tensor["chunks"]:
        filename = chunk["file"]
        require(re.fullmatch(r"chunk_[0-9]{8}\.npy", filename), "chunk path")
        path = dirpath / filename
        require(chunk["offset"] == offset and chunk["file_bytes"] == path.stat().st_size, "chunk offset")
        with path.open("rb") as f:
            chunk_sha = sha256()
            while raw := f.read(1 << 20):
                chunk_sha.update(raw)
        require(chunk_sha.hexdigest() == chunk["sha256"], "chunk sha")
        data = np.load(path, mmap_mode="r", allow_pickle=False)
        require(data.dtype == "<f4" and data.shape == (chunk["count"],), "chunk format")
        h.update(data)
        offset += data.size
        while data.size:
            take = min(data.size, buf.size-pos)
            buf[pos:pos+take] = data[:take]
            data = data[take:]
            pos += take
            if pos == buf.size:
                yield buf.reshape(ROWS, width)
                pos = 0
    require(pos == 0 and offset == width*width and h.hexdigest() == tensor["payload_sha256"], "payload sha")


def nonsingular_minor(old, new, n=16):
    """Fraction-free integer elimination on an exactly scaled binary minor."""
    def integer(x):
        p, q = float(x).as_integer_ratio()
        return p*((1 << 149)//q)

    m = [[integer(new[i, j]) - integer(old[i, j]) for j in range(n)] for i in range(n)]
    last = 1
    for k in range(n-1):
        pivot = next((i for i in range(k, n) if m[i][k]), None)
        if pivot is None:
            return False
        m[k], m[pivot] = m[pivot], m[k]
        for i in range(k+1, n):
            for j in range(k+1, n):
                val, rem = divmod(m[i][j]*m[k][k]-m[i][k]*m[k][j], last)
                require(rem == 0, "non-integral minor")
                m[i][j] = val
        last = m[k][k]
    return bool(m[-1][-1])


def signs(v):
    """Interleave positive and negative rows per lane, and repeat."""
    return np.tile(np.stack((v, -v), axis=1).reshape(8, -1), (ROWS//8, 1))


def reconstruct(width, target):
    alpha = math.sqrt(3*width)/2
    spectral = np.zeros((4, width))
    spectral[:, 40:40+target.shape[1]] = target
    exact = idct(spectral, type=2, norm="ortho", workers=1) / alpha
    rounded = exact.astype("<f4")
    singular = np.linalg.svd(rounded.astype(float), compute_uv=False) * math.sqrt(width/4)
    # This radius covers the factor quantization separately from the subsequent addition.
    factor_radius = np.linalg.norm(exact - rounded) * math.sqrt(width/4)
    return alpha, spectral, rounded, singular, factor_radius


def layer(original, edited, tensor, receipt, spec, index):
    alpha, spectral, rounded, singular, factor_radius = spec
    width = rounded.shape[1]
    name = f"drive_{index:02d}.npy"
    block = f"blocks.{index}.drive.weight"
    require(tensor["shape"] == [width, width] and tensor["name"] == receipt["block"] == block
            and receipt["name"] == name and receipt["pre"] == tensor["payload_sha256"], "layer identity")
    mat = np.load(edited / name, mmap_mode="r", allow_pickle=False)
    require(mat.dtype == "<f4" and mat.shape == (width, width) and mat.flags.c_contiguous, "edited layout")
    require(sha(mat) == receipt["post"], "edited payload")
    intent = signs(rounded)
    desired = signs(spectral[:, 40:773])
    gram = np.zeros((40, 40))
    peaks, energy = Counter(), Counter()
    changed = rows = 0
    for old in read_records(original, tensor):
        updated = mat[rows:rows+ROWS]
        if not rows:
            require(nonsingular_minor(old, updated), "minor rank")
        rows += ROWS
        rebuilt = np.add(old, intent, dtype=np.float32)
        require(np.isfinite(rebuilt).all() and np.array_equal(rebuilt.view("u4"), updated.view("u4")),
                "mismatch in physical F32 bits")
        changed += int(np.count_nonzero(old != updated))
        difference = np.subtract(updated, old, dtype=np.float64)
        error = difference - intent
        for key, values in (("before", old), ("after", updated), ("delta", difference), ("error", error)):
            energy[key] += np.sum(np.square(values, dtype=np.float64))
        freq = dct(difference, type=2, norm="ortho", workers=1) * alpha
        safe = freq[:, :40]
        gram += safe.T @ safe
        for key, arr in (("addition", error), ("recorded_metric", (updated-old)-intent),
                         ("protected", safe), ("address", freq[:, 40:773]-desired),
                         ("tail", freq[:, 773:])):
            peaks[key] = max(peaks[key], float(np.abs(arr).max()))
    require(rows == width and changed == receipt["changed"] and peaks["recorded_metric"] == receipt["max_rounding"],
            "receipt and measurements disagree")
    before, after, delta, radius = (math.sqrt(energy[k]) for k in ("before", "after", "delta", "error"))
    protected_norm = math.sqrt(max(0., np.linalg.eigvalsh(gram)[-1]))
    bound = alpha*(radius + factor_radius)
    eps = np.finfo(np.float32).eps
    threshold_low = width*float(eps)*(singular[0]-radius)
    threshold_high = width*float(eps)*(singular[0]+radius)
    require(radius < threshold_low and singular[3]-radius > threshold_high, "effective rank")
    require(protected_norm <= bound <= 1e-4 and max(peaks[k] for k in ("protected", "address", "tail")) < 1e-6,
            "subspace mismatch")
    return dict(layer=index, changed=changed, norm_before=before, norm_after=after, norm_delta=delta,
                relative_delta=delta/before, max_addition_rounding=peaks["addition"], rounding_frobenius=radius,
                effective_rank=4, algebraic_rank_at_least=16, max_protected=peaks["protected"],
                max_address_error=peaks["address"], max_tail=peaks["tail"],
                protected_operator=protected_norm, protected_operator_bound=bound)


def check_size(size, folder, edited, pins, keys, target, source):
    width, n = SIZES[size]
    raw = (folder / "manifest.json").read_bytes()
    body_raw = (edited / "body.json").read_bytes()
    require(sha(raw) == pins["parent"] and sha(body_raw) == pins["manifest"], "manifest mismatch")
    manifest, body = json.loads(raw), json.loads(body_raw)
    conf = manifest["metadata"]["config"]
    require(conf["width"] == body["width"] == width and conf["layers"] == body["layers"] == n
            and manifest["metadata"]["preset"] == body["preset"] == size and body["parent"] == sha(raw)
            and body["schema"] == "renewal.phrase-drive.v1", "shape or parent mismatch")
    require(body["lexicon_sha256"] == source["table_sha256"] and keys == body["vocabulary"], "phrase table")
    require(len(body["edited"]) == n and len(list(edited.glob("drive_*.npy"))) == n, "incomplete layers")
    tensors = {t["name"]: t for t in manifest["tensors"]}
    require(len(tensors) == len(manifest["tensors"]), "duplicate tensors")
    spec = reconstruct(width, target)
    alpha, _, rounded, singular, factor_radius = spec
    factors = np.load(edited / "factors.npy", mmap_mode="r", allow_pickle=False)
    require(factors.dtype == "<f4" and factors.shape == (4, width) and factors.flags.c_contiguous
            and sha(factors) == pins["factors"] == body["factors_sha256"] == sha(rounded), "factor mismatch")
    measurements = [layer(folder, edited, tensors[f"blocks.{i}.drive.weight"], receipt, spec, i)
                    for i, receipt in enumerate(body["edited"])]
    changed = sum(item["changed"] for item in measurements)
    require(changed == pins["changed"] == pins["edited_sites"] == width*width*n, "changed count")
    radius = max(item["rounding_frobenius"] for item in measurements)
    eps = float(np.finfo(np.float32).eps)
    summary = dict(width=width, layers=n, changed=changed, alpha=alpha,
                   parent=sha(raw), body=sha(body_raw), factors=sha(factors),
                   stored_factor_values=rounded.size, singular_values_before_addition=singular.tolist(),
                   sigma5_upper=radius, sigma4_lower=singular[3]-radius,
                   f32_threshold_range=[width*eps*(singular[0]+s*radius) for s in (-1, 1)],
                   effective_rank=4, algebraic_rank_at_least=16,
                   factor_quantization_frobenius=factor_radius)
    for field in ("norm_before", "norm_after", "norm_delta", "relative_delta"):
        numbers = [item[field] for item in measurements]
        summary[field+"_range"] = [min(numbers), max(numbers)]
        if field != "relative_delta":
            summary[field+"_stacked"] = math.sqrt(math.fsum(x*x for x in numbers))
    for field in ("max_addition_rounding", "max_protected", "max_address_error", "max_tail",
                  "protected_operator", "protected_operator_bound"):
        summary[field] = max(item[field] for item in measurements)
    return dict(summary=summary, layers=measurements)


def run(models, edits, root):
    keys, target, source = table(root/"tools/hcsn/semantic_stem_20261228/lexicon.py")
    pins = root/"research/hcsn_internal_edit_20261228/build.jsonl"
    pinned = {p["size"]: p for p in map(json.loads, pins.read_text().splitlines())}
    require(pinned.keys() == SIZES.keys(), "pin set")
    print(json.dumps(source), flush=True)
    result = {"source": source, "checks": {}}
    for size in SIZES:
        report = check_size(size, models/size, edits/size, pinned[size], keys, target, source)
        print(json.dumps(report["summary"]), flush=True)
        result["checks"][size] = report
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("models", type=Path)
    p.add_argument("edits", type=Path)
    p.add_argument("--source-root", type=Path, default=ROOT)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    results = run(args.models, args.edits, args.source_root)
    output = HERE/"VERIFIED.json"
    text = json.dumps(results, sort_keys=True, indent=2, allow_nan=False) + "\n"
    if args.check:
        require(text == output.read_text(), "result changed")
    else:
        output.write_text(text)
