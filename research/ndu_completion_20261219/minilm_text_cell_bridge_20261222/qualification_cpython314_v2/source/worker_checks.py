"""Ten existing-owner commands: unchanged original17 plus audio23 in the same real lib."""
from hashlib import sha256
from pathlib import Path
import json
import re
import time
import byte_inputs as bio
from byte_inputs import require, check_time, raw_file, file_identity, IO
from owned_command import run

RESERVATIONS = []
OBSERVED = []
BORROW_OBSERVED = []
