"""Acquire shared execution slots before importing tensor runtimes."""
import fcntl
from pathlib import Path
import tempfile
import time


def lease(group,capacity):
    root=Path(tempfile.gettempdir())/"037661-editing-runtime"/"execution-slots"
    root.mkdir(parents=True,exist_ok=True)
    handles=[(root/f"{group}-{idx}").open("a") for idx in range(capacity)]
    while True:
        for h in handles:
            try:fcntl.flock(h,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:continue
            for item in handles:
                if item!=h:item.close()
            # The original shared Xeon host recorded repeated SIGKILL even with one
            # main fit plus one auxiliary. A single large runtime prevents overlap.
            # The ai395 jobs used the frozen two-lane deployment source recorded in
            # wikiscale_ai395_decision.json, prior to this local recovery refinement.
            common=(root/"shared-host-full-tensor-runtime").open("a")
            fcntl.flock(common,fcntl.LOCK_EX)
            return h,common
        time.sleep(1)


def key_lease(out):
    root=out.parent/"worker_locks";root.mkdir(parents=True,exist_ok=True)
    file=(root/(out.stem+".lock")).open("a");fcntl.flock(file,fcntl.LOCK_EX);return file
