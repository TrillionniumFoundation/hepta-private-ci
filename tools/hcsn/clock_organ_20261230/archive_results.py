"""Post-run archival only: preserve failed bytes and recovery records; never import a model."""
from pathlib import Path
import argparse
import datetime
import gzip
import hashlib
import json


def sha(data):
    return hashlib.sha256(data).hexdigest()


def metadata(data):
    return dict(bytes=len(data), sha256=sha(data))


def write_json(path, obj):
    with path.open("x") as stream:
        stream.write(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)+"\n")


def inspect_jsonl(data):
    report = dict(complete_rows=0, observed_events=0, recorded_forward_calls=0, bad_lines=[])
    for index, line in enumerate(data.splitlines(), 1):
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            detail = dict(line=index, bytes=len(line), sha256=sha(line), error=str(exc),
                          prefix=line[:220].decode(), tail=line[-220:].decode())
            text = line.decode()
            for name in ("pair", "mirror", "terminal"):
                key = '"'+name+'":'
                at = text.find(key)
                if at >= 0:
                    try:
                        value, end = json.JSONDecoder().raw_decode(text, at+len(key))
                        detail[name] = (dict(actual_forward_calls=value["actual_forward_calls"])
                                        if name == "terminal" else value)
                        detail[name+"_end_offset"] = end
                    except (json.JSONDecodeError, KeyError):
                        pass
            report["bad_lines"].append(detail)
            continue
        report["complete_rows"] += 1
        report["observed_events"] += len(row["observations"])
        report["recorded_forward_calls"] += row["result"]["terminal"]["actual_forward_calls"]
    return report


def archive(failed, recovery, destination):
    failed, recovery, destination = map(Path, (failed, recovery, destination))
    assert failed.resolve() != recovery.resolve()
    qualification = json.loads((recovery/"QUALIFICATION.json").read_text())
    assert qualification["episodes"] == 768 and all(qualification["checks"].values())
    destination.mkdir(parents=True, exist_ok=False)
    mapping, files, prefix_checks, failure_records = [], {}, [], []

    def store(name, data, compressed=False):
        payload = gzip.compress(data, compresslevel=6, mtime=0) if compressed else data
        path = destination/name
        if path.exists():
            assert path.read_bytes() == payload
        else:
            with path.open("xb") as stream:
                stream.write(payload)
        assert (gzip.decompress(path.read_bytes()) if compressed else path.read_bytes()) == data
        files[name] = dict(path=name, **metadata(payload), encoding="gzip" if compressed else "identity")
        return name

    for path in sorted(recovery.iterdir()):
        assert path.is_file()
        data = path.read_bytes()
        is_episode = path.name.startswith("EPISODES_") and path.suffix == ".jsonl"
        name = store(path.name+(".gz" if is_episode else ""), data, is_episode)
        entry = dict(run="recovery", logical_path=path.name, archive_path=name,
                     uncompressed=metadata(data))
        if is_episode:
            summary = inspect_jsonl(data)
            assert summary["complete_rows"] == 32 and not summary["bad_lines"]
            entry["jsonl"] = summary
        mapping.append(entry)

    for path in sorted(failed.glob("EPISODES_*.jsonl")):
        old, new = path.read_bytes(), (recovery/path.name).read_bytes()
        exact, prefix = old == new, new.startswith(old)
        assert prefix
        name = path.name+".gz" if exact else store("FAILED_"+path.name+".gz", old, True)
        summary = inspect_jsonl(old)
        entry = dict(run="first_failed", logical_path=path.name, archive_path=name,
                     uncompressed=metadata(old), jsonl=summary, reuses_recovery_archive=exact)
        mapping.append(entry)
        failure_records.append(dict(path=path.name, **metadata(old), **summary))
        prefix_checks.append(dict(path=path.name, failed=metadata(old), recovery=metadata(new),
                                  exact_file_equality=exact, entire_failed_bytes_match_prefix=prefix))

    for label, directory in (("FAILED", failed), ("RECOVERY", recovery)):
        for suffix, out in (("execution.jsonl", "EXECUTION.jsonl"),
                            ("stdout.log", "STDOUT.log"), ("stderr.log", "STDERR.log")):
            path = directory.parent/(directory.name+"."+suffix)
            data = path.read_bytes()
            name = store(label+"_"+out, data)
            mapping.append(dict(run=label.lower(), logical_path=path.name, archive_path=name,
                                uncompressed=metadata(data)))
    relocation = failed.parent/"FAILED_RUN_RELOCATION.json"
    store(relocation.name, relocation.read_bytes())

    complete = sum(x["complete_rows"] for x in failure_records)
    recorded = sum(x["recorded_forward_calls"] for x in failure_records)
    bad = [b for x in failure_records for b in x["bad_lines"]]
    assert complete == 664 and len(bad) == 1 and bad[0]["terminal"]["actual_forward_calls"] == 66
    lower = recorded+bad[0]["terminal"]["actual_forward_calls"]
    # Preserve a conservative extra-episode allowance for the failed buffered write.
    upper = lower+66
    execution = (failed.parent/(failed.name+".execution.jsonl")).read_bytes()
    parsed_execution, incomplete_execution = [], []
    for number, line in enumerate(execution.splitlines(), 1):
        try:
            parsed_execution.append(json.loads(line))
        except json.JSONDecodeError as exc:
            incomplete_execution.append(dict(line=number, bytes=len(line), sha256=sha(line),
                                             error=str(exc), prefix=line[:180].decode()))
    inventory = dict(schema="hepta.hcsn.clock-first-run-failure.v1", failure="ENOSPC at episode stream.write",
        complete_episodes=complete, complete_observed_events=sum(x["observed_events"] for x in failure_records),
        fully_persisted_episode_forward_calls=recorded, partial_row_terminal_forward_calls=66,
        actual_forward_calls_lower_bound=lower, actual_forward_calls_conservative_upper_bound=upper,
        bound_explanation="664 complete rows plus one complete terminal object prove the lower bound; allow one additional N32 episode for buffered-write timing. No exact final process counter is reconstructed.",
        cold_consumer_executed=False, qualification_written=False, files=failure_records,
        complete_execution_lines=parsed_execution, incomplete_execution_lines=incomplete_execution,
        exit_code_evidence="Unfinished second execution line explicitly contains exit_code 1 and elapsed_seconds 87.88281163600004; it is retained as invalid JSONL, not repaired.")
    prefix_report = dict(schema="hepta.hcsn.clock-recovery-prefix-check.v1",
        exact_file_matches=sum(x["exact_file_equality"] for x in prefix_checks),
        all_failed_bytes_match=True, files=prefix_checks, additional_model_forward_calls=0)
    for name, obj in (("FAILURE_INVENTORY.json", inventory), ("RECOVERY_PREFIX_CHECK.json", prefix_report)):
        store(name, (json.dumps(obj, ensure_ascii=False, indent=2)+"\n").encode())
    index = dict(schema="hepta.hcsn.clock-artifacts-index.v1",
        created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        protocol_commit=qualification["protocol_commit"], artifact_commit=qualification["artifact_commit"],
        raw_failed_directory=str(failed), raw_recovery_directory=str(recovery),
        archive_script_sha256=sha(Path(__file__).read_bytes()), additional_model_forward_calls=0,
        recovery_forward_calls=qualification["all_model_forward_calls"],
        failed_forward_calls_bounds=[lower, upper],
        combined_execution_forward_calls_bounds=[lower+qualification["all_model_forward_calls"],
                                                 upper+qualification["all_model_forward_calls"]],
        failed_full_files_reuse_recovery_gzip=True,
        index_self_hash_excluded_to_avoid_circular_identity=True,
        files=list(files.values()), logical_raw_files=mapping)
    write_json(destination/"INDEX.json", index)
    print(json.dumps(dict(destination=str(destination), files=len(list(destination.iterdir())),
        bytes=sum(p.stat().st_size for p in destination.iterdir()),
        failed_forward_calls_bounds=[lower, upper], recovery_forward_calls=qualification["all_model_forward_calls"],
        exact_failed_files=prefix_report["exact_file_matches"], all_failed_prefixes_match=True), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--failed", required=True, type=Path)
    parser.add_argument("--recovery", required=True, type=Path)
    parser.add_argument("--destination", required=True, type=Path)
    arguments = parser.parse_args()
    archive(arguments.failed, arguments.recovery, arguments.destination)
