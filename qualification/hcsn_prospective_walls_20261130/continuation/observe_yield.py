"""Observe metadata events around one cooperative yield without polling the GPU."""
import ctypes
import importlib.util
import json
import os
from pathlib import Path
import select
import struct
import time

state = Path.home() / ".local/state"
root = state / "hcsn-38f92-long-gpu"
short = state / "hcsn-38f92-flickr-million"
release = root / "released-after-reconciliation.json"
owner = Path("/proc/3598659")
sp = importlib.util.spec_from_file_location("registered_bridge", state / "hcsn-38f92-existing-owner-f5e4c656.py")
bridge = importlib.util.module_from_spec(sp)
sp.loader.exec_module(bridge)
lib = ctypes.CDLL(None, use_errno=True)
fd = lib.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
if fd < 0:
    raise OSError(ctypes.get_errno(), "inotify_init1")
flags = 0x0040 | 0x0080 | 0x0100 | 0x0200 | 0x0400 | 0x0800
wbase = lib.inotify_add_watch(fd, os.fsencode(state), flags)
wroot = lib.inotify_add_watch(fd, os.fsencode(root), flags)
if wbase < 0 or wroot < 0:
    raise OSError(ctypes.get_errno(), "inotify_add_watch")


def identity():
    target = (root / "owner.lock").stat()
    fd_lock = False
    for entry in (owner / "fd").iterdir():
        try:
            st = entry.stat()
            if (st.st_dev, st.st_ino) != (target.st_dev, target.st_ino):
                continue
            for line in (owner / "fdinfo" / entry.name).read_text().splitlines():
                fields = line.split()
                if len(fields) >= 7 and fields[0] == "lock:" and fields[2:6] == ["FLOCK", "ADVISORY", "WRITE", "3598659"]:
                    fd_lock = True
        except OSError:
            continue
    ticks = int((owner / "stat").read_text().split(") ")[1].split()[19])
    return dict(owner_start_ticks=ticks, fd_flock=fd_lock,
                original_global_match=bridge.owned_by_original(root) == (3598659, 4893859),
                short=short.exists(), release=release.exists())


def emit(kind, **fields):
    print(json.dumps(dict(utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                          kind=kind, **fields)), flush=True)


emit("watch_started", **identity())
deadline = time.monotonic() + 1200
while time.monotonic() < deadline:
    ready, _, _ = select.select([fd], [], [], max(0., deadline - time.monotonic()))
    if not ready:
        break
    buf = os.read(fd, 65536)
    pos = 0
    while pos < len(buf):
        watch, mask, cookie, size = struct.unpack_from("iIII", buf, pos)
        name = buf[pos + 16:pos + 16 + size].split(b"\x00", 1)[0].decode()
        pos += 16 + size
        if mask & 0x4000:
            raise RuntimeError("inotify queue overflow; evidence incomplete")
        if mask & (0x0400 | 0x0800 | 0x8000):
            raise RuntimeError("watched parent changed; evidence incomplete")
        if (watch == wbase and name == short.name) or (watch == wroot and name == release.name):
            emit("priority_metadata_event", entry=name, mask=hex(mask))
        if watch == wroot and name == "cooperative-status.json" and mask & (0x0080 | 0x0100):
            event = json.loads((root / name).read_bytes())
            emit("cooperative_transition", state=event["state"], **identity())
            if event["state"] == "yielded_numerical_lease_to_original_owner":
                raise SystemExit(0)
emit("watch_window_finished", **identity())
