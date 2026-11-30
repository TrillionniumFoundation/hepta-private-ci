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
            return h
        time.sleep(1)


def key_lease(out):
    root=out.parent/"worker_locks";root.mkdir(parents=True,exist_ok=True)
    file=(root/(out.stem+".lock")).open("a");fcntl.flock(file,fcntl.LOCK_EX);return file
