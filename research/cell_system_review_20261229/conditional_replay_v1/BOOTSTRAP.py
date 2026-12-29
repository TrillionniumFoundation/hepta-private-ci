"""Create one isolated comparison run, then execute the retained launcher."""
import json
import os
from pathlib import Path
import sys

os.umask(0o077)
request = json.load(sys.stdin)
root = Path("/home/qian-qi/hepta-conditional-compare-v1-82bfb0d6061d/research/cell_system_review_20261229/conditional_replay_v1")
root.mkdir(parents=True, exist_ok=False)
(root / "work").mkdir()
for name in ("run_comparison.py", "BOOTSTRAP.py"):
    with (root / name).open("x", encoding="utf-8") as stream:
        stream.write(request["scripts"][name])
with (root / "work" / "TRANSPORT_INPUT.json").open("x", encoding="utf-8") as stream:
    json.dump(request["payload"], stream, ensure_ascii=False)
    stream.write("\n")
os.execv(sys.executable, [sys.executable, "-B", str(root / "run_comparison.py")])
