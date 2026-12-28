"""Same accepted HIA ELF at actual owner query sites; no reference actor fallback."""
import ctypes
import hashlib
import os
from pathlib import Path
import stat
import sys

import actor_numeric_interface as numeric
from elf_shared_abi import inspect_owned_shared_elf
from lifecycle_io import need, pin, meta, raw_json

ENTRY = "ndu_actor_q24_row_v1"
ROW_BYTES, PARAM_BYTES, OUT_BYTES = 6432, 25632, 40
QUERY_CAP = 112


def guarded(data):
    initial = b"\xa5"*16 + data + b"\xa5"*16
    memory = (ctypes.c_ubyte*len(initial)).from_buffer_copy(initial)
    return memory, initial, ctypes.cast(ctypes.byref(memory,16),ctypes.c_void_p)


class NativeActor:
    """Only __call__(public_x, physical_legal) enters the inference interface."""
    def __init__(self, budget, source, source_observation, parameters, parameter_pin, elf_pin):
        self.budget, self.source = budget, Path(source)
        self.fd, self.library, self.function = None, None, None
        self.parameters, self.parameter_pin, self.elf_pin = parameters, parameter_pin, elf_pin
        self.elf_observation = source_observation["ACTOR.so"]
        need(pin(parameters) == parameter_pin and len(parameters) == PARAM_BYTES,
             "exact accepted current parameter buffer")
        need(self.elf_observation["pin"] == elf_pin, "original ELF copy source binding")
        self.record = {"schema":"hepta.hia.owner-native-calls.v1","complete":False,
            "target_load_attempts":0,"target_load_returns":0,
            "native_attempts":0,"native_returns":0,"calls":[],
            "actual_critic_HEAD_calls":0,"reference_actor_calls":0,
            "native_output_mask_selector_checks":0,
            "re_emissions":0,"fits":0,"encoder_forwards":0,
            "ranking_logits_not_calibrated_NDU":True,
            "universal_backend_refinement_proved":False,"old_181_proof_applies":False,
            "entry":ENTRY,"parameters":parameter_pin,"elf":elf_pin}

    def held_bytes(self):
        b = self.budget
        need(self.fd is not None, "held original target descriptor")
        os.lseek(self.fd,0,os.SEEK_SET)
        pieces, size, cap = [], 0, self.elf_pin["bytes"]
        while True:
            b.tick()
            count = min(65536,cap-size+1)
            need(count > 0, "held ELF EOF sentinel")
            b.bump("read_attempts",1,16384)
            b.bump("read_requested_bytes",count,512<<20)
            part = os.read(self.fd,count)
            b.bump("read_returned_bytes",len(part),512<<20)
            size += len(part)
            need(size <= cap, "held ELF exact extent")
            if not part:
                break
            pieces.append(part)
        raw = b"".join(pieces)
        need(pin(raw) == self.elf_pin and
             meta(os.fstat(self.fd)) == self.elf_observation["metadata"] ==
             meta(os.stat(self.source/"ACTOR.so",follow_symlinks=False)),
             "held descriptor, complete bytes and named ELF identity")
        return raw

    def load(self):
        self.budget.tick()
        need(self.record["target_load_attempts"] == 0 and
             sys.platform == "linux" and sys.byteorder == "little" and
             os.uname().machine in ("x86_64","amd64") and
             ctypes.sizeof(ctypes.c_void_p) == ctypes.sizeof(ctypes.c_uint64) == 8,
             "one admitted Linux x86-64 pointer/word load")
        path = self.source/"ACTOR.so"
        need(path.resolve(strict=True) == path and stat.S_ISREG(path.lstat().st_mode),
             "canonical private copy of original ELF")
        self.fd = self.budget.open(path,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW|os.O_NONBLOCK)
        raw = self.held_bytes()
        inventory = inspect_owned_shared_elf(raw,(ENTRY,))
        need(inventory["dynamic_exports"] == [ENTRY] and
             inventory["unresolved_imports"] == ["abort"], "same actual ELF import/export surface")
        self.record["inventory"] = inventory
        self.record["target_load_attempts"] = 1
        self.budget.native_event({"kind":"load_attempt","elf":self.elf_pin,
            "parameters":self.parameter_pin,"entry":ENTRY,"query_cap":QUERY_CAP,
            "inventory":inventory})
        self.library = ctypes.CDLL("/proc/self/fd/"+str(self.fd),
                                  mode=os.RTLD_LOCAL|os.RTLD_NOW)
        self.record["target_load_returns"] = 1
        self.function = getattr(self.library,ENTRY)
        self.function.argtypes = [ctypes.c_void_p,ctypes.c_uint64]*3
        self.function.restype = ctypes.c_uint64
        self.parameter_memory, self.parameter_initial, self.parameter_pointer = guarded(self.parameters)
        self.budget.native_event({"kind":"loaded","entry":ENTRY,"target_load_returns":1})

    def __call__(self, public_x, physical_legal):
        self.budget.tick()
        index = self.record["native_attempts"]
        need(self.function is not None and
             self.record["native_returns"] == index < QUERY_CAP, "bounded sequential real native calls")
        row = numeric.pack_row(public_x,physical_legal)
        public_key = pin(raw_json([public_x,physical_legal]))["sha256"]
        row_memory,row_initial,row_pointer = guarded(row)
        output_memory,output_initial,output_pointer = guarded(b"\xa5"*OUT_BYTES)
        call = {"index":index,"public_key_sha256":public_key,"row":pin(row),
                "parameters":self.parameter_pin,"returned":False}
        self.record["calls"].append(call)
        self.record["native_attempts"] += 1
        self.budget.native_event({"kind":"attempt",**call})
        status = int(self.function(row_pointer,ROW_BYTES,self.parameter_pointer,PARAM_BYTES,
                                   output_pointer,OUT_BYTES))
        self.record["native_returns"] += 1
        raw = bytes(output_memory)[16:16+OUT_BYTES]
        same_input = bytes(row_memory) == row_initial
        same_parameters = bytes(self.parameter_memory) == self.parameter_initial
        same_guards = (bytes(output_memory)[:16] == output_initial[:16] and
                       bytes(output_memory)[-16:] == output_initial[-16:])
        call.update(returned=True,status_word=str(status),output_hex=raw.hex(),
            input_unchanged=same_input,parameters_unchanged=same_parameters,
            output_guards_unchanged=same_guards)
        self.budget.native_event({"kind":"return",**call})
        need(status == 0 and same_input and same_parameters and same_guards,
             "native status and observed caller allocation preservation")
        scores,selected = numeric.decode_output(raw)
        need(physical_legal[selected] and selected == numeric.selector(scores,physical_legal),
             "native selector agrees with exact physical legal-mask rule")
        self.record["native_output_mask_selector_checks"] += 1
        call.update(scores_q32=scores,selected=selected)
        return tuple(scores), {"index":index,"selected":selected,
                              "public_key_sha256":public_key,"row":call["row"]}

    def finish(self):
        need(self.record["target_load_attempts"] == self.record["target_load_returns"] == 1 and
             self.record["native_attempts"] == self.record["native_returns"] == QUERY_CAP,
             "one load and all actual owner native queries")
        self.held_bytes()
        need(bytes(self.parameter_memory) == self.parameter_initial,
             "retained original parameter allocation unchanged")
        self.budget.native_event({"kind":"complete","native_attempts":QUERY_CAP,
                                  "native_returns":QUERY_CAP,"target_load_returns":1})
        self.record.update(complete=True,caller_buffers_preserved=True,
                           held_ELF_rechecked=True)
        return self.record

    def close(self):
        if self.fd is not None:
            fd,self.fd = self.fd,None
            self.budget.close(fd)
        # Keep library and caller allocations alive until this H-owned process exits.
