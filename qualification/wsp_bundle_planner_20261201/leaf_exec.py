"""Source-bound resource narrowing for one reviewed public compiler/control leaf.

No installation, model, external input or subprocess creation. os.execv replaces
this same owned PID; the owner wait4 includes Python setup and executed program.
"""
import os
from pathlib import Path
import resource
import sys

def main():
    if len(sys.argv) < 3:
        raise ValueError("profile and fixed executable required")
    profile, executable = sys.argv[1:3]
    if profile not in ("compiler", "controls"):
        raise ValueError("fixed public leaf profile")
    path = Path(executable)
    if not path.is_absolute() or not path.is_file():
        raise ValueError("absolute existing executable")
    # An inherited tighter limit must never be silently enlarged.
    for kind, maximum in ((resource.RLIMIT_AS, 512 << 20),
                          (resource.RLIMIT_FSIZE, (16 if profile == "compiler" else 1) << 20)):
        soft, hard = resource.getrlimit(kind)
        if ((hard != resource.RLIM_INFINITY and hard < maximum)
                or (soft != resource.RLIM_INFINITY and soft < maximum)):
            raise ValueError("inherited fixed leaf limit unavailable")
        resource.setrlimit(kind, (maximum, maximum))
    os.execv(str(path), [str(path), *sys.argv[3:]])

if __name__ == "__main__":
    main()
