"""Opt-in private Q32 observer. Only a trusted host supplies the pinned config."""
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import sys
import time

IMAGE = "89f1f72ae942c163dc481579fb56ccaf75512ae69a81641d7c512f514d27f099"
FUNCTION = "plasticity_delta"
ABI = {FUNCTION: {"params": ["i64"] * 6, "returns": ["i64"]},
       "q32_mul": {"params": ["i64"] * 2, "returns": ["i64"]}}
CONFIG = "hepta.q32.private-consumer-config.v1"
REQUEST = "hepta.q32.private-consumer-request.v1"
RESPONSE = "hepta.q32.private-consumer-observation.v1"


class Rejected(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise Rejected(reason)


def wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def decode(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda value: require(False, "nonfinite JSON"))


def fields(value, names):
    require(type(value) is dict and set(value) == set(names.split()), "unexpected fields")


def sha(value):
    require(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value), "invalid SHA256")


def identifier(value):
    require(type(value) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,191}", value),
            "invalid identifier")


def integer(value, low, high):
    require(type(value) is str and re.fullmatch(r"0|-?[1-9][0-9]{0,19}", value),
            "integer must be a canonical decimal string")
    result = int(value)
    require(low <= result <= high, "integer outside declared range")
    return result


def reference(value):
    fields(value, "id sha256 uri")
    identifier(value["id"])
    sha(value["sha256"])
    require(type(value["uri"]) is str and re.fullmatch(r"hia://artifacts/[A-Za-z0-9-]+", value["uri"]),
            "invalid issued artifact reference")


def directory(value, private=False):
    require(type(value) is str, "directory must be a string")
    path = Path(value)
    require(path.is_absolute() and path.resolve(strict=True) == path, "directory must be absolute without symlinks")
    info = path.stat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid(), "directory must belong to operator")
    require(info.st_mode & (0o077 if private else 0o022) == 0, "directory permissions are too broad")
    return path


def validate_config(config):
    fields(config, "schema enabled consumer_sha256 installation_root state_root journal_root installation slot generation artifact build_receipt abi max_calls max_wall_ms")
    require(config["schema"] == CONFIG and config["enabled"] is True, "private consumer is not enabled")
    require(config["consumer_sha256"] == digest(Path(__file__).read_bytes()), "consumer source differs from configuration")
    directory(config["installation_root"])
    directory(config["state_root"], private=True)
    directory(config["journal_root"], private=True)
    fields(config["installation"], "worker_sha256 backend_sha256 catalog_sha256")
    for value in config["installation"].values():
        sha(value)
    identifier(config["slot"])
    integer(config["generation"], 0, (1 << 64) - 1)
    reference(config["artifact"])
    reference(config["build_receipt"])
    require(config["artifact"]["sha256"] == IMAGE, "image is outside this Q32 qualification")
    require(config["abi"] == ABI, "ABI differs from the fixed Q32 contract")
    for name, maximum in (("max_calls", 64), ("max_wall_ms", 60000)):
        require(type(config[name]) is int and 1 <= config[name] <= maximum, "invalid consumer limit")


def load_config(path, expected_sha256):
    sha(expected_sha256)
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path, "config path must be absolute without symlinks")
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == os.geteuid()
                and info.st_mode & 0o022 == 0 and info.st_size <= 32768, "config file is not operator-owned immutable input")
        raw = os.read(fd, 32769)
    finally:
        os.close(fd)
    require(digest(raw) == expected_sha256, "config digest differs")
    config = decode(raw)
    validate_config(config)
    return config


def validate_request(request, maximum):
    fields(request, "schema request_id profile_transport_sha256 calls")
    require(request["schema"] == REQUEST, "request schema differs")
    identifier(request["request_id"])
    sha(request["profile_transport_sha256"])
    require(type(request["calls"]) is list and 1 <= len(request["calls"]) <= maximum,
            "call count exceeds fixed configuration")
    for args in request["calls"]:
        require(type(args) is list and len(args) == 6, "Q32 requires six i64 arguments")
        for arg in args:
            integer(arg, -(1 << 63), (1 << 63) - 1)


def service_for(config):
    root = Path(config["installation_root"])
    require(not any(name == "hepta" or name.startswith("hepta.") for name in sys.modules),
            "consumer requires a fresh process without a preloaded Hepta package")
    sys.path.insert(0, str(root))
    contract = importlib.import_module("hepta.hia_agent_contract")
    module = importlib.import_module("hepta.hia_agent_service")
    for loaded in (contract, module):
        require(Path(loaded.__file__).resolve().is_relative_to(root), "import escaped configured installation")
    require(contract.installation_manifest() == config["installation"], "installed source inventory differs")
    service = module.HIAAgentService(config["state_root"])
    try:
        reply = service.call("hia_read", {"catalog_sha256": config["installation"]["catalog_sha256"],
            "artifact": config["build_receipt"], "max_bytes": 65536})
        require(reply.get("status") == "completed", "retained build receipt read failed")
        page = reply["result"]
        require(page["artifact"] == config["build_receipt"] and page["encoding"] == "utf8"
                and page["next_cursor"] is None, "build receipt is not a complete bounded observation")
        raw = page["content"].encode()
        require(digest(raw) == config["build_receipt"]["sha256"], "build receipt bytes differ")
        build = decode(raw)
        require(build.get("schema") == "hepta.hia.agent.build.v1" and build.get("output_kind") == "shared"
                and build.get("installation") == config["installation"]
                and build.get("native_artifact") == config["artifact"] and build.get("signatures") == ABI,
                "retained build identity or ABI differs")
        snapshot = service.inspect_slot(config["slot"])
        require(snapshot["current"]["generation"] == config["generation"]
                and snapshot["active_artifact"] == config["artifact"], "slot generation or image differs")
        return service
    except BaseException:
        service.close()
        raise


class Journal:
    def __init__(self, root, config_sha256):
        path = root / "operations.sqlite"
        require(not path.is_symlink(), "journal symlink refused")
        self.db = sqlite3.connect(path, timeout=2, isolation_level=None)
        try:
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.execute("CREATE TABLE IF NOT EXISTS config (id INTEGER PRIMARY KEY, digest TEXT NOT NULL)")
            self.db.execute("CREATE TABLE IF NOT EXISTS operations (id TEXT PRIMARY KEY, request TEXT NOT NULL, phase TEXT NOT NULL, detail TEXT NOT NULL)")
            self.db.execute("INSERT OR IGNORE INTO config VALUES (1, ?)", (config_sha256,))
            require(self.db.execute("SELECT digest FROM config WHERE id=1").fetchone()[0] == config_sha256,
                    "journal belongs to another configuration")
        except BaseException:
            self.db.close()
            raise

    def begin(self, request):
        key, body = request["request_id"], wire(request).decode()
        self.db.execute("BEGIN IMMEDIATE")
        try:
            row = self.db.execute("SELECT request, phase, detail FROM operations WHERE id=?", (key,)).fetchone()
            if row:
                require(row[0] == body, "request key already has different content")
                require(row[1] == "complete", "prior operation is unresolved; never retry or release automatically")
                result = decode(row[2])
            else:
                self.db.execute("INSERT INTO operations VALUES (?, ?, 'acquiring', '{}')", (key, body))
                result = None
            self.db.execute("COMMIT")
            return result
        except BaseException:
            self.db.execute("ROLLBACK")
            raise

    def record(self, key, phase, detail):
        require(self.db.execute("UPDATE operations SET phase=?, detail=? WHERE id=?",
            (phase, wire(detail).decode(), key)).rowcount == 1, "journal intent disappeared")


def observe(config, config_sha256, request):
    started = time.monotonic_ns()
    deadline = started + config["max_wall_ms"] * 1_000_000
    validate_request(request, config["max_calls"])
    journal = Journal(Path(config["journal_root"]), config_sha256)
    service = None
    try:
        cached = journal.begin(request)
        if cached is not None:
            return cached
        service = service_for(config)
        lease = service.acquire_slot(config["slot"])
        journal.record(request["request_id"], "acquired", {"lease": lease})
        require(lease["slot"] == config["slot"] and lease["generation"] == config["generation"]
                and lease["artifact"] == config["artifact"], "acquired generation differs; lease retained")
        rows, outcome = [], "observed"
        for index, values in enumerate(request["calls"]):
            if time.monotonic_ns() >= deadline:
                outcome = "budget_exceeded"
                break
            journal.record(request["request_id"], "invoking", {"lease": lease, "index": index, "completed": rows})
            actual = service.invoke_lease(lease, FUNCTION, [int(value) for value in values])
            require(actual.get("termination_confirmed") is True and actual.get("generation") == config["generation"]
                    and actual.get("artifact") == config["artifact"], "native termination or binding is unknown; lease retained")
            row = {"index": index, "arguments": values, "status": actual["status"]}
            if actual["status"] == "returned":
                returned = actual.get("values")
                require(type(returned) is list and len(returned) == 1 and type(returned[0]) is int
                        and -(1 << 63) <= returned[0] < (1 << 63), "native result is not one exact i64")
                row["value"] = str(returned[0])
            rows.append(row)
            if actual["status"] not in ("returned", "trapped"):
                outcome = "execution_failed"
                break
        journal.record(request["request_id"], "releasing", {"lease": lease, "calls": rows})
        released = service.release_slot(lease)
        require(released.get("released") is True and released.get("generation") == config["generation"],
                "release lacks a confirmed matching generation")
        elapsed = time.monotonic_ns() - started
        if elapsed >= config["max_wall_ms"] * 1_000_000:
            outcome = "budget_exceeded"
        result = {"schema": RESPONSE, "scope": "numeric_observation_only", "request_id": request["request_id"],
            "request_sha256": digest(wire(request)), "profile_binding_verified": False,
            "config_sha256": config_sha256, "profile_transport_sha256": request["profile_transport_sha256"],
            "artifact": config["artifact"], "generation": config["generation"], "abi": ABI,
            "lease": lease,
            "wall_ns": str(elapsed), "wall_scope": "observe entry through confirmed release; excludes terminal journal commit and output",
            "calls": rows, "outcome": outcome, "planned_calls_complete": len(rows) == len(request["calls"]),
            "release": released}
        journal.record(request["request_id"], "complete", result)
        return result
    finally:
        if service is not None:
            service.close()
        journal.db.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--admin-config", required=True)
    parser.add_argument("--expected-config-sha256", required=True)
    args = parser.parse_args()
    config = load_config(args.admin_config, args.expected_config_sha256)
    raw = sys.stdin.buffer.read(65537)
    require(len(raw) <= 65536, "request exceeds 64 KiB")
    print(wire(observe(config, args.expected_config_sha256, decode(raw))).decode())


if __name__ == "__main__":
    try:
        main()
    except (Rejected, OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"status": "rejected_or_unresolved", "error": str(exc)}), file=sys.stderr)
        raise SystemExit(2)
