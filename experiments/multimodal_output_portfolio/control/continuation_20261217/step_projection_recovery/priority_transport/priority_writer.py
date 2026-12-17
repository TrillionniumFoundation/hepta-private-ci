"""Prepare all declared exports, then preserve frozen files without executing them."""
import hashlib
import math
import os
from pathlib import Path
import tempfile
import time
import zipfile

import priority_common as c


class PreparedExports:
    """Single-owner, one-use state. Resume collection, never replay this writer."""

    def __init__(self, directory, identity, budget=c.Budget()):
        self.identity, self.budget = identity.validate(), budget.validate()
        self.directory = c.root_path(directory, exists=False)
        self.staging = c.root_path(str(self.directory) + "-staging", exists=False)
        bodies = {}
        for name in c.NAMES:
            bodies[name] = c.EMPTY_ZIP if name in c.PARTS else c.encode({
                "schema": "hepta-transport-missing-v1", **identity.fields(),
                "artifact": name, "reason": "not_yet_published", "complete": False,
            })
            c.need(len(bodies[name]) <= budget.cap(name), "initial artifact exceeds individual cap")
        alias_bytes = sum(len(bodies[n]) for n in c.ALIASES)
        c.need(alias_bytes <= budget.aliases, "initial aliases exceed combined cap")
        reserved = alias_bytes + 22 * len(c.PARTS) + budget.index + budget.delivery
        reserved += budget.stdout + budget.stderr + budget.optional_provider_manifest
        c.need(reserved <= budget.total and sum(map(len, bodies.values())) <= budget.total,
               "initial metadata reservation exceeds aggregate cap")
        self.directory.mkdir(mode=0o700)
        self.staging.mkdir(mode=0o700)
        self.root_inode = (self.directory.stat().st_dev, self.directory.stat().st_ino)
        self.owned, self.used = {}, False
        for name, body in bodies.items():
            with (self.directory / name).open("xb") as stream:
                stream.write(body)
            self.owned[name] = c.snapshot((self.directory / name).stat())

    def temporary(self):
        fd, name = tempfile.mkstemp(prefix="part-", dir=self.staging)
        os.close(fd)
        return Path(name)

    def publish(self, name, temporary):
        path = self.directory / name
        c.need(name in self.owned and not path.is_symlink()
               and c.snapshot(path.stat()) == self.owned[name], "export ownership changed")
        c.need((self.directory.stat().st_dev, self.directory.stat().st_ino) == self.root_inode,
               "export directory replaced")
        os.replace(temporary, path)
        self.owned[name] = c.snapshot(path.stat())

    def write(self, name, body):
        c.need(len(body) <= self.budget.cap(name), "export metadata byte cap")
        temporary = self.temporary()
        try:
            temporary.write_bytes(body)
            self.publish(name, temporary)
        finally:
            temporary.unlink(missing_ok=True)


def pack(task_root, prepared, science, *, deadline):
    """No provider calls. Caller must exit with returned required_exit_code.

    The immutable wrapper must separately cap its outer stdout/stderr and call
    this once. Successful byte packing is not an independent metrics audit.
    """
    p, budget = prepared, prepared.budget
    c.need(type(p) is PreparedExports and not p.used, "prepared state already consumed")
    p.used = True
    root = c.root_path(task_root)
    c.need(all(not root.is_relative_to(v) and not v.is_relative_to(root)
               for v in (p.directory, p.staging)), "source, export and staging trees must be disjoint")
    c.need(type(deadline) in (int, float) and math.isfinite(deadline)
           and deadline > time.monotonic(), "expired or nonfinite deadline")
    started = time.monotonic()
    errors, records = [], []
    aliases = {n: {"original": v, "status": "missing_or_invalid"} for n, v in c.ALIASES.items()}
    parts = {name: {"path": name, "bytes": 22, "sha256": c.digest(c.EMPTY_ZIP), "chunk_count": 0}
             for name in c.PARTS}
    active, next_part = None, 0
    charged, reservation, metadata = 0, 0, None

    def guard():
        if time.monotonic() > deadline:
            raise TimeoutError("fixed packing deadline exceeded")

    def failure(exc):
        errors.append({"type": type(exc).__name__, "message": str(exc)[:1000]})

    def close_part():
        nonlocal active
        if active is None:
            return
        current, active = active, None
        try:
            current["zip"].close()
            current["stream"].close()
            row = c.file_bytes(current["temporary"], budget.part - 1)
            c.need(row["bytes"] == current["size"], "ZIP structure accounting mismatch")
            p.publish(current["name"], current["temporary"])
            parts[current["name"]] = {"path": current["name"], **row,
                                      "chunk_count": current["chunks"]}
        finally:
            current["stream"].close()
            current["temporary"].unlink(missing_ok=True)

    def write_chunk(number, offset, body):
        nonlocal active, next_part, charged
        member = f"chunks/{number:05d}/{offset:010d}.bin"
        wire_cost = len(body) + 76 + 2 * len(member.encode("ascii"))
        if active is not None and (active["size"] + wire_cost >= budget.part
                                   or active["payload"] + len(body) > budget.payload):
            close_part()
        c.need(charged + wire_cost <= budget.total, "aggregate reserved byte cap")
        if active is None:
            c.need(next_part < len(c.PARTS), "all fixed parts exhausted")
            temporary = p.temporary()
            stream = temporary.open("r+b")
            active = {"name": c.PARTS[next_part], "temporary": temporary, "stream": stream,
                      "zip": zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED, allowZip64=False),
                      "size": 22, "payload": 0, "chunks": 0}
            next_part += 1
        c.need(active["size"] + wire_cost < budget.part and len(body) <= budget.payload,
               "individual part bound")
        info = zipfile.ZipInfo(member, date_time=(1980, 1, 1, 0, 0, 0))
        info.compress_type, info.create_system = zipfile.ZIP_STORED, 3
        info.external_attr = (0o100600 << 16)
        active["zip"].writestr(info, body)
        active["size"] += wire_cost
        active["payload"] += len(body)
        active["chunks"] += 1
        charged += wire_cost
        return {"artifact": active["name"], "member": member, "offset": offset,
                "bytes": len(body), "sha256": c.digest(body)}

    try:
        for name, original in c.ALIASES.items():
            guard()
            try:
                row, raw = c.file_bytes(root / original, budget.aliases, keep=True)
                slots = {n: c.file_bytes(p.directory / n, budget.aliases)["bytes"] for n in c.ALIASES}
                following = sum(slots.values()) - slots[name] + len(raw)
                c.need(following <= budget.aliases, "combined alias cap including retained placeholders")
                p.write(name, raw)
                aliases[name] = {"original": original, "status": "present", **row}
            except (OSError, ValueError) as exc:
                failure(exc)
                aliases[name] = {"original": original, "status": "missing_or_invalid"}
        alias_bytes = sum(c.file_bytes(p.directory / name, budget.aliases)["bytes"] for name in c.ALIASES)
        c.need(alias_bytes <= budget.aliases, "actual alias aggregate cap")
        reservation = budget.index + budget.delivery + budget.stdout + budget.stderr + budget.optional_provider_manifest
        charged = reservation + alias_bytes + 22 * len(c.PARTS)
        c.need(charged <= budget.total, "metadata reservation exceeds aggregate cap")
        for number, name in enumerate(science.order):
            guard()
            row = {"path": name, "bytes": None, "sha256": None, "complete": False, "chunks": []}
            records.append(row)
            try:
                stream, before = c.open_regular(root / name, budget.total)
            except FileNotFoundError as exc:
                failure(exc)
                continue
            row["bytes"] = before.st_size
            h, offset = hashlib.sha256(), 0
            with stream:
                while offset < before.st_size or (before.st_size == 0 and not row["chunks"]):
                    guard()
                    body = stream.read(min(c.CHUNK, before.st_size - offset))
                    c.need(len(body) == min(c.CHUNK, before.st_size - offset), "source truncated")
                    row["chunks"].append(write_chunk(number, offset, body))
                    h.update(body)
                    offset += len(body)
                c.need(stream.read(1) == b"", "source grew")
                c.unchanged(root / name, stream, before)
            row.update(complete=True, sha256=h.hexdigest())
        close_part()
        available = {v["path"]: {k: v[k] for k in ("bytes", "sha256")} for v in records if v["complete"]}
        for name, row in available.items():
            guard()
            c.need(c.file_bytes(root / name, budget.total) == row, "source changed after packing")
        def read(name):
            row, raw = c.file_bytes(root / name, budget.aliases, keep=True)
            c.need(row == available.get(name), "metadata changed after packing")
            return raw
        metadata = science.metadata(available, read, p.identity)
        for name, row in aliases.items():
            c.need(row["status"] == "present" and available.get(row["original"]) ==
                   {k: row[k] for k in ("bytes", "sha256")}, "alias/archive identity differs")
        guard()
    except (OSError, ValueError, KeyError, TypeError, TimeoutError, zipfile.BadZipFile) as exc:
        failure(exc)
    finally:
        try:
            close_part()
        except (OSError, ValueError, zipfile.BadZipFile) as exc:
            failure(exc)

    # A failed publication can leave only a prefix of a file. Never promote it.
    for row in records:
        kept = [v for v in row["chunks"] if parts[v["artifact"]]["chunk_count"]]
        if len(kept) != len(row["chunks"]):
            row.update(complete=False, sha256=None)
        row["chunks"] = kept
    received = {r["path"] for r in records if r["complete"]}
    complete = not errors and received == set(science.order) and metadata is not None
    reported = metadata["scientific_complete_reported"] if metadata else None
    index = {"schema": "hepta-priority-multipart-v1", **p.identity.fields(),
             "inventory_sha256": c.INVENTORY_SHA, "budget": budget.__dict__,
             "aliases": aliases, "artifacts": list(parts.values()), "files": records,
             "missing_files": [v for v in science.order if v not in received],
             "transport_complete": complete, "scientific_complete_reported": reported,
             "errors": errors, "metadata_and_outer_log_reservation_bytes": reservation}
    delivery = {"schema": "hepta-priority-delivery-v1", **p.identity.fields(),
                "complete": False, "transport_complete": complete,
                "scientific_complete_reported": reported, "required_exit_code": 1,
                "independent_metrics_verified": False, "router_collection_verified": False,
                "runtime_release_verified": False, "runtime_release_action_taken": False,
                "errors": list(errors[:16]), "error_count": len(errors)}
    try:
        p.write(c.INDEX, c.encode(index))
        delivery["index"] = c.file_bytes(p.directory / c.INDEX, budget.index)
        delivery["exports_before_delivery_bytes"] = sum(
            c.file_bytes(p.directory / n, budget.cap(n))["bytes"] for n in c.NAMES if n != c.DELIVERY)
        delivery["outer_logs_and_optional_manifest_reserve"] = budget.stdout + budget.stderr + budget.optional_provider_manifest
        bound = delivery["exports_before_delivery_bytes"] + budget.delivery + delivery["outer_logs_and_optional_manifest_reserve"]
        c.need(bound <= budget.total, "final reserved all-provider-output cap")
        delivery["reserved_all_provider_output_bytes"] = bound
        if time.monotonic() > deadline:
            raise TimeoutError("final packing observation exceeded deadline")
        delivery["complete"] = complete and reported is True
        delivery["required_exit_code"] = 0 if delivery["complete"] else 1
    except (OSError, ValueError, TimeoutError) as exc:
        delivery["complete"], delivery["required_exit_code"] = False, 1
        delivery["errors"].append({"type": type(exc).__name__, "message": str(exc)[:1000]})
    delivery["elapsed_before_delivery_write_seconds"] = time.monotonic() - started
    p.write(c.DELIVERY, c.encode(delivery))
    if time.monotonic() > deadline and delivery["required_exit_code"] == 0:
        delivery.update(complete=False, required_exit_code=1)
        delivery["errors"].append({"type": "TimeoutError", "message": "delivery publication exceeded deadline"})
        p.write(c.DELIVERY, c.encode(delivery))
    # The owned empty staging directory remains outside provider exports. No
    # successful filesystem operation follows the final deadline observation.
    return delivery
