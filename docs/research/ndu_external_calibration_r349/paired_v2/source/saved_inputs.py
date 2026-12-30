"""Pinned archive reader and exact identity joins; never imports archived code."""
from fractions import Fraction as F
import hashlib
import io
import json
import os
from pathlib import PurePosixPath
import stat
import struct
import tarfile

from paired_bounds import ACTIONS, KINDS, ROOTS, SCALE, STATES, integer, interval, rational


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def metadata(st):
    return {k: str(getattr(st, "st_" + k)) for k in
            ("dev", "ino", "mode", "nlink", "uid", "gid", "size", "mtime_ns", "ctime_ns")}


def error_record(exc):
    try:
        return {"type": type(exc).__name__, "message": str(exc)}
    except BaseException:
        return {"type": "error-description-unavailable", "message": ""}


def record_late(rows, stage, exc):
    try:
        rows.append({"stage": stage, "error": error_record(exc)})
    except BaseException:
        pass


def read_regular(path, cap, late):
    fd = None
    primary = None
    output = None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        before = metadata(os.fstat(fd))
        if not stat.S_ISREG(int(before["mode"])) or not 0 <= int(before["size"]) <= cap:
            raise ValueError("bounded regular input file required")
        chunks, length = [], 0
        while True:
            part = os.read(fd, min(65536, cap + 1 - length))
            if not part:
                break
            length += len(part)
            if length > cap:
                raise ValueError("read byte cap")
            chunks.append(part)
        data = b"".join(chunks)
        after = metadata(os.fstat(fd))
        if before != after or len(data) != int(before["size"]):
            raise ValueError("input changed during read")
        output = (data, {"path": str(path), **pin(data), "before": before, "after": after})
    except BaseException as exc:
        primary = exc
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as exc:
                record_late(late, "input-close", exc)
                if primary is None:
                    primary = exc
    if primary is not None:
        raise primary.with_traceback(primary.__traceback__)
    return output


def json_value(data):
    if len(data) > 1024 * 1024:
        raise ValueError("bounded original JSON")

    def pairs(values):
        row = {}
        for key, value in values:
            if key in row:
                raise ValueError("duplicate JSON key")
            row[key] = value
        return row

    def no_constant(value):
        raise ValueError("nonfinite JSON constant")

    return json.loads(data, object_pairs_hook=pairs, parse_constant=no_constant)


def member_bytes(archive, member, late):
    close_stage = "member-close:" + member.name
    stream, primary, body = None, None, None
    try:
        stream = archive.extractfile(member)
        if stream is None:
            raise ValueError("regular archive member stream unavailable")
        body = stream.read(member.size + 1)
    except BaseException as exc:
        primary = exc
    finally:
        if stream is not None:
            try:
                stream.close()
            except BaseException as exc:
                if primary is None:
                    primary = exc
                record_late(late, close_stage, exc)
    if primary is not None:
        raise primary.with_traceback(primary.__traceback__)
    return body


def verify_archive_after(config, original_read, late):
    data, after = read_regular(config["archive_path"], 512000, late)
    if pin(data) != config["archive_pin"] or after["before"] != original_read["before"]:
        raise ValueError("original archive changed across postprocess")
    return after


class Saved:
    def __init__(self, config, meter, late, progress):
        self.config, self.meter, self.late = config, meter, late
        self.members, self.histograms, self.audit_rows = {}, {}, []
        data, self.archive_read = read_regular(config["archive_path"], 512000, late)
        # Publish the successful read even if this constructor later raises.
        progress["archive_before"] = self.archive_read
        if pin(data) != config["archive_pin"]:
            raise ValueError("original archive whole pin")
        expected = {r["name"]: r for r in config["archive_members"]}
        if len(expected) != 500:
            raise ValueError("fixed complete member set")
        expanded = 0
        archive, buffer, primary = None, None, None
        try:
            buffer = io.BytesIO(data)
            archive = tarfile.open(fileobj=buffer, mode="r:gz")
            for member in archive:
                meter.hit("archive_member")
                name = member.name
                if (not member.isfile() or name in self.members or name not in expected
                        or str(PurePosixPath(name)) != name or ".." in PurePosixPath(name).parts
                        or PurePosixPath(name).is_absolute() or not 0 <= member.size <= 1024 * 1024):
                    raise ValueError("fixed regular archive member")
                body = member_bytes(archive, member, late)
                if pin(body) != {k: expected[name][k] for k in ("bytes", "sha256")}:
                    raise ValueError("member pin mismatch: " + name)
                expanded += len(body)
                if expanded > 3 * 1024 * 1024:
                    raise ValueError("archive expanded byte cap")
                self.members[name] = body
        except BaseException as exc:
            primary = exc
        finally:
            for label, handle in (("archive-close", archive), ("archive-buffer-close", buffer)):
                if handle is not None:
                    try:
                        handle.close()
                    except BaseException as exc:
                        if primary is None:
                            primary = exc
                        record_late(late, label, exc)
        if primary is not None:
            raise primary.with_traceback(primary.__traceback__)
        if set(self.members) != set(expected) or expanded != config["archive_expanded_bytes"]:
            raise ValueError("whole member inventory")
        index = self.get("ARCHIVE_INDEX.json")
        if index["index_excludes_itself"] is not True or len(index["files"]) != 499:
            raise ValueError("original archive index scope")
        indexed = set()
        for row in index["files"]:
            name = row["name"]
            if name in indexed or name == "ARCHIVE_INDEX.json":
                raise ValueError("original index duplicates")
            indexed.add(name)
            actual = pin(self.members[name])
            if actual != {k: row[k] for k in actual} or actual != row["expected"]:
                raise ValueError("original index pin join")
        if indexed != set(self.members) - {"ARCHIVE_INDEX.json"}:
            raise ValueError("original index full scope")
        protocol = self.get("PROTOCOL.json")
        if config["profile"] != {"h": "1", "rho": "1", "lambda": "1/4", "beta": "1/4", "M": "1"}:
            raise ValueError("frozen derivative profile")
        pp = protocol["objective"]["profile"]
        if (any(pp[k] != config["profile"][k] for k in ("h", "rho", "lambda", "beta"))
                or pp["value_box"] != ["-1", "0"]
                or protocol["menu"]["seeds"] != [39001, 39002]
                or protocol["menu"]["states"] != list(STATES)
                or protocol["menu"]["actions"] != list(ACTIONS)
                or protocol["menu"]["calibration_n"] != [64, 4096]
                or protocol["menu"]["comparisons"] != 144
                or protocol["menu"]["delta"] != "1/32"):
            raise ValueError("original complete protocol join")
        self.protocol_identity = pin(self.members["PROTOCOL.json"])
        self.laws = {}
        for row in self.get("output/truth/LAW.json")["rows"]:
            key = (row["state"], row["action"])
            if key in self.laws or key[0] not in STATES or key[1] not in ACTIONS:
                raise ValueError("full support identity")
            terminal = key[0] not in ROOTS
            if row["terminal"] is not terminal:
                raise ValueError("terminal support kind")
            outcomes = tuple(rational(x) for x in row["outcomes"]) if terminal else tuple(row["outcomes"])
            if len(outcomes) != (8 if terminal else 2):
                raise ValueError("complete support cardinality")
            if not terminal and outcomes != ("after." + key[0][-1] + ".0",
                                             "after." + key[0][-1] + ".1"):
                raise ValueError("complete root support order")
            if terminal and any(not -1 <= x <= 0 for x in outcomes):
                raise ValueError("terminal value domain")
            # Deliberately discard counts. They never enter any new bound.
            self.laws[key] = {"terminal": terminal, "outcomes": outcomes,
                              "cost": rational(row["cost"])}
        if len(self.laws) != 18:
            raise ValueError("all fixed action supports")
        self._raw_inventory()

    def get(self, name):
        self.meter.hit("saved_JSON_read")
        return json_value(self.members[name])

    def join_row_pin(self, row, prefix="output/"):
        name = prefix + row["name"]
        if pin(self.members[name]) != {k: row[k] for k in ("bytes", "sha256")}:
            raise ValueError("saved transport pin join")
        return name

    def _raw_inventory(self):
        expected = set()
        total = 0
        for seed in (39001, 39002):
            for phase, size in (("train", 256), ("calibration", 64), ("calibration", 4096)):
                for state in STATES:
                    for action in ACTIONS:
                        name = f"output/samples/{seed}/{phase}-{size}/{state}--{action}.u8"
                        expected.add(name)
                        data = self.members[name]
                        width = len(self.laws[(state, action)]["outcomes"])
                        if len(data) != size:
                            raise ValueError("original raw length")
                        counts = [0] * width
                        for value in data:
                            if value >= width:
                                raise ValueError("original joint index domain")
                            counts[value] += 1
                        self.histograms[name] = tuple(counts)
                        self.meter.hit("saved_raw_index", units=len(data))
                        total += len(data)
        actual = {n for n in self.members if n.startswith("output/samples/") and n.endswith(".u8")}
        if expected != actual or len(actual) != 108 or total != 158976:
            raise ValueError("complete historical raw inventory")
        self.raw_inventory = {"files": len(actual), "bytes": total, "new_draws": 0}

    def restore(self, frame):
        if set(frame) != set(STATES):
            raise ValueError("six frozen critic values")
        result = {}
        for state in STATES:
            row = frame[state]
            value = row["value"]
            if type(value) is not float or not -1 <= value <= 0:
                raise ValueError("original finite critic domain")
            if struct.pack(">d", value).hex() != row["word_be"]:
                raise ValueError("exact original binary64 word")
            exact = F.from_float(value)
            if exact != rational(row["exact"]):
                raise ValueError("original word/dyadic join")
            result[state] = exact
            self.meter.hit("frozen_critic_word", exact)
        return result

    def batch(self, seed, size):
        frame = self.get(f"output/freezes/POLICY_{seed}_n{size}.json")
        train_name = self.join_row_pin(frame["train_freeze"])
        train = self.get(train_name)
        if (frame["seed"] != seed or frame["n"] != size or train["seed"] != seed
                or frame["analytic_truth_reference_opened"] is not False
                or train["calibration_opened"] is not False):
            raise ValueError("freeze chronology fields")
        for kind in KINDS:
            if frame["critic_frames"][kind] != train[kind]:
                raise ValueError("critic changed after train freeze")
        if (frame["baseline_policy"] != train["baseline_policy"]
                or any(a != train["baseline_action"] for a in frame["baseline_policy"].values())):
            raise ValueError("baseline fixed action; no STOP reselection")
        critics = {kind: self.restore(frame["critic_frames"][kind]) for kind in KINDS}
        bounds = {kind: {s: {} for s in STATES} for kind in KINDS}
        moments = {}
        if len(frame["calibration_rows"]) != 36:
            raise ValueError("complete per-batch calibration rows")
        pinned = {self.join_row_pin(r) for r in frame["calibration_rows"]}
        for state in STATES:
            for action in ACTIONS:
                support = self.laws[(state, action)]
                rawname = f"output/samples/{seed}/calibration-{size}/{state}--{action}.u8"
                histogram = self.histograms[rawname]
                for kind in KINDS:
                    name = f"output/bounds/{seed}/n{size}/{state}--{action}--{kind}.json"
                    if name not in pinned:
                        raise ValueError("calibration member missing from original freeze")
                    row = self.get(name)
                    if (row["seed"], row["n"], row["state"], row["action"], row["critic"]) != (
                            seed, size, state, action, kind):
                        raise ValueError("calibration row identity")
                    if self.join_row_pin(row["raw_sample"]) != rawname:
                        raise ValueError("original same raw law identity")
                    if rational(row["deterministic_stage_cost"]) != support["cost"]:
                        raise ValueError("complete original cost")
                    values = support["outcomes"] if support["terminal"] else tuple(
                        critics[kind][s] for s in support["outcomes"])
                    total = sum((v * count for v, count in zip(values, histogram)), F())
                    squares = sum((v * v * count for v, count in zip(values, histogram)), F())
                    stats = row["moments_and_backup"]
                    if (stats["n"] != size or total != rational(stats["exact_sum"])
                            or squares != rational(stats["exact_sum_squares"])
                            or total / size != rational(stats["mean"])
                            or squares / size - (total / size) ** 2 != rational(stats["variance"])):
                        raise ValueError("exact original sample moments")
                    pair = interval(stats["backup"])
                    saved_pair = tuple(F(integer(x), SCALE) for x in frame["bounds"][kind][state][action])
                    if pair != saved_pair or not -1 <= pair[0] <= pair[1] <= 0:
                        raise ValueError("original backup/freeze join")
                    radius = rational(stats["radius"])
                    if (rational(stats["mean_error"]) != min(F(1), radius)
                            or rational(stats["variance_error"]) != min(F(1, 4), 3 * radius)
                            or radius <= 0 or 2 * size * radius * radius < 10):
                        raise ValueError("unchanged original confidence radius")
                    bounds[kind][state][action] = pair
                    moments[(state, action, kind)] = stats
                    self.meter.hit("saved_empirical_row", total, squares, *pair)
        return frame, critics, bounds, moments

    def verify_archive_after(self):
        return verify_archive_after(self.config, self.archive_read, self.late)
