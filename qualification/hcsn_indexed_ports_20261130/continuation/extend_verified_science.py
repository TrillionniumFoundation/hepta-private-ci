"""Continue one HCSN research journal after its previously registered investigator finishes.

Both the baseline and the final receipt refer to a complete accepted journal prefix.
Only the original investigator executes new scientific rounds.
"""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import select
import sys

LIVE = "strict-turn-tools-1130-v1"
PINS = {
    "repair_archive_offset_index.py": "a983444efc32bbfa0a33d7373c286721fa5c4e9d488f72701ff493b06b1f6689",
    "study_records.indexfix_candidate.py": "82805ba8208aef19e4e75c2f327923f4fe2f76b05bfa17bd583a11d8ab3e3c24",
    "check_archive_offset_regression.py": "f859da9d8f8cc6c69c021787e433958f9c00a306e74ab0cefe859f4b0c3c9cbf",
    "after_gate.py": "53e88c1857347806e748420a580e7ef680f0a698a43cd217cf8458fc87098168",
    "study_records.py": "55fa4b75a357413083708ad6ba83949a94f402e69d7d5f921fea5f01711f4221",
    "continue_study.py": "90403854f5050102139f3d54a232216450bc57de58e8343e7899d476b6a3ec98",
    "publish_rounds.py": "9d0ad4cdef078c6aa3d65d04228ce09fd8c6c95545358cd0879909273f2f0445",
}
REFERENCE_ROW = 45
REFERENCE_HASH = "e71c2ade452b6e8a489c4a512150389363cf09c369baa5a2ccc31640698810f8"
OBSERVED = datetime.fromisoformat("2026-11-30T13:50:22.151476+00:00")
DURATION_MS = 72_900_000


def load_helpers(area):
    directory = area / LIVE
    for name, digest in PINS.items():
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != digest:
            raise RuntimeError("previous live implementation changed: " + name)
    sys.path.insert(0, str(directory))
    # The original issued writer used one mutable ZipInfo for two different ZIP files.
    # Load the regression-tested correction without replacing files or live imports in prior writers.
    spec = importlib.util.spec_from_file_location("study_records", directory / "study_records.indexfix_candidate.py")
    corrected = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = corrected
    spec.loader.exec_module(corrected)
    import check_archive_offset_regression
    if check_archive_offset_regression.run(corrected, True):
        raise ValueError("legacy ZIP failure remains")
    import after_gate
    import study_records
    return after_gate, study_records


def wait_for_event(path, condition, registered):
    """Subscribe before checking. A file and directory are both EVFILT_VNODE subjects."""
    fd = os.open(path, os.O_RDONLY)
    try:
        with closing(select.kqueue()) as queue:
            event = select.kevent(fd, filter=select.KQ_FILTER_VNODE,
                                  flags=select.KQ_EV_ADD | select.KQ_EV_CLEAR,
                                  fflags=select.KQ_NOTE_WRITE | select.KQ_NOTE_DELETE |
                                  select.KQ_NOTE_RENAME)
            queue.control([event], 0, 0)
            print(json.dumps({"event": registered, "at": datetime.now(timezone.utc).isoformat()}), flush=True)
            while True:
                if not os.path.samestat(os.fstat(fd), path.stat()):
                    raise RuntimeError("original event source replaced: " + path.name)
                answer = condition()
                if answer is not None:
                    return answer
                queue.control(None, 1, None)
    finally:
        os.close(fd)


def turn_anchor(root, records):
    lines, rows = records.read_journal(root)
    if len(rows) < REFERENCE_ROW or records.sha(b"".join(lines[:REFERENCE_ROW])) != REFERENCE_HASH:
        raise RuntimeError("original 45-round published prefix differs")
    for i, row in enumerate(rows[REFERENCE_ROW:], REFERENCE_ROW + 1):
        if row["accepted"] and datetime.fromisoformat(row["when"]) >= OBSERVED:
            elapsed = sum(map(records.milliseconds, rows[:i]))
            # Verify the actual conclusion and all observed evidence at the new boundary.
            files = list(records.evidence(root, row))
            return {"round": i, "utc": row["when"], "accepted_ms": elapsed,
                    "index_prefix_sha256": records.sha(b"".join(lines[:i])),
                    "summary_sha256": row["summary_sha256"], "files": len(files),
                    "verified_bytes": sum(len(content) for _, content in files),
                    "target_ms": elapsed + DURATION_MS, "new_required_ms": DURATION_MS}
    return None


def verify_existing_packages(root, records):
    """Keep immutable historical archives and write a separately verifiable offset correction."""
    import repair_archive_offset_index
    from zipfile import BadZipFile

    area = root / "continuation-state"
    output = area / "after-81306b1f" / "archive-readbacks"
    output.mkdir(parents=True, exist_ok=True)
    for bundle in sorted((area / "rounds").iterdir()):
        if not bundle.name.isdigit():
            continue
        receipt = output / (bundle.name + ".json")
        if receipt.exists():
            continue
        manifest = json.loads((bundle / "manifest.json").read_text())
        records.repository_payload(bundle)
        public = [entry for entry in manifest["files"] if entry["in_repository_capsule"]]
        records.verify_archived_members(bundle / "reproduction.zip", public)
        full = bundle / "evidence.zip"
        if records.sha(full.read_bytes()) != manifest["full_package_sha256"]:
            raise ValueError("archive body differs from published manifest")
        fixed = output / (bundle.name + ".corrected.zip")
        changes = 0
        try:
            records.verify_archived_members(full, manifest["files"])
            checked_sha = manifest["full_package_sha256"]
        except (BadZipFile, ValueError):
            raw, details = repair_archive_offset_index.repair(full.read_bytes(), manifest)
            checked_sha = records.sha(raw)
            changes = details["patched_central_offset_fields"]
            if not fixed.exists():
                tmp = fixed.with_suffix(".partial")
                tmp.write_bytes(raw)
                tmp.replace(fixed)
            if records.sha(fixed.read_bytes()) != checked_sha:
                raise ValueError("different existing correction")
            records.verify_archived_members(fixed, manifest["files"])
        result = {"round": int(bundle.name), "verified_full_members": len(manifest["files"]),
                  "verified_public_members": len(public), "source_sha256": manifest["full_package_sha256"],
                  "checked_sha256": checked_sha, "patched_central_offsets": changes,
                  "public_sha256": manifest["capsule_sha256"]}
        from continue_study import write_once
        write_once(receipt, result)
        print(json.dumps(result), flush=True)


def main(root, action):
    root = root.resolve(strict=True)
    area = root / "continuation-state"
    private = area / "after-81306b1f"
    private.mkdir(mode=0o700, exist_ok=True)
    previous, records = load_helpers(area)
    original = root / "supervise.py"
    if records.sha(original.read_bytes()) != records.SUPERVISOR_SHA:
        raise ValueError("original scientific investigator differs")
    with (private / (action + ".lock")).open("a") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if action == "archive":
            verify_existing_packages(root, records)
        anchor = wait_for_event(root / "session-index.jsonl", lambda: turn_anchor(root, records),
                                "registered_next_accepted_research_round")
        previous.write_once(private / ("anchor-" + action + ".json"), anchor)
        print(json.dumps({"event": "anchor_verified", **anchor}), flush=True)

        def get_previous():
            target = area / "strict-turn-verified.json"
            return json.loads(target.read_text()) if target.exists() else None

        if action == "archive":
            # Prior rounds continue to be published through their original exclusive owner.
            # Verify the historical full evidence as soon as each newly packaged round is visible.
            with closing(select.kqueue()) as queue:
                descriptors = [os.open(path, os.O_RDONLY) for path in (area, area / "rounds")]
                try:
                    events = [select.kevent(fd, filter=select.KQ_FILTER_VNODE,
                              flags=select.KQ_EV_ADD | select.KQ_EV_CLEAR,
                              fflags=select.KQ_NOTE_WRITE) for fd in descriptors]
                    queue.control(events, 0, 0)
                    print(json.dumps({"event": "registered_original_round_archive_readback"}), flush=True)
                    while True:
                        verify_existing_packages(root, records)
                        old = get_previous()
                        if old is not None:
                            break
                        queue.control(None, 2, None)
                finally:
                    for fd in descriptors:
                        os.close(fd)
        else:
            old = wait_for_event(area, get_previous, "registered_predecessor_scientific_receipt")
        target = anchor["target_ms"]

        def exact_receipt(root, lines, rows):
            if (records.sha(b"".join(lines[:anchor["round"]])) != anchor["index_prefix_sha256"]
                    or sum(map(records.milliseconds, rows[:anchor["round"]])) != anchor["accepted_ms"]):
                raise ValueError("anchored research journal changed")
            gate = records.verified_gate(root, lines, rows, target)
            if gate is None:
                return None
            return {"anchor": anchor, "verification": gate,
                    "net_accepted_ms": gate["accepted_ms"] - anchor["accepted_ms"]}

        lines, rows = records.read_journal(root)
        if previous.receipt(root, lines, rows) != old:
            raise RuntimeError("preceding duration receipt failed full evidence readback")
        if action == "archive":
            previous.archive(root, extra_gate=("after-81306b1f-72900", target, exact_receipt),
                             blocking_lock=True)
            verify_existing_packages(root, records)
            return
        with (root / "session-index.jsonl").open("rb") as stream:
            # The previous scientist holds this same lock through its final journal write.
            fcntl.flock(stream, fcntl.LOCK_EX)
            lines, rows = records.read_journal(root)
            result = exact_receipt(root, lines, rows)
            if result is None:
                if (root / "rounds" / f"{len(rows)+1:04d}").exists():
                    raise RuntimeError("unindexed round present; preserve it for recovery")
                os.environ["TMPDIR"] = str(root / "runtime-storage" / "tmp")
                os.environ["PATH"] = "/opt/homebrew/bin:" + os.environ.get("PATH", "/usr/bin:/bin")
                spec = importlib.util.spec_from_file_location("original_hcsn_science", original)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                if module.ROOT.resolve() != root or module.SECONDS * 1000 != records.ORIGINAL_MS:
                    raise RuntimeError("original investigator identity or budget changed")
                module.SECONDS = target / 1000
                print(json.dumps({"event": "original_scientist_handed_off", "next_round": len(rows)+1,
                                  "target_ms": target}), flush=True)
                code = module.run()
                lines, rows = records.read_journal(root)
                result = exact_receipt(root, lines, rows)
                if code or result is None:
                    raise RuntimeError("scientific worker stopped before its new exact gate")
            previous.write_once(private / "verified.json", result)
            print(json.dumps({"event": "new_duration_verified", **result}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("action", choices=["science", "archive"])
    args = parser.parse_args()
    main(args.root, args.action)
