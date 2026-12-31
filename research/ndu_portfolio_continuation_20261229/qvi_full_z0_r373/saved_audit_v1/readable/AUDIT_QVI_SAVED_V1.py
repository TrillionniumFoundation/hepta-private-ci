"""SOURCE_ONLY independent saved-data audit. No model/native/solver entry exists."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time

RUNTIME_NAMES = ("AUDIT_QVI_SAVED_V1.py", "qvi_saved_io.py", "qvi_saved_words.py",
                 "qvi_saved_receipts.py", "BINDINGS.json")
BOOT_CLEANUP = []
BOOT_OBJECTS = []


def require(ok, message):
    if not ok:
        raise ValueError(message)


def byte_pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def identity(st):
    return [getattr(st, k) for k in ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid",
            "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")]


def pairs(rows):
    result = {}
    for key, value in rows:
        require(key not in result, "duplicate source-freeze key")
        result[key] = value
    return result


def bootstrap_read(path, cap):
    fd, primary = None, None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_size <= cap, "bounded source original")
        parts, total = [], 0
        while True:
            part = os.read(fd, min(65536, cap + 1 - total))
            if not part:
                break
            total += len(part)
            require(total <= cap, "source input cap")
            parts.append(part)
        raw = b"".join(parts)
        require(identity(before) == identity(os.fstat(fd)) == identity(os.lstat(path)),
                "source stable same-fd and path")
        return raw, {"pin": byte_pin(raw), "metadata": identity(before)}
    except BaseException as error:
        primary = error
        BOOT_OBJECTS.append(error)
        raise
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as error:
                BOOT_OBJECTS.append(error)
                BOOT_CLEANUP.append({"type": type(error).__name__, "stage": "source_close"})
                if primary is None:
                    raise


def load_verified(freeze_path, freeze_sha):
    root = Path(__file__).absolute().parent
    require(freeze_path.absolute().parent == root and freeze_path.name == "SOURCE_FREEZE.json",
            "source freeze is next to this auditor")
    freeze_raw, freeze_id = bootstrap_read(freeze_path, 65536)
    require(byte_pin(freeze_raw)["sha256"] == freeze_sha, "trusted complete source freeze")
    freeze = json.loads(freeze_raw, object_pairs_hook=pairs)
    require(freeze["schema"] == "hepta.qvi.full-z0.saved-audit-source-freeze.v1"
            and [row["name"] for row in freeze["files"]] == list(RUNTIME_NAMES), "five frozen runtime files")
    bodies, identities = {}, {"SOURCE_FREEZE.json": freeze_id}
    for row in freeze["files"]:
        raw, observed = bootstrap_read(root / row["name"], 262144)
        require(byte_pin(raw) == {"bytes": row["bytes"], "sha256": row["sha256"]},
                "auditor source exact bytes")
        bodies[row["name"]] = raw
        identities[row["name"]] = observed
    require(not BOOT_CLEANUP, "source read cleanup")
    modules = {}
    for name in ("qvi_saved_io.py", "qvi_saved_words.py", "qvi_saved_receipts.py"):
        namespace = {"__name__": "independent_" + name[:-3], "__file__": str(root / name)}
        exec(compile(bodies[name], str(root / name), "exec"), namespace)
        modules[name] = namespace
    return modules, bodies, identities, freeze_raw


def run(args):
    started = time.monotonic()
    modules, sources, source_before, freeze_raw = load_verified(args.source_freeze, args.freeze_sha256)
    api = modules["qvi_saved_io.py"]
    errors, work = api["Errors"](), None
    work = api["Work"](errors)
    pin, decode, encode, need = api["pin"], api["decode"], api["encode"], api["need"]
    binding = decode(sources["BINDINGS.json"])
    output = args.output.absolute()
    output.mkdir(mode=0o700, exist_ok=False)
    result = {"schema": "hepta.qvi.full-z0.independent-saved-audit.v1",
              "source_only_parent": True, "complete": False,
              "original_science_not_replayed": True, "native_model_root_solver_calls": 0,
              "source_before": source_before, "input_before": [], "input_after": [],
              "receipt_checks": [], "word_audit": None, "external_receipt_pins": [],
              "provider_status": "requires separate review of pinned normal provider originals",
              "ancestor_security_scope": "owned static local staging; leaf NOFOLLOW and same-fd checks"}
    observations, source_after = [], {}
    manifest_raw, artifacts, members, private = None, {}, {}, {}

    def read_bound(path, wanted, cap, label):
        observations.append({"path": str(path), "wanted": wanted, "cap": cap, "stage": label})
        raw, row = work.read(path, cap, label)
        result["input_before"].append(row)
        need(pin(raw) == wanted, "input exact identity:" + label)
        return raw

    try:
        need(sys.flags.isolated == 1 and sys.flags.no_site == 1 and sys.dont_write_bytecode,
             "auditor uses -I -S -B")
        manifest_raw, row = work.read(args.manifest, 262144, "root_bound_manifest")
        result["input_before"].append(row)
        need(pin(manifest_raw)["sha256"] == args.manifest_sha256, "trusted actual input manifest")
        observations.append({"path": str(args.manifest), "wanted": pin(manifest_raw),
                             "cap": 262144, "stage": "root_bound_manifest"})
        manifest = decode(manifest_raw)
        need(manifest["schema"] == "hepta.qvi.full-z0.saved-audit-manifest.v1"
             and [row["name"] for row in manifest["artifacts"]] == binding["artifacts"],
             "eleven actual artifacts in frozen order")
        need(set(manifest) == {"schema", "artifacts", "private_archive", "external_receipts"},
             "explicit actual manifest fields")
        need(len(manifest["external_receipts"]) <= 8
             and sum(row["bytes"] for row in manifest["external_receipts"]) <= 8 * (1 << 20),
             "bounded external evidence files/bytes")
        names = set(binding["artifacts"])
        all_rows = manifest["artifacts"] + manifest["external_receipts"]
        for row in all_rows:
            need(set(row) == {"name", "bytes", "sha256"} and type(row["bytes"]) is int
                 and 0 <= row["bytes"] <= 4 * (1 << 20)
                 and type(row["sha256"]) is str and len(row["sha256"]) == 64
                 and all(c in "0123456789abcdef" for c in row["sha256"]), "actual original descriptor")
            api["basename"](row["name"])
        for row in manifest["external_receipts"]:
            need(row["name"] not in names, "unique external original")
            names.add(row["name"])
        for row in manifest["artifacts"]:
            wanted = {"bytes": row["bytes"], "sha256": row["sha256"]}
            cap = (4 * (1 << 20) if row["name"].endswith(".zipchunk") else
                   (1 << 20) if row["name"] == "QVI_Z0_OWNER.json" else
                   65536 if row["name"] == "QVI_Z0_BUILD.json" else 65537)
            need(row["bytes"] <= cap, "original per-artifact hard bound")
            artifacts[row["name"]] = read_bound(args.inputs / row["name"], wanted, cap,
                                                "artifact:" + row["name"])
        for row in manifest["external_receipts"]:
            wanted = {"bytes": row["bytes"], "sha256": row["sha256"]}
            read_bound(args.inputs / row["name"], wanted, 4 * (1 << 20), "external:" + row["name"])
            result["external_receipt_pins"].append(row)
        joined = b"".join(artifacts[name] for name in binding["artifacts"][:7])
        need(len(joined) <= 28 * (1 << 20) and pin(joined) == manifest["private_archive"],
             "ordered seven-part whole archive identity")
        owner = decode(artifacts["QVI_Z0_OWNER.json"])
        need(owner["archive"]["zip"] == pin(joined), "original owner whole archive identity")
        members = api["zip_members"](joined, binding["archive_names"], work, errors)
        index = decode(members["ARCHIVE_INDEX.json"])
        wanted_index = [{"name": name, **pin(members[name])} for name in binding["archive_names"][:-1]]
        need(index["schema"] == "hepta.qvi.full-z0.private-archive-index.v1"
             and index["members"] == wanted_index
             and index["original_bytes_without_index"] == sum(len(members[name]) for name in binding["archive_names"][:-1]),
             "complete original archive index")
        need(owner["archive"]["members"] == len(members)
             and owner["archive"]["original_bytes"] == sum(map(len, members.values())),
             "complete archive byte/member accounting")
        container = members["private/" + binding["input_name"]]
        need(pin(container) == binding["input_container"], "original private container bytes")
        private = api["zip_members"](container, tuple(binding["input_members"]), work, errors,
                                      stored=False, ordered=False)
        result["receipt_audit"] = modules["qvi_saved_receipts.py"]["audit_receipts"](
            artifacts, members, private, binding, api, result["receipt_checks"])
        result["word_audit"] = {}
        modules["qvi_saved_words.py"]["audit"](
            [members["native/GROUP_%02d.words" % i] for i in range(12)],
            private["inputs/FIXED_INPUTS.bin"], private["inputs/BASE_AFTER.hcsnq"], result["word_audit"])
        need(result["word_audit"]["failures"] == 0, "saved exact-word relation failures")
        result["archive_pin"] = pin(joined)
        result["archive_originals"] = wanted_index
        result["complete"] = True
    except BaseException as error:
        errors.record("saved_audit", error)
    finally:
        for original in observations:
            try:
                raw, row = work.read(Path(original["path"]), original["cap"], "after:" + original["stage"])
                result["input_after"].append(row)
                need(pin(raw) == original["wanted"], "original changed after saved audit")
                first = next((r for r in result["input_before"]
                              if r["path"] == original["path"] and r["stage"] == original["stage"]), None)
                need(first is not None and row["before"] == first["before"],
                     "original metadata changed after saved audit")
            except BaseException as error:
                errors.record("input_after:" + original["stage"], error)
        for name, before in source_before.items():
            try:
                raw, row = work.read(Path(__file__).absolute().parent / name, 262144, "source_after:" + name)
                source_after[name] = {"pin": pin(raw), "metadata": row["before"]}
                need(source_after[name] == before, "auditor source unchanged")
            except BaseException as error:
                errors.record("source_after:" + name, error)
    result["source_after"] = source_after
    result["errors"] = errors.snapshot()
    result["complete"] = result["complete"] and errors.ok()
    result["all_requested_saved_checks_passed"] = result["complete"]
    result["all_original_temporal_checks_independently_replayed"] = False
    result["read_bytes_before_output"] = work.read_bytes
    result["elapsed_before_output_seconds"] = time.monotonic() - started
    output_pins = {}
    for name, raw in (("SOURCE_FREEZE.original.json", freeze_raw),
                      ("MANIFEST.original.json", manifest_raw),
                      ("RESULT.json", encode(result))):
        if raw is None:
            continue
        try:
            output_pins[name] = work.write(output / name, raw)
        except BaseException as error:
            errors.record("audit_output:" + name, error)
    final = {"schema": "hepta.qvi.full-z0.independent-saved-audit-final.v1",
             "accepted": result["complete"] and errors.ok(), "outputs": output_pins,
             "errors": errors.snapshot(), "new_native_model_root_solver_calls": 0,
             "final_stdout_status": "requires external capture and successful exit"}
    final_pin = None
    try:
        final_raw = encode(final)
        need(len(final_raw) <= 65536, "audit final receipt bound")
        final_pin = work.write(output / "FINAL.json", final_raw, final=True)
    except BaseException as error:
        errors.record("final_receipt", error)
    last = {"schema": "hepta.qvi.full-z0.independent-saved-audit-stream.v1",
            "accepted": result["complete"] and errors.ok() and final_pin is not None,
            "final": final_pin, "outputs": output_pins, "errors": errors.snapshot(),
            "physical_read_bytes": work.read_bytes, "physical_write_bytes": work.write_bytes}
    try:
        raw = encode(last)
        need(len(raw) <= 65536 and sys.stdout.buffer.write(raw) == len(raw), "audit final stdout complete")
        sys.stdout.buffer.flush()
    except BaseException as error:
        errors.record("final_stdout", error)
        try:
            sys.stderr.buffer.write(encode({"accepted": False, "errors": errors.snapshot()})[:65536])
            sys.stderr.buffer.flush()
        except BaseException:
            pass
        return 1
    return 0 if last["accepted"] else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--source-freeze", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        return run(args)
    except BaseException as error:
        BOOT_OBJECTS.append(error)
        row = {"schema": "hepta.qvi.full-z0.saved-audit-bootstrap-failure.v1",
               "accepted": False, "primary_type": type(error).__name__, "cleanup": BOOT_CLEANUP}
        try:
            sys.stderr.buffer.write((json.dumps(row, sort_keys=True) + "\n").encode())
            sys.stderr.buffer.flush()
        except BaseException:
            pass
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
