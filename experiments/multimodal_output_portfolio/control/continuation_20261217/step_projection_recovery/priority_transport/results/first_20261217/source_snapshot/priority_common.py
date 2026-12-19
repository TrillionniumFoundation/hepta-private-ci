"""Frozen science identities and byte-only transport primitives; no model imports.

Callers own stable, exclusive source/export/cache parents. Resolve/stat checks
detect ordinary replacement; they are not an adversarial concurrent dirfd walk.
"""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import stat

SCIENCE = "ndu-generator-step-projection-20261215-v1"
COMMIT = "0258ddd19087b9b55c33b6df80abd253eb3ccf2c"
OLD_WRAPPER = "6b09ad437608897f05be1b18be7b21bfbcdaf951285deea862603ee66cab7866"
INVENTORY_SHA = "fa3a594f21f21681ca3c93823dafb5a8bb37e1842801619951912f362296ff9c"
BASE_MANIFEST_SHA = "520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d"
OUT = "outputs/step_projection/"
PARTS = tuple(f"10_part_{i:02d}.zip" for i in range(24))
INDEX, DELIVERY = "04_transport_index.json", "05_delivery.json"
ALIASES = dict(zip(
    ("00_result.json", "01_science_manifest.json", "02_selection_freeze.json", "03_engineering_preflight.json"),
    (OUT + "result.json", OUT + "artifact-manifest.json", OUT + "selection_freeze.json", OUT + "engineering_preflight.json"),
))
NAMES = tuple(ALIASES) + (INDEX, DELIVERY) + PARTS
EMPTY_ZIP = b"PK\x05\x06" + bytes(18)
CHUNK = 256 * 1024


class IntegrityError(ValueError):
    pass


def need(value, message):
    if not value:
        raise IntegrityError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def sha(value):
    need(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value), "invalid SHA256")
    return value


def integer(value, maximum):
    need(type(value) is int and 0 <= value <= maximum, "invalid integer bound")
    return value


def unique_pairs(pairs):
    value = {}
    for key, item in pairs:
        need(key not in value, "duplicate JSON key")
        value[key] = item
    return value


def parse(raw):
    def invalid(_):
        raise IntegrityError("nonfinite JSON")
    return json.loads(raw, object_pairs_hook=unique_pairs, parse_constant=invalid)


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def root_path(value, *, exists=True):
    path = Path(value).absolute()
    need(path == path.resolve(), "root has symlink components")
    need(path.is_dir() if exists else not path.exists(), "invalid root existence")
    return path


def snapshot(st):
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns


def open_regular(path, cap):
    path = Path(path)
    need(path.absolute() == path.resolve(), "input ancestor or leaf symlink")
    initial = path.lstat()
    need(stat.S_ISREG(initial.st_mode), "input is not regular")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    stream = os.fdopen(fd, "rb")
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode), "input is not regular")
        integer(before.st_size, cap)
        need(snapshot(initial) == snapshot(path.stat()) == snapshot(before), "input replaced before read")
        return stream, before
    except BaseException:
        stream.close()
        raise


def unchanged(path, stream, before):
    need(snapshot(os.fstat(stream.fileno())) == snapshot(before)
         and snapshot(Path(path).stat()) == snapshot(before), "input changed while reading")


def file_bytes(path, cap, *, keep=False):
    stream, before = open_regular(path, cap)
    total, h, blocks = 0, hashlib.sha256(), []
    with stream:
        while block := stream.read(CHUNK):
            total += len(block)
            need(total <= cap, "input grew past byte bound")
            h.update(block)
            if keep:
                blocks.append(block)
        unchanged(path, stream, before)
    need(total == before.st_size, "input size changed")
    row = {"bytes": total, "sha256": h.hexdigest()}
    return (row, b"".join(blocks)) if keep else row


@dataclass(frozen=True)
class Budget:
    total: int = 512 * 1024 * 1024
    part: int = 22 * 1024 * 1024
    payload: int = 22 * 1024 * 1024 - 65536
    aliases: int = 4 * 1024 * 1024
    index: int = 1024 * 1024
    delivery: int = 65536
    stdout: int = 256 * 1024
    stderr: int = 256 * 1024
    optional_provider_manifest: int = 65536

    def validate(self):
        ceilings = (536870912, 23068672, 23003136, 4194304, 1048576, 65536, 262144, 262144, 65536)
        for value, upper in zip(self.__dict__.values(), ceilings):
            need(type(value) is int and 0 < value <= upper, "invalid or increased budget")
        need(self.payload < self.part and self.part <= self.total, "inconsistent part budget")
        return self

    def cap(self, name):
        if name in PARTS:
            return self.part - 1
        return {INDEX: self.index, DELIVERY: self.delivery, "stdout": self.stdout,
                "stderr": self.stderr}.get(name, self.aliases)


@dataclass(frozen=True)
class Identity:
    transport_request_id: str
    wrapper_sha256: str

    def validate(self):
        need(type(self.transport_request_id) is str
             and re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", self.transport_request_id), "invalid transport id")
        sha(self.wrapper_sha256)
        need(self.wrapper_sha256 != OLD_WRAPPER, "new transport cannot reuse original wrapper identity")
        return self

    def fields(self):
        return {**self.__dict__, "scientific_request_id": SCIENCE, "scientific_commit": COMMIT}


class Science:
    def __init__(self, inventory_raw, base_manifest_raw):
        need(digest(inventory_raw) == INVENTORY_SHA, "inventory is not the frozen v2")
        need(digest(base_manifest_raw) == BASE_MANIFEST_SHA, "original base manifest mismatch")
        self.inventory = i = parse(inventory_raw)
        tiers = i["original_expected_file_tiers"]
        primary = tiers["primary_without_finite_vectors"]
        names = [name for key, rows in primary.items() if key != "count" for name in rows]
        self.tiers = {"core": [OUT + x for x in tiers["core"]["files"]],
                      "primary": [OUT + x for x in names]}
        self.tiers["finite"] = self.tiers["primary"] + [OUT + x for x in tiers["finite_diagnostics_addition"]["files"]]
        self.tiers["full"] = self.tiers["finite"] + [OUT + x for x in tiers["weight_and_step_witness_addition"]["files"]]
        self.provenance = tiers["non_scientific_files"]
        self.order = sorted(self.provenance) + sorted(self.tiers["primary"])
        self.order += sorted(set(self.tiers["finite"]) - set(self.tiers["primary"]))
        self.order += sorted(set(self.tiers["full"]) - set(self.tiers["finite"]))
        need(len(self.order) == len(set(self.order)) == 181, "inventory coverage")
        self.pins = {"sources/" + v["file"]: {k: v[k] for k in ("bytes", "sha256")}
                     for v in i["execution_sources"].values()}
        self.pins["sources/source_manifest.json"] = {k: i["source_manifest"][k] for k in ("bytes", "sha256")}
        base = {v["path"]: v for v in parse(base_manifest_raw)["files"]}
        self.inputs = dict(self.pins)
        for name in i["base_inputs"]["names"]:
            item = i["base_inputs"]["manifest"] if name == "artifact-manifest.json" else base[name]
            self.inputs["inputs/original/" + name] = {k: item[k] for k in ("bytes", "sha256")}
        need(len(self.inputs) == 17, "input provenance coverage")

    def metadata(self, available, read, identity):
        """Hash/provenance checks only; this is not a numerical science audit."""
        for name, pin in self.pins.items():
            need(available.get(name) == pin, "frozen source missing or altered: " + name)
        need(available.get("cloud_step_projection_bundle.py", {}).get("sha256") == identity.wrapper_sha256,
             "new wrapper source mismatch")
        sources = parse(read("sources/source_manifest.json"))
        result, manifest = (parse(read(OUT + n)) for n in ("result.json", "artifact-manifest.json"))
        need(result.get("protocol") == "generator-step-projection-v1"
             and result.get("sources") == sources and result.get("source_manifest_sha256") == self.inventory["source_manifest"]["sha256"],
             "result source binding")
        need(digest(canonical(result["contract"])) == self.inventory["frozen_contract"]["sha256"]
             == result.get("contract_sha256"), "frozen contract binding")
        need(type(result.get("complete")) is bool and type(manifest.get("complete")) is bool
             and result["complete"] == manifest["complete"] and manifest.get("request_id") == SCIENCE,
             "original completion metadata")
        entries = {}
        for row in manifest["files"]:
            name = OUT + row["path"]
            need(name in self.tiers["full"] and name != OUT + "artifact-manifest.json" and name not in entries,
                 "unexpected original manifest member")
            entries[name] = {"bytes": integer(row["bytes"], 512 * 1024 * 1024), "sha256": sha(row["sha256"])}
            if name in available:
                need(available[name] == entries[name], "original manifest byte mismatch: " + name)
        need(OUT + "result.json" in entries, "result must be bound by original inner manifest")
        if result["complete"]:
            need(set(entries) == set(self.tiers["full"]) - {OUT + "artifact-manifest.json"}
                 and not result.get("unhashed_artifact_names") and not manifest.get("unhashed_artifact_names"),
                 "complete science must bind all original files")
        provenance = parse(read("input_provenance.json"))
        need(provenance.get("commit") == COMMIT and provenance.get("schema") == "hepta-public-pinned-inputs-v1",
             "input provenance identity")
        rows = provenance["files"]
        need(len(rows) == 17 and len({v["path"] for v in rows}) == 17, "input provenance count")
        for row in rows:
            need(self.inputs.get(row["path"]) == {k: row[k] for k in ("bytes", "sha256")}, "original input pin")
        bound = {name for name, pair in entries.items() if available.get(name) == pair}
        bound.add(OUT + "artifact-manifest.json")  # Bound by the outer provider/index/alias chain.
        return {"scientific_complete_reported": result["complete"], "original_manifest_entries": entries,
                "original_manifest_bound_science_files": bound}
