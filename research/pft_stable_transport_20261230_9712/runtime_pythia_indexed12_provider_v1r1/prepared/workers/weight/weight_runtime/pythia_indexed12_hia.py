"""Concrete caller of the fixed Hepta native runner, with durable no-retry evidence.

No HIA registration, compilation, evaluation service, model or network is called
at import time. The runner source is unchanged and its evidence limits remain
explicit: native original stdout/stderr bytes and separate wait4 CPU are absent.
"""
import importlib
import math
import os
from pathlib import Path
import re
import stat
import sys
import time

from .artifacts import atomic_create
from .errors import WeightError, canonical, digest, loads, need
from .pythia_indexed12_contract import blob_identity, read_exact, bump
from .hia_index_wire import ELF_PIN, make_call, accept_result, WireRejected

CLOSURE_PIN = {"bytes": 76439, "sha256": "50c838f40619204279a84537caf6a73395bb6547007681d0bb4b1e7deedda7f7"}
CLOSURE_PATH = Path(__file__).with_name("HEPTA_SOURCE_CLOSURE_V1.json")
MAX_RETAINED_RUNNER_JSON = 4 << 20


class HeptaClosure:
    def __init__(self, root, profile, policy, trace):
        root = Path(root)
        need(root.is_absolute() and root.resolve(strict=True) == root and
             policy.read(root, directory=True) == root and root != policy.output and
             policy.output not in root.parents,
             "INDEX_HEPTA_ROOT", "Hepta sources require a separate canonical declared input root")
        self.root, self.package, self.io = root, root / "hepta", trace
        self.profile_pin = {k: profile["hepta_closure"][k] for k in ("bytes", "sha256")}
        need(self.profile_pin == CLOSURE_PIN, "INDEX_CLOSURE_PIN", "Closure profile differs")
        self.manifest = loads(read_exact(CLOSURE_PATH.resolve(), CLOSURE_PIN, self.io))
        need(self.manifest["schema"] == "pft.hepta-indexed12-source-closure.v1" and
             self.manifest["commit"] == profile["hepta_closure"]["commit"] and
             len(self.manifest["files"]) == 339 and
             sum(item["bytes"] for item in self.manifest["files"]) == 5242035,
             "INDEX_CLOSURE_MANIFEST", "Hepta source closure differs")
        self.files = {item["path"]: item for item in self.manifest["files"]}
        # The pinned upstream package has 337 Python modules and two .hepta
        # resources. Both resources remain in the full directory/hash checks.
        resources = {"hia_binary64_gemm2x128_reference.hepta",
                     "hia_binary64_r50_reference.hepta"}
        python_names = {n for n in self.files
                        if re.fullmatch(r"[A-Za-z0-9_]+\.py", n)}
        need(len(self.files) == 339 and len(python_names) == 337 and
             set(self.files) == python_names | resources,
             "INDEX_CLOSURE_ROSTER", "Only the 337 Python files and two pinned resources are admitted")
        self.check()
        # The child starts with cwd=root and -E -s -B. The parent uses the same
        # exact source package; no installation or search for an alternate helper.
        text = str(root)
        if text not in sys.path:
            sys.path.insert(0, text)
        self.module = importlib.import_module("hepta.hia_agent_runner")
        self.runner = self.module.run_native_batch
        self.check()

    def check(self):
        need(sys.platform == "linux" and sys.flags.dont_write_bytecode and
             not [k for k in os.environ if k.startswith("HEPTA_HIA_")],
             "INDEX_HELPER_ENV", "This isolated source profile admits no external HIA selector")
        info = self.package.lstat()
        need(stat.S_ISDIR(info.st_mode) and self.package.resolve(strict=True) == self.package and
             info.st_uid == os.geteuid() and not info.st_mode & 0o022,
             "INDEX_CLOSURE_DIRECTORY", "Hepta package must be owned and non-writable by others")
        names = {p.name for p in self.package.iterdir()}
        need(names == set(self.files), "INDEX_CLOSURE_ROSTER", "Extra/missing source or bytecode file")
        for name, expected in sorted(self.files.items()):
            path = self.package / name
            st = path.lstat()
            need(stat.S_ISREG(st.st_mode) and st.st_uid == os.geteuid() and not st.st_mode & 0o022,
                 "INDEX_CLOSURE_FILE", "Source must be a regular owned file")
            read_exact(path, {k: expected[k] for k in ("bytes", "sha256")}, self.io)
        read_exact(CLOSURE_PATH.resolve(), CLOSURE_PIN, self.io)
        for name, module in tuple(sys.modules.items()):
            if name == "hepta" or name.startswith("hepta."):
                leaf = "__init__.py" if name == "hepta" else name[6:] + ".py"
                need(leaf in self.files and getattr(module, "__file__", None) is not None and
                     Path(module.__file__).resolve() == self.package / leaf,
                     "INDEX_LOADED_SOURCE", "An already loaded Hepta module has another origin")
        if hasattr(self, "module"):
            need(self.module.run_native_batch is self.runner,
                 "INDEX_RUNNER_REBOUND", "Native runner callable was replaced")
        bump(self.io, "complete_hepta_source_checks")


class NativeIndexedRouter:
    def __init__(self, closure, elf, packed, profile, store, packed_reference, pack_trace_reference):
        need(blob_identity(elf) == ELF_PIN and type(packed) is bytes and len(packed) == 6272,
             "INDEX_ROUTER_INPUT", "Fixed ELF and packed body are required")
        self.closure, self.elf, self.body = closure, elf, packed
        self.body_pin, self.profile, self.store = blob_identity(packed), profile, store
        self.generation = profile["generation"]
        self.records, self.poisoned, self.binding_id = [], False, None
        self.ledger = store.root / "indexed12-native-requests"
        self.scratch = store.root / "indexed12-native-tmp"
        self.ledger.mkdir(mode=0o700, exist_ok=True)
        self.scratch.mkdir(mode=0o700, exist_ok=True)
        need(not self.ledger.is_symlink() and not self.scratch.is_symlink() and
             self.ledger.resolve() == self.ledger and self.scratch.resolve() == self.scratch,
             "INDEX_LEDGER_PATH", "Native request directories must be canonical")
        self.packed_reference, self.pack_trace_reference = packed_reference, pack_trace_reference
        self.attempted = self.historical_returned = 0

    def bind(self, binding_id):
        need(self.binding_id is None and type(binding_id) is str and
             re.fullmatch("[0-9a-f]{64}", binding_id),
             "INDEX_BINDING", "Router can be bound exactly once")
        binding = {"schema": "hepta.weight.indexed12-native-binding.v1",
                   "binding_id": binding_id, "generation": self.generation,
                   "body": self.body_pin, "elf": ELF_PIN}
        atomic_create(self.ledger / "binding.json", canonical(binding) + b"\n")
        names = {p.name for p in self.ledger.iterdir()}
        need(len(names) <= 177 and all(n == "binding.json" or
             re.fullmatch(r"[0-9]{3}\.(pending|done)\.json", n) for n in names),
             "INDEX_LEDGER_ROSTER", "Unexpected native ledger entry")
        pending_numbers = []
        for name in sorted(n for n in names if n.endswith(".pending.json")):
            path = self.ledger / name
            need(path.is_file() and not path.is_symlink() and path.stat().st_size <= 65536,
                 "INDEX_LEDGER_SIZE", "Pending record is not bounded regular JSON")
            pending = loads(path.read_bytes())
            number = int(name[:3])
            need(1 <= number <= 88 and pending["binding"] == binding and
                 pending["ordinal"] == number, "INDEX_LEDGER_IDENTITY", "Native record identity differs")
            pending_numbers.append(number)
            done_path = path.with_name(f"{number:03d}.done.json")
            if done_path.exists():
                need(done_path.is_file() and not done_path.is_symlink() and done_path.stat().st_size <= 65536,
                     "INDEX_LEDGER_SIZE", "Done record is not bounded regular JSON")
                done = loads(done_path.read_bytes())
                need(done["pending_sha256"] == digest(pending) and
                     done["termination_confirmed"] is True,
                     "INDEX_LEDGER_IDENTITY", "Native completion does not bind its original request")
                # A known terminal refusal is also terminal for this generation.
                # Do not depend only on the outer Runtime .done budget: a crash
                # can occur after this native .done but before that outer write.
                prior = done.get("record", {})
                if (type(prior) is not dict or prior.get("status") != "accepted_route_only" or
                        prior.get("returned") is not True or
                        prior.get("result_retention_complete") is not True or
                        prior.get("completion_record_failed") or prior.get("error")):
                    self.poisoned = True
                self.historical_returned += 1
            else:
                self.poisoned = True
        need(pending_numbers == list(range(1, len(pending_numbers) + 1)) and
             not any(n.endswith(".done.json") and
                     n.replace(".done.json", ".pending.json") not in names for n in names),
             "INDEX_LEDGER_SEQUENCE", "Native ledger is not a complete prefix")
        self.attempted = len(pending_numbers)
        self.binding_id = binding_id
        self.binding = binding

    def _retain_result(self, result):
        raw = canonical(result)
        need(len(raw) <= MAX_RETAINED_RUNNER_JSON, "INDEX_RESULT_CAP", "Runner JSON exceeds cap")
        refs = [self.store.put_bytes(raw[i:i + (1 << 20)], "indexed12-runner-json-utf8-chunk",
                {"whole": blob_identity(raw), "offset": i, "raw_native_stream": False})
                for i in range(0, len(raw), 1 << 20)]
        return {"identity": blob_identity(raw), "chunks": refs,
                "encoding": "canonical JSON of the complete returned Python object",
                "native_stdout_original_retained": False,
                "native_stderr_original_retained": False,
                "native_wait4_cpu_seconds": None, "native_wait4_rss_bytes": None}

    def query(self, raw, deadline):
        need(self.binding_id is not None and not self.poisoned and
             self.attempted < self.profile["budgets"]["max_native_queries"],
             "INDEX_ROUTER_CLOSED", "Router is unbound, poisoned or exhausted")
        need(type(raw) is bytes and len(raw) == 512,
             "INDEX_QUERY_BYTES", "Actual last-hidden query must be 512 immutable bytes")
        self.closure.check()
        remaining = math.floor((deadline - time.monotonic()) * 1000)
        need(remaining > 0, "INDEX_REQUEST_LATE", "No native call starts after the request deadline")
        timeout = min(remaining, self.profile["budgets"]["native_timeout_ms"])
        call = make_call(self.elf, raw, self.body, self.generation, self.body_pin, timeout)
        number = self.attempted + 1
        pending = {"schema": "hepta.weight.indexed12-native-pending.v1",
                   "binding": self.binding, "ordinal": number, "call": call,
                   "no_automatic_retry": True}
        pending_raw = canonical(pending) + b"\n"
        need(len(pending_raw) <= 65536, "INDEX_PENDING_CAP", "Native intent cap")
        atomic_create(self.ledger / f"{number:03d}.pending.json", pending_raw)
        self.attempted = number
        record = {"ordinal": number, "pending_sha256": digest(pending), "returned": False,
                  "route": None, "generation": self.generation, "binding_id": self.binding_id,
                  "query_identity": blob_identity(raw), "body_identity": self.body_pin,
                  "runner_entered": False, "runner_returned": False,
                  "termination_confirmed": None, "retry_allowed": False,
                  "result_retention_complete": False,
                  "native_original_stdout": None, "native_original_stderr": None,
                  "native_wait4_cpu_seconds": None, "native_wait4_rss_bytes": None}
        self.records.append(record)
        terminal, wire_trace, result = False, {}, None
        try:
            record["runner_entered"] = True
            result = self.closure.runner(self.elf, call["signatures"], call["cases"],
                       **call["kwargs"], _temporary_root=self.scratch)
            record["runner_returned"] = True
            terminal = type(result) is dict and result.get("termination_confirmed") is True
            record["termination_confirmed"] = terminal
            record["runner_result"] = self._retain_result(result)
            record["result_retention_complete"] = True
            need(len(canonical(result.get("report"))) <= self.profile["budgets"]["max_native_report_bytes"],
                 "INDEX_REPORT_CAP", "Complete native report exceeds the fixed profile cap")
            # Native runner time is only its reported wall / ctypes time. It
            # cannot supply missing raw streams or an independent wait4 record.
            accepted = accept_result(result, call, wire_trace)
            record["acceptance"] = {k: v for k, v in accepted.items() if k != "raw_result"}
            self.closure.check()
            need(time.monotonic() < deadline, "INDEX_REQUEST_LATE",
                 "A terminal native result observed after the request deadline is not success")
            record.update(returned=True, route=accepted["route"], reason=accepted["reason"],
                          core_u32=accepted["core_u32"], status="accepted_route_only")
            return record
        except BaseException as error:
            self.poisoned = True
            record["status"] = "failed" if terminal else "UNKNOWN"
            record["error"] = {"type": type(error).__name__,
                               "code": str(error) if isinstance(error, WireRejected)
                                       else getattr(error, "code", None)}
            record["acceptance"] = {k: v for k, v in wire_trace.items() if k != "raw_result"}
            if not terminal:
                raise WeightError("INDEXED_NATIVE_UNKNOWN",
                    "Native termination was not established; only inspect original evidence") from error
            raise
        finally:
            record["result_object_returned"] = result is not None
            # With no terminal proof the pending file remains unresolved forever
            # in this generation. A replayed Runtime request cannot invoke again.
            if terminal:
                try:
                    done = {"schema": "hepta.weight.indexed12-native-done.v1",
                            "pending_sha256": digest(pending),
                            "termination_confirmed": True, "record": record}
                    encoded = canonical(done) + b"\n"
                    need(len(encoded) <= 65536, "INDEX_DONE_CAP", "Native completion metadata cap")
                    atomic_create(self.ledger / f"{number:03d}.done.json", encoded)
                except BaseException:
                    self.poisoned = True
                    record["completion_record_failed"] = True
                    raise
