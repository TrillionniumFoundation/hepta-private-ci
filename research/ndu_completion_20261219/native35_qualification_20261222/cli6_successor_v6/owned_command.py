"""Original owned lifecycle with an optional sampled free-space check; close chain unchanged."""
from hashlib import sha256
from pathlib import Path
import errno
import os
import selectors
import signal
import subprocess
import time

from byte_inputs import check_time, require, write_json, write_new

DISK_INTERVAL_NS = 10_000_000_000

