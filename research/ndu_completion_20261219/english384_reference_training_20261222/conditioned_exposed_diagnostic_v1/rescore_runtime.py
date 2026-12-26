"""A current loaded numerical epoch; old fourteen content pins remain hard gates."""
import hashlib
import os
from pathlib import Path
import sys
import time
import types
import recovered_runtime as old

MAP_CAP = 1 << 20
BYTE_CAP, CALL_CAP, OPEN_CAP = 2 << 30, 16384, 4100
FILE_CAP, MODULE_CAP = 2048, 4096
READER_FILE_CAP, READER_CAP = 512, 8
VIRTUAL = {"torch.classes": ("_classes.py", "torch._classes", "_Classes", "classes"),
           "torch.ops": ("_ops.py", "torch._ops", "_Ops", "ops")}
VIRTUAL_SOURCE_PINS = {
    str(old.SITE / "torch/_classes.py"): dict(bytes=1786, sha256="0db3dc302e28fd085065ea2883ce33fa4af406b9fd1439f2a431f053e9a764b9"),
    str(old.SITE / "torch/_ops.py"): dict(bytes=67363, sha256="55e4d9a86949d4960649283a43d2a09e20340f7d5fd8e83621646be5806cd72a")}


def static_field(value, name, default=None):
    data = vars(value)
    if name in data:
        return data[name]
    for kind in type(value).__mro__:
        if name in vars(kind):
            return vars(kind)[name]
    return default


def need(ok, why):
    if not ok:
        raise ValueError(why)


class ReaderBook(dict):
    """Keep old.Reader's local gates and reserve each actual request globally first."""
    def __init__(self, values, owner):
        self.owner = owner
        super().__init__(values)

    def __setitem__(self, key, value):
        if key in ("reserved_bytes", "read_calls", "opens"):
            delta = value - self.get(key, 0)
            need(type(delta) is int and delta >= 0, "monotone_reader_account")
            self.owner._actual_reserve(delta if key == "reserved_bytes" else 0,
                                       delta if key == "read_calls" else 0,
                                       delta if key == "opens" else 0)
        super().__setitem__(key, value)


class Epoch:
    def __init__(self, source, output, historical, system, work_deadline, final_deadline):
        self.source, self.output, self.historical, self.system = source, output, historical, system
        self.deadline, self.final_deadline = work_deadline, final_deadline
        self.allowed = (source, old.VENV, Path("/usr/lib"), Path("/usr/bin"))
        self.expected, self.logical = {}, {}
        self._active_reader = None
        self.obs = dict(reserved_bytes=0, returned_bytes=0, reserved_calls=0, returned_calls=0,
                        opens=0, maps_reads=0, readers=[], preflight={}, snapshots={},
                        historical_metadata_drift=[], cleanup_errors=[], reader_file_cap=READER_FILE_CAP,
                        reader_cap=READER_CAP,
                        actual_IO_reservations=dict(bytes=0, calls=0, opens=0))

    def _reserve(self, size, calls, opens=1):
        need(time.monotonic() < self.deadline, "current_epoch_deadline")
        need(0 <= size and self.obs["reserved_bytes"] + size <= BYTE_CAP
             and self.obs["reserved_calls"] + calls <= CALL_CAP
             and self.obs["opens"] + opens <= OPEN_CAP, "current_epoch_total_IO")
        self.obs["reserved_bytes"] += size
        self.obs["reserved_calls"] += calls
        self.obs["opens"] += opens

    def _actual_reserve(self, size, calls, opens):
        book = self.obs["actual_IO_reservations"]
        need(time.monotonic() < self.deadline and book["bytes"] + size <= BYTE_CAP
             and book["calls"] + calls <= CALL_CAP and book["opens"] + opens <= OPEN_CAP,
             "current_epoch_actual_pre_IO_cap")
        book["bytes"] += size; book["calls"] += calls; book["opens"] += opens

    def _target(self, path):
        need(path.is_absolute(), "absolute_loaded_member")
        target = path.resolve(strict=True)
        need(any(target.is_relative_to(root) for root in self.allowed), "loaded_member_outside_roots")
        need(target.parent.resolve(strict=True) == target.parent, "canonical_loaded_parent")
        return target

    def _reader(self):
        if self._active_reader is None or self._active_reader.obs["opens"] >= READER_FILE_CAP:
            need(len(self.obs["readers"]) < READER_CAP, "current_epoch_reader_shard_cap")
            self._active_reader = old.Reader()
            self._active_reader.obs = ReaderBook(self._active_reader.obs, self)
            self.obs["readers"].append(self._active_reader.obs)
        return self._active_reader

    def _file(self, name, destination):
        path = Path(name)
        before = old.metadata(path)
        need(0 <= before["bytes"] <= 512 << 20, "loaded_file_cap")
        # Include a short read followed by EOF after concurrent truncation; failure is charged.
        calls = (before["bytes"] + (1 << 20) - 1) // (1 << 20) + 2
        self._reserve(before["bytes"] + min(1 << 20, before["bytes"] + 1) + 1, calls)
        reader = self._reader()
        item = dict(before=before, pin=None, after=None)
        destination[name] = item
        a, b = reader.obs["read_calls"], reader.obs["returned_bytes"]
        try:
            item["pin"] = reader.read(path, self.expected.get(name), 512 << 20, False)
        finally:
            self.obs["returned_calls"] += reader.obs["read_calls"] - a
            self.obs["returned_bytes"] += reader.obs["returned_bytes"] - b
        item["after"] = old.metadata(path)
        need(item["before"] == item["after"], "stable_loaded_file")

    def preflight(self):
        need(not self.expected and not self.obs["preflight"], "one_critical_preflight")
        p = self.historical
        need(p["schema"] == "hepta.e96.new-physical-runtime-epoch.v1" and len(p["files"]) == 14
             and p["executable"] == sys.executable == str(old.VENV / "bin/python")
             and sys.prefix == sys.exec_prefix == str(old.VENV)
             and sys.version == p["python_version"], "historical_interpreter_content_contract")
        for name, row in p["files"].items():
            target = old.links(Path(name), row["links"])
            need(str(target) == row["resolved"], "unchanged_critical_link_chain")
            self.logical[name] = str(target)
            self.expected[str(target)] = {k: row[k] for k in ("bytes", "sha256")}
        for name, pin in self.system.items():
            need(str(self._target(Path(name))) == name and name not in self.expected,
                 "explicit_separate_current_system_object")
            self.expected[name] = pin
        for name, pin in VIRTUAL_SOURCE_PINS.items():
            need(str(self._target(Path(name))) == name and name not in self.expected,
                 "exact_torch_virtual_defining_source")
            self.expected[name] = pin
        for name in sorted(self.expected):
            self._file(name, self.obs["preflight"])
        self._critical_links()
        for name, row in p["files"].items():
            if self.obs["preflight"][self.logical[name]]["before"] != row["natural"]:
                self.obs["historical_metadata_drift"].append(name)
        need(all(not r["cleanup_errors"] for r in self.obs["readers"]), "critical_readers_closed")

    def _critical_links(self):
        for name, row in self.historical["files"].items():
            need(str(old.links(Path(name), row["links"])) == self.logical[name],
                 "critical_links_stable")

    def _maps(self):
        self._reserve(MAP_CAP + 1, 1)
        self._actual_reserve(MAP_CAP + 1, 1, 1)
        self.obs["maps_reads"] += 1
        stream, primary, raw = None, None, None
        try:
            stream = open("/proc/self/maps", "rb")
            raw = stream.read(MAP_CAP + 1)
            self.obs["returned_bytes"] += len(raw)
            self.obs["returned_calls"] += 1
            need(len(raw) <= MAP_CAP, "complete_maps_cap")
        except BaseException as error:
            primary = error
        if stream is not None:
            try:
                stream.close()
            except BaseException as error:
                self.obs["cleanup_errors"].append(dict(type=type(error).__name__, message=str(error)))
                if primary is None:
                    primary = error
        if primary is not None:
            raise primary
        rows, kernel = {}, set()
        for line in raw.decode("ascii").splitlines():
            part = line.split(None, 5)
            need(len(part) >= 5, "complete_maps_record")
            address, permissions, offset, device, inode = part[:5]
            name = part[5] if len(part) == 6 else ""
            if not name or name.startswith("["):
                if "x" in permissions:
                    need(name in ("[vdso]", "[vsyscall]"), "unknown_anonymous_executable_map")
                    kernel.add(name)
                continue
            need(name.startswith("/") and "\\" not in name and not name.endswith(" (deleted)"),
                 "ordinary_named_mapping")
            target = self._target(Path(name))
            info = target.stat()
            major, minor = (int(x, 16) for x in device.split(":"))
            need(info.st_ino == int(inode) and os.major(info.st_dev) == major
                 and os.minor(info.st_dev) == minor, "map_device_inode_matches_file")
            row = rows.setdefault(str(target), dict(device=info.st_dev, inode=info.st_ino, permissions=set()))
            need(row["device"] == info.st_dev and row["inode"] == info.st_ino, "one_mapped_identity")
            row["permissions"].add(permissions)
        need(len(rows) <= FILE_CAP, "bounded_map_set")
        for row in rows.values():
            row["permissions"] = sorted(row["permissions"])
        return dict(files=dict(sorted(rows.items())), kernel_executable=sorted(kernel),
                    raw_bytes=len(raw), raw_sha256=hashlib.sha256(raw).hexdigest())

    def _module(self, name, module, table):
        if module is None:
            return dict(kind="none")
        if name in VIRTUAL:
            sentinel, owner_name, type_name, singleton = VIRTUAL[name]
            owner, top = table.get(owner_name), table.get("torch")
            need(type(owner) is types.ModuleType and type(top) is types.ModuleType,
                 "fixed_torch_virtual_modules")
            definitions, public = vars(owner), vars(top)
            kind = definitions.get(type_name)
            need(type(kind) is type and type(module) is kind and table.get(name) is module
                 and definitions.get(singleton) is module and public.get(singleton) is module
                 and vars(kind).get("__module__") == owner_name and kind.__name__ == type_name,
                 "fixed_torch_virtual_singleton")
            need(vars(module).get("__name__") == name
                 and vars(kind).get("__file__") == sentinel
                 and static_field(module, "__file__") == sentinel, "fixed_torch_virtual_sentinel")
            declared = definitions.get("__file__")
            need(type(declared) is str and declared == str(old.SITE / "torch" / sentinel),
                 "fixed_torch_virtual_source_path")
            source = str(self._target(Path(declared)))
            need(source == declared and self.expected.get(source) == VIRTUAL_SOURCE_PINS[source],
                 "preflight_torch_virtual_source_pin")
            return dict(kind="virtual", sentinel=sentinel, type_module=owner_name,
                        type_name=type_name, singleton_attr=singleton, source_file=source)
        path = static_field(module, "__file__")
        spec = static_field(module, "__spec__")
        origin = None if spec is None else static_field(spec, "origin")
        need(origin is None or type(origin) is str, "serializable_module_origin")
        if path is not None:
            need(type(path) is str, "ordinary_module_file_string")
            need(Path(path).is_absolute(), "absolute_loaded_member")
        if origin in ("built-in", "frozen"):
            return dict(kind=origin)
        if path is not None:
            target = self._target(Path(path))
            need(target.suffix != ".pyc", "no_unbound_bytecode_input")
            return dict(kind="file", file=str(target), declared=path)
        locations = [str(self._target(Path(p))) for p in static_field(module, "__path__", ())]
        return dict(kind="namespace_or_intrinsic", locations=locations, origin=origin)

    def _modules(self):
        table = dict(sys.modules)
        need(len(table) <= MODULE_CAP, "bounded_module_set")
        rows = {name: self._module(name, module, table) for name, module in sorted(table.items())}
        for name, (_, owner_name, _, _) in VIRTUAL.items():
            need(rows.get(name, {}).get("kind") == "virtual"
                 and rows.get(owner_name, {}).get("kind") == "file"
                 and rows[owner_name]["file"] == rows[name]["source_file"],
                 "virtual_alias_source_in_full_SHA_set")
        return rows

    def _after_budget(self, row):
        # The first pass has now measured every file. Admit its complete second
        # pass before scoring; this is a reservation projection, not returned I/O.
        budget = dict(bytes=self.obs["reserved_bytes"] + 2 * (MAP_CAP + 1),
                      calls=self.obs["reserved_calls"] + 2,
                      opens=self.obs["opens"] + len(row["files"]) + 2,
                      file_opens=sum(r["opens"] for r in self.obs["readers"]) + len(row["files"]))
        for item in row["files"].values():
            size = item["pin"]["bytes"]
            budget["bytes"] += size + min(1 << 20, size + 1) + 1
            budget["calls"] += (size + (1 << 20) - 1) // (1 << 20) + 2
        row["complete_after_reservation"] = budget
        need(budget["bytes"] <= BYTE_CAP and budget["calls"] <= CALL_CAP
             and budget["opens"] <= OPEN_CAP
             and budget["file_opens"] <= READER_FILE_CAP * READER_CAP,
             "complete_after_snapshot_fits_current_budget")

    def snapshot(self, phase):
        need(phase in ("before", "after") and phase not in self.obs["snapshots"],
             "one_loaded_snapshot_each_phase")
        if phase == "after":
            self.deadline = self.final_deadline
        need(__debug__ and sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1
             and sys.pycache_prefix == str(self.output / "pycache")
             and not (self.output / "pycache").exists(), "isolated_empty_bytecode_namespace")
        row = dict(complete=False, modules=None, maps=None, files={}, error=None)
        self.obs["snapshots"][phase] = row
        try:
            self._critical_links()
            modules, maps = self._modules(), self._maps()
            row.update(modules=modules, maps=maps)
            targets = {r["file"] for r in modules.values() if r["kind"] == "file"}
            targets.update(maps["files"])
            targets.update(self.expected)
            need(len(targets) <= FILE_CAP, "bounded_loaded_file_union")
            for name in sorted(targets):
                previous = self.obs["preflight"].get(name) if phase == "before" else None
                if previous is not None:
                    need(previous["pin"] == self.expected[name]
                         and old.metadata(Path(name)) == previous["after"], "preimport_SHA_still_current")
                    row["files"][name] = dict(previous)
                else:
                    self._file(name, row["files"])
            self._critical_links()
            last = self._maps()
            row["maps_after"] = last
            need(last["files"] == maps["files"] and last["kernel_executable"] == maps["kernel_executable"]
                 and self._modules() == modules, "loaded_set_stable_during_snapshot")
            need(all(not r["cleanup_errors"] for r in self.obs["readers"]) and not self.obs["cleanup_errors"],
                 "current_epoch_reader_cleanup")
            actual = self.obs["actual_IO_reservations"]
            need(actual == dict(
                bytes=sum(r["reserved_bytes"] for r in self.obs["readers"]) + self.obs["maps_reads"] * (MAP_CAP + 1),
                calls=sum(r["read_calls"] for r in self.obs["readers"]) + self.obs["maps_reads"],
                opens=sum(r["opens"] for r in self.obs["readers"]) + self.obs["maps_reads"]),
                "actual_per_request_global_account_join")
            need(sum(r["reserved_bytes"] for r in self.obs["readers"])
                 + self.obs["maps_reads"] * (MAP_CAP + 1) <= self.obs["reserved_bytes"],
                 "actual_reader_requests_within_reserved_bound")
            if phase == "before":
                self._after_budget(row)
            if phase == "after":
                first = self.obs["snapshots"]["before"]
                need(first["complete"] and modules == first["modules"]
                     and maps["files"] == first["maps"]["files"]
                     and maps["kernel_executable"] == first["maps"]["kernel_executable"]
                     and row["files"] == first["files"], "same_complete_loaded_epoch_before_after")
            row["complete"] = True
            return row
        except BaseException as error:
            row["error"] = dict(type=type(error).__name__, message=str(error)[:2000])
            raise
