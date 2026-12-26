"""Reassemble upstream and check full native buffers, without using its verification driver."""
from collections import Counter
import ctypes as C
from hashlib import sha256
import os
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory
from time import perf_counter_ns,process_time_ns

from recheck.milestone20 import distance
from ...reproduce import require,read

NAME = "exact_bias3_distance_ball"
CORE = "9a7c4bd82b9c4862a73a1f28c151ed0c2969aa340d6474d3c64c9a2440cbf52d"
IMAGE = "f01c2a001c916994fb396982110563b19593355f4b6077b09d26daa26e038775"
HIA = "7dd008ba8b7eaccc8c9237e5a88e50f363880c56a288ac065cc3e8025834c610"
MARK = bytes.fromhex("a55ac33c969669a5")
WORK = b"\xa5"*3168


def timed(fn):
    cpu,wall = process_time_ns(),perf_counter_ns()
    value = fn()
    return value,dict(cpu_ns=process_time_ns()-cpu,wall_ns=perf_counter_ns()-wall)


def build(folder):
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_agent_contract import installation_manifest
    from hepta.hia_program_native import build_program_machine
    raw = (folder/"BIAS3_DISTANCE.hia").read_bytes()
    require(sha256(raw).hexdigest()==HIA,"input")
    program = assemble_program(raw.decode())
    require(program.sha256==CORE,"assembly")
    with TemporaryDirectory() as work:
        path = Path(work)/"program.so"
        meta = build_program_machine(program,path,linker="ld",foreign_buffer_exports=((NAME,3168),))
        image = path.read_bytes()
        require(len(image)==34384 and sha256(image).hexdigest()==meta["artifact_sha256"]==IMAGE,"binary")
        kernel = getattr(C.CDLL(str(path)),NAME)
        kernel.argtypes = (C.c_void_p,C.c_uint64)*3
        kernel.restype = C.c_uint32
    return kernel,dict(core=CORE,image=IMAGE,installation=installation_manifest())


def prepare(raw,sizes=(56,3168,8)):
    q = [C.create_string_buffer(s,len(s)) for s in (raw,WORK[:sizes[1]],MARK[:sizes[2]])]
    require(list(map(len,q))==list(sizes),"prepared shape")
    return tuple(v for x in q for v in (x,len(x)))


def expected(raw,sizes=(56,3168,8)):
    status,inside,memory = distance(raw,list(sizes))
    return (status,raw,memory if status==0 else WORK[:sizes[1]],
            pack("<Q",inside) if status==0 else MARK[:sizes[2]])


def result(kernel,job):
    return kernel(*job),job[0].raw,job[2].raw,job[4].raw


def calibration(kernel,folder):
    stats = Counter()
    jobs = read(folder,"SAVED_CASE_RESULTS.json")["cases"]
    for row in jobs:
        raw = bytes.fromhex(row["input_hex"])
        sizes = row["initial_buffer_lengths"]
        y = result(kernel,prepare(raw,sizes))
        require(y==expected(raw,sizes) and y[0]==row["expected_status"] and
                y[-1].hex()==row["output_hex"],"numeric calibration")
        stats[str(y[0])] += 1
    require(stats=={"0":22,"3":4,"1":4,"4":2},"complete calibration")
    return stats


def setup():
    source = Path(os.environ["BIAS_SOURCE"])
    (kernel,summary),times = timed(lambda:build(source))
    summary["artificial"] = calibration(kernel,source)
    return kernel,summary,times


if __name__=="__main__":
    print(setup()[1:])
