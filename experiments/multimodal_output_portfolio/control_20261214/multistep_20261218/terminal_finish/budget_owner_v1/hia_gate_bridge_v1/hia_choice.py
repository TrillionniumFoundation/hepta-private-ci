"""Use the previously validated native integer gate before a shared-owner action."""
import ctypes
from dataclasses import asdict
import hashlib
import os
from pathlib import Path
import platform
import sys
import threading
import time

from owner import restore_checkpoint

SCORES = {0: (0, 2, 1, -1), 1: (0, -1, 2, -1), 7: (1, -1, -1, -1)}
POSITION = {0: 0, 1: 1, 7: 2}


class HiaChoice:
    def __init__(self, library, protocol):
        if "torch" in sys.modules:
            raise RuntimeError("Native library admission precedes model loading")
        raw = Path(library).read_bytes()
        identity = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                    "git_blob": hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()}
        if identity != protocol["native_artifact"]["identity"]:
            raise ValueError("Exactly the already validated shared-library bytes are required")
        if (sys.platform != "linux" or platform.machine() != "x86_64" or sys.byteorder != "little"
                or ctypes.sizeof(ctypes.c_void_p) != 8
                or ctypes.sizeof(ctypes.c_int32) != 4 or ctypes.sizeof(ctypes.c_uint32) != 4):
            raise ValueError("The registered x86_64 SysV scalar ABI is required")
        self.library = ctypes.CDLL(str(Path(library).resolve()), mode=os.RTLD_LOCAL | os.RTLD_NOW)
        self.function = self.library.select_muni_action
        self.function.argtypes = [ctypes.c_int32, ctypes.c_int32, ctypes.c_uint32] + [ctypes.c_int32] * 4
        self.function.restype = ctypes.c_uint32
        self.entered, self.completed, self.records = 0, 0, []
        self.thread = threading.get_ident()
        self.binding = {"identity": identity, "library": str(Path(library).resolve()),
                        "platform": platform.platform(), "machine": platform.machine(),
                        "signature": "u32 select_muni_action(i32,i32,u32,i32,i32,i32,i32)",
                        "load_mode": "RTLD_LOCAL|RTLD_NOW", "loaded": True,
                        "torch_imported": False, "native_calls_at_admission": 0,
                        "new_compilation": False, "tensor_backend_changed": False}

    def choose(self, cursor, checkpoint):
        from adapter import cursor_binding_sha, cursor_state_sha
        if threading.get_ident() != self.thread:
            raise RuntimeError("The registered choice sequence is serial on its creating thread")
        cursor._validate()
        if cursor_binding_sha(cursor) != checkpoint.binding_sha256:
            raise ValueError("Choice and real cursor bindings differ")
        owner = restore_checkpoint(checkpoint, cursor_state_sha(cursor))
        before = owner.receipt()
        k = cursor.k
        if (type(k) is not int or k not in POSITION or before["cap"] != 16
                or before["terminal_reserve"] != 2 or before["inherited_calls"] != 0
                or len(before["operations"]) != POSITION[k]
                or before["revision"] != 2 * POSITION[k]
                or before["entered"] != 2 * k or before["completed"] != 2 * k
                or not all(row["complete"] for row in before["operations"])):
            raise ValueError("Only the registered live three-node path is admitted")
        budget = before["remaining_unentered_calls"]
        horizon = 3 - len(before["operations"])
        arguments = [k, budget, horizon, *SCORES[k]]
        for index, value in enumerate(arguments):
            low, high = (0, (1 << 32) - 1) if index == 2 else (-(1 << 31), (1 << 31) - 1)
            if type(value) is not int or not low <= value <= high:
                raise ValueError("Exact native ABI integers required; no ctypes truncation")
        row = {"arguments": arguments, "checkpoint": asdict(checkpoint),
               "owner_before": before, "owner_after": None, "action": None,
               "target_step": None, "allowance": None, "complete": False}
        self.records.append(row)
        started = time.perf_counter()
        self.entered += 1
        try:
            action = int(self.function(*arguments))
            self.completed += 1
            row["action"] = action
            if action not in (0, 1, 2):
                raise ValueError("Invalid or unsupported native action in the registered path")
            target = None if action == 0 else (1 if action == 1 else 7)
            allowance = 2 if action == 0 else 2 * (target - k)
            reserve = 0 if action == 0 else 2
            if allowance <= 0 or allowance + reserve > budget or (action != 0 and horizon < 2):
                raise ValueError("Native output does not fit the real action and terminal reserve")
            row.update(target_step=target, allowance=allowance, complete=True)
            return row
        finally:
            row["wall_seconds"] = time.perf_counter() - started
            row["owner_after"] = owner.receipt()
            if row["owner_after"] != before:
                row["complete"] = False
                raise RuntimeError("Selection changed or raced the authoritative owner")
