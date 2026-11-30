"""Read-only ROG power telemetry between committed updates of the registered experiment."""
import ctypes
import datetime
import fcntl
import json
import os
from pathlib import Path
import select
import statistics
import struct
import time


SEEDS = (1543, 1559, 1571)
ARMS = ("full", "noprice", "lif", "attention")
ROOT = Path.home() / ".local/state/hcsn-38f92-long-gpu"
OUT = ROOT / "out"
SHORT = ROOT.parent / "hcsn-38f92-flickr-million"
DEVICE = Path("/sys/class/drm/card1/device")
KFD = Path("/sys/class/kfd/kfd/proc")
PRIVATE = ROOT / "independent-verification-037661/energy"
BINDING = "aaa6009556688ebc4d73322f06700e2b3ff5c042988b6ce95e1009e883caa67a"


def stamp():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def capture(ppt):
    now = time.monotonic()
    data = {}
    try:
        data["ppt_w"] = int(ppt.read_text()) / 1e6
    except (OSError, ValueError):
        pass
    try:
        raw = (DEVICE / "gpu_metrics").read_bytes()
        size, major, minor = struct.unpack_from("<HBB", raw)
        if (major, minor) == (3, 0) and size == len(raw) and size >= 172:
            for name, offset in (("socket_w", 112), ("apu_w", 120), ("gfx_w", 124), ("all_cpu_w", 132)):
                mw = struct.unpack_from("<I", raw, offset)[0]
                if mw < 1_000_000:
                    data[name] = mw / 1000.
    except (OSError, ValueError, struct.error):
        pass
    # KFD lists compute clients. Additional graphics/OS load can share the SoC.
    ident = None
    other = None
    kfd_owner = None
    try:
        status = json.loads((ROOT / "cooperative-status.json").read_bytes())
        if (status["state"] == "serving_existing_waiting_owner" and status["owner_pid"] == 3598659
                and status["owner_start_ticks"] == 4893859 and not SHORT.exists()):
            pid = status["child_pid"]
            proc = Path("/proc") / str(pid)
            args = (proc / "cmdline").read_bytes().split(b"\0")
            guard = os.fsencode(ROOT.parent / "hcsn-38f92-guarded-curve-325b6aab.py")
            if guard in args and b"worker" in args:
                ticks = int((proc / "stat").read_text().rsplit(") ", 1)[1].split()[19])
                ident = [pid, ticks]
                clients = {p.name for p in KFD.iterdir() if p.name.isdigit()}
                kfd_owner = str(pid) in clients
                other = len(clients - {str(pid)})
    except (OSError, ValueError, KeyError):
        pass
    return dict(t=now, watts=data, worker=ident, original_kfd=kfd_owner, other_kfd=other,
                observer_cpu=time.process_time())


def label(meta):
    return {k: meta[k] for k in ("seed", "arm", "step", "active_s", "updated")}


def summarize(start, end, rows):
    old, old_delay = start
    new, new_delay = end
    active = new["active_s"] - old["active_s"]
    steps = new["step"] - old["step"]
    if (old["seed"], old["arm"]) != (new["seed"], new["arm"]) or steps <= 0 or not 119 <= active <= 122:
        return None
    stage = next((x for x, y in ((240, 960), (960, 3840), (3840, 6120))
                  if x <= old["active_s"] < new["active_s"] <= y + 2), None)
    if stage is None or len(rows) < 3:
        return None
    first = rows[0]["t"]
    gaps = [r["t"] - l["t"] for l, r in zip(rows, rows[1:])]
    elapsed = rows[-1]["t"] - first
    fields = set.intersection(*(set(row["watts"]) for row in rows))
    power = {}
    for field in sorted(fields):
        watts = [row["watts"][field] for row in rows]
        if min(watts) < 0 or max(watts) <= 0:
            continue
        joules = sum(dt * (a + b) * .5 for dt, a, b in zip(gaps, watts, watts[1:]))
        power[field] = dict(joules=joules, joules_per_update=joules/steps,
                            mean_w=joules/elapsed, min_w=min(watts), max_w=max(watts))
    known_worker = rows[0]["worker"] is not None and all(row["worker"] == rows[0]["worker"] for row in rows)
    counts = [row["other_kfd"] for row in rows]
    observable = all(v is not None for v in counts)
    matched = stage + 115 <= old["active_s"] <= stage + 125 and stage + 235 <= new["active_s"] <= stage + 245
    return dict(utc=stamp(), initial=label(old), final=label(new), stage_from_s=stage, steps=steps,
                synchronized_optimizer_seconds=active, elapsed_checkpoint_seconds=elapsed,
                preselected_window=matched, sample_count=len(rows), max_sample_gap_s=max(gaps),
                median_sample_gap_s=statistics.median(gaps), event_lag_s=[old_delay, new_delay],
                observer_cpu_s=rows[-1]["observer_cpu"]-rows[0]["observer_cpu"],
                continuous_original_worker=known_worker, kfd_visible_all_samples=observable,
                original_kfd_all_samples=all(row["original_kfd"] is True for row in rows),
                maximum_other_kfd_clients=max(counts) if observable else None,
                synchronized_window_quality=(max(gaps) < 3 and max(abs(old_delay),abs(new_delay)) < 1
                                             and abs(elapsed-active) < 5 and known_worker),
                graphics_or_host_background_excluded=False, power=power,
                sensor_fields=sorted(fields), samples=[
                    [round(row["t"]-first, 6), *(row["watts"][f] for f in sorted(fields)),
                     row["other_kfd"]] for row in rows])


def main():
    import hashlib
    if hashlib.sha256((OUT/"BINDING.json").read_bytes()).hexdigest() != BINDING:
        raise RuntimeError("different registered experiment")
    if "PCI_ID=1002:1586" not in (DEVICE/"uevent").read_text():
        raise RuntimeError("different PCI device")
    hwmons = [p for p in (DEVICE/"hwmon").iterdir() if (p/"name").read_text().strip()=="amdgpu"]
    ppt = hwmons[0]/"power1_average"
    PRIVATE.mkdir(parents=True,mode=0o700,exist_ok=True)
    lock = (PRIVATE/"observer.lock").open("a+")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return
    lib = ctypes.CDLL(None, use_errno=True)
    fd = lib.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
    if fd < 0:
        raise OSError(ctypes.get_errno(), "inotify_init1")
    watched = {}
    for seed in SEEDS:
        for arm in ARMS:
            folder = OUT / f"{seed}-{arm}"
            wd = lib.inotify_add_watch(fd, os.fsencode(folder), 0x80 | 0x400 | 0x800)
            if wd < 0:
                raise OSError(ctypes.get_errno(), "register optimizer-progress watch")
            watched[wd] = folder
    sample = capture(ppt)
    print(json.dumps(dict(utc=stamp(),stage="armed",fields=list(sample["watts"]),
                          original_kfd=sample["original_kfd"],other_kfd=sample["other_kfd"])), flush=True)
    start = None
    rows = []
    next_read = time.monotonic() + 1.
    while not (OUT/"VERIFIED.json").exists():
        ready, _, _ = select.select([fd], [], [], max(0., next_read-time.monotonic()))
        if time.monotonic() >= next_read:
            current = capture(ppt)
            if start is not None:
                if current["t"] - rows[0]["t"] > 200:
                    start, rows = None, []
                else:
                    rows.append(current)
            next_read = current["t"] + 1.
        if not ready:
            continue
        buf = os.read(fd, 65536)
        pos = 0
        while pos < len(buf):
            key, mask, _, size = struct.unpack_from("iIII", buf, pos)
            name = buf[pos + 16:pos + 16 + size].split(b"\0",1)[0]
            pos += 16 + size
            if mask & (0x400 | 0x800 | 0x4000 | 0x8000):
                raise RuntimeError("optimizer event coverage was interrupted")
            if name != b"progress.json":
                continue
            file = watched[key]/"progress.json"
            current = capture(ppt)
            event = json.loads(file.read_bytes()), time.time() - file.stat().st_mtime_ns/1e9
            if start is not None:
                rows.append(current)
                window = summarize(start, event, rows)
                if window:
                    kind = "matched" if window["preselected_window"] else "first"
                    stem = f"{kind}-{window['stage_from_s']}-{window['initial']['seed']}-{window['initial']['arm']}"
                    dest = PRIVATE / (stem + ".json")
                    if not dest.exists():
                        tmp = dest.with_suffix(".pending")
                        tmp.write_text(json.dumps(window,allow_nan=False)+"\n")
                        os.replace(tmp,dest)
                        print(json.dumps({k:v for k,v in window.items() if k not in ("samples","sensor_fields")}),flush=True)
            start, rows = event, [current]
            if all((PRIVATE/f"matched-960-{seed}-{arm}.json").is_file() for seed in SEEDS for arm in ARMS):
                print(json.dumps(dict(utc=stamp(),stage="all_three_seed_four_arm_registered_windows")),flush=True)
                os.close(fd)
                return
    os.close(fd)


if __name__ == "__main__":
    main()
