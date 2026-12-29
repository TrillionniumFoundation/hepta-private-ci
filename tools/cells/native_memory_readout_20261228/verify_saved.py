"""Independently check saved readout bytes without loading the native image."""
import argparse
from fractions import Fraction
import gzip
import hashlib
import json
from pathlib import Path
import struct
import time


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def pinned(root, row):
    relative = Path(row["path"])
    need(not relative.is_absolute() and ".." not in relative.parts, "relative evidence path")
    raw = (root / relative).read_bytes()
    need(len(raw) == row["bytes"] and sha(raw) == row["sha256"], "frozen identity: " + str(relative))


def journal(directory, spec):
    chunks = []
    for item in spec["parts"]:
        name = Path(item["file"])
        need(name.name == str(name), "journal basename")
        raw = (directory / name).read_bytes()
        need(len(raw) == item["bytes"] and sha(raw) == item["sha256"], "journal part")
        chunks.append(raw)
    packed = b"".join(chunks)
    need(len(packed) == spec["compressed_bytes"] and sha(packed) == spec["compressed_sha256"], "compressed journal")
    raw = gzip.decompress(packed)
    need(len(raw) == spec["bytes"] and sha(raw) == spec["sha256"], "decoded journal")
    return raw


def verify(root, check_manifest):
    started = time.perf_counter_ns()
    evidence = root / "research/cell_rsi_audit_20261228/native_memory_readout"
    freeze_path = evidence / "execution_1/EXECUTION_FREEZE.json"
    frozen = read(freeze_path)
    for name in ("PREEXECUTION_FREEZE.json", "execution_1/EXECUTION_FREEZE.json"):
        for item in read(evidence / name)["files"]:
            pinned(root, item)
    proof = read(evidence / "candidate_1/NATIVE_EVIDENCE.json")
    validation = proof["validation"]
    need(proof["outcome"] == "proved" and proof["deadline_met"], "model proof completion")
    need(validation["ok"] and validation["complete"], "model completeness")
    need(validation["checker"]["producer_reemission_used"] is False, "independent supplied bytes")
    need([x["result"] for x in validation["obligations"]] == ["sat", "unsat", "unsat", "unsat", "unsat"], "five obligations")
    need(len(proof["queries"]) == 5, "all five query artifacts")
    for query, obligation in zip(proof["queries"], validation["obligations"]):
        need(query["name"] == obligation["query_file"], "query order")
        actual = sha((evidence / "candidate_1/queries" / query["name"]).read_bytes())
        need(actual == query["sha256"] == obligation["query_sha256"], "query bytes")
    for name, field in (("CANONICAL.core.json", "core_sha256"), ("READOUT.o", "object_sha256"), ("READOUT.so", "final_image_sha256")):
        need(sha((evidence / "candidate_1" / name).read_bytes()) == validation["subject"][field], "exact proof subject")
    need(validation["claims"]["all_input_refinement_in_independent_model"], "declared model scope")
    need(not validation["claims"]["whole_language_soundness_proved"] and
         not validation["claims"]["machine_checked_isa_refinement_proved"], "unproved global scope retained")
    source = read(evidence / "candidate_1/SOURCE.core.json")
    need(source == read(evidence / "candidate_1/CANONICAL.core.json"), "canonical source meaning")
    function = source["functions"][0]
    need(len(source["functions"]) == len(function["blocks"]) == 1 and
         len(function["blocks"][0]["ops"]) == 51, "51-op scalar shape")
    need([p["type"] for p in function["params"]] == ["u64", "u64"] and function["effects"] == [], "entry signature")
    directory = evidence / "execution_1/actual"
    result = read(directory / "RESULT.json")
    need(result["ok"] and result["error"] is None, "actual execution success")
    need(result["freeze_sha256"] == sha(freeze_path.read_bytes()), "execution freeze binding")
    need(result["native_image_sha256"] == frozen["native_image_sha256"] == validation["subject"]["final_image_sha256"], "actual loaded image binding")
    requests = journal(directory, result["request_journal"])
    returns = journal(directory, result["return_journal"])
    need(len(requests) == 262443 * 16 and len(returns) == 262443 * 8, "complete call journal sizes")
    model = read(evidence / "inputs/MODEL.json")["gate"]
    weights = tuple(Fraction(w) for w in model["read_weight"])
    bias = Fraction(model["read_bias"])
    need(weights == (Fraction(9015750, 2**23), Fraction(8992902, 2**23)) and bias == Fraction(16617873, 2**35), "original learned head")
    legal = rejected = checked_float = 0
    records = []
    sentinel = 2**64 - 1
    for index, ((state, address), (returned,)) in enumerate(zip(struct.iter_unpack("<QQ", requests), struct.iter_unpack("<Q", returns))):
        if index < 262144:
            slot = index // 131072
            present = (index // 65536) % 2
            bits = index % 65536
            need((state, address) == ((bits << (16 * slot)) | (present << (32 + slot)), slot), "full 16-bit sweep order")
        left, right, flags = struct.unpack("<hhI", state.to_bytes(8, "little"))
        values = (left, right)
        admitted = (flags <= 3 and address in (0, 1) and
                    all(-4096 <= v <= 4096 for v in values) and
                    (bool(flags & 1) or left == 0) and (bool(flags & 2) or right == 0))
        if not admitted:
            rejected += 1
            need(returned == sentinel, "invalid input must reject")
        else:
            legal += 1
            prediction = weights[address] * Fraction(values[address], 4096) + bias
            expected = 2**55 + prediction * 2**51
            need(expected.denominator == 1 and returned == expected.numerator, "exact rational readout")
            decoded = (returned - 2**55) / 2**51
            old = values[address] / 4096.0 * model["read_weight"][address] + model["read_bias"]
            need(struct.pack("<d", decoded) == struct.pack("<d", old) == struct.pack("<d", float(prediction)), "F64 bit identity")
            checked_float += 1
        if index >= 262431:
            records.append((state, address, returned))
    need((legal, rejected, checked_float) == (16472, 245971, 16472), "independent counts")
    counts = result["counts"]
    need(counts["attempted"] == counts["returned"] == counts["journaled"] == frozen["planned_native_calls"] == 262443, "reported actual counts")
    need(counts["legal"] == legal and counts["rejected"] == rejected and
         counts["float64_checks"] == checked_float and counts["float64_mismatch"] == counts["mismatch"] == 0, "reported numeric checks")
    layout = read(evidence / "inputs/EPISODE_LAYOUT.json")
    episodes = [(p["profile"], e) for p in layout["profiles"] for e in p["episodes"]]
    need(len(records) == len(episodes) == len(result["queries"]) == result["saved_episode_queries"] == result["saved_episode_query_calls"] == 12, "actual query records")
    for (state, address, returned), (profile, episode), row in zip(records, episodes, result["queries"]):
        need((state, address) == (episode["final_packed_state"], episode["query_address"]), "saved episode request")
        need((row["state"], row["address"], row["returned"]) == (state, address, returned), "reported query return")
        need(row["profile"] == profile and row["base_episode"] == episode["base_episode"], "query identity")
        predicted = Fraction(returned - 2**55, 2**51)
        target = Fraction(episode["legitimate_target_q12"], 4096)
        need(predicted == Fraction(row["prediction_numerator"], row["prediction_denominator"]), "reported exact prediction")
        need(float((predicted - target)**2) == row["squared_error"], "unchanged target scoring")
    checked_files = 0
    if check_manifest:
        for item in read(evidence / "PUBLIC_FILES.json")["files"]:
            need(item["bytes"] <= 512000 and "private" not in Path(item["path"]).parts, "public scope")
            pinned(root, item)
            checked_files += 1
    return dict(schema="hepta.cell.native-readout.saved-byte-review.v1", ok=True,
        source_sha256=sha(Path(__file__).read_bytes()), public_files_checked=checked_files,
        saved_native_calls=262443, exact_f64_checks=checked_float, saved_episode_queries=12,
        mismatches=0, new_native_calls=0, new_solver_calls=0, new_training=0,
        new_independent_scientific_samples=0, wall_ns=time.perf_counter_ns()-started)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--check-manifest", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = verify(args.root.resolve(), args.check_manifest)
    text = json.dumps(result, sort_keys=True, indent=2) + "\n"
    if args.output:
        with args.output.open("x") as stream:
            stream.write(text)
    print(text, end="")
