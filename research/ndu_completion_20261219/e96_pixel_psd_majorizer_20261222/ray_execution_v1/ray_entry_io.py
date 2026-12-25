"""Bounded ray source/metadata helpers; original Book and exclusive writer retained."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys
import types
from e96_qual_owner_io import need


def failure(error):
    return dict(type=type(error).__name__, message=str(error))


def public_H(value):
    keys = {"job_id", "request_digest", "exit_code", "complete", "durable",
            "terminal_confirmed", "stdout_eof", "stderr_eof"}
    need(type(value) is dict and set(value) == keys and type(value["job_id"]) is str and value["job_id"]
         and type(value["request_digest"]) is str and len(value["request_digest"]) == 64
         and all(c in "0123456789abcdef" for c in value["request_digest"])
         and type(value["exit_code"]) is int and value["exit_code"] == 0
         and all(value[k] is True for k in keys-{"job_id", "request_digest", "exit_code"}),
         "complete_actual_zero_H_public_receipt")
    return value


def publication(value, source_pin):
    need(type(value) is dict and set(value) == {"observed_commit", "ref_update_succeeded",
             "normal_ref_full_content_and_blob_equal", "source_manifest_sha256"}
         and type(value["observed_commit"]) is str and len(value["observed_commit"]) == 40
         and all(c in "0123456789abcdef" for c in value["observed_commit"])
         and value["ref_update_succeeded"] is True
         and value["normal_ref_full_content_and_blob_equal"] is True
         and value["source_manifest_sha256"] == source_pin["sha256"], "real_connector_publication_receipt")


class Metadata:
    def __init__(self):
        self.reserved, self.events = 0, []

    def write(self, path, value):
        raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
        need(self.reserved+len(raw) <= 8 << 20, "all_entry_metadata_reservations_8MiB")
        self.reserved += len(raw)
        event = dict(path=str(path), reserved_bytes=len(raw), written_bytes=0, complete=False)
        self.events.append(event)
        stream = primary = None
        try:
            stream = path.open("xb")
            count = stream.write(raw)
            event["written_bytes"] = count
            need(count == len(raw), "complete_metadata_write")
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException as error:
            primary = error
            event["failure"] = failure(error)
            raise
        finally:
            if stream is not None:
                event["close_attempted"] = True
                try:
                    stream.close()
                    event["close_returned"] = True
                except BaseException as error:
                    event["close_failure"] = failure(error)
                    if primary is not None:
                        primary.add_note(str(error))
                    else:
                        raise
        observed = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        event.update(complete=True, **observed)
        return observed


def source_pass(book, root, own, own_pin, dependencies, bodies=()):
    expected = {str(root/"SOURCE_MANIFEST.json"): own_pin}
    for name, pin in own["files"].items():
        relative = PurePosixPath(name)
        need(not relative.is_absolute() and len(relative.parts) == 1 and name not in (".", "..", "SOURCE_MANIFEST.json"),
             "fixed_flat_business_source_member")
        expected[str(root/name)] = {k: pin[k] for k in ("bytes", "sha256")}
    for path, pin in dependencies["files"].items():
        need(path not in expected or expected[path] == pin, "consistent_external_source_pin")
        expected[path] = pin
    need(len(expected) <= 96 and sum(v["bytes"] for v in expected.values()) <= 2 << 20,
         "bounded_declared_source_closure")
    observed, raws = {}, {}
    for path in sorted(expected):
        if path in bodies:
            raw, value = book.read(Path(path), expected[path], 1 << 20, True)
            raws[path] = raw
        else:
            value = book.read(Path(path), expected[path], 1 << 20)
        observed[path] = value
    return observed, raws


def load_module(name, path, raw):
    need(name not in sys.modules and Path(path).is_absolute(), "one_fixed_module_load")
    module = types.ModuleType(name)
    module.__file__ = path
    module.__package__ = ""
    sys.modules[name] = module
    exec(compile(raw, path, "exec"), module.__dict__)
    return module


def inventory(root, checkpoint):
    need(root.is_absolute() and root.resolve(strict=True) == root, "ordinary_flat_output")
    answer, total = {}, 0
    before = root.lstat()
    with os.scandir(root) as entries:
        for entry in entries:
            checkpoint()
            info = entry.stat(follow_symlinks=False)
            need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and not entry.is_symlink(),
                 "ordinary_output_file_without_subdirectories")
            answer[entry.name] = info.st_size
            total += info.st_size
            need(len(answer) <= 96 and total <= 192 << 20, "complete_final_output_96_files_192MiB")
    after = root.lstat()
    need(all(getattr(before, k) == getattr(after, k) for k in
             ("st_dev", "st_ino", "st_mode", "st_mtime_ns", "st_ctime_ns")),
         "stable_final_directory_inventory")
    checkpoint()
    return dict(files=answer, count=len(answer), bytes=total)
