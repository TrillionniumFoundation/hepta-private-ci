"""Lower only the dedicated scientific OS child's file cap, then exec the frozen entry."""
import os
from pathlib import Path
import resource
import sys

def main():
    argv = sys.argv[1:]
    if (len(argv) < 4 or Path(argv[0]).resolve() != Path(sys.executable).resolve()
            or argv[1] != "-B" or Path(argv[2]).name != "qualify_three.py"):
        raise ValueError("exact frozen scientific Python argv required")
    if resource.getrlimit(resource.RLIMIT_AS) != (17179869184, 17179869184):
        raise ValueError("inherited address-space limits differ")
    if len(os.sched_getaffinity(0)) != 1:
        raise ValueError("one inherited CPU required")
    if resource.getrlimit(resource.RLIMIT_FSIZE) != (33554432, 33554432):
        raise ValueError("parent file cap differs")
    resource.setrlimit(resource.RLIMIT_FSIZE, (4194304, 4194304))
    if resource.getrlimit(resource.RLIMIT_FSIZE) != (4194304, 4194304):
        raise ValueError("scientific file cap readback differs")
    os.execv(argv[0], argv)

if __name__ == "__main__":
    main()
