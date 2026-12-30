"""Build the corrected preparation bundle without changing any frozen v1 file."""
import ast
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
files = ["minimal_replay.py", "upstream/wsp/common.py", "upstream/wsp/tasks.py",
         "upstream/LICENSE", "upstream/results/v2/capital_fable_s2.json"]
bundle = {"REPLAY_PROTOCOL.json": (HERE / "REPLAY_PROTOCOL_V2.json").read_text(),
          "source_manifest_corrected_v2.json": (HERE / "source_manifest_corrected_v2.json").read_text()}
bundle.update({name: (HERE / name).read_text() for name in files})
payload = "# Generated public-artifact pilot v2. Frozen v1 is retained separately.\nBUNDLE = " + repr(bundle) + "\n" + (HERE / "colab_wrapper_v2.py").read_text()
body = payload.encode()
assert len(body) < 262144
ast.parse(payload)
(HERE / "task_v2.py").write_bytes(body)
print(json.dumps({"file": str(HERE / "task_v2.py"), "bytes": len(body),
                  "sha256": hashlib.sha256(body).hexdigest(), "embedded_files": list(bundle)}))
