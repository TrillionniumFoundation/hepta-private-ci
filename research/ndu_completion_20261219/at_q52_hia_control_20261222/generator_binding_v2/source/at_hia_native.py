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
