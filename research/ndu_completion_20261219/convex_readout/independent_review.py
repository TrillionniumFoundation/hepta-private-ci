"""Re-score the frozen readout outputs with the independently written decoder.

This reads retained bytes. It imports neither the training solver nor its media
codec. Transcendental CE enclosures use the previously frozen rational audit.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path, PurePosixPath
import tarfile
import time
from fractions import Fraction as F

HERE = Path(__file__).resolve().parent
MODES = ("text", "image", "audio", "video")
EXTENSIONS = ("txt", "png", "wav", "avi")
COMMIT = "3994addd91595c2f2f0b4b9498ae3e8e2d5ceb50"
ARCHIVE_SHA = "b57c2d4868530dca345c76f3e7f16823e8b04b6673188ef815a01254e427c390"
BANK_SHA = "909d479dfe4b72615bbafa36ea5973dda1266cf816abdca74e978b0226fa644c"
AUDIT_SHA = "108c3b898b8bd813f4cdd1b3e0a953964646a5e61187bbdfedbd415e1a7bf702"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON key: {key}")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique)


def load_audit():
    path = HERE.parent / "scientific_results/independent_review/audit_s32.py"
    assert sha(path.read_bytes()) == AUDIT_SHA
    spec = importlib.util.spec_from_file_location("ndu_independent_codec", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def archive_bytes(path):
    assert path.stat().st_size == 25430323
    assert sha(path.read_bytes()) == ARCHIVE_SHA
    files = {}
    with tarfile.open(path, "r:gz") as archive:
        for member in archive:
            name = PurePosixPath(member.name)
            assert not name.is_absolute() and ".." not in name.parts
            assert member.isdir() or member.isfile()
            if member.isdir():
                continue
            assert member.name not in files
            assert 0 <= member.size <= 5_000_000
            raw = archive.extractfile(member).read()
            assert len(raw) == member.size
            files[member.name] = raw
    assert sum(map(len, files.values())) < 40_000_000
    return files


def fraction(pair):
    assert len(pair) == 2 and all(isinstance(v, str) for v in pair)
    return F(int(pair[0]), int(pair[1]))


def main(archive, bank, output):
    started = time.perf_counter()
    old = load_audit()
    check = old.Audit()
    files = archive_bytes(archive)
    manifest = read_json(files["ARTIFACT_MANIFEST.json"])
    check.equal("manifest", "source commit", manifest["source_commit"], COMMIT)
    declared = set()
    for row in manifest["files"]:
        name = "calculation/" + row["path"]
        check.check("identity", name + " unique", name not in declared)
        declared.add(name)
        raw = files[name]
        check.equal("identity", name + " length", len(raw), row["bytes"])
        check.equal("identity", name + " SHA256", sha(raw), row["sha256"])
    actual = {name for name in files if name.startswith("calculation/")}
    check.equal("manifest", "complete calculation file set", actual, declared)
    check.equal("manifest", "file count", len(declared), 1001)
    check.equal("manifest", "declared count", len(declared), manifest["file_count"])
    check.equal("manifest", "total bytes", sum(len(files[k]) for k in declared), manifest["total_bytes"])
    bank_raw = (bank / "BANK_MANIFEST.json").read_bytes()
    assert sha(bank_raw) == BANK_SHA
    packets = sorted(read_json(bank_raw)["packets"], key=lambda p: p["embedding"]["name"])
    targets, inputs = [], []
    for index, packet in enumerate(packets):
        check.equal("bank", f"packet {index} embedding order", packet["embedding"]["name"], f"packets/{index:02}/unit4x768.f32le")
        rows = []
        for group in ("targets", "inputs"):
            data = []
            for row in packet[group]:
                raw = (bank / row["name"]).read_bytes()
                check.equal("bank", row["name"] + " length", len(raw), row["bytes"])
                check.equal("bank", row["name"] + " SHA256", sha(raw), row["sha256"])
                data.append(raw)
            rows.append(data)
        targets.append(rows[0]); inputs.append(rows[1])
    check.equal("bank", "packet count", len(packets), 16)
    check.check("bank", "participant split", not ({p["participant_id"] for p in packets[:8]} & {p["participant_id"] for p in packets[8:]}))
    decoded_targets = [[old.decode(m, row[j]) for j, m in enumerate(MODES)] for row in targets]
    predictions = read_json(files["calculation/PREDICTIONS_FIXED_BEFORE_EVALUATION.json"])
    check.equal("prediction manifest", "source commit", predictions["source_commit"], COMMIT)
    check.equal("prediction manifest", "payload count", len(predictions["payloads"]), 960)
    for row in predictions["payloads"] + predictions["models"]:
        raw = files["calculation/" + row["path"]]
        check.equal("prediction identity", row["path"] + " length", len(raw), row["bytes"])
        check.equal("prediction identity", row["path"] + " SHA256", sha(raw), row["sha256"])
    index = read_json(files["calculation/RESULTS_INDEX.json"])
    check.equal("results", "source commit", index["source_commit"], COMMIT)
    check.equal("results", "payload count", index["canonical_payloads"], 960)
    expected_arms = {f"{feature}_{form}_{objective}" for feature in ("constant", "raw", "centered") for form in ("direct", "residual") for objective in ("mse", "ndu")}
    expected_arms.update(("input_copy", "wrong_input_cycle", "constant_p_gray127_silence"))
    check.equal("results", "all fixed arms", set(index["summaries"]), expected_arms)
    summaries = {}
    for arm in sorted(expected_arms):
        originals = [[files[f"calculation/payloads/{arm}/{i:02}/output.{m}.{ext}"] for m, ext in zip(MODES, EXTENSIONS)] for i in range(16)]
        decoded = [[old.decode(m, row[j]) for j, m in enumerate(MODES)] for row in originals]
        for i, row in enumerate(decoded):
            for m, values in zip(MODES, row):
                check.check("independent decode", f"{arm}/{i}/{m}", len(values) > 0)
        record = read_json(files[f"calculation/arms/{arm}.json"])
        check.equal("results", f"{arm} identity", record["arm"], arm)
        summaries[arm] = {}
        for split, ids in (("train", list(range(8, 16))), ("eval", list(range(8)))):
            label = arm + "/" + split
            saved = record["scores"][split]
            check.equal("scores", label + " packet indices", saved["packet_indices"], ids)
            matrix = [[[old.quality(mode, decoded[i][m], decoded_targets[j][m]) for j in ids] for i in ids] for m, mode in enumerate(MODES)]
            for m, mode in enumerate(MODES):
                for i in range(8):
                    for j in range(8):
                        check.equal("cross-target score", f"{label}/{mode}/{i}/{j}", matrix[m][i][j], fraction(saved["cross_target_matrices"][m][i][j]))
            quality = [[matrix[m][i][i] for m in range(4)] for i in range(8)]
            for i, row in enumerate(quality):
                for m, q in enumerate(row):
                    check.equal("paired score", f"{label}/{i}/{m}", q, fraction(saved["quality_by_packet"][i][m]))
            mean = [sum(row[m] for row in quality)/8 for m in range(4)]
            utility = [sum(row)/8 + min(row)/2 for row in quality]
            retrieval = []
            for rows in matrix:
                credits = [F(1, sum(x == max(row) for x in row)) if row[i] == max(row) else F(0) for i, row in enumerate(rows)]
                retrieval.append(sum(credits)/8)
            exact_text = sum(originals[i][0] == targets[i][0] for i in ids)
            summary = {
                "packet_indices": ids,
                "mean_quality": [old.qrecord(q) for q in mean],
                "joint_mean": old.qrecord(sum(utility)/8),
                "joint_ce": old.interval_record(old.ce_enclosure(tuple((1, q) for q in utility))),
                "net_ce_one_emission": old.interval_record(old.ce_enclosure(tuple((1, q-F(5, 32)) for q in utility))),
                "logical_fee": old.qrecord(F(5, 32)),
                "dynamic_policy_executed": False,
                "fractional_top1": [old.qrecord(q) for q in retrieval],
                "exact_text_matches": exact_text,
                "text_bytes_hex": [originals[i][0].hex() for i in ids],
                "unique_payload_counts": [len({originals[i][m] for i in ids}) for m in range(4)],
            }
            for key, value in summary.items():
                check.equal("recomputed summary", label + "/" + key, value, saved[key])
                check.equal("index summary", label + "/" + key, value, index["summaries"][arm][split][key])
            summaries[arm][split] = summary
        if arm == "input_copy":
            check.equal("control identity", "all input bytes copied exactly", originals, inputs)
        if arm == "wrong_input_cycle":
            order = [1, 2, 3, 4, 5, 6, 7, 0, 9, 10, 11, 12, 13, 14, 15, 8]
            check.equal("control identity", "wrong pairing fixed within split", originals, [inputs[i] for i in order])
    result = {
        "schema": "hepta.ndu.convex-readout-independent-review.v1",
        "passed": not check.failures, "checks": dict(check.counts),
        "total_checks": sum(check.counts.values()), "failures": check.failures,
        "source_commit": COMMIT, "archive_sha256": ARCHIVE_SHA,
        "archive_bytes": archive.stat().st_size, "bank_manifest_sha256": BANK_SHA,
        "decoder_and_ce_module_sha256": AUDIT_SHA,
        "review_source_sha256": sha(Path(__file__).read_bytes()),
        "canonical_payloads_decoded": 960, "model_forward_calls": 0,
        "all_arms_retained": True, "new_population_or_semantic_claim": False,
        "summaries": summaries, "wall_seconds": time.perf_counter()-started,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+"\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ("summaries", "checks")}, sort_keys=True))
    if check.failures:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--bank", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    main(args.archive, args.bank, args.output)
