"""Mirror declared artifacts into an existing provider work directory.

This adapter wraps publish, never edits PreparedExports.owned, and never uses
hard links or symlinks. Both parents must remain exclusive and stable.
"""
import hashlib
import math
import os
from pathlib import Path
import shutil
import tempfile
import time

import priority_common as c
import priority_writer as writer


class CopyMirror:
    def __init__(self, prepared, work, *, deadline):
        c.need(type(prepared) is writer.PreparedExports and not prepared.used,
               "unused exact PreparedExports required")
        c.need(type(deadline) in (int, float) and math.isfinite(deadline)
               and deadline > time.monotonic(), "finite mirror deadline required")
        self.prepared, self.budget, self.deadline = prepared, prepared.budget, deadline
        self.work = c.root_path(work)
        c.need(self.work != prepared.directory and self.work != prepared.staging,
               "provider work must differ from private export/staging")
        self.work_inode = self._inode(self.work)
        self.owned, self.expected, self.source_stats = {}, {}, {}
        self.failures, self.cleanup_failed, self.installed = [], False, False
        self.io = dict(source_hash_read_bytes=0, source_copy_read_bytes=0,
                       temporary_write_bytes=0, temporary_verify_read_bytes=0,
                       initial_write_bytes=0, final_private_read_bytes=0,
                       final_work_read_bytes=0, copies=0, unchanged=0,
                       largest_mirror_temporary_bytes=0)
        self.maximum_item = max(self.budget.cap(n) for n in c.NAMES)
        self.logical_payload_envelope = 2*self.budget.total + 2*self.maximum_item
        free = shutil.disk_usage(self.work).free
        c.need(free >= self.logical_payload_envelope, "insufficient observed free space for logical payload envelope")
        self.initial_free_bytes = free
        for name in c.NAMES:
            c.need(not os.path.lexists(self.work/name), "provider artifact already exists")
        # Initialization is create-only. Failure prevents any science launch.
        for name in c.NAMES:
            self._guard()
            pair, raw = c.file_bytes(prepared.directory/name, self.budget.cap(name), keep=True)
            self.io["source_hash_read_bytes"] += len(raw)
            if name in c.PARTS:
                c.need(raw == c.EMPTY_ZIP, "initial part must be a valid empty ZIP")
            else:
                value = c.parse(raw)
                c.need(value.get("schema") == "hepta-transport-missing-v1"
                       and value.get("artifact") == name and value.get("complete") is False
                       and all(value.get(k) == v for k, v in prepared.identity.fields().items()),
                       "initial metadata must be the same typed placeholder")
            with (self.work/name).open("xb") as stream:
                stream.write(raw)
            self.io["initial_write_bytes"] += len(raw)
            actual = c.file_bytes(self.work/name, self.budget.cap(name))
            self.io["temporary_verify_read_bytes"] += actual["bytes"]
            c.need(actual == pair, "initial mirror byte mismatch")
            self.owned[name] = c.snapshot((self.work/name).stat())
            self.expected[name] = pair
            self.source_stats[name] = c.snapshot((prepared.directory/name).stat())
        self.initialized = True

    @staticmethod
    def _inode(path):
        value = path.stat()
        return value.st_dev, value.st_ino

    def _guard(self):
        c.need(not self.cleanup_failed, "previous mirror temporary cleanup failed")
        c.need(self._inode(self.work) == self.work_inode, "provider work directory changed")
        if time.monotonic() > self.deadline:
            raise TimeoutError("fixed mirror deadline exceeded")

    def _destination(self, name):
        c.need(name in c.NAMES and name in self.owned, "unowned mirror destination")
        path = self.work/name
        c.need(not path.is_symlink() and c.snapshot(path.stat()) == self.owned[name],
               "provider artifact ownership changed")
        c.need(path.stat().st_nlink == 1, "provider artifact must remain a private regular file")
        return path

    def update(self, name):
        self._guard()
        target = self._destination(name)
        private = self.prepared.directory/name
        c.need(c.snapshot(private.stat()) == self.prepared.owned[name], "private publication ownership changed")
        current = c.snapshot(private.stat())
        if current == self.source_stats[name]:
            self.io["unchanged"] += 1
            return
        pair = c.file_bytes(private, self.budget.cap(name))
        self.io["source_hash_read_bytes"] += pair["bytes"]
        if pair == self.expected[name]:
            self.source_stats[name] = current
            self.io["unchanged"] += 1
            return
        c.need(shutil.disk_usage(self.work).free >= pair["bytes"],
               "insufficient observed free space for mirror temporary")
        fd, temporary_name = tempfile.mkstemp(prefix=".priority-mirror-", dir=self.work)
        temporary = Path(temporary_name)
        self.io["largest_mirror_temporary_bytes"] = max(
            self.io["largest_mirror_temporary_bytes"], pair["bytes"])
        try:
            digest, written = hashlib.sha256(), 0
            with os.fdopen(fd, "wb") as destination:
                stream, before = c.open_regular(private, self.budget.cap(name))
                with stream:
                    while body := stream.read(c.CHUNK):
                        self._guard()
                        written += len(body)
                        c.need(written <= pair["bytes"], "private export grew while mirroring")
                        destination.write(body)
                        digest.update(body)
                        self.io["source_copy_read_bytes"] += len(body)
                        self.io["temporary_write_bytes"] += len(body)
                    c.unchanged(private, stream, before)
            c.need({"bytes": written, "sha256": digest.hexdigest()} == pair, "private copy SHA mismatch")
            actual = c.file_bytes(temporary, self.budget.cap(name))
            self.io["temporary_verify_read_bytes"] += actual["bytes"]
            c.need(actual == pair and temporary.stat().st_nlink == 1, "mirror temporary SHA/link mismatch")
            self._guard()
            self._destination(name)
            os.replace(temporary, target)
            self.owned[name] = c.snapshot(target.stat())
            self.expected[name] = pair
            self.source_stats[name] = c.snapshot(private.stat())
            self.io["copies"] += 1
        finally:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                self.cleanup_failed = True
                raise

    def install(self):
        c.need(self.initialized and not self.installed and not self.prepared.used, "mirror install state")
        original_publish = self.prepared.publish

        def publish(name, temporary):
            try:
                original_publish(name, temporary)
                self.update(name)
            except Exception as error:
                self.failures.append({"artifact": name, "type": type(error).__name__,
                                      "message": str(error)[:1000]})
                raise

        self.prepared.publish = publish
        self.installed = True

    def finish(self):
        """Read actual provider files, not merely the private delivery claim."""
        self._guard()
        rows = []
        for name in c.NAMES:
            self._guard()
            target = self._destination(name)
            private = self.prepared.directory/name
            c.need(c.snapshot(private.stat()) == self.prepared.owned[name], "private ownership at final audit")
            private_pair = c.file_bytes(private, self.budget.cap(name))
            work_pair = c.file_bytes(target, self.budget.cap(name))
            self.io["final_private_read_bytes"] += private_pair["bytes"]
            self.io["final_work_read_bytes"] += work_pair["bytes"]
            c.need(private_pair == work_pair == self.expected[name], "final private/work/expected SHA mismatch")
            rows.append({"artifact": name, **work_pair})
        size = sum(row["bytes"] for row in rows)
        outer = self.budget.stdout + self.budget.stderr + self.budget.optional_provider_manifest
        c.need(size + outer <= self.budget.total, "provider output plus outer reservation exceeds cap")
        c.need(sum(self.expected[n]["bytes"] for n in c.ALIASES) <= self.budget.aliases,
               "final actual mirror alias cap")
        self._guard()
        return {"schema": "hepta-priority-work-mirror-v1", "all_declared_files_verified": True,
                "prior_mirror_failure": bool(self.failures), "files": rows,
                "provider_export_bytes": size, "outer_reserved_bytes": outer,
                "provider_collection_cap_bytes": self.budget.total,
                "logical_payload_envelope_bytes": self.logical_payload_envelope,
                "logical_payload_scope": "regular-file bytes in private exports + work mirror + at most one private and one mirror temporary; excludes task sources/inputs and provider runtime",
                "filesystem_block_rounding_and_metadata_overhead_bounded": False,
                "statvfs_scope": "observed filesystem free bytes; not a user-quota or future reservation guarantee",
                "initial_observed_free_bytes": self.initial_free_bytes,
                "final_observed_free_bytes": shutil.disk_usage(self.work).free,
                "mirror_logical_io": dict(self.io), "failures": list(self.failures),
                "hardlinks_created": 0, "writer_owned_state_modified": False}
