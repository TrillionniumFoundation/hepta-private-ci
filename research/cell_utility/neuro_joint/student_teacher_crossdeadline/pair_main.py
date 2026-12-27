"""Correct CLI for pair.combine. The initial entry point counted one argument too few."""
from pathlib import Path
import sys
from time import process_time_ns, perf_counter_ns

from .pair import combine, save, require


if __name__ == "__main__":
    require(len(sys.argv) == 5)
    t = process_time_ns(), perf_counter_ns()
    save(combine(*map(Path, sys.argv[2:])), t)
