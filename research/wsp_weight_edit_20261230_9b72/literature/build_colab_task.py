"""Create one auditable UTF-8 Colab payload; no remote actions or model loading."""
import ast
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
files = ["REPLAY_PROTOCOL.json", "source_manifest.json", "minimal_replay.py",
         "upstream/wsp/common.py", "upstream/wsp/tasks.py", "upstream/LICENSE",
         "upstream/results/v2/capital_fable_s2.json"]
bundle = {name: (HERE / name).read_text() for name in files}
payload = "# Generated public-artifact pilot bundle. No model bytes embedded.\nBUNDLE = " + repr(bundle) + "\n" + (HERE / "colab_wrapper.py").read_text()
body = payload.encode()
assert len(body) < 262144
ast.parse(payload)
(HERE / "task.py").write_bytes(body)
print(json.dumps({"file": str(HERE / "task.py"), "bytes": len(body),
                  "sha256": hashlib.sha256(body).hexdigest(), "embedded_files": files}))
