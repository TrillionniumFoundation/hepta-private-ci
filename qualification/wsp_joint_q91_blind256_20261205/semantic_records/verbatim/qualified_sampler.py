"""One explicit, SHA-bound fresh public-schedule draw; import/check reads no entropy."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import time

FIELDS = ("schema", "deadline", "initial_budget", "target_tick", "duration", "drive",
          "reliability", "read_price", "read_delay", "prior_distance", "latency_price",
          "repair_price", "failure_probability")
DOMAIN_ORDER = ("iid", "ood")
COUNT = 32
MAX_ENTROPY_REQUESTS = 4096
NAMESPACE = "hepta-fit53-fixed-hybrid-new-schedules-20261204/v1"
SCHEMA = "joint-current-at-due-fixed-deadline-v1"


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def snapshot(path, expected):
    path = Path(path)
    before = path.stat()
    raw = path.read_bytes()
    after = path.stat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    if tuple(getattr(before, f) for f in fields) != tuple(getattr(after, f) for f in fields):
        raise ValueError("input changed while being read: " + str(path))
    if len(raw) != expected["bytes"] or sha(raw) != expected["sha256"]:
        raise ValueError("input identity mismatch: " + str(path))
    return raw


def pins_at(root):
    raw = (root / "DESIGN_SEAL.json").read_bytes()
    seal = json.loads(raw)
    for name, expected in seal["files"].items():
        snapshot(root / name, expected)
    return raw, seal, json.loads((root / "INPUT_BINDING.json").read_bytes())


def menus(protocol, domain):
    d = protocol["train_domain" if domain == "iid" else "ood_domain"]
    groups = (("duration", d["durations"]), ("drive", d["drives"]),
              ("reliability", d["reliabilities"]), ("read_price", d["prices"]),
              ("read_delay", d["delays"]))
    return [(name, list(values)) for name, values in groups for _ in range(6)] + [
        ("prior_distance", list(protocol["prior_distances"]))]


def support_size(protocol, domain):
    n = 1
    for _, values in menus(protocol, domain):
        if not values or len(set(values)) != len(values):
            raise ValueError("menus must have distinct choices")
        n *= len(values)
    return n


def decode_rank(rank, protocol, domain, ordinal):
    specs = menus(protocol, domain)
    n = support_size(protocol, domain)
    if type(rank) is not int or not 0 <= rank < n:
        raise ValueError("rank outside declared support")
    digits = [0] * len(specs)
    work = rank
    for i in range(len(specs) - 1, -1, -1):
        work, digits[i] = divmod(work, len(specs[i][1]))
    assert work == 0
    reconstructed = 0
    for digit, (_, options) in zip(digits, specs, strict=True):
        reconstructed = reconstructed * len(options) + digit
    assert reconstructed == rank
    d = protocol["train_domain" if domain == "iid" else "ood_domain"]
    public = {"schema": SCHEMA, "id": f"{NAMESPACE}/{domain}/{ordinal:04d}",
              "deadline": 6, "initial_budget": 3, "target_tick": 6,
              "latency_price": d["latency_price"], "repair_price": d["repair_price"],
              "failure_probability": d["failure_probability"],
              "packets": [f"not_read_{j}.json" for j in range(6)],
              "packet_sha256": ["0" * 64 for _ in range(6)]}
    for (name, options), digit in zip(specs, digits, strict=True):
        if name == "prior_distance":
            public[name] = float(options[digit])
        else:
            public.setdefault(name, []).append(options[digit])
    return public


def schedule_hash(public):
    return sha(encoded({name: public[name] for name in FIELDS}))


def synced_new(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def append_record(stream, record):
    stream.write(encoded(record) + b"\n")
    stream.flush()
    os.fsync(stream.fileno())


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def check_design(root):
    raw, seal, inputs = pins_at(root)
    for name, pin in inputs["artifacts"].items():
        snapshot(pin["path"], pin)
    protocol = json.loads(snapshot(inputs["artifacts"]["original_protocol"]["path"], inputs["artifacts"]["original_protocol"]))
    known = json.loads(snapshot(inputs["artifacts"]["known_schedule_hashes"]["path"], inputs["artifacts"]["known_schedule_hashes"]))
    assert known == sorted(set(known)) and len(known) == 17076
    assert all(re.fullmatch("[0-9a-f]{64}", item) for item in known)
    assert support_size(protocol, "iid") == 3 * 48**6
    assert support_size(protocol, "ood") == 3 * 72**6
    return {"status": "design_identities_verified", "design_seal_sha256": sha(raw),
            "bound_artifacts": len(inputs["artifacts"]), "entropy_calls": 0,
            "decoded_new_schedules": 0, "policy_or_DP_calls": 0}


def draw(root, freeze_path, expected_freeze_sha, output):
    from execution_validation import validate
    freeze_raw, freeze, inputs, captures, artifacts = validate(root, freeze_path, expected_freeze_sha)
    seal_raw, seal, _ = pins_at(root)
    assert str(output.resolve()) == freeze["output_directory"]
    locations = freeze["artifact_locations"]
    # Reader binary/source/qualification, runner, invocation and limits are sealed
    # by explicit metadata-only inputs. The sampler never executes these files.
    limits = freeze["limits"]
    assert limits["worlds_per_domain"] == COUNT and limits["max_states_per_world"] == 20000
    for name in ("memory_bytes", "wall_seconds", "maximum_raw_response_bytes", "maximum_evidence_bytes"):
        assert type(limits[name]) is int and limits[name] > 0
    protocol = json.loads(captures["original_protocol"])
    known_list = json.loads(captures["known_schedule_hashes"])
    assert known_list == sorted(set(known_list)) and len(known_list) == 17076
    assert all(re.fullmatch("[0-9a-f]{64}", item) for item in known_list)
    known = set(known_list)
    assert support_size(protocol, "iid") == 36691771392
    assert support_size(protocol, "ood") == 417942208512
    os.umask(0o077)
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    marker = {"schema": "hepta-fit53-new-schedule-draw-started-v1", "execution_freeze_sha256": sha(freeze_raw),
              "design_seal_sha256": sha(seal_raw), "sampler_sha256": sha(Path(__file__).read_bytes()),
              "started_unix_ns": time.time_ns(), "count_per_domain": COUNT,
              "maximum_entropy_requests": MAX_ENTROPY_REQUESTS, "quality_interface": False}
    synced_new(output / "DRAW_STARTED.json", encoded(marker) + b"\n")
    sync_directory(output)
    accepted, selected_hashes, requests = [], set(), 0
    try:
        with (output / "ENTROPY.jsonl").open("xb") as entropy_log:
            for domain in DOMAIN_ORDER:
                n = support_size(protocol, domain)
                cutoff = (1 << 256) - ((1 << 256) % n)
                ordinal = 0
                while ordinal < COUNT:
                    if requests >= MAX_ENTROPY_REQUESTS:
                        raise RuntimeError("fixed entropy request budget exhausted")
                    entropy = os.urandom(32)
                    request_index = requests
                    requests += 1
                    # Durable entropy precedes any rank/public computation.
                    append_record(entropy_log, {"kind": "entropy", "request": request_index,
                                                "domain": domain, "hex": entropy.hex()})
                    x = int.from_bytes(entropy, "little")
                    if x >= cutoff:
                        append_record(entropy_log, {"kind": "decision", "request": request_index, "reason": "integer_range_rejection"})
                        continue
                    rank = x % n
                    public = decode_rank(rank, protocol, domain, ordinal)
                    fingerprint = schedule_hash(public)
                    reason = "known_history" if fingerprint in known else "within_batch_duplicate" if fingerprint in selected_hashes else "accepted"
                    decision = {"kind": "decision", "request": request_index, "rank": rank,
                                "schedule13_sha256": fingerprint, "reason": reason}
                    if reason == "accepted":
                        decision.update(domain=domain, ordinal=ordinal)
                        accepted.append({"domain": domain, "ordinal": ordinal, "entropy_request": request_index,
                                         "rank": rank, "schedule13_sha256": fingerprint,
                                         "public_json_sha256": sha(encoded(public) + b"\n"),
                                         "public_json_bytes": len(encoded(public) + b"\n"), "public": public})
                        selected_hashes.add(fingerprint)
                        ordinal += 1
                    append_record(entropy_log, decision)
        assert len(accepted) == len(selected_hashes) == 64
        final = validate(root, freeze_path, expected_freeze_sha)
        assert final[0] == freeze_raw and final[3] == captures and final[4] == artifacts
        schedules_raw = encoded({"schema": "hepta-fit53-new-public-schedules-v1", "execution_freeze_sha256": sha(freeze_raw),
                                 "design_seal_sha256": sha(seal_raw), "namespace": NAMESPACE, "worlds": accepted}) + b"\n"
        synced_new(output / "SCHEDULES.json", schedules_raw)
        receipt = {"schema": "hepta-fit53-new-schedule-draw-complete-v1", "status": "complete",
                   "execution_freeze_sha256": sha(freeze_raw), "design_seal_sha256": sha(seal_raw),
                   "counts": {d: sum(w["domain"] == d for w in accepted) for d in DOMAIN_ORDER},
                   "entropy_requests": requests, "known_history_count": len(known),
                   "all_known_history_excluded": selected_hashes.isdisjoint(known),
                   "documented_missing_history_count": 512, "all_historical_exclusion_proven": False,
                   "schedule_bytes": len(schedules_raw), "schedule_sha256": sha(schedules_raw),
                   "entropy_log_sha256": sha((output / "ENTROPY.jsonl").read_bytes()),
                   "policy_or_DP_calls": 0, "parameter_fits": 0, "finished_unix_ns": time.time_ns()}
        synced_new(output / "DRAW_COMPLETE.json", encoded(receipt) + b"\n")
        sync_directory(output)
        return receipt
    except BaseException as error:
        failure = {"schema": "hepta-fit53-new-schedule-draw-failed-v1", "error": type(error).__name__ + ": " + str(error),
                   "entropy_requests": requests, "accepted_partial_count": len(accepted),
                   "partial_schedule_records": accepted, "do_not_redraw_or_replace": True}
        synced_new(output / "DRAW_FAILED.json", encoded(failure) + b"\n")
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("check-design", "draw"))
    parser.add_argument("--design-root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--execution-freeze", type=Path)
    parser.add_argument("--expected-execution-freeze-sha256")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.command == "check-design":
        result = check_design(args.design_root.resolve(strict=True))
    else:
        if not args.execution_freeze or not args.expected_execution_freeze_sha256 or not args.output:
            parser.error("draw requires all three execution-freeze/hash/output arguments")
        result = draw(args.design_root.resolve(strict=True), args.execution_freeze,
                      args.expected_execution_freeze_sha256, args.output)
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
