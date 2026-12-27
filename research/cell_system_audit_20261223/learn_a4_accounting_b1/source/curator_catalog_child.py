"""A separate curator process reads label identities, never learner features."""
import argparse
import os
import pathlib
import sys
import time


def main():
    if sys.flags.optimize or not sys.flags.isolated or not sys.dont_write_bytecode:
        raise RuntimeError("original isolated curator child")
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--input-sha256", required=True)
    args = parser.parse_args()
    source_root = pathlib.Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(source_root / "source"))
    from bindings import require, pin, pinned, decode, put_json
    from science_gate import admit_study, admit_sources
    from prospective_start import _process
    original = pin(args.input, 65536)
    require(original["sha256"] == args.input_sha256, "original curator dispatch bytes")
    packet = decode(pinned(original, 65536))
    require(packet["schema"] == "hepta.learn.har.a4-curator-child-input.b1"
            and packet["attempt"] == 1 and pathlib.Path(packet["source_root"]) == source_root
            and packet["reader_calls"] == packet["native_calls"] == packet["training_updates"] == 0,
            "one actual fixed-scope curator dispatch")
    deadline = packet["original_deadline_ns"]
    require(type(deadline) is int and time.monotonic_ns() < deadline, "original curator deadline")
    config = admit_study(packet["execution_inputs"], packet["study_go"], source_root)
    require(packet["curator_go"] == config["curator_catalog_request"]["go"]
            and packet["output"] == config["curator_catalog_request"]["output"],
            "same original authorized curator subtask")
    owner = packet["original_controller"]
    boot = pathlib.Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    parent = _process(os.getppid(), boot)
    require(parent["pid"] == owner["controller"]["pid"]
            and parent["identity"] == owner["controller"]["identity"]
            and parent["parent_pid"] == owner["controller"]["parent_pid"]
            and boot == owner["boot_id"]
            and os.readlink("/proc/self/ns/time") == owner["controller"]["time_namespace"],
            "actual original parent and clock, not a detached replay")
    cgroups = [r[3:] for r in pathlib.Path("/proc/self/cgroup").read_text().splitlines()
               if r.startswith("0::")]
    require(len(cgroups) == 1 and "/sys/fs/cgroup" + cgroups[0] == owner["cgroup"],
            "curator cost remains inside the original accounted cgroup")
    go = decode(pinned(packet["curator_go"], 65536))
    require(go["source_manifest_sha256"] == config["source_manifest"]["sha256"]
            and go["maximum_active_ns"] == 60_000_000_000,
            "source-bound independent curator GO, bound into the actual study GO")
    from reference_loader import load_references
    from curator_catalog import create
    references = load_references(source_root / "references")
    catalog = create(pathlib.Path(packet["output"]),
        curator_result_pin=config["curator_result"],
        original_curator_go_pin=packet["curator_go"], references=references)
    admit_sources(source_root, config["source_manifest"])
    require(time.monotonic_ns() < deadline, "original curator deadline after catalog retention")
    put_json(pathlib.Path(packet["output"]).parent / "CURATOR_RESULT.json", {
        "schema": "hepta.learn.har.a4-curator-child-result.b1", "status": "COMPLETE",
        "original_input": original, "curator_go": packet["curator_go"],
        "catalog": catalog, "reader_calls": 0, "native_calls": 0, "training_updates": 0,
        "independent_curator_label_roles": ["V1", "V2", "E"],
        "learner_E_release": False, "parent_shared_interval_accounts_actual_whole_child": True,
    }, 65536)
    require(time.monotonic_ns() < deadline, "original curator deadline after final child write")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
