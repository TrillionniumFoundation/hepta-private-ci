"""Fixed raw4 -> existing qualified Rust trace19 CLI. No libm/NumPy exp."""
import os
from pathlib import Path
import struct
import numpy as np
import native_once as N
from qualification_io import pin

INPUT_MAGIC=b"RXF235I1"
OUTPUT_MAGIC=b"RXF235O1"
SIGN=1<<63
EXPONENT=0x7ff0000000000000
BOUND=0x4085e00000000000
CONTROL=0xe040
MASKED_EXCEPTIONS=0x1f80

def public_capsule(current,protocol,store):
    """Metadata only, before private decode; never select or execute an exp path."""
    cpus=sorted(os.sched_getaffinity(0))
    with Path("/proc/cpuinfo").open("rb") as stream: raw=stream.read((4<<20)+1)
    if len(raw)>4<<20: raise ValueError("bounded public CPU metadata")
    rows=[]
    for section in raw.decode("ascii",errors="strict").split("\n\n"):
        fields={}
        for line in section.splitlines():
            if ":" not in line: continue
            key,value=line.split(":",1);key=key.strip();value=value.strip()
            if key in fields: raise ValueError("unambiguous CPU metadata")
            fields[key]=value
        if "processor" in fields and fields["processor"].isdigit():
            if int(fields["processor"]) in cpus: rows.append(fields)
    features=np._core._multiarray_umath.__cpu_features__
    observed=dict(schema="hepta-exp235-native-public-capsule-v1",
        elf=protocol["native_terminal"]["elf"],source=protocol["native_terminal"]["source"],
        libc=current["libc"],cpu_affinity=cpus,proc_cpuinfo=pin(raw),
        selected_cpu_rows=len(rows),
        proc_fma3=None if len(rows)!=1 else "fma" in rows[0].get("flags","").split(),
        proc_fma4=None if len(rows)!=1 else "fma4" in rows[0].get("flags","").split(),
        numpy_features={k:features.get(k) for k in ("FMA3","FMA4")},
        ELF_executed=False,exp_dispatch_selector=False,
        compiler_builtins_FMA_automatic_dispatch_present=True,
        exact_FMA_machine_path_observed=False,
        feature_scope="Metadata observations, not Rust CPUID/path attestation. No feature is selected, disabled or changed.")
    receipt=store.json("NATIVE_PUBLIC_CAPSULE_BEFORE_PRIVATE.json",observed)
    libc=current["libc"].split()
    if (len(cpus)!=1 or len(rows)!=1 or not rows[0].get("flags")
            or any(type(observed["numpy_features"][k]) is not bool for k in ("FMA3","FMA4"))
            or len(libc)!=2 or libc[0]!="glibc"
            or len(libc[1].split("."))<2 or not all(x.isdigit() for x in libc[1].split("."))
            or tuple(map(int,libc[1].split(".")))<(2,34)):
        raise ValueError("native public metadata/GLIBC2.34 contract before private decode")
    return receipt

class Terminal:
    def __init__(self, executable, root, protocol, store, work, progress, budget, wall_remaining):
        self.executable=Path(executable)
        self.root=Path(root)
        self.p=protocol
        self.store,self.work,self.progress=store,work,progress
        self.budget,self.wall_remaining=budget,wall_remaining
        self.ordinal=0
        self.failed=False
        self.plan=[(i,a) for i in protocol["world_order"] for a in ("KEEP","FIXED48")]
        self.plan += [(i,a) for i in protocol["world_order"] for a in ("EDIT","GD128_FULL","GD128_EIGHTH")]
        if len(self.plan)!=160 or self.root.exists():
            raise ValueError("one fixed fresh native-leaf root")
        self.root.mkdir(mode=0o700)
        fd=os.open(self.root.parent,os.O_RDONLY|os.O_DIRECTORY)
        try: os.fsync(fd)
        finally: os.close(fd)
        self.authenticate_elf()

    def authenticate_elf(self):
        q=self.p["native_terminal"]["elf"]
        raw=N.read(self.executable,q["sha256"],q["bytes"],cap=1<<20)
        if len(raw)<20 or raw[:6]!=b"\x7fELF\x02\x01" or int.from_bytes(raw[18:20],"little")!=62:
            raise ValueError("whole pinned x86-64 little-endian ELF")
        if not os.access(self.executable,os.X_OK):raise ValueError("pre-staged executable permission")
        return pin(raw)

    def __call__(self, raw4, world, arm):
        if self.failed or self.ordinal>=len(self.plan) or self.plan[self.ordinal]!=(world,arm):
            raise ValueError("no native replay, alternate order or extra frame")
        if (type(raw4) is not np.ndarray or raw4.dtype!=np.dtype("<f8")
                or raw4.ndim!=2 or raw4.shape[1]!=4 or not raw4.flags.c_contiguous
                or not 0<len(raw4)<=1000):
            raise ValueError("complete bounded C binary64 raw4 frame")
        raw=raw4.tobytes()
        inputs=tuple(struct.iter_unpack("<4Q",raw))
        if any(w&EXPONENT==EXPONENT for row in inputs for w in row):
            raise ValueError("all finite raw words before native execution")
        self.budget()
        wall=min(5.0,self.wall_remaining())
        if wall<=0: raise TimeoutError("body deadline before native fork")
        self.authenticate_elf()
        ordinal=self.ordinal
        self.ordinal+=1
        directory=self.root/format(ordinal,"04d")
        request=INPUT_MAGIC+struct.pack("<I",len(raw4))+raw
        self.work["native_cli_attempts"]=self.work.get("native_cli_attempts",0)+1
        self.progress["native_current"]=dict(ordinal=ordinal,world=world,arm=arm,
            requested_rows=len(raw4),request=pin(request),phase="before_fork",
            complete_response_observed=False,word_checked_rows=0,
            source_operation_counts_status="UNKNOWN_UNTIL_COMPLETE_FRAME_AND_WORD_GATES")
        try:
            record=N.native_once(self.executable,request,directory,
                dict(schema="hepta-legacy-terminal-native-claim-v1",
                    study_identity=self.p["study_identity"],ordinal=ordinal,world=world,arm=arm,
                    elf=self.p["native_terminal"]["elf"],source=self.p["native_terminal"]["source"]),
                wall_seconds=wall)
            self.progress["native_current"].update(phase="process_returned",process=record)
            self.work["native_cli_records_returned"]=self.work.get("native_cli_records_returned",0)+1
            if record["waited_child_cpu_seconds"] is not None:
                self.work["native_wait4_cpu_seconds"]=self.work.get("native_wait4_cpu_seconds",0.0)+record["waited_child_cpu_seconds"]
            # PROCESS is already fsynced by the unchanged helper. Keep a flat
            # receipt too; the outer owner packs all original files after reap.
            self.store.append("NATIVE_RETURNS.jsonl",dict(ordinal=ordinal,world=world,arm=arm,process=record))
            if not record["child_reaped"] or not record["cleanup_certain"]:
                raise RuntimeError("unknown native writer; no stream traversal")
            response=N.read(directory/"NATIVE.bin",cap=N.RESPONSE_CAP)
            stderr=N.read(directory/"STDERR.log",cap=N.FILE_CAP)
            self.progress["native_current"].update(response=pin(response),stderr=pin(stderr))
            if not record["complete"] or stderr:
                raise RuntimeError("native leaf failed; complete returned prefix retained")
            self.progress["native_current"]["phase"]="process_complete_response_returned_unchecked"
            self.authenticate_elf()
            if len(response)!=20+len(raw4)*19*8 or response[:8]!=OUTPUT_MAGIC:
                raise ValueError("complete native response extent/magic")
            count,before,after=struct.unpack("<III",response[8:20])
            if count!=len(raw4):raise ValueError("native declared count differs")
            self.work["native_complete_response_frames_observed"]=self.work.get("native_complete_response_frames_observed",0)+1
            self.work["native_complete_response_rows_observed"]=self.work.get("native_complete_response_rows_observed",0)+count
            self.progress["native_current"].update(complete_response_observed=True,
                response_declared_rows=count,response_trace_words=19*count,
                before_mxcsr=before,after_mxcsr=after)
            if any(x&CONTROL or x&MASKED_EXCEPTIONS!=MASKED_EXCEPTIONS for x in (before,after)):
                raise ValueError("native count or RN/gradual/masked MXCSR")
            words=tuple(struct.iter_unpack("<19Q",response[20:]))
            # Preserve the original complete binary response before all word gates.
            # These checks execute no exp, subtraction or replacement arithmetic.
            for row,(given,trace) in enumerate(zip(inputs,words)):
                if any(w&EXPONENT==EXPONENT for w in trace):
                    raise ArithmeticError("nonfinite native trace")
                clip=(given[3]&SIGN)|BOUND if (given[3]&~SIGN)>BOUND else given[3]
                if (trace[:4]!=given or trace[4]!=clip or trace[5]!=(clip^SIGN)
                        or trace[13]!=0 or trace[14:17]!=given[:3]
                        or trace[17]!=trace[10] or trace[18]!=trace[12]):
                    self.progress["native_current"]["word_gate_failed_row"]=row
                    raise ArithmeticError("native raw/protected-Q/clip/stage mapping differs")
                self.progress["native_current"]["word_checked_rows"]=row+1
            self.work["native_frames_word_checked"]=self.work.get("native_frames_word_checked",0)+1
            self.work["native_exp_rows_returned"]=self.work.get("native_exp_rows_returned",0)+count
            self.work["native_source_RN_FMA_returned"]=self.work.get("native_source_RN_FMA_returned",0)+9*count
            self.work["native_source_r_squared_products_returned"]=self.work.get("native_source_r_squared_products_returned",0)+count
            self.work["native_downstream_RN_operations_returned"]=self.work.get("native_downstream_RN_operations_returned",0)+6*count
            self.work["native_trace_words_returned"]=self.work.get("native_trace_words_returned",0)+19*count
            # Byte copy only: no JSON float conversion or arithmetic reconstruction.
            scores=np.frombuffer(b"".join(struct.pack("<6Q",*w[13:19]) for w in words),dtype="<f8").reshape(count,6).copy()
            belief=np.frombuffer(b"".join(struct.pack("<Q",w[8]) for w in words),dtype="<f8").copy()
            self.progress["native_current"]["phase"]="complete_trace_returned"
            self.progress["native_current"]["source_operation_counts_status"]="COMPLETE_FRAME_SOURCE_DERIVED_NOT_INSTRUCTION_COUNT"
            return scores,belief,raw4
        except BaseException:
            self.failed=True
            raise
