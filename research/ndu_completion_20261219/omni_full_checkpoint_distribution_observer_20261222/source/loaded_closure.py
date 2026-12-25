"""SOURCE ONLY: official third-party records and observed loaded-file closure."""
import csv
from email.parser import Parser
import importlib.metadata
import io
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import time
import types
import zipfile
from official_wheels import JIEBA_SOURCE_KIND, normalized, parse_record, require, top_level_dist_info
from torch_overlay import identity, snapshot, write_new
from shared_anonymous import Reference, SENTINEL, observe_many, parse as parse_mapping
from provider_cuda_copy import (NAME as CUDA_COPY_NAME, VERSION as CUDA_COPY_VERSION,
    PROVIDER as CUDA_COPY_PATH, REFERENCE as CUDA_COPY_REFERENCE, verify_copy as verify_cuda_copy)

TORCH_ENTRY_IDENTITY = {"bytes": 130530, "sha256":
    "bd4a10ff16357ed78f45aaf4b46ce5b771fdc0e8549402206e324d0eb792c672"}
TORCH_VIRTUAL_MODULES = {
    "torch.ops": ("torch._ops", "ops", "_Ops", "_ops.py",
        {"bytes": 67363, "sha256": "55e4d9a86949d4960649283a43d2a09e20340f7d5fd8e83621646be5806cd72a"}),
    "torch.classes": ("torch._classes", "classes", "_Classes", "_classes.py",
        {"bytes": 1786, "sha256": "0db3dc302e28fd085065ea2883ce33fa4af406b9fd1439f2a431f053e9a764b9"})}


GOOGLE_NAMESPACE_SOURCE = {
    "module": "google", "distribution": "google-colab", "version": "1.0.0",
    "path": "/usr/local/lib/python3.13/dist-packages/google/__init__.py",
    "repository": "googlecolab/colabtools",
    "commit": "b82964b68358d9e6304689cc3db59b5e035a88ad",
    "member": "google/__init__.py",
    "git_blob": "ad2916be4ab6255dc8d87961ef621679f501c4f6",
    "identity": {"bytes": 774,
        "sha256": "c2ae5d4e8e9c6e95ab2b0ffaa19dbb5ebcaf85f78743452b4d0f8d215ce9be02"}}


CORE = {
    "nvidia-cublas": "13.1.1.3", "nvidia-cuda-runtime": "13.0.96",
    "nvidia-cufft": "12.0.0.61", "nvidia-cufile": "1.15.1.6",
    "nvidia-cuda-cupti": "13.0.85", "nvidia-curand": "10.4.0.35",
    "nvidia-cusolver": "12.0.4.66", "nvidia-cusparse": "12.6.3.3",
    "nvidia-nvjitlink": ">=13.0.88,<14", "nvidia-cuda-nvrtc": "13.0.88",
    "nvidia-nvtx": "13.0.85", "cuda-pathfinder": "1.10.0",
    "nvidia-cudnn-cu13": "9.24.0.43", "nvidia-cusparselt-cu13": "0.8.1",
    "nvidia-nccl-cu13": "2.30.7", "nvidia-nvshmem-cu13": "3.4.5", "triton": "3.8.0"}
SYSTEM_ROOTS = (Path("/usr/lib"), Path("/usr/lib64-nvidia"), Path("/lib"),
                Path("/usr/local/lib/python3.13"))
DEVICE_RULES = {"/dev/nvidia0": ("nvidia", 0), "/dev/nvidiactl": ("nvidia", 255),
                "/dev/nvidia-uvm": ("nvidia-uvm", 0), "/dev/nvidia-uvm-tools": ("nvidia-uvm", 1)}


# cuda-toolkit 13.0.3.0 official METADATA, full wheel SHA verified offline:
# metadata SHA256 3e28bf0013ae8db8cf863ae392897248f4a1ff6c946fe966547fd4b6c44c0057.
def native_version_allowed(name, version):
    if not isinstance(version, str):
        return False
    if name == "cuda-bindings":
        return bool(re.fullmatch(r"13\.\d+\.\d+", version)) and (
            tuple(map(int, version.split("."))) >= (13, 0, 3))
    if name != "nvidia-nvjitlink":
        return version == CORE[name]
    if len(version) > 64 or not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*))*", version):
        return False
    release = tuple(map(int, version.split(".")))
    release += (0,) * max(0, 3 - len(release))
    return (13, 0, 88) <= release < (14, 0, 0)


def snapshot_native_versions(output, deadline, emit):
    require(not any(n == "torch" or n.startswith("torch.") for n in sys.modules),
            "native_versions_before_torch_import")
    rows = {}
    for name, rule in {**CORE, "cuda-bindings": ">=13.0.3,<14; three-part 13.x release"}.items():
        row = {"requirement": rule, "version": None, "accepted": False,
               "distribution_root": None, "metadata_error": None,
               "official_file_identity_verified": False}
        try:
            dist = importlib.metadata.distribution(name)
            row["version"] = dist.version
            row["distribution_root"] = str(dist.locate_file(""))
            require(normalized(dist.metadata["Name"]) == name, "queried_distribution_name")
            row["accepted"] = native_version_allowed(name, dist.version)
        except Exception as exc:
            row["metadata_error"] = {"type": type(exc).__name__, "message": str(exc)[:2048]}
        rows[name] = row
    raw = (json.dumps({"schema": "hepta.omni.native-version-observation.v1", "files_attested": False,
                      "rows": rows}, sort_keys=True, separators=(",", ":")) + "\n").encode()
    require(len(raw) <= 32768, "native_version_observation_bound")
    write_new(output / "NATIVE_VERSION_PLAN.json", raw)
    emit({"event": "native_versions_observed_before_large_downloads", "rows": rows})
    require(time.monotonic() < deadline, "native_versions_before_setup_deadline")
    for name, row in rows.items():
        require(row["metadata_error"] is None, "native_metadata_available:" + name)
        require(row["accepted"], "fixed_native_version:" + name)
    return rows


def wheel_destination(base, name):
    parts = PurePosixPath(name).parts
    require(parts and ".." not in parts, "no_relocated_parent_in_loaded_record")
    if parts[0].endswith(".data"):
        if len(parts) < 3 or parts[1] not in ("purelib", "platlib"):
            return None
        parts = parts[2:]
    return base.joinpath(*parts)


def code_member(name):
    return name.endswith((".py", ".pyd", ".dylib", "/METADATA", "/WHEEL")) or ".so" in Path(name).name


class LoadedClosure:
    def __init__(self, wheels, torch_members, overlay, private_wheels, wheelhouse,
                 expected_base, trusted, output, deadline, emit, native_versions):
        self.wheels, self.deadline, self.emit, self.output = wheels, deadline, emit, output
        self.output.mkdir(exist_ok=False)
        self.known, self.checked, self.distributions, self.observations = {}, {}, {}, []
        self.virtual_modules, self.virtual_module_objects = {}, {}
        self.official_source_members = {}
        self.trusted = {str(Path(p).resolve(strict=True)): row for p, row in trusted.items()}
        self.provider_system, self.provider_devices, self.owner_index = {}, {}, None
        self.observation_bytes = 0
        self.module_snapshots, self.module_rejections, self.diagnostic_errors = [], [], []
        self.maps_snapshots, self.maps_rejections = [], []
        self.shared_anonymous_observations = []
        self.provider_cuda_copies = {}
        self.diagnostic_reserved_bytes = 0
        self.native_versions = native_versions
        self.expected_base = {normalized(k): v for k, v in expected_base.items()}
        record = torch_members["torch-2.14.1+cu130.dist-info/RECORD"]
        self.wheels.cache[("torch", "2.14.1+cu130")] = {
            "receipt": {"name": "torch", "version": "2.14.1+cu130", "origin": "fixed_full_wheel_stage_A2"},
            "rows": parse_record(record)}
        for item in private_wheels:
            path = wheelhouse / item["filename"]
            observed, _ = identity(path, deadline)
            require(observed["sha256"] == item["sha256"] and
                    (item.get("size") is None or observed["bytes"] == item["size"]), "private_whole_wheel_identity")
            with zipfile.ZipFile(path) as archive:
                record_name = top_level_dist_info(archive.namelist(), item["name"], item["version"], "RECORD")
                require(archive.getinfo(record_name).file_size <= 4 << 20, "private_wheel_record_bound")
                rows = parse_record(archive.read(record_name))
                require(record_name in rows and rows[record_name] is None, "private_record_self_blank")
            key = (normalized(item["name"]), item["version"])
            require(key not in self.wheels.cache, "no_duplicate_private_distribution")
            self.wheels.cache[key] = {"receipt": {"name": key[0], "version": key[1],
                "origin": "fixed_pinned_private_wheel", **observed}, "rows": rows}
        require(str(Path(overlay["overlay"]).resolve()) == sys.path[0], "official_overlay_resolution_first")

    def _remember(self, path, expected, owner, allow_link=False):
        require(allow_link or not path.is_symlink(), "no_unverified_distribution_link")
        actual_path = path.resolve(strict=True)
        actual, before = identity(actual_path, self.deadline)
        require(actual == expected, "official_distribution_member_bytes:" + str(path))
        key = str(actual_path)
        if key in self.known:
            require(self.known[key]["identity"] == actual, "shared_distribution_bytes_agree")
        self.known[key] = {"identity": actual, "stat": before, "owner": owner}
        return key

    def _jieba_local_metadata(self, dist, base, official):
        """Observe local build records; never label them official source bytes."""
        require((normalized(dist.metadata["Name"]), dist.version) == ("jieba", "0.42.1") and
                official["receipt"].get("origin") == JIEBA_SOURCE_KIND, "jieba_source_scope")
        names = [str(n) for n in (dist.files or [])]
        require(0 < len(names) <= 512 and len(set(names)) == len(names), "jieba_local_record_count")
        meta = top_level_dist_info(names, "jieba", "0.42.1", "METADATA")
        record = top_level_dist_info(names, "jieba", "0.42.1", "RECORD")
        wheel = meta.rsplit("/", 1)[0] + "/WHEEL"
        require(wheel in names and record.rsplit("/", 1)[0] == meta.rsplit("/", 1)[0],
                "jieba_same_local_metadata_owner")
        observed, bodies = {}, {}
        for member in (meta, wheel, record):
            path = base / member
            require(not path.is_symlink() and path.resolve(strict=True) == path and
                    not path.parent.is_symlink(), "jieba_local_metadata_regular_origin")
            actual, before = identity(path, self.deadline)
            require(actual["bytes"] <= 131072, "jieba_local_metadata_bound")
            with path.open("rb") as f:
                body = f.read(131073)
            require({"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()} == actual and
                    identity(path, self.deadline) == (actual, before), "jieba_local_metadata_stable")
            observed[str(path)] = {"identity": actual, "stat": before,
                                  "scope": "local_build_metadata_not_official_wheel"}
            bodies[member] = body
        metadata = Parser().parsestr(bodies[meta].decode("utf-8"))
        tags = Parser().parsestr(bodies[wheel].decode("utf-8"))
        require(metadata.get_all("Name") == ["jieba"] and metadata.get_all("Version") == ["0.42.1"] and
                not metadata.get_all("Requires-Dist") and not metadata.get_all("Provides-Extra"),
                "jieba_local_name_version_no_new_requirements")
        installed_tags = set(tags.get_all("Tag", []))
        require(tags.get_all("Wheel-Version") == ["1.0"] and
                tags.get_all("Root-Is-Purelib") == ["true"] and "py3-none-any" in installed_tags and
                installed_tags <= {"py2-none-any", "py3-none-any"}, "jieba_local_pure_python_layout")
        rows, seen = [], set()
        for row in csv.reader(io.StringIO(bodies[record].decode("utf-8"), newline="")):
            require(len(row) == 3 and row[0] not in seen, "jieba_local_record_unique_rows")
            name = row[0]
            path = PurePosixPath(name)
            require(not path.is_absolute() and str(path) == name and "\\" not in name and
                    ".." not in path.parts, "jieba_local_record_safe_path")
            seen.add(name)
            if row[1] == row[2] == "" and name != record:
                require(name.startswith("jieba/") and "/__pycache__/" in name and name.endswith(".pyc"),
                        "jieba_only_unattested_bytecode_record_rows")
                continue
            require(not code_member(name) or name in official["rows"] or name in (meta, wheel),
                    "jieba_no_extra_declared_executable_member")
            rows.append(row)
        require(seen == set(names), "jieba_local_file_listing_agrees_with_record")
        encoded = io.StringIO(newline="")
        csv.writer(encoded).writerows(rows)
        parsed = parse_record(encoded.getvalue().encode())
        require(parsed.get(record, False) is None and
                all(parsed.get(n) == row for n, row in official["rows"].items()) and
                all(parsed.get(n) == observed[str(base / n)]["identity"] for n in (meta, wheel)),
                "jieba_local_record_self_consistency_with_official_source")
        return observed

    def distribution(self, dist, fetch=True):
        name, version = normalized(dist.metadata["Name"]), dist.version
        if name in self.distributions:
            require(self.distributions[name]["version"] == version, "one_loaded_distribution_version")
            return
        if name in self.expected_base:
            require(version == self.expected_base[name], "unchanged_declared_base_version:" + name)
        key = (name, version)
        require(fetch or key in self.wheels.cache, "new_unattested_distribution_after_network_close")
        official = self.wheels.record(dist) if fetch else self.wheels.cache[key]
        base = Path(dist.locate_file("")).resolve(strict=True)
        require(base == Path("/usr/local/lib/python3.13/dist-packages") or
                base in {Path(p) for p in sys.path[:2]}, "bounded_distribution_origin")
        source_members = official["receipt"].get("origin") == JIEBA_SOURCE_KIND
        local_metadata = self._jieba_local_metadata(dist, base, official) if source_members else {}
        count, record_count = 0, 0
        for member, row in official["rows"].items():
            if row is None or (not code_member(member) and name != "setuptools" and not source_members):
                continue
            path = wheel_destination(base, member)
            if path is None:
                continue
            if source_members:
                require(member.startswith("jieba/") and path.resolve(strict=True) == path and
                        not any(p.is_symlink() for p in path.parents if p.is_relative_to(base)),
                        "jieba_source_member_regular_origin")
            self._remember(path, row, name, allow_link=name == "torch")
            record_count += 1
            count += int(code_member(member))
        if name == "setuptools":
            require(record_count == len(official["rows"]) - 1, "complete_setuptools_loaded_record")
        if source_members:
            require(record_count == 54 and count == 23, "jieba_complete_official_package_members")
        require(count > 0 and len(self.known) <= 100000, "official_code_closure_bound")
        self.distributions[name] = {"version": version, "base": str(base), "verified_code_files": count,
                                    "verified_record_files": record_count, "official": official["receipt"]}
        if source_members:
            self.distributions[name].update(verification_kind=JIEBA_SOURCE_KIND,
                local_build_metadata=local_metadata, official_wheel_claimed=False)

    def preimport_native(self):
        require(not any(n == "torch" or n.startswith("torch.") for n in sys.modules),
                "native_provenance_before_torch_import")
        require(set(self.native_versions) == set(CORE) | {"cuda-bindings"},
                "complete_native_version_observation")
        current = {}
        for name in [*CORE, "cuda-bindings"]:
            dist = importlib.metadata.distribution(name)
            row = self.native_versions[name]
            require(row["metadata_error"] is None and row["accepted"] and
                    dist.version == row["version"] and native_version_allowed(name, dist.version),
                    "native_version_unchanged_since_observation:" + name)
            current[name] = dist
        for dist in current.values():
            self.distribution(dist)
        required = set(self.expected_base) | {key[0] for key in self.wheels.cache} | {"setuptools"}
        for name in sorted(required):
            self.distribution(importlib.metadata.distribution(name))
        self.emit({"event": "official_native_preimport_closed", "distributions": self.distributions,
                   "known_files": len(self.known), "native_operations_executed": 0})

    def _index_owners(self):
        chosen = {}
        for dist in importlib.metadata.distributions():
            name = normalized(dist.metadata["Name"])
            chosen.setdefault(name, dist)
        require(len(chosen) <= 2048, "provider_distribution_metadata_bound")
        owners, count = {}, 0
        for name, dist in chosen.items():
            for member in dist.files or []:
                if not code_member(str(member)):
                    continue
                path = Path(dist.locate_file(member)).resolve()
                owners.setdefault(str(path), {})[name] = dist
                count += 1
                require(count <= 1000000, "provider_record_index_bound")
        self.owner_index = owners

    def _provider_system(self, path):
        # Provider Python/OS/driver is an explicit trust boundary, not a wheel claim.
        require(not any(x in path.parts for x in ("site-packages", "dist-packages")) and
                any(path.is_relative_to(root.resolve()) for root in SYSTEM_ROOTS),
                "unowned_loaded_file_outside_declared_system_roots")
        st = path.stat()
        require(st.st_uid == 0 and not (st.st_mode & 0o022), "readonly_provider_system_file")
        actual, before = identity(path, self.deadline)
        row = {"identity": actual, "stat": before, "scope": "provider_OS_Python_driver"}
        if str(path) in self.provider_system:
            require(self.provider_system[str(path)] == row, "provider_system_file_changed")
        self.provider_system[str(path)] = row

    def _provider_cuda_copy(self, filename, path, context):
        require(context is not None and context.get("stage") == "mapped_file" and
                filename == CUDA_COPY_PATH and str(path) == CUDA_COPY_PATH,
                "provider_cuda_exact_mapped_role")
        observed = {"path": filename, "stage": "pending"}
        context["provider_cuda_observation"] = observed
        registered = {"path": CUDA_COPY_REFERENCE, "complete": False, "identity": None, "stat": None,
                      "partial_read_bytes_on_failure": None, "reader": "original_torch_overlay.identity",
                      "reference_output_root": str(self.wheels.output)}
        observed["registered_installed_read"] = registered
        actual, before = identity(Path(CUDA_COPY_REFERENCE), self.deadline)
        registered.update(identity=actual, stat=before, complete=True)
        row = verify_cuda_copy(self.wheels.cache.get((CUDA_COPY_NAME, CUDA_COPY_VERSION)),
            self.distributions.get(CUDA_COPY_NAME), self.known.get(CUDA_COPY_REFERENCE),
            context.get("mapped_regions"), self.deadline, observed, registered)
        if filename in self.provider_cuda_copies:
            require(self.provider_cuda_copies[filename] == row, "provider_cuda_copy_unchanged")
        self.provider_cuda_copies[filename] = row
        self.checked[filename] = row["identity"]

    def _device(self, filename):
        # Observe only four declared character nodes. Never open/hash a device.
        require(filename in DEVICE_RULES, "undeclared_device_mapping")
        path = Path(filename)
        st = path.lstat()
        require(not path.is_symlink() and stat.S_ISCHR(st.st_mode), "ordinary_character_device_node")
        allowed_gids = {0}
        for line in Path("/etc/group").read_text().splitlines():
            parts = line.split(":")
            if len(parts) == 4 and parts[0] in {"video", "render"} and parts[2].isdigit():
                allowed_gids.add(int(parts[2]))
        mode = stat.S_IMODE(st.st_mode)
        require(st.st_uid == 0 and st.st_gid in allowed_gids and mode in {0o600, 0o660, 0o666},
                "declared_device_ownership_and_permissions")
        character, majors = False, {}
        for line in Path("/proc/devices").read_text().splitlines():
            if line == "Character devices:":
                character = True
            elif line == "Block devices:":
                character = False
            elif character:
                parts = line.split()
                if len(parts) == 2 and parts[0].isdigit():
                    majors.setdefault(parts[1], []).append(int(parts[0]))
        driver, minor = DEVICE_RULES[filename]
        names = {"nvidia", "nvidia-frontend"} if driver == "nvidia" else {driver}
        registered = [(name, major) for name in names for major in majors.get(name, [])]
        expected_major = 195 if driver == "nvidia" else os.major(st.st_rdev)
        require(len(registered) == 1 and registered[0][1] == expected_major and
                os.major(st.st_rdev) == expected_major and os.minor(st.st_rdev) == minor,
                "declared_device_registered_driver_major_minor")
        row = {"path": filename, "dev": st.st_dev, "inode": st.st_ino, "rdev": st.st_rdev,
               "major": os.major(st.st_rdev), "minor": os.minor(st.st_rdev), "uid": st.st_uid,
               "gid": st.st_gid, "mode": mode, "ctime_ns": st.st_ctime_ns,
               "driver": registered[0][0], "contents_read_or_verified": False}
        if filename in self.provider_devices:
            require(self.provider_devices[filename] == row, "device_node_identity_changed")
        self.provider_devices[filename] = row
        return row

    def _official_google_namespace(self, filename, path, owners, fetch, context):
        # One pinned official source member; never attest the whole provider package.
        fixed = GOOGLE_NAMESPACE_SOURCE
        require(context.get("module_name") == "google", "google_namespace_exact_module")
        require(fetch is True, "google_namespace_first_observation_before_network_close")
        require(type(filename) is str and filename == fixed["path"] and
                str(path) == fixed["path"], "google_namespace_exact_regular_origin")
        require(set(owners) == {"google-colab"}, "google_namespace_single_distribution_owner")
        dist = owners["google-colab"]
        name, version = normalized(dist.metadata["Name"]), dist.version
        context["active_distribution_owner"] = {"name": name, "version": version}
        require(name == "google-colab" and version == "1.0.0",
                "google_namespace_fixed_owner_version")
        base = Path(dist.locate_file(""))
        require(str(base) == "/usr/local/lib/python3.13/dist-packages" and
                base.resolve(strict=True) == base, "google_namespace_exact_owner_root")
        node = path.lstat()
        require(stat.S_ISREG(node.st_mode) and not path.is_symlink() and
                node.st_uid == 0 and not (node.st_mode & 0o022) and
                node.st_size == fixed["identity"]["bytes"],
                "google_namespace_ordinary_root_owned_extent")
        key = self._remember(path, fixed["identity"], "official_source_member:google-colab")
        row = {"module": "google", "path": key, "distribution": name, "version": version,
               "official_source": fixed, "whole_distribution_verified": False}
        if key in self.official_source_members:
            require(self.official_source_members[key] == row,
                    "google_namespace_source_binding_unchanged")
        self.official_source_members[key] = row
        self.checked[key] = dict(fixed["identity"])

    def _loaded(self, filename, fetch, context=None):
        path = Path(filename).resolve(strict=True)
        if context is not None:
            context.update(resolved_path=str(path), distribution_owners=[],
                           active_distribution_owner=None)
        key = str(path)
        if key == CUDA_COPY_PATH:
            self._provider_cuda_copy(filename, path, context)
            return
        if key in self.known:
            require(snapshot(path) == self.known[key]["stat"], "known_loaded_file_changed")
            self.checked[key] = self.known[key]["identity"]
            return
        if key in self.trusted:
            self._remember(path, self.trusted[key], "frozen_task_source_or_input")
            self.checked[key] = self.trusted[key]
            return
        if any(x in path.parts for x in ("site-packages", "dist-packages")):
            if self.owner_index is None:
                self._index_owners()
            owners = self.owner_index.get(key, {})
            require(owners, "loaded_third_party_file_has_distribution_owner")
            if context is not None:
                context["distribution_owners"] = [
                    {"name": normalized(dist.metadata["Name"]), "version": dist.version}
                    for dist in owners.values()]
            if context is not None and context.get("module_name") == "google":
                self._official_google_namespace(filename, path, owners, fetch, context)
                return
            for dist in owners.values():
                if context is not None:
                    context["active_distribution_owner"] = {
                        "name": normalized(dist.metadata["Name"]), "version": dist.version}
                self.distribution(dist, fetch=fetch)
            require(key in self.known, "loaded_third_party_file_in_official_record")
            self.checked[key] = self.known[key]["identity"]
        else:
            self._provider_system(path)
            self.checked[key] = self.provider_system[key]["identity"]

    def _virtual_torch_source(self, name, module, filename, fetch, context):
        # Only the two official ModuleType instances; never resolve their sentinels.
        owner_name, attr, class_name, sentinel, expected = TORCH_VIRTUAL_MODULES[name]
        torch, owner = sys.modules.get("torch"), sys.modules.get(owner_name)
        require(type(torch) is types.ModuleType and type(owner) is types.ModuleType,
                "virtual_torch_real_module_owners")
        owner_vars, torch_vars = vars(owner), vars(torch)
        kind = owner_vars.get(class_name)
        require(type(kind) is type and kind.__bases__ == (types.ModuleType,) and
                vars(kind).get("__module__") == owner_name and
                kind.__qualname__ == class_name,
                "virtual_torch_exact_owner_class")
        require(type(module) is kind and module is sys.modules.get(name) and
                module is owner_vars.get(attr) and module is torch_vars.get(attr),
                "virtual_torch_same_registered_object")
        require(vars(module).get("__name__") == name and filename == sentinel and
                vars(kind).get("__file__") == sentinel and
                vars(module).get("__file__", sentinel) == sentinel,
                "virtual_torch_exact_name_and_sentinel")
        sources = []
        for obj, leaf, expected_identity in ((torch, "__init__.py", TORCH_ENTRY_IDENTITY),
                                             (owner, sentinel, expected)):
            source = vars(obj).get("__file__")
            require(type(source) is str and Path(source).is_absolute() and
                    Path(source).name == leaf, "virtual_torch_absolute_owner_source")
            self._loaded(source, fetch, context)
            resolved = str(Path(source).resolve(strict=True))
            known = self.known.get(resolved)
            require(known is not None and known["owner"] == "torch" and
                    known["identity"] == expected_identity,
                    "virtual_torch_official_owner_identity")
            sources.append({"path": resolved, "identity": dict(expected_identity)})
        row = {"module": name, "sentinel": sentinel, "owner_module": owner_name,
               "class": class_name, "source_files": sources,
               "scope": "official virtual module; no sentinel file is opened"}
        if name in self.virtual_modules:
            require(self.virtual_modules[name] == row and
                    self.virtual_module_objects[name] is module,
                    "virtual_torch_identity_unchanged")
        self.virtual_modules[name] = row
        self.virtual_module_objects[name] = module

    def _write_diagnostic(self, name, raw):
        # Share the existing 8 MiB per observation / 32 MiB total cap.
        require(len(raw) <= 8 << 20 and self.observation_bytes + len(raw) <= 32 << 20,
                "complete_loaded_observations_fit_artifact_contract")
        self.observation_bytes += len(raw)
        self.diagnostic_reserved_bytes += len(raw)
        write_new(self.output / name, raw)

    def _snapshot_modules(self, label, modules):
        row = {"label": label, "file": label + ".modules.json",
               "identity": None, "persisted": False}
        self.module_snapshots.append(row)
        raw = (json.dumps({"label": label, "stage": "modules_precheck", "modules": modules,
                           "admission_checked": False}, sort_keys=True, allow_nan=False,
                          separators=(",", ":")) + "\n").encode()
        row["identity"] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        self._write_diagnostic(row["file"], raw)
        row["persisted"] = True

    def _record_module_rejection(self, context, error):
        # This record never permits a rejected file and never replaces its exception.
        row = {**context, "failure_type": type(error).__name__, "failure_rule": str(error),
               "module_snapshot": (dict(self.module_snapshots[-1]) if self.module_snapshots else None),
               "rejection_record_persisted": False, "rejection_record_identity": None}
        self.module_rejections.append(row)
        try:
            content = {key: value for key, value in row.items() if key not in
                       {"rejection_record_persisted", "rejection_record_identity"}}
            raw = (json.dumps(content, sort_keys=True, allow_nan=False,
                              separators=(",", ":")) + "\n").encode()
            self._write_diagnostic(context["label"] + ".rejection.json", raw)
            row["rejection_record_identity"] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            row["rejection_record_persisted"] = True
        except BaseException as logging_error:
            self.diagnostic_errors.append({"label": context["label"],
                "failure_type": type(logging_error).__name__, "message": str(logging_error)})

    def _snapshot_maps(self, label):
        row = {"label": label, "file": label + ".maps.raw", "identity": None,
               "persisted": False, "read_complete": False, "observed_bytes": None}
        self.maps_snapshots.append(row)
        with Path("/proc/self/maps").open("rb") as source:
            raw = source.read((8 << 20) + 1)
        row["observed_bytes"] = len(raw)
        require(len(raw) <= 8 << 20, "native_maps_raw_byte_bound")
        row["read_complete"] = True
        row["identity"] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        self._write_diagnostic(row["file"], raw)
        row["persisted"] = True
        return raw

    def _record_maps_rejection(self, context, error):
        row = {**context, "failure_type": type(error).__name__, "failure_rule": str(error),
               "module_snapshot": (dict(self.module_snapshots[-1]) if self.module_snapshots else None),
               "maps_snapshot": (dict(self.maps_snapshots[-1]) if self.maps_snapshots else None),
               "rejection_record_persisted": False, "rejection_record_identity": None}
        self.maps_rejections.append(row)
        try:
            body = {key: value for key, value in row.items() if key not in
                    {"rejection_record_persisted", "rejection_record_identity"}}
            raw = (json.dumps(body, sort_keys=True, allow_nan=False,
                              separators=(",", ":")) + "\n").encode()
            self._write_diagnostic(context["label"] + ".maps.rejection.json", raw)
            row["rejection_record_identity"] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            row["rejection_record_persisted"] = True
        except BaseException as logging_error:
            self.diagnostic_errors.append({"label": context["label"], "stage": "maps_rejection",
                "failure_type": type(logging_error).__name__, "message": str(logging_error)})

    def _observe_shared_anonymous(self, label, rows):
        record = {"label": label, "passed": False, "reference": None,
                  "probe_closed": None, "regions": [], "failure": None}
        self.shared_anonymous_observations.append(record)
        reference, first_error = None, None
        try:
            with Reference(self.deadline) as reference:
                record["reference"] = reference.record
                self._write_diagnostic(label + ".shared_reference.maps.raw", reference.raw)
                regions, checked_raw = observe_many(rows, reference.record, self.deadline)
                self._write_diagnostic(label + ".shared_checked.maps.raw", checked_raw)
                record["regions"] = regions
            require(reference.closed, "shared_anon_reference_closed")
            record["passed"] = True
        except BaseException as error:
            first_error = error
            record["failure"] = {"type": type(error).__name__, "rule": str(error),
                                 "mapping_row": getattr(error, "mapping_row", None)}
        finally:
            record["probe_closed"] = reference.closed if reference is not None else None
            try:
                raw = (json.dumps(record, sort_keys=True, allow_nan=False,
                                  separators=(",", ":")) + "\n").encode()
                self._write_diagnostic(label + ".shared_anonymous.json", raw)
            except BaseException as logging_error:
                self.diagnostic_errors.append({"label": label, "stage": "shared_anonymous",
                    "failure_type": type(logging_error).__name__, "message": str(logging_error)})
                if first_error is None:
                    first_error = logging_error
                else:
                    first_error.add_note("shared_anon_diagnostic_failed: " + repr(logging_error))
        if first_error is not None:
            raise first_error

    def _observe_maps(self, label, fetch):
        context = {"label": label, "stage": "maps_snapshot", "module_loop_completed": True,
                   "line_number": None, "line_text": None, "parsed_fields": None,
                   "module_name": None, "original_filename": None, "resolved_path": None}
        try:
            raw = self._snapshot_maps(label)
            context["stage"] = "maps_decode"
            text = raw.decode("utf-8")
            mapped, first_lines, shared_rows, shared_origins = {}, {}, [], {}
            for number, line in enumerate(text.splitlines(), 1):
                parts = line.split(maxsplit=5)
                context.update(stage="maps_parse", line_number=number, line_text=line,
                               parsed_fields=list(parts), original_filename=None, resolved_path=None)
                if len(parts) != 6 or not parts[5].startswith("/"):
                    continue
                context["original_filename"] = parts[5]
                if parts[5] == SENTINEL:
                    parsed = parse_mapping(line)
                    shared_origins[(parsed["start"], parsed["end"])] = (number, line, list(parts))
                    shared_rows.append(parsed)
                    continue
                require(not parts[5].endswith(" (deleted)"), "no_deleted_loaded_native_file")
                first_lines.setdefault(parts[5], (number, line, list(parts)))
                mapped.setdefault(parts[5], []).append(parts[:5])
            if shared_rows:
                context.update(stage="shared_anonymous_data", line_number=None, line_text=None,
                               parsed_fields=None, original_filename=SENTINEL, resolved_path=None)
                try:
                    self._observe_shared_anonymous(label, shared_rows)
                except BaseException as error:
                    bad = getattr(error, "mapping_row", None)
                    if bad is not None and (bad["start"], bad["end"]) in shared_origins:
                        number, line, parts = shared_origins[(bad["start"], bad["end"])]
                        context.update(line_number=number, line_text=line, parsed_fields=parts)
                    raise
            context.update(stage="maps_count", line_number=None, line_text=None,
                           parsed_fields=None, original_filename=None, mapped_files=len(mapped))
            require(len(mapped) <= 1024, "native_mapping_count_bound")
            device_rows = {}
            for filename, regions in mapped.items():
                context.pop("provider_cuda_observation", None)
                context.pop("mapped_regions", None)
                number, line, parts = first_lines[filename]
                context.update(stage="mapped_file", line_number=number, line_text=line,
                               parsed_fields=parts, original_filename=filename, resolved_path=None,
                               distribution_owners=[], active_distribution_owner=None)
                if Path(filename).is_relative_to("/dev"):
                    context["stage"] = "mapped_device"
                    device_rows[filename] = {"node": self._device(filename), "mapped_regions": regions}
                else:
                    if filename == CUDA_COPY_PATH:
                        context["mapped_regions"] = regions
                    self._loaded(filename, fetch, context)
            return mapped, device_rows
        except BaseException as error:
            self._record_maps_rejection(context, error)
            raise

    def diagnostics(self):
        return {"module_snapshots": list(self.module_snapshots),
                "module_rejections": list(self.module_rejections),
                "maps_snapshots": list(self.maps_snapshots),
                "maps_rejections": list(self.maps_rejections),
                "shared_anonymous_observations": list(self.shared_anonymous_observations),
                "official_byte_equivalent_provider_files": dict(self.provider_cuda_copies),
                "io_or_budget_errors": list(self.diagnostic_errors),
                "diagnostic_reserved_bytes": self.diagnostic_reserved_bytes,
                "observation_and_diagnostic_reserved_bytes": self.observation_bytes,
                "scope": "sampled code provenance plus controlled shared-anonymous data metadata; no memory sandbox"}

    def observe(self, label, fetch):
        module_objects = dict(sys.modules)
        modules = {name: getattr(module, "__file__", None) for name, module in module_objects.items()}
        require(len(modules) <= 16384, "loaded_module_count_bound")
        context = {"label": label, "stage": "modules_snapshot", "module_name": None,
                   "original_filename": None, "resolved_path": None}
        try:
            self._snapshot_modules(label, modules)
            for name, filename in modules.items():
                context.update(stage="module_loop", module_name=name,
                               original_filename=filename, resolved_path=None,
                               distribution_owners=[], active_distribution_owner=None)
                if name in TORCH_VIRTUAL_MODULES:
                    self._virtual_torch_source(name, module_objects[name], filename, fetch, context)
                    continue
                if not filename or filename.startswith("<"):
                    continue
                require(not filename.endswith((".pyc", ".pyo")), "no_unbound_loaded_bytecode")
                self._loaded(filename, fetch, context)
        except BaseException as error:
            self._record_module_rejection(context, error)
            raise
        mapped, device_rows = self._observe_maps(label, fetch)
        row = {"label": label, "modules": modules, "mapped_files": sorted(mapped),
               "virtual_modules": dict(self.virtual_modules),
               "official_source_members": dict(self.official_source_members),
               "checked_files": dict(self.checked), "official_distributions": self.distributions,
               "provider_system_trust_boundary": self.provider_system,
               "official_byte_equivalent_provider_files": dict(self.provider_cuda_copies),
               "provider_device_observations": device_rows,
               "shared_anonymous_data_observations": list(self.shared_anonymous_observations),
               "wire_bytes": self.wheels.wire_bytes, "http_requests": len(self.wheels.requests)}
        raw = (json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode()
        require(len(raw) <= 8 << 20 and self.observation_bytes + len(raw) <= 32 << 20,
                "complete_loaded_observations_fit_artifact_contract")
        self.observation_bytes += len(raw)
        write_new(self.output / (label + ".json"), raw)
        self.observations.append(label)
        self.emit({"event": "loaded_closure_verified", "label": label, "modules": len(modules),
                   "native_mapped_files": len(mapped), "checked_files": len(self.checked),
                   "official_distributions": len(self.distributions), "network_enabled": fetch})
        return {"modules": len(modules), "native_files": len(mapped),
                "checked_files": len(self.checked), "distributions": len(self.distributions)}

    def close(self):
        for filename, previous in self.provider_cuda_copies.items():
            context = {"stage": "mapped_file", "mapped_regions": previous["mapped_regions"]}
            self._provider_cuda_copy(filename, Path(filename), context)
        for item in self.distributions.values():
            for path, row in item.get("local_build_metadata", {}).items():
                actual, before = identity(Path(path), self.deadline)
                require(actual == row["identity"] and before == row["stat"],
                        "jieba_local_build_metadata_changed_at_close")
        for filename in list(self.provider_devices):
            self._device(filename)
        for path, item in {**self.known, **self.provider_system}.items():
            actual, before = identity(Path(path), self.deadline)
            require(actual == item["identity"] and before == item["stat"], "loaded_closure_changed_at_close")
        return {"native_versions": self.native_versions, "official_distributions": self.distributions,
                "verified_potential_code_files": len(self.known),
                "actually_observed_files": len(self.checked), "observations": self.observations,
                "virtual_modules": dict(self.virtual_modules),
                "official_source_members": dict(self.official_source_members),
                "provider_system_files": len(self.provider_system), "wire_bytes": self.wheels.wire_bytes,
                "official_byte_equivalent_provider_files": dict(self.provider_cuda_copies),
                "http_requests": self.wheels.requests, "all_known_files_unchanged": True,
                "protected_reference_attempts": self.wheels.protected_reference_attempts,
                "retained_reference_reserved_bytes": self.wheels.retained_reference_bytes,
                "provider_devices": self.provider_devices, "device_contents_verified": False,
                "pristine_environment_claimed": False}
