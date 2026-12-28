"""Print a second, four-cycle goal protocol. The original worker is left intact."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ORIGINAL = "415681ce5a7e4cf5e59e379d03d687045389ee7faa64618429a9b1355b0f31ae"


def payload():
    src = subprocess.check_output([sys.executable, "-B", str(HERE / "pack.py")])
    if sha256(src).hexdigest() != ORIGINAL:
        raise ValueError("Original worker has changed")
    changes = [
        (b"seeds = SEEDS * (1 + ix)", b'seeds = SEEDS * (4 if mode == "goal" else 1)'),
        (b"seeds=SEEDS, target_val_ce=TARGET", b"seeds=SEEDS, goal_cycles=4, target_val_ce=TARGET"),
    ]
    for old, new in changes:
        if src.count(old) != 1:
            raise ValueError("Unexpected worker shape")
        src = src.replace(old, new)
    if b"if len(text.encode()) >= 11000:" not in src:
        raise ValueError("Result size guard absent")
    compile(src, "hx_digits_power_extended", "exec")
    return src


if __name__ == "__main__":
    sys.stdout.buffer.write(payload())
