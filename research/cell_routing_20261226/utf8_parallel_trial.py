"""Run the matched multilingual content experiment."""
import multiprocessing as mp
from pathlib import Path
import sys

from massive_panel import body
from utf8_parallel import run


if __name__=="__main__":
    lib,archive,*save=sys.argv[1:]
    with mp.get_context("spawn").Pool(4) as pool:
        result=run(Path(lib),Path(archive),pool,*save)
    sys.stdout.buffer.write(body(result)+b"\n")
