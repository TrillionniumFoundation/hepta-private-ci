"""Fixed raw-ABI rejection cases in sequential, owned disposable processes."""
import argparse
import ctypes
import json
import mmap
import os
from pathlib import Path
import signal
import struct
import subprocess
import sys
import time
import traceback

from resource_utils import (MIB, identity, limit_worker, poll_owned, require,
                            save, terminate_owned, wait_owned)
from service import SealedBytes, ServiceFeedback, TABLE_BYTES

CASES = (
    ("negative_min_subnormal", 0x8000000000000001, "original", 8),
    ("negative_one", 0xbff0000000000000, "original", 8),
    ("positive_infinity", 0x7ff0000000000000, "original", 8),
    ("negative_infinity", 0xfff0000000000000, "original", 8),
    ("quiet_nan", 0x7ff8000000000000, "original", 8),
    ("signaling_nan", 0x7ff0000000000001, "original", 8),
    ("empty_table", None, "empty", 8),
    ("short_table", None, "short", 8),
    ("wrong_magic", None, "magic", 8),
    ("output_length_zero", None, "original", 0),
    ("output_length_seven", None, "original", 7),
    ("output_length_nine", None, "original", 9),
)


def raw_worker(args):
    work = Path(args.work)
    expected_parent = dict(pid=args.parent_pid, pgid=args.parent_pgid,
                           start_ticks=args.parent_start_ticks)
    state = limit_worker(256*MIB, (3,5), args.cpu, args.parent_pid, expected_parent)
    state.update(case_index=args.case_index, native_calls=0, gate_read=False)
    native = ServiceFeedback(args.build, args.build_manifest_sha256)
    name, word, transform, length = CASES[args.case_index]
    table = native.table_raw
    if transform == "empty":
        table = b""
    elif transform == "short":
        table = table[:-1]
    elif transform == "magic":
        table = bytes((table[0]^1,))+table[1:]
    table_memory = SealedBytes(table or b"\x00", "hcsn-guard-table", True)
    fd = os.open(work/"OUTPUT_SHARED.bin", os.O_RDWR)
    shared = mmap.mmap(fd, 32, flags=mmap.MAP_SHARED,
                       prot=mmap.PROT_READ | mmap.PROT_WRITE)
    output = (ctypes.c_ubyte*32).from_buffer(shared)
    address = ctypes.addressof(output)+8
    state.update(name=name, table_bytes=len(table), output_length=length,
                 artifact_load_seconds=native.load_seconds, immutable_table=True)
    save(work/"READY.json", state)
    gate = os.read(args.gate_fd, 1)
    os.close(args.gate_fd)
    require(gate == b"G" and os.getppid() == args.parent_pid, "Guard owner gate")
    if word is None:
        word = struct.unpack("<Q", struct.pack("<d", 17/20))[0]
    state.update(native_calls_attempted=1, native_calls_completed=0,
                 gate_read=True, input_word=str(word), state="native_call_inflight")
    save(work/"CALL_STATE.json", state)
    packed = int(native.function(table_memory.address, len(table), address, length, word))
    state.update(native_calls_completed=1, state="native_returned",
                 packed_abi_word=str(packed), abi_status=packed >> 32,
                 core_result=packed & 0xffffffff)
    save(work/"CALL_STATE.json", state)
    del output
    shared.close()
    os.close(fd)
    table_memory.close()
    native.close()
    return 0


def run_case(index, build, manifest_sha, output, cpu, deadline, record):
    require(type(index) is int and 0 <= index < len(CASES), "Fixed guard case")
    work = Path(output)/("guard_"+str(index).zfill(2))
    work.mkdir()
    (work/"OUTPUT_SHARED.bin").write_bytes(bytes([165])*32)
    record.update(index=index, name=CASES[index][0], state="prepared",
                  native_call_count=None, accepted=False, automatic_retries=0,
                  popen_attempted=False, popen_returned_handle=False, startup_state="not_attempted")
    save(work/"PARENT_STATE.json", record)
    parent_identity = identity(os.getpid())
    gate_read, gate_write = os.pipe()
    child, expected = None, None
    try:
        command = [sys.executable, "-B", str(Path(__file__).resolve()),
                   "--raw-worker", "--case-index", str(index), "--work", str(work),
                   "--build", str(Path(build).resolve()), "--build-manifest-sha256", manifest_sha,
                   "--cpu", str(cpu), "--parent-pid", str(os.getpid()),
                   "--parent-pgid", str(parent_identity["pgid"]),
                   "--parent-start-ticks", str(parent_identity["start_ticks"]),
                   "--gate-fd", str(gate_read)]
        final_deadline = min(deadline, time.monotonic()+10.)
        with (work/"STDOUT.txt").open("xb") as stdout, (work/"STDERR.txt").open("xb") as stderr:
            record.update(popen_attempted=True, startup_state="popen_call_inflight")
            save(work/"PARENT_STATE.json", record)
            child = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=stdout,
                stderr=stderr, pass_fds=(gate_read,))
            record.update(popen_returned_handle=True, startup_state="owned_handle_returned",
                          child_pid=child.pid)
            save(work/"PARENT_STATE.json", record)
            os.close(gate_read)
            gate_read = None
            expected = identity(child.pid)
            record["child_identity"] = expected
            while not (work/"READY.json").exists():
                require(poll_owned(child, record) is None, "Guard exited before readiness")
                require(time.monotonic() < final_deadline, "Guard readiness wall budget")
                time.sleep(.01)
            ready = json.loads((work/"READY.json").read_text())
            require(ready["identity"] == expected and ready["case_index"] == index
                    and ready["parent_pid"] == os.getpid()
                    and ready["rlimit_as"] == [256*MIB]*2
                    and ready["rlimit_cpu"] == [3,5] and ready["rlimit_core"] == [0,0]
                    and ready["parent_death_signal_number"] == signal.SIGKILL
                    and ready["parent_death_signal_get"] is True
                    and ready["parent_identity_before"] == ready["parent_identity_after"] == parent_identity
                    and all(mask == [cpu] for mask in ready["thread_affinities"].values()),
                    "Guard exact identity and resource handshake")
            require(poll_owned(child, record) is None, "Guard died before gate")
            record["gate_write_intent"] = True
            save(work/"PARENT_STATE.json", record)
            require(os.write(gate_write, b"G") == 1, "Unique guard gate")
            os.close(gate_write)
            gate_write = None
            record["gate_writes"] = 1
            wait_owned(child, record, final_deadline)
        call = json.loads((work/"CALL_STATE.json").read_text())
        unchanged = (work/"OUTPUT_SHARED.bin").read_bytes() == bytes([165])*32
        record.update(call_state=call, output_all_32_bytes_unchanged=unchanged,
                      native_call_count=call.get("native_calls_attempted"),
                      state="terminal")
        # An arbitrary fault/ABI rejection is not proof that checked Core guards ran.
        record["accepted"] = (record["returncode"] == -signal.SIGABRT
            and record.get("reaped") is True and unchanged
            and call.get("state") == "native_call_inflight"
            and call.get("native_calls_attempted") == 1
            and call.get("native_calls_completed") == 0 and call.get("gate_read") is True)
    except BaseException as exc:
        record.update(state="failed", accepted=False,
                      failure=dict(type=type(exc).__name__, message=str(exc),
                                   traceback=traceback.format_exc()))
    finally:
        record.setdefault("descriptor_close_errors", [])
        for fd in (gate_read, gate_write):
            if fd is not None:
                try:
                    os.close(fd)
                except BaseException as exc:
                    record["descriptor_close_errors"].append(dict(fd=fd,
                        type=type(exc).__name__, message=str(exc)))
                    record["accepted"] = False
        try:
            terminate_owned(child, expected, record)
        except BaseException as exc:
            record["cleanup_failure"] = dict(type=type(exc).__name__, message=str(exc))
            record["accepted"] = False
        if child is not None:
            record["reaped"] = child.returncode is not None
        elif record["popen_attempted"]:
            record.update(reaped=None, startup_state="unknown_after_popen_attempt", accepted=False)
        else:
            record.update(reaped=True, startup_state="not_attempted")
        record["output_all_32_bytes_unchanged"] = (
            (work/"OUTPUT_SHARED.bin").read_bytes() == bytes([165])*32)
        save(work/"PARENT_STATE.json", record)
    require(record["accepted"], "Fixed guard failed: "+CASES[index][0])
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw-worker", action="store_true", required=True)
    for name in ("work", "build", "build-manifest-sha256"):
        parser.add_argument("--"+name, required=True)
    for name in ("cpu", "parent-pid", "parent-pgid", "parent-start-ticks", "gate-fd", "case-index"):
        parser.add_argument("--"+name, type=int, required=True)
    return raw_worker(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
