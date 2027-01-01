"""Bounded archive and exact-result codec; no module-level graph evaluation."""
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
import os
import re
import stat
import zipfile
import zlib

from terminal_box import bounded, cvar, exact_sum, mean, need

INPUT_CAP = 4 << 20
JSON_CAP = 1 << 20
CASE_JSON_CAP = 8 << 20
OUTPUT_CAP = 7 << 19
RESERVE = 5 << 18
ADMIN_RESERVE = 1 << 18
ALPHA = F(19, 20)
MASTER_SHA = "5a776c0c1b7f0d168ac1d18f8bc87c324ba07eab2c2cabfca25f8d9be139550c"


class WorkBudgetExceeded(RuntimeError):
    pass


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def checked(raw, ref):
    need(len(raw) == ref["bytes"] and pin(raw)["sha256"] == ref["sha256"],
         "complete stored bytes identity")
    return raw


def unique_json(raw):
    def pairs(rows):
        out = {}
        for k, v in rows:
            need(k not in out, "duplicate JSON key")
            out[k] = v
        return out
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: need(False, "nonfinite JSON value"))


def fraction(value):
    need(type(value) is str and 0 < len(value) <= 10000, "exact rational text")
    need(re.fullmatch(r"-?[0-9]+(?:/[1-9][0-9]*)?", value) is not None,
         "rational lexical domain")
    q = bounded(F(value))
    need(str(q) == value, "canonical rational text")
    return q


def raw_json(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def inflate(raw, cap):
    d = zlib.decompressobj(31)
    out = d.decompress(raw, cap + 1)
    need(len(out) <= cap and not d.unconsumed_tail, "gzip expansion cap")
    rest = d.flush(cap + 1 - len(out))
    out += rest
    need(len(out) <= cap and d.eof and not d.unused_data, "complete single gzip member")
    return out


def safe_zip(raw, maximum, names=None):
    need(len(raw) <= maximum, "zip byte cap")
    archive = zipfile.ZipFile(io.BytesIO(raw))
    infos = archive.infolist()
    axes = [i.filename for i in infos]
    need(0 < len(axes) <= 512 and len(axes) == len(set(axes)) and not archive.comment,
         "unique bounded zip namespace")
    if names is not None:
        need(set(axes) == set(names), "exact zip members")
    for i in infos:
        need(i.compress_type == zipfile.ZIP_STORED and not i.flag_bits & 1 and
             not i.is_dir() and stat.S_ISREG(i.external_attr >> 16),
             "stored regular unencrypted zip member")
        need(i.file_size == i.compress_size and 0 <= i.file_size <= maximum,
             "zip declared stored size")
    return archive


class Payload:
    def __init__(self, raw):
        self.archive = safe_zip(raw, INPUT_CAP)
        need(all(re.fullmatch(r"objects/[a-f0-9]{64}", n)
                 for n in self.archive.namelist()), "content-addressed payload")
        self.reads = self.bytes = self.decoded = 0

    def read(self, ref):
        need(ref["object"] == "objects/" + ref["sha256"], "content-addressed identity")
        info = self.archive.getinfo(ref["object"])
        need(info.file_size == ref["bytes"] <= INPUT_CAP, "member size before allocation")
        raw = checked(self.archive.read(info), ref)
        self.reads += 1
        self.bytes += len(raw)
        return raw

    def json(self, ref):
        raw = self.read(ref)
        if ref["path"].endswith(".gz"):
            raw = inflate(raw, JSON_CAP)
        need(len(raw) <= JSON_CAP, "scientific JSON cap")
        self.decoded += 1
        return unique_json(raw), raw


def actions(payload, ref, masks):
    raw = payload.read(ref)
    need(len(raw) == len(masks) and all(len(m) == 6 for m in masks), "action axis")
    out = list(raw)
    need(all(a < 6 and type(m[a]) is bool and m[a] for a, m in zip(out, masks)),
         "saved legal action")
    return out, raw


def cached_pmf(payload, ref, n):
    value, _raw = payload.json(ref)
    atoms = value["payoff"]
    need(type(atoms) is list and 0 < len(atoms) <= 81, "cached payoff support")
    pmf = {}
    for atom in atoms:
        r, m = fraction(atom["payoff"]), fraction(atom["mass"])
        need(r not in pmf and m > 0, "positive unique payoff mass")
        pmf[r] = m
    need(exact_sum(pmf.values()) == 1, "cached unit PMF")
    average, risk = mean(pmf), cvar(pmf, ALPHA)
    need(average == fraction(value["mean"]["exact"]) and
         risk == fraction(value["cvar95"]["exact"]), "cached complete-payoff metrics")
    occupancy = [fraction(x) for x in value["occupancy_exact"]]
    need(len(occupancy) == n and occupancy[0] == 1 and all(x >= 0 for x in occupancy),
         "cached occupancy axis")
    return dict(payoff=pmf, mean=average, cvar=risk, calls=exact_sum(occupancy))


def wire(value):
    if type(value) is F:
        return str(value)
    if type(value) is tuple:
        return [wire(x) for x in value]
    if type(value) is list:
        return [wire(x) for x in value]
    if type(value) is dict:
        need(all(type(k) in (str, int) for k in value), "wire dictionary key")
        out = {str(k): wire(v) for k, v in value.items()}
        need(len(out) == len(value), "wire key collision")
        return out
    need(value is None or type(value) in (str, int, bool, float), "wire scalar type")
    return value


def pmf_rows(pmf):
    return [dict(payoff=r, mass=m) for r, m in sorted(pmf.items())]


def restore_collection(value):
    row_fields = {"fee", "mass", "correct", "positive_p", "owner_fee_word"}
    out = dict(value)
    out["rows"] = [dict((k, fraction(v) if k in row_fields else v) for k, v in r.items())
                   for r in value["rows"]]
    out["fixed_C_structure"] = {
        int(k): tuple((int(j), str(h)) for j, h in v)
        for k, v in value["fixed_C_structure"].items()}
    for k in ("calls", "continuation", "task_fees", "original_submit_probability"):
        if k in out:
            out[k] = fraction(out[k])
    if "terminal_fee_residuals" in out:
        out["terminal_fee_residuals"] = {k: fraction(v)
                                        for k, v in out["terminal_fee_residuals"].items()}
    if "per_edge_fee_residuals" in out:
        out["per_edge_fee_residuals"] = [
            dict((k, fraction(v) if k in ("fee", "residual") else v)
                 for k, v in r.items()) for r in out["per_edge_fee_residuals"]]
    return out


def restore_witness(value):
    fields = {"eta", "budget", "minimum_resource", "minimum_eta_risk", "mean",
              "eta_risk", "used_resource", "lambda_value", "dual", "cvar"}
    out = dict(value)
    for k in fields & out.keys():
        out[k] = fraction(out[k])
    if "decisions" in out:
        out["decisions"] = [fraction(x) for x in out["decisions"]]
    return out


def zip_bytes(members, maximum):
    predicted = 22 + sum(76 + 2 * len(name.encode("utf-8")) + len(raw)
                         for name, raw in members)
    need(predicted <= maximum, "complete stored zip output cap")
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as z:
        for name, raw in members:
            need(name.isascii(), "fixed ASCII artifact name")
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o600) << 16
            z.writestr(info, raw)
    out = stream.getvalue()
    need(len(out) == predicted <= maximum, "actual stored zip output size")
    return out


class Output:
    def __init__(self):
        self.members, self.records = [], []
        self.case_bytes = self.admin_bytes = 0

    def add_case(self, index, value, administrative=False):
        data = wire(value)
        encoder = json.JSONEncoder(sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream = io.BytesIO()
        count = 0
        cap = 8192 if administrative else CASE_JSON_CAP
        with gzip.GzipFile(fileobj=stream, mode="wb", mtime=0) as gz:
            for piece in encoder.iterencode(data):
                b = piece.encode()
                count += len(b)
                need(count <= cap, "case JSON output cap")
                gz.write(b)
            count += 1
            need(count <= cap, "case JSON output newline cap")
            gz.write(b"\n")
        compressed = stream.getvalue()
        cost = len(compressed) + 160
        if administrative:
            need(cost <= 16384 and self.admin_bytes + cost <= ADMIN_RESERVE,
                 "administrative failure output reserve")
            self.admin_bytes += cost
        else:
            need(self.case_bytes + cost <= OUTPUT_CAP - RESERVE,
                 "scientific case output pool")
            self.case_bytes += cost
        name = f"cases/{index:03d}.json.gz"
        need(name not in {n for n, _ in self.members}, "case output once")
        self.members.append((name, compressed))
        record = dict(index=index, member=name, raw_json_bytes=count,
                      compressed=pin(compressed), outcome=value["outcome"],
                      case_id=value["case_id"])
        self.records.append(record)
        return record

    def finish(self, report, path):
        # Open the sole output before serializing the live open-audit list,
        # so both os.open and fdopen are included in the saved audit.
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as f:
            raw = raw_json(wire(report | {"cases": self.records}))
            need(len(raw) + self.admin_bytes <= RESERVE, "report and administrative reserve")
            body = zip_bytes(self.members + [("BATCH_RESULT.json", raw)], OUTPUT_CAP)
            f.write(body)
            f.flush()
            os.fsync(f.fileno())
        return pin(body)
