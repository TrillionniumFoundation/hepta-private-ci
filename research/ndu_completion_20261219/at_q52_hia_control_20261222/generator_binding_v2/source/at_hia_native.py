"""Bound the retained scalar HIA ELF to the existing at-node fourth ticket.

This module does not create a process, draw a ticket, run a model, or unload a
library. The existing outer owns the source freeze, numerical Epoch and H.
"""
import _thread
import ctypes
import hashlib
import math
import os
from pathlib import Path
import stat
import sys
import time
from at_q52_control import Q52, select_existing_at_ticket

ELF_NAME = "libat_q52_control.so"
ELF_PIN = dict(bytes=13720, sha256="4b4e6b21332945dc750349a3a2e37b2b98ffa46288c10f0c951aa17eeaf046f5")
SYMBOL = "at_q52_control"
MAX_BINDINGS, MAX_CALLS, MAX_READS = 1098, 618, 3


def need(ok, why):
    if not ok:
        raise ValueError(why)


def arguments(j, ticket):
    need(type(j) is int and 0 <= j <= 9, "hia_at_token_u64_domain")
    need(type(ticket) is int and 0 <= ticket < Q52, "hia_at_ticket_u64_domain")
    return j, ticket


def stamp(s):
    return {k: getattr(s, k) for k in ("st_dev", "st_ino", "st_mode", "st_nlink",
                                      "st_size", "st_mtime_ns", "st_ctime_ns")}


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def new_record():
    return dict(schema="hepta.at-hia-native.binding.v1", source=None, elf=dict(ELF_PIN),
        export=SYMBOL, abi="SysV AMD64 (u64,u64)->u64", host=None,
        open_attempted=0, open_returned=0, descriptor_closed=False,
        loads_started=0, loads_returned=0, load_ns=0, symbol_bound=False,
        bindings=0, calls_started=0, calls_returned=0, calls_verified=0,
        ffi_ns=0, comparison_ns=0, comparison_slots_reserved=0,
        u64_argument_words_reserved=0, u64_result_words_returned=0,
        read_calls=0, read_reserved_bytes=0, read_returned_bytes=0,
        hash_bytes=0, reads=[], calls=[], completed=False, first_error=None,
        cleanup_errors=[], native_traps_executed=0, fallback_calls=0,
        external_ticket_generation_cost=None, selector_physical_cost=None,
        loading_and_residency_physical_cost=None, ffi_physical_cost=None,
        source_comparison_units="reserved source-level slots, not hardware instructions",
        lifetime="CDLL/function retained through the outer after-Epoch and process exit; no dlclose",
        runtime_scope="same existing loaded-file Epoch, including this ELF and actual ctypes dependencies")


class AtHiaBinding:
    def __init__(self, source_root, *, record, deadline, final_deadline):
        need(type(record) is dict and record == new_record(), "fresh_hia_at_record")
        self.obs, self.deadline, self.final_deadline = record, deadline, final_deadline
        self.path = Path(source_root) / ELF_NAME
        self._fd, self._library, self._function, self._before = None, None, None, None
        self._closed, self._busy, self._thread = False, False, _thread.get_ident()
        need(type(deadline) in (int, float) and type(final_deadline) in (int, float)
             and math.isfinite(deadline) and math.isfinite(final_deadline)
             and time.monotonic() < deadline <= final_deadline, "hia_at_deadlines")
        need(self.path.is_absolute() and self.path.parent.resolve(strict=True) == self.path.parent,
             "hia_at_fixed_source_parent")
        record["source"] = str(self.path)

    def _error(self, error):
        if self.obs["first_error"] is None:
            self.obs["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])

    def _active(self):
        need(not self._closed and not self._busy and _thread.get_ident() == self._thread
             and self.obs["symbol_bound"] and self.obs["first_error"] is None
             and time.monotonic() < self.deadline, "hia_at_active_single_caller")

    def _read(self, phase, final=False):
        o = self.obs
        need(self._fd is not None and o["read_calls"] < MAX_READS
             and time.monotonic() < (self.final_deadline if final else self.deadline),
             "hia_at_read_cap_or_deadline")
        row = dict(phase=phase, before=None, after=None, pin=None, error=None)
        o["reads"].append(row)
        o["read_calls"] += 1
        o["read_reserved_bytes"] += ELF_PIN["bytes"] + 1
        try:
            row["before"] = stamp(os.fstat(self._fd))
            need(row["before"] == self._before == stamp(self.path.lstat()),
                 "hia_at_same_open_regular_image")
            raw = os.pread(self._fd, ELF_PIN["bytes"] + 1, 0)
            o["read_returned_bytes"] += len(raw); o["hash_bytes"] += len(raw)
            row["pin"] = pin(raw)
            row["after"] = stamp(os.fstat(self._fd))
            need(row["pin"] == ELF_PIN and row["after"] == self._before
                 and stamp(self.path.lstat()) == self._before,
                 "hia_at_complete_stable_image")
            return raw
        except BaseException as error:
            row["error"] = dict(type=type(error).__name__, message=str(error)[:1000])
            raise

    def open(self):
        o = self.obs
        try:
            need(not self._closed and o["open_attempted"] == 0
                 and _thread.get_ident() == self._thread
                 and time.monotonic() < self.deadline, "one_hia_at_open")
            host = dict(system=sys.platform, machine=os.uname().machine,
                byteorder=sys.byteorder, pointer_bytes=ctypes.sizeof(ctypes.c_void_p),
                long_bytes=ctypes.sizeof(ctypes.c_long), u64_bytes=ctypes.sizeof(ctypes.c_uint64))
            o["host"] = host
            need(host == dict(system="linux", machine="x86_64", byteorder="little",
                              pointer_bytes=8, long_bytes=8, u64_bytes=8), "hia_at_Linux_SysV_u64")
            need(self.path.resolve(strict=True) == self.path, "hia_at_canonical_ELF")
            s = self.path.lstat(); self._before = stamp(s)
            need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_size == ELF_PIN["bytes"],
                 "hia_at_single_link_regular_ELF")
            o["open_attempted"] += 1
            self._fd = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
            o["open_returned"] += 1
            raw = self._read("before_load")
            need(raw[:6] == b"\x7fELF\x02\x01" and int.from_bytes(raw[16:18], "little") == 3
                 and int.from_bytes(raw[18:20], "little") == 62, "hia_at_bound_ELF64_x86_64")
            o["loads_started"] += 1
            start = time.monotonic_ns()
            try:
                self._library = ctypes.CDLL("/proc/self/fd/" + str(self._fd),
                                             mode=os.RTLD_NOW | os.RTLD_LOCAL)
                o["loads_returned"] += 1
            finally:
                o["load_ns"] += time.monotonic_ns() - start
            self._function = getattr(self._library, SYMBOL)
            self._function.argtypes = [ctypes.c_uint64, ctypes.c_uint64]
            self._function.restype = ctypes.c_uint64
            need(self._function.argtypes == [ctypes.c_uint64, ctypes.c_uint64]
                 and self._function.restype is ctypes.c_uint64, "hia_at_exact_scalar_signature")
            self._read("after_load")
            need(time.monotonic() < self.deadline, "hia_at_load_deadline")
            o["symbol_bound"] = True
            return self
        except BaseException as error:
            self._error(error)
            raise

    def bind(self, control, deadline):
        try:
            self._active()
            need(type(control) is dict and control["admitted"] is True
                 and control["reached"] is False and "hia_native" not in control
                 and deadline <= self.deadline and self.obs["bindings"] < MAX_BINDINGS,
                 "hia_at_fresh_fixed_profile_binding")
            self.obs["bindings"] += 1
            control["hia_native"] = dict(binding_index=self.obs["bindings"] - 1,
                elf_sha256=ELF_PIN["sha256"], export=SYMBOL, call_index=None,
                reached=False, returned=False, verified=False)
        except BaseException as error:
            self._error(error)
            raise

    def select(self, j, ticket, *, initial_token, work):
        o = self.obs
        row = None
        try:
            self._active()
            j, ticket = arguments(j, ticket)
            control, nodes = work["at_control"], work["nodes"]
            local = control["hia_native"]
            need(control["admitted"] is True and control["reached"] is True
                 and control["node"] is nodes[-1] and len(nodes) == 4
                 and work["selected_policy"] == "mean600"
                 and nodes[0]["selected"] == initial_token
                 and nodes[1]["selected"] == 1 and nodes[2]["selected"] == j
                 and nodes[3]["ticket"] == ticket
                 and work["internal_tickets_consumed"] == 4
                 and local["call_index"] is None and not local["reached"],
                 "hia_at_actual_pt_and_existing_fourth_ticket")
            need(o["calls_started"] < MAX_CALLS, "hia_at_fixed_call_cap")
            row = dict(index=o["calls_started"], binding_index=local["binding_index"],
                mode=control["requested_mode"], initial_token=initial_token,
                refined_token=j, fourth_ticket=ticket, returned=None, expected=None,
                verified=False, ffi_ns=0, comparison_ns=0, error=None)
            o["calls"].append(row)
            local["call_index"], local["reached"] = row["index"], True
            o["calls_started"] += 1
            o["comparison_slots_reserved"] += 16
            o["u64_argument_words_reserved"] += 2
            self._busy = True
            start = time.monotonic_ns()
            try:
                selected = self._function(j, ticket)
                row["returned"] = selected
                local["returned"] = True
                o["calls_returned"] += 1
                o["u64_result_words_returned"] += 1
            finally:
                row["ffi_ns"] = time.monotonic_ns() - start
                o["ffi_ns"] += row["ffi_ns"]
                self._busy = False
            start = time.monotonic_ns()
            try:
                expected = select_existing_at_ticket(j, ticket)
                row["expected"] = expected
                need(type(selected) is int and selected in (0, 2) and selected == expected,
                     "hia_at_native_python_exact_return")
                row["verified"], local["verified"] = True, True
                o["calls_verified"] += 1
            finally:
                row["comparison_ns"] = time.monotonic_ns() - start
                o["comparison_ns"] += row["comparison_ns"]
            need(time.monotonic() < self.deadline, "hia_at_post_call_deadline")
            return selected
        except BaseException as error:
            if row is not None:
                row["error"] = dict(type=type(error).__name__, message=str(error)[:1000])
            self._error(error)
            raise

    def close(self):
        need(not self._closed and not self._busy and _thread.get_ident() == self._thread,
             "one_hia_at_close")
        self._closed = True
        primary = None
        if self._fd is not None:
            try:
                self._read("at_close", final=True)
            except BaseException as error:
                primary = error; self._error(error)
            fd, self._fd = self._fd, None
            try:
                os.close(fd)
                self.obs["descriptor_closed"] = True
            except BaseException as error:
                self.obs["cleanup_errors"].append(
                    dict(type=type(error).__name__, message=str(error)[:1000]))
                self._error(error)
                if primary is None:
                    primary = error
        else:
            self.obs["descriptor_closed"] = True
        self.obs["completed"] = (self.obs["symbol_bound"] and self.obs["first_error"] is None
            and self.obs["read_calls"] == 3 and self.obs["descriptor_closed"]
            and not self.obs["cleanup_errors"]
            and self.obs["calls_started"] == self.obs["calls_returned"] == self.obs["calls_verified"])
        if primary is not None:
            raise primary

