"""Second independent attempt. The previous directory is read-only input to diagnostics."""
from pathlib import Path
import json
import os
import sys

import paired_setup as trial

trial.GROUP = "pairedSplitB"


if __name__=="__main__":
    os.umask(0o077)
    action,*args = sys.argv[1:]
    if action=="controller":
        sys.stdout.write(trial.controller())
    elif action=="setup":
        print(json.dumps(trial.setup(Path(args[0]),args[1]),sort_keys=True))
    elif action=="export":
        sys.stdout.buffer.write(trial.read(Path(args[0]),*args[1:]))
    else:
        raise ValueError("mode")
