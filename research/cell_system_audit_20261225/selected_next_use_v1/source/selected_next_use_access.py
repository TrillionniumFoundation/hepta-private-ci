"""One-shot controller audit limits; this is not an OS isolation claim."""
import os
import pathlib
import stat
import sys
import time
from bindings import require, pin, pinned, decode, checked_path
from selected_next_use_contract import OPERATION, UNIT, SEED, ORIGINALS, HEAD_SHA


class Access:
    def __init__(self, config, deadline):
        self.config, self.deadline = config, deadline
        self.outputs = tuple(checked_path(config[k]) for k in ("output_directory", "transport_root"))
        self.root = self.outputs[0] / "units/a3.s0"
        self.window, self.operations, self.reader_reserved = None, [], 0

    def install(self):
        sys.addaudithook(self._audit)

    def bind(self, window):
        require(self.window is None and not self.operations, "bind one original input once")
        self.window = window

    def _dispatch(self, executable, argv, cwd, environment):
        from process_once import ENV
        cfg = self.config
        require(self.window is not None and not self.operations and self.reader_reserved == 0
                and type(argv) is list and len(argv) == 5
                and executable == argv[0] == cfg["a2_binary"]["path"]
                and argv[1] == "--input" and argv[3] == "--input-sha256" and environment == ENV,
                "one exact original A2 process, no other child or retry")
        original = pin(argv[2], 1048576)
        require(original["sha256"] == argv[4], "exact just-prepared input bytes")
        value = decode(pinned(original, 1048576))
        require(value["schema"] == "hepta.research.har.a2-invocation.v1"
                and value["mode"] == "owned_chunk" and value["phase"] == "next_use"
                and value["ordinal"] == 1 and value["checkpoint_slot"] == "selected_next_use"
                and value["invocation_id"] == OPERATION and value["unit_id"] == UNIT
                and value["arm"] == "box_lsq" and value["seed"] == SEED
                and value["learning_generation"] == 2
                and value["head"] == {"kind": "owner", "selection": ORIGINALS["owner_selection"]}
                and value["profile"] == cfg["profile"] and value["windows"] == [self.window]
                and value["executable_sha256"] == cfg["a2_binary"]["sha256"]
                and value["frozen_source_manifest_sha256"] == cfg["a2_source_manifest"]["sha256"]
                and value["scope_id"] == cfg["study_id"] + "." + OPERATION + ".scope"
                and value["run_id"] == cfg["study_id"] + "." + OPERATION + ".run"
                and value["output_directory"] == str(self.root / OPERATION)
                and value["unit_output_directory"] == str(self.root)
                and value["transport_directory"] == str(self.outputs[1] / OPERATION)
                and original["path"] == str(self.root / (OPERATION + ".INPUT.json"))
                and pathlib.Path(cwd) == self.root / ("phase." + OPERATION)
                and value["clock"]["deadline_monotonic_ns"] == self.deadline
                and 0 < value["clock"]["remaining_unit_active_ns"] <= 120_000_000_000
                and time.monotonic_ns() < self.deadline, "exact original-owner one-window dispatch")
        require(decode(pinned(ORIGINALS["owner_selection"], 65536))["head"]["json_sha256"] == HEAD_SHA,
                "unchanged original selection before the one dispatch")
        self.operations.append({"operation": OPERATION, "input": original})
        self.reader_reserved = 1

    def _audit(self, event, args):
        if event == "subprocess.Popen":
            self._dispatch(*args)
        elif event.startswith(("socket.", "ctypes.")) or event in {
                "os.system", "os.exec", "os.posix_spawn", "os.fork", "os.forkpty"}:
            raise ValueError("unscoped process/network/native activation: " + event)
        elif event == "import" and args[0].split(".")[0] in ("numpy", "scipy", "autograd", "ctypes"):
            raise ValueError("no numerical training or native activation in this controller")
        elif event in {"os.remove", "os.rename", "os.rmdir", "os.link", "os.symlink",
                       "os.truncate", "os.chmod", "os.chown", "os.utime"}:
            raise ValueError("no mutation/replacement of original artifacts: " + event)
        elif event == "os.mkdir":
            path = pathlib.Path(os.fsdecode(args[0])).absolute()
            require(".." not in path.parts and any(path.is_relative_to(r) for r in self.outputs),
                    "new evidence and transport directories only")
        elif event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
            path = pathlib.Path(os.fsdecode(args[0])).absolute()
            require(".." not in path.parts and not ({"sealed", "evaluator", "train", "validation"} & set(path.parts))
                    and not path.name.endswith((".jsonl", ".zip", ".npy", ".npz"))
                    and ".labels" not in path.name, "no role payload, raw dataset, labels, or E")
            mode, flags = args[1], args[2]
            writing = bool(mode and any(c in mode for c in "wax+")) or bool(
                flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
            if writing:
                devnull = (str(path) == os.devnull and not path.is_symlink()
                           and stat.S_ISCHR(path.stat().st_mode)
                           and path.stat().st_rdev == os.makedev(1, 3)
                           and (flags & (os.O_WRONLY | os.O_RDWR)) == os.O_RDWR
                           and not flags & (os.O_CREAT | os.O_TRUNC | os.O_APPEND))
                require(devnull or any(path.is_relative_to(root) for root in self.outputs),
                        "only the new output/transport and the real Popen DEVNULL input")
