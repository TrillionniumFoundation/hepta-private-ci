"""Three fixed arithmetic paths; expected outputs never enter these call interfaces."""
import ctypes
import os
from pathlib import Path
import stat
import sys

import actor_numeric_interface as numeric
from benchmark_io import need, pin, meta
from elf_shared_abi import inspect_owned_shared_elf
from english_pair_math import Q24, rnd
from english_pair_fit import critic_projections, critic_scores

ENTRY = "ndu_actor_q24_row_v1"
ROW_BYTES, PARAM_BYTES, OUT_BYTES = 6432, 25632, 40
ROWS, NATIVE_CAP = 240, 960


def original_reader(model, feature, control, legal, work):
    projected = critic_projections(model, feature, work)
    scores = critic_scores(model, projected, control, work)
    return projected, scores, numeric.selector(scores, legal)


def python_fused(model, feature, control, legal, work):
    need(len(feature) == 2 and all(len(x) == 384 for x in feature)
         and len(control) == 32 and len(legal) == 4 and legal[3]
         and all(type(v) is bool for v in legal)
         and all(type(x) is int and abs(x) <= Q24
                 for part in (*feature, control) for x in part),
         "same full public input domain")
    projected, scores = [], []
    for action in range(4):
        pair = []
        for side in range(2):
            weights = model["heads_q24"][action][side]
            need(len(weights) == 384 and all(type(w) is int and abs(w) <= Q24 for w in weights)
                 and sum(map(abs, weights)) <= 3*Q24, "same side parameter domain")
            total = 0
            for j in range(384):
                total += weights[j] * feature[side][j]
                work["side_products"] = work.get("side_products", 0)+1
            need(abs(total) <= 3*Q24*Q24, "same proven side accumulator range")
            pair.append(rnd(total, Q24))
            work["side_RNE"] = work.get("side_RNE", 0)+1
        row = model["control"][action]
        weights, bias = row["weights_q24"], row["bias_q24"]
        need(len(weights) == 32 and all(type(w) is int and abs(w) <= Q24 for w in weights)
             and sum(map(abs, weights)) <= Q24//2 and
             type(bias) is int and abs(bias) <= Q24//8, "same control parameter domain")
        total = bias * Q24
        for j in range(32):
            total += weights[j] * control[j]
            work["control_products"] = work.get("control_products", 0)+1
        need(abs(total) <= 5*Q24*Q24//8, "same control including bias accumulator range")
        mixed = pair[0]+pair[1]+rnd(total, Q24)
        work["control_RNE"] = work.get("control_RNE", 0)+1
        need(abs(mixed) <= 53*Q24//8, "same complete mixed range")
        limited = max(-Q24//16, min(Q24//16, mixed))
        work["clips"] = work.get("clips", 0)+int(limited != mixed)
        scores.append(limited*16384)
        projected.append(pair)
    work["rows"] = work.get("rows", 0)+1
    return projected, scores, numeric.selector(scores, legal)


def guarded(raw):
    initial = b"\xa5"*16+raw+b"\xa5"*16
    memory = (ctypes.c_ubyte*len(initial)).from_buffer_copy(initial)
    return memory, initial, ctypes.cast(ctypes.byref(memory, 16), ctypes.c_void_p)


class NativeBatch:
    """Only public packed rows and accepted parameter bytes reach the original ELF."""
    def __init__(self, budget, source, source_observation, parameters, parameter_pin, elf_pin):
        self.budget, self.source = budget, Path(source)
        self.fd, self.library, self.function = None, None, None
        self.parameters, self.parameter_pin, self.elf_pin = parameters, parameter_pin, elf_pin
        self.elf_observation = source_observation["ACTOR.so"]
        self.attempts, self.returns = 0, 0
        self.load_attempts, self.load_returns = 0, 0
        need(pin(parameters) == parameter_pin and len(parameters) == PARAM_BYTES,
             "exact accepted parameter bytes")
        need(self.elf_observation["pin"] == elf_pin, "original ELF in admitted private source")

    def held_bytes(self):
        b = self.budget
        need(self.fd is not None, "held original ELF descriptor")
        os.lseek(self.fd, 0, os.SEEK_SET)
        chunks, size, cap = [], 0, self.elf_pin["bytes"]
        while True:
            b.tick()
            count = min(65536, cap-size+1)
            need(count > 0, "held ELF EOF sentinel")
            b.bump("read_attempts", 1, 16384)
            b.bump("read_requested_bytes", count, 512<<20)
            raw = os.read(self.fd, count)
            b.bump("read_returned_bytes", len(raw), 512<<20)
            size += len(raw)
            need(size <= cap, "held ELF exact extent")
            if not raw:
                break
            chunks.append(raw)
        data = b"".join(chunks)
        need(pin(data) == self.elf_pin and
             meta(os.fstat(self.fd)) == self.elf_observation["metadata"] ==
             meta(os.stat(self.source/"ACTOR.so", follow_symlinks=False)),
             "same complete ELF and descriptor/named metadata")
        return data

    def load(self):
        need(self.load_attempts == 0 and sys.platform == "linux" and
             sys.byteorder == "little" and os.uname().machine in ("x86_64", "amd64")
             and ctypes.sizeof(ctypes.c_void_p) == ctypes.sizeof(ctypes.c_uint64) == 8,
             "one Linux x86-64 LP64 target load")
        path = self.source/"ACTOR.so"
        need(path.resolve(strict=True) == path and stat.S_ISREG(path.lstat().st_mode),
             "canonical private original ELF")
        self.fd = self.budget.open(path, os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW|os.O_NONBLOCK)
        inventory = inspect_owned_shared_elf(self.held_bytes(), (ENTRY,))
        need(inventory["dynamic_exports"] == [ENTRY] and
             inventory["unresolved_imports"] == ["abort"], "unchanged export/import ABI")
        self.inventory = inventory
        self.load_attempts = 1
        self.budget.native_event({"kind":"load_attempt","elf":self.elf_pin,
                                 "parameters":self.parameter_pin,"native_cap":NATIVE_CAP})
        self.library = ctypes.CDLL("/proc/self/fd/"+str(self.fd), mode=os.RTLD_LOCAL|os.RTLD_NOW)
        self.function = getattr(self.library, ENTRY)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64]*3
        self.function.restype = ctypes.c_uint64
        self.load_returns = 1
        self.budget.native_event({"kind":"loaded","entry":ENTRY,"load_returns":1})

    def prepare(self, packed_rows):
        need(len(packed_rows) == ROWS*ROW_BYTES and self.function is not None,
             "preallocated complete public row matrix")
        self.parameter_memory, self.parameter_initial, self.parameter_pointer = guarded(self.parameters)
        self.rows, self.outputs = [], []
        for index in range(ROWS):
            self.rows.append(guarded(packed_rows[index*ROW_BYTES:(index+1)*ROW_BYTES]))
            self.outputs.append(guarded(b"\xa5"*OUT_BYTES))
        return {"rows":ROWS,"input_bytes":len(packed_rows),"parameter_bytes":PARAM_BYTES,
                "output_bytes":ROWS*OUT_BYTES,"guards_per_allocation":32}

    def reset_outputs(self):
        need(bytes(self.parameter_memory) == self.parameter_initial, "parameters before pass")
        for memory, initial, _ in self.outputs:
            ctypes.memmove(ctypes.addressof(memory), initial, len(initial))

    def call(self, index):
        need(type(index) is int and 0 <= index < ROWS and self.returns == self.attempts < NATIVE_CAP,
             "bounded sequential native pass call")
        self.attempts += 1
        status = int(self.function(self.rows[index][2], ROW_BYTES,
                                  self.parameter_pointer, PARAM_BYTES,
                                  self.outputs[index][2], OUT_BYTES))
        self.returns += 1
        return status

    def capture_prefix(self, statuses):
        need(0 <= len(statuses) <= ROWS, "bounded raw native returned prefix")
        same_parameters = bytes(self.parameter_memory) == self.parameter_initial
        out = []
        for index, status in enumerate(statuses):
            row_memory, row_initial, _ = self.rows[index]
            output_memory, output_initial, _ = self.outputs[index]
            full = bytes(output_memory)
            raw = full[16:16+OUT_BYTES]
            out.append({"index":index,"status_word":str(status),"output_hex":raw.hex(),
                        "input_unchanged":bytes(row_memory) == row_initial,
                        "parameters_unchanged":same_parameters,
                        "output_guards_unchanged":
                        full[:16] == output_initial[:16] and full[-16:] == output_initial[-16:]})
        return out

    def read_pass(self, statuses, out):
        need(len(statuses) == ROWS and type(out) is list and not out,
             "fresh complete native output")
        out.extend(self.capture_prefix(statuses))
        for record in out:
            need(record["status_word"] == "0" and record["input_unchanged"]
                 and record["parameters_unchanged"] and record["output_guards_unchanged"],
                 "native status and all allocation guards")
            scores, selected = numeric.decode_output(bytes.fromhex(record["output_hex"]))
            record.update(scores_q32=scores, selected=selected)
        return out

    def finish(self):
        need(self.load_attempts == self.load_returns == 1 and
             self.attempts == self.returns == NATIVE_CAP, "one load and exactly 960 native calls")
        self.held_bytes()
        need(bytes(self.parameter_memory) == self.parameter_initial, "final parameter allocation")
        return {"complete":True,"load_attempts":1,"load_returns":1,
                "native_attempts":self.attempts,"native_returns":self.returns,
                "elf":self.elf_pin,"parameters":self.parameter_pin,"inventory":self.inventory,
                "old_181_proof_applies":False,"universal_backend_refinement_proved":False}

    def close(self):
        if self.fd is not None:
            fd, self.fd = self.fd, None
            self.budget.close(fd)
        # Keep CDLL and caller buffers alive through runtime-after and process exit.
