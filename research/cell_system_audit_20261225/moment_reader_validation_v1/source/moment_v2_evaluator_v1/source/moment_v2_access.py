"""Controller-local access limits for one explicitly admitted independent moment V2 evaluation."""
import os
import pathlib
import stat
import sys
import time
from bindings import require, pin, pinned, decode
from moment_v2_gate import UNIT
from moment_v2_runtime import operation_id, scope_ids


class Access:
    def __init__(self, config, deadline_ns):
        self.config, self.deadline = config, deadline_ns
        self.root = pathlib.Path(config["output_directory"]) / "units/a3.s0"
        self.outputs = (pathlib.Path(config["output_directory"]), pathlib.Path(config["transport_root"]))
        curator = decode(pinned(config["curator_result"], 1048576))
        self.labels = curator["outputs"]["evaluator/V2.labels.jsonl"]
        self.denied = {r["path"] for name, r in curator["outputs"].items()
                       if name.startswith(("sealed/", "train/")) or name in ("evaluator/V1.labels.jsonl", "validation/V1.inputs.jsonl")}
        self.operations, self.reader_reserved = [], 0
        self.label_reads, self.label_gate = 0, None
        self.windows, self.chunks = None, None

    def install(self):
        sys.addaudithook(self._audit)

    def bind_windows(self, windows):
        require(self.windows is None and len(windows) == 151, "one complete prelabel V2 binding")
        self.windows = [w.a2() for w in windows]
        self.chunks = [self.windows[i:i + 64] for i in range(0, 151, 64)]
        require([len(c) for c in self.chunks] == [64, 64, 23], "exact complete original chunks")

    def open_labels(self, completed_pin):
        completed = decode(pinned(completed_pin, 1048576))
        require(self.label_gate is None and self.label_reads == 0
                and completed["schema"] == "hepta.learn.moment-v2-predictions.v1"
                and completed["method"] == self.config["method"]
                and completed["moment_result"] == self.config["moment_result"]
                and completed["post_result_verification"] == self.config["post_result_verification"]
                and completed["Reader_completed_records"] == 302
                and len(self.operations) == 6 and self.reader_reserved == 302
                and completed["label_file_opened"] is False
                and completed["original_candidate"] == self.config["candidate"]
                and completed["original_parent"] == self.config["parent"], "both original predictions first")
        ids = [w["window_id"] for w in self.windows]
        require(all([p["id"] for p in completed["groups"][side]["predictions"]] == ids
                    for side in ("parent", "candidate")), "both full prediction populations")
        self.label_gate = dict(completed_pin)

    def close_labels(self):
        require(self.label_gate is not None and self.label_reads == 1, "one complete authorized V2 label read")
        self.label_gate = None

    def _dispatch(self, executable, argv, cwd, environment):
        from process_once import ENV
        cfg = self.config
        require(self.windows is not None and type(argv) is list and len(argv) == 5
                and executable == argv[0] == cfg["a2_binary"]["path"]
                and argv[1] == "--input" and argv[3] == "--input-sha256" and environment == ENV,
                "only the exact qualified ordinary A2 executable may be dispatched")
        input_pin = pin(argv[2], 1048576)
        require(input_pin["sha256"] == argv[4], "literal just-prepared invocation input")
        inv = decode(pinned(input_pin, 1048576))
        stage, ordinal, slot = inv["phase"], inv["ordinal"], inv["checkpoint_slot"]
        require(stage in ("validation_parent", "validation_candidate"), "no next-use, training or E dispatch")
        side = "parent" if stage == "validation_parent" else "candidate"
        require(type(ordinal) is int and 0 <= ordinal < 3 and slot == side,
                "three complete V2 chunks per head")
        order = [(s, i) for s in ("parent", "candidate") for i in range(3)]
        require(len(self.operations) < 6 and (side, ordinal) == order[len(self.operations)],
                "six operations in the frozen paired order")
        expected, head = self.chunks[ordinal], {"kind": "file", "artifact": cfg[side]}
        operation = operation_id(stage, ordinal)
        scope, run = scope_ids(cfg["study_id"], operation)
        require(inv["invocation_id"] == operation and operation not in self.operations
                and inv["mode"] == "owned_chunk" and inv["unit_id"] == UNIT
                and inv["arm"] == "box_lsq" and inv["seed"] == 20261223101
                and inv["learning_generation"] == 2 and inv["head"] == head
                and inv["scope_id"] == scope and inv["run_id"] == run
                and inv["windows"] == expected and inv["profile"] == cfg["profile"]
                and inv["executable_sha256"] == cfg["a2_binary"]["sha256"]
                and inv["frozen_source_manifest_sha256"] == cfg["a2_source_manifest"]["sha256"]
                and inv["output_directory"] == str(self.root / operation)
                and inv["unit_output_directory"] == str(self.root)
                and inv["transport_directory"] == str(pathlib.Path(cfg["transport_root"]) / operation)
                and pathlib.Path(input_pin["path"]) == self.root / (operation + ".INPUT.json")
                and pathlib.Path(cwd) == self.root / ("phase." + operation)
                and inv["clock"]["deadline_monotonic_ns"] == self.deadline
                and time.monotonic_ns() < self.deadline, "exact new original invocation scope and deadline")
        require(self.reader_reserved + len(expected) <= 302, "hard prospective Reader capacity")
        self.operations.append(operation)
        self.reader_reserved += len(expected)

    def _audit(self, event, args):
        if event == "subprocess.Popen":
            self._dispatch(args[0], args[1], args[2], args[3])
        elif event.startswith(("socket.", "ctypes.dlopen")) or event in {
                "os.system", "os.exec", "os.posix_spawn", "os.fork", "os.forkpty"}:
            raise ValueError("paired controller forbids unscoped execution: " + event)
        elif event == "import" and args[0].split(".")[0] in ("numpy", "scipy", "autograd"):
            raise ValueError("independent moment V2 evaluation does not activate a training solver")
        elif event in {"os.remove", "os.rename", "os.rmdir", "os.link", "os.symlink",
                       "os.truncate", "os.chmod", "os.chown", "os.utime"}:
            raise ValueError("paired controller forbids original mutation: " + event)
        elif event == "os.mkdir":
            require(any(pathlib.Path(args[0]).absolute().is_relative_to(root) for root in self.outputs),
                    "new paired result/socket directories only")
        elif event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
            path = pathlib.Path(os.fsdecode(args[0])).absolute()
            require("sealed" not in path.parts and str(path) not in self.denied, "no E or training-role read")
            if str(path) == self.labels["path"]:
                require(self.label_gate is not None and self.label_reads == 0, "both predictions precede sole label read")
                self.label_reads += 1
            mode, flags = args[1], args[2]
            writing = bool(mode and any(c in mode for c in "wax+")) or bool(
                flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
            if writing:
                # Popen(stdin=DEVNULL) opens this standard device O_RDWR before spawning.
                devnull = (str(path) == os.devnull and not path.is_symlink()
                           and stat.S_ISCHR(path.stat().st_mode)
                           and path.stat().st_rdev == os.makedev(1, 3)
                           and (flags & (os.O_WRONLY | os.O_RDWR)) == os.O_RDWR
                           and not (flags & (os.O_CREAT | os.O_TRUNC | os.O_APPEND)))
                require(devnull or any(path.is_relative_to(root) for root in self.outputs),
                        "original artifacts stay immutable; only standard DEVNULL process input is exempt")
