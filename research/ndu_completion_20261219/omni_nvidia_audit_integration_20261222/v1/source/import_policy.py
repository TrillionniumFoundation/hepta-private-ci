"""SOURCE ONLY: new inference-job initialization contract; never changes old Q."""
from pathlib import Path
from threading import current_thread
import shutil
import stat
import sys
from checkpoint_http import allowed_url
from full_common import identity, require


class InferencePolicy:
    PHASES = ("provenance_before_import", "dependencies", "provenance_imported", "abi",
              "provenance_abi", "meta", "load", "ready", "generate", "done")
    PROVENANCE = {"provenance_before_import", "provenance_imported", "provenance_abi"}
    # OfficialWheels separately binds the sole NVIDIA URL, full wheel SHA and RECORD.
    OFFICIAL_HOSTS = {"pypi.org", "files.pythonhosted.org", "download.pytorch.org",
                      "download-r2.pytorch.org", "pypi.nvidia.com"}
    PROCESS_CAPS = {"ldconfig": 8, "ffmpeg": 1}

    def __init__(self, output, record):
        self.output, self.record = Path(output), record
        self.phase = "provenance_before_import"
        self.violations, self.process_attempts, self.network_attempts = [], [], []
        self.pending_spawn, self.spawn_backends = {}, []
        self.sources, self.binaries = {}, {}
        self._capture()

    def _capture(self):
        base = Path("/usr/local/lib/python3.13/dist-packages")
        fixed = {"stdlib/ctypes_util.py": Path("/usr/lib/python3.13/ctypes/util.py"),
                 "stdlib/subprocess.py": Path("/usr/lib/python3.13/subprocess.py"),
                 "torch/__init__.py": base / "torch/__init__.py",
                 "torch/cuda/__init__.py": base / "torch/cuda/__init__.py",
                 "torch/cuda/_utils.py": base / "torch/cuda/_utils.py"}
        finder = base / "cuda/pathfinder"
        paths = sorted(finder.rglob("*.py"))
        require(1 <= len(paths) <= 64 and all(not p.is_symlink() for p in paths),
                "bounded_actual_pathfinder_sources")
        for p in paths:
            fixed["pathfinder/" + str(p.relative_to(finder))] = p
        required = ("__init__.py", "_dynamic_libs/load_nvidia_dynamic_lib.py",
                    "_dynamic_libs/platform_loader.py", "_dynamic_libs/load_dl_linux.py")
        require(all("pathfinder/" + n in fixed for n in required), "actual_pathfinder_closure")
        total = 0
        destination = self.output / "runtime_sources"
        destination.mkdir()
        for name, path in sorted(fixed.items()):
            observed = identity(path, 262144)
            total += observed["bytes"]
            require(total <= 2 << 20, "runtime_source_observation_bound")
            target = destination / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as f:
                f.write(path.read_bytes())
            require(identity(target) == observed, "runtime_source_copy_identity")
            self.sources[name] = {"path": str(path), **observed}
        requested = {"ldconfig": Path("/sbin/ldconfig"),
                     "ffmpeg": Path(shutil.which("ffmpeg") or "/MISSING_FFMPEG")}
        for name, path in requested.items():
            resolved = path.resolve(strict=True)
            st = resolved.stat()
            require(stat.S_ISREG(st.st_mode) and st.st_uid == 0 and not (st.st_mode & 0o022),
                    "root_owned_readonly_initialization_binary")
            self.binaries[name] = {"requested": str(path), "resolved": str(resolved),
                                   **identity(resolved, 16 << 20)}
        self.ld_cache = identity("/etc/ld.so.cache", 2 << 20)
        self.record({"event": "new_runtime_initialization_observed", "sources": self.sources,
                     "binaries": self.binaries, "scope": "current new inference process; not recovery of old UNKNOWN"})

    def transition(self, phase):
        require(self.PHASES.index(phase) == self.PHASES.index(self.phase) + 1,
                "single_forward_lifecycle_transition")
        self.record({"event": "inference_phase", "from": self.phase, "to": phase})
        self.phase = phase
        self.pending_spawn.clear()

    def audit(self, event, args):
        try:
            return self._checked_audit(event, args)
        except BaseException as exc:
            self.violations.append({"event": event, "phase": self.phase,
                                    "error_type": type(exc).__name__})
            raise

    def _checked_audit(self, event, args):
        # An observed Popen may be followed immediately by CPython's spawn audit.
        # Pop before checking: a mismatch, replay, or intervening event cannot reuse it.
        thread = current_thread()
        pending = self.pending_spawn.pop(thread, None)
        if event == "os.posix_spawn":
            executable, argv, env = args
            require(self.phase in {"dependencies", "abi"} and pending is not None and
                    isinstance(executable, str) and Path(executable).is_absolute() and
                    executable == pending["executable"] and tuple(argv) == pending["argv"] and
                    isinstance(env, dict) and tuple(sorted(env.items())) == pending["env"],
                    "posix_spawn_requires_matching_immediate_Popen")
            row = {"name": pending["name"], "backend": event, "thread_ident": thread.ident,
                   "executable": executable, "argv": list(argv),
                   "matched_process_attempt": pending["attempt"], "one_shot": True}
            self.spawn_backends.append(row)
            self.record({"event": "declared_Popen_spawn_backend", **row})
            return
        if event == "subprocess.Popen":
            executable, argv, cwd, env = args
            name = None
            if (executable == "/sbin/ldconfig" and list(argv) == ["/sbin/ldconfig", "-p"]
                    and cwd is None and env == {"LC_ALL": "C", "LANG": "C"}):
                name = "ldconfig"
            if executable == "ffmpeg" and list(argv) == ["ffmpeg", "-version"] and cwd is None and env is None:
                name = "ffmpeg"
            used = [r["name"] for r in self.process_attempts]
            if (self.phase in {"dependencies", "abi"} and name in self.binaries and
                    used.count(name) < self.PROCESS_CAPS[name]):
                binding = self.binaries[name]
                found = Path(shutil.which("ffmpeg")) if name == "ffmpeg" and shutil.which("ffmpeg") else Path(binding["requested"])
                require(str(found.resolve(strict=True)) == binding["resolved"] and
                        identity(Path(binding["resolved"]), 16 << 20) ==
                        {k: binding[k] for k in ("bytes", "sha256")}, "initialization_binary_stable")
                row = {"name": name, "argv": list(argv), "phase": self.phase,
                       "owner_scope": "same owned process group; upstream performs direct wait"}
                self.process_attempts.append(row)
                self.record({"event": "declared_initialization_subprocess", **row})
                if isinstance(executable, str) and Path(executable).is_absolute() and isinstance(env, dict):
                    self.pending_spawn[thread] = {"name": name, "executable": executable,
                        "argv": tuple(argv), "env": tuple(sorted(env.items())),
                        "attempt": len(self.process_attempts) - 1}
                return
        if event in ("socket.getaddrinfo", "socket.connect", "socket.connect_ex"):
            if self.phase == "load" or self.phase in self.PROVENANCE:
                if event == "socket.getaddrinfo":
                    host, port = args[:2]
                    if isinstance(host, bytes):
                        host = host.decode("ascii")
                    require(port == 443, "https_download_port")
                    if self.phase == "load":
                        allowed_url("https://" + host)
                    else:
                        require(host in self.OFFICIAL_HOSTS, "official_provenance_https_host")
                self.network_attempts.append({"event": event, "phase": self.phase})
                return
        if event in ("socket.getaddrinfo", "socket.connect", "socket.connect_ex", "subprocess.Popen",
                     "os.system", "os.posix_spawn", "os.posix_spawnp", "os.exec", "resource.setrlimit"):
            raise RuntimeError("undeclared_full_inference_operation:" + event)

    def finish(self):
        require(identity("/etc/ld.so.cache", 2 << 20) == self.ld_cache, "ld_cache_changed")
        for item in self.sources.values():
            require(identity(item["path"], 262144) == {k: item[k] for k in ("bytes", "sha256")},
                    "initialization_source_changed")
        for item in self.binaries.values():
            require(str(Path(item["requested"]).resolve(strict=True)) == item["resolved"] and
                    identity(item["resolved"], 16 << 20) == {k: item[k] for k in ("bytes", "sha256")},
                    "initialization_binary_changed")
        require(not self.violations, "runtime_scope_violation_latched")
        return {"phase": self.phase, "sources_unchanged": True, "binaries_unchanged": True,
                "process_attempts": self.process_attempts, "network_event_count": len(self.network_attempts),
                "matched_spawn_backends": self.spawn_backends,
                "violations": self.violations, "ld_so_cache": self.ld_cache,
                "predeclared_process_caps": self.PROCESS_CAPS,
                "unknown_original_job_recovered": False}
