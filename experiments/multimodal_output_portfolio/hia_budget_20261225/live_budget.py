"""Research-only live call gate for the exact retained HIA budget ELF.

The caller explicitly chooses to load this known artifact on a compatible
research host. This grants no production authority and creates no deployment.
"""
import ctypes
import fcntl
import hashlib
import os
import platform
from pathlib import Path

import numpy as np


ELF_SHA256 = "eb552ed77389de7c7258df948f460a843e450d350b4b0e9b7e35deeb9f2d1a6f"
DEPTHS = (0, 16, 32, 64)
REJECT = (1 << 32)-1

# Linux x86-64 UAPI values, also checked against the execution host's
# /usr/include/x86_64-linux-gnu/bits/fcntl-linux.h. Some Python builds omit
# these names even though the kernel supports the same fcntl operations.
# A failed operation or missing seal remains an error; no unsealed fallback.
LINUX_SEAL_CONSTANTS = {"F_ADD_SEALS": 1033, "F_GET_SEALS": 1034,
                        "F_SEAL_SEAL": 1, "F_SEAL_SHRINK": 2,
                        "F_SEAL_GROW": 4, "F_SEAL_WRITE": 8}


class RetainedHiaBudget:
    def __init__(self, artifact):
        artifact = Path(artifact).resolve()
        image = artifact.read_bytes()
        if hashlib.sha256(image).hexdigest() != ELF_SHA256:
            raise ValueError("only the independently checked exact ELF is admitted")
        if platform.system() != "Linux" or platform.machine() not in ("x86_64", "AMD64"):
            raise ValueError("retained artifact requires Linux x86-64 SysV")
        if ctypes.sizeof(ctypes.c_void_p) != 8 or ctypes.sizeof(ctypes.c_uint32) != 4:
            raise ValueError("incompatible native scalar ABI")
        for name, value in LINUX_SEAL_CONSTANTS.items():
            if getattr(fcntl, name, value) != value:
                raise ValueError("incompatible Linux file-sealing ABI")
        fd = os.memfd_create("hepta-verified-budget", os.MFD_ALLOW_SEALING | os.MFD_CLOEXEC)
        try:
            offset = 0
            while offset < len(image):
                written = os.write(fd, image[offset:])
                if written <= 0:
                    raise OSError("incomplete retained image write")
                offset += written
            seals = (LINUX_SEAL_CONSTANTS["F_SEAL_WRITE"] | LINUX_SEAL_CONSTANTS["F_SEAL_GROW"]
                     | LINUX_SEAL_CONSTANTS["F_SEAL_SHRINK"] | LINUX_SEAL_CONSTANTS["F_SEAL_SEAL"])
            fcntl.fcntl(fd, LINUX_SEAL_CONSTANTS["F_ADD_SEALS"], seals)
            self.actual_seals = fcntl.fcntl(fd, LINUX_SEAL_CONSTANTS["F_GET_SEALS"])
            if self.actual_seals & seals != seals:
                raise OSError("retained image is not sealed")
            self.library = ctypes.CDLL(f"/proc/self/fd/{fd}")
        finally:
            os.close(fd)
        self.function = self.library.qvi_budget_transition
        self.function.argtypes = [ctypes.c_uint32]*4
        self.function.restype = ctypes.c_uint32
        self.records = []

    def transition(self, budget, stage, remaining, action):
        arguments = (budget, stage, remaining, action)
        if any(isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer))
               or not 0 <= int(v) <= REJECT for v in arguments):
            raise ValueError("arguments must be actual unsigned 32-bit integers")
        arguments = tuple(int(v) for v in arguments)
        result = int(self.function(*arguments))
        self.records.append({"arguments": list(arguments), "result": result})
        return result


class HiaGatedMomentCritic:
    """Use HIA return codes to admit actions before actual QVI execution."""
    def __init__(self, critic, stage, native, decision_type):
        if type(stage) is not int or not 0 <= stage < 4:
            raise ValueError("invalid frozen decision stage")
        expected = ("Emit",) if stage == 3 else ("Emit", "Continue")
        if (critic.maximum_steps != 64 or critic.budget_cap != 71
                or critic.action_names != expected or critic.profile.eta != 4.
                or critic.profile.reward_low != -.0355 or critic.profile.reward_high != 1.):
            raise ValueError("critic does not have the frozen control profile")
        self.critic, self.stage, self.native, self.decision_type = critic, stage, native, decision_type
        self.decisions = 0

    def choose(self, state, costs, controller_units):
        expected = [("Emit", 2, 0)]
        if self.stage < 3:
            expected.append(("Continue", DEPTHS[self.stage+1]-DEPTHS[self.stage], 3))
        if (controller_units != 1 or state.step_count != DEPTHS[self.stage]
                or [(c.name, c.spend, c.reserve_after) for c in costs] != expected):
            raise ValueError("caller supplied a different execution tariff or stage")
        codes = [self.native.transition(71, self.stage, state.remaining_budget, action)
                 for action in range(len(costs))]
        legal = np.array([code != REJECT for code in codes])
        if not np.any(legal):
            raise ValueError("HIA rejected the resource ledger before execution")
        moments, values = self.critic.predict([state])
        selected = int(np.argmin(np.where(legal, moments[0], np.inf)))
        code = codes[selected]
        if selected == 0:
            if not 128 <= code <= 195:
                raise RuntimeError("unexpected successful Emit code")
            remaining_after = code-128
        else:
            if not 3 <= code < 128:
                raise RuntimeError("unexpected successful Continue code")
            remaining_after = code
        charged = state.remaining_budget-remaining_after
        if charged != controller_units+costs[selected].spend:
            raise RuntimeError("HIA charged units differ from actual execution contract")
        self.decisions += 1
        return self.decision_type(selected, self.critic.action_names[selected],
                                  float(values[0, selected]), float(moments[0, selected]),
                                  charged, remaining_after)
