"""Original bounded command owner with Linux subreaper/group-reap completion."""
from hashlib import sha256
from pathlib import Path
import errno
import ctypes
import sys
import threading
import os
import selectors
import signal
import subprocess
import time

from byte_inputs import check_time, require, write_json, write_new

DISK_INTERVAL_NS = 10_000_000_000

SUBREAPER_GRACE_SECONDS = 5.0
SUBREAPER_POLL_SECONDS = 0.01
SUBREAPER_WAIT_CAP = 1024
SUBREAPER_REAP_CAP = 128
_SUBREAPER_LOCK = threading.Lock()


class _LinuxSubreaper:
    """One serialized owner; wait only its session leader's original PGID."""
    def __init__(self):
        self.libc = self.prctl = None
        self.locked = self.enabled = False
        self.record = {"schema": "hepta.owner.linux-subreaper.v1",
