"""Audit each remaining original time budget exactly once when all 12 physical files arrive."""
import ctypes
import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import struct
import sys

BINDING="aaa6009556688ebc4d73322f06700e2b3ff5c042988b6ce95e1009e883caa67a"
NORMALIZATION="ba871eb72a0c97bd6dca62251bf2e9b7b7bc195af649a1872d20850263de25a7"
VALIDATOR="72974140c222ce2ab2ff4d36f99d976e443d4c68ef65382cee45341c010b67f3"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def emit(key,**fields):
    print(json.dumps(dict(event=key,utc=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                          **fields)),flush=True)


def main(validator):
    if digest(validator.encode())!=VALIDATOR:
        raise ValueError("incorrect original budget validator")
    context={"__name__":"embedded_validated_budget"}
    exec(compile(validator,"verify_matched_clock.py","exec"),context)
    root=Path.home()/".local/state/hcsn-38f92-long-gpu"
    out=root/"out"
    area=root/"independent-verification-037661"
    area.mkdir(mode=0o700,exist_ok=True)
    if digest((out/"BINDING.json").read_bytes())!=BINDING or digest((out/"NORMALIZATION.json").read_bytes())!=NORMALIZATION:
        raise ValueError("registered experiment changed")
    arms=[out/f"{seed}-{arm}" for seed in context["SEEDS"] for arm in context["ARMS"]]
    with (area/"remaining-budgets.lock").open("a+") as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            emit("existing_budget_auditor")
            return
        lib=ctypes.CDLL(None,use_errno=True)
        fd=lib.inotify_init1(os.O_CLOEXEC)
        if fd<0:
            raise OSError(ctypes.get_errno(),"inotify")
        try:
            for a in arms:
                if lib.inotify_add_watch(fd,os.fsencode(a),0x0080|0x0400|0x0800)<0:
                    raise OSError(ctypes.get_errno(),"cannot watch original arm")
            emit("armed",budgets=[960,3840,6120],validator_sha256=VALIDATOR)
            for b in (960,3840,6120):
                result=area/f"matched_{b}s.json"
                while not result.exists():
                    if all((a/f"s{b}.pt").is_file() for a in arms):
                        data=context["inspect"](out,b)
                        if data["matched_panel_complete"]:
                            if data["binding_sha256"]!=BINDING or data["normalization_sha256"]!=NORMALIZATION:
                                raise ValueError("experiment input identity changed")
                            blob=(json.dumps(data,sort_keys=True)+"\n").encode()
                            temp=area/f".budget-{b}-{os.getpid()}.tmp"
                            try:
                                with temp.open("xb") as s:
                                    s.write(blob)
                                    s.flush()
                                    os.fsync(s.fileno())
                                os.link(temp,result)
                            finally:
                                temp.unlink(missing_ok=True)
                            break
                    buf=os.read(fd,65536)
                    pos=0
                    while pos<len(buf):
                        _,mask,_,n=struct.unpack_from("iIII",buf,pos)
                        if mask&(0x0400|0x0800|0x8000):
                            raise RuntimeError("original arm directory disappeared")
                        pos+=16+n
                data=json.loads(result.read_bytes())
                if (not data["matched_panel_complete"] or len(data["verified_points"])!=12 or
                    data["budget_per_seed_arm_s"]!=b or data["binding_sha256"]!=BINDING):
                    raise ValueError("conflicting saved evidence")
                emit("original_matched_budget_verified",budget_s=b,steps=data["total_steps_at_points"],
                     optimizer_s=data["total_active_s_at_points"],sha256=digest(result.read_bytes()))
        finally:
            os.close(fd)


if __name__=="__main__":
    main(sys.argv[1])
