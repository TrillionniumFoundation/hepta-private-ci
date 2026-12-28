"""Execute the unchanged upstream example once and retain its existing values."""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import resource
import sys
import traceback


def pinned(record):
    data = Path(record["path"]).read_bytes()
    if len(data) != record["bytes"] or hashlib.sha256(data).hexdigest() != record["sha256"]:
        raise RuntimeError("source identity changed: " + record["path"])
    return data


protocol_path, protocol_sha, output = sys.argv[1:]
raw = Path(protocol_path).read_bytes()
assert hashlib.sha256(raw).hexdigest() == protocol_sha
protocol = json.loads(raw)
for record in protocol["source_pins"] + [protocol["interpreter"]]:
    pinned(record)
assert list(resource.getrlimit(resource.RLIMIT_CPU)) == protocol["child_cpu"]
assert sorted(os.sched_getaffinity(0)) == [0]
versions = {name: importlib.metadata.version(name) for name in ("numpy", "scipy")}
assert versions == protocol["package_versions"]
entry = protocol["official_entry"]
namespace = {"__name__": "__main__", "__file__": entry, "__package__": None}
sys.argv = [entry]
exit_code = 0
error = None
try:
    exec(compile(Path(entry).read_bytes(), entry, "exec"), namespace)
except SystemExit as exc:
    exit_code = exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
except BaseException:
    exit_code = 1
    error = traceback.format_exc()
    print(error, file=sys.stderr)

np = namespace.get("np")


def existing_value(value):
    if np is not None and isinstance(value, np.ndarray):
        return {"dtype": str(value.dtype), "shape": list(value.shape), "values": value.tolist()}
    if np is not None and isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {str(k): existing_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [existing_value(v) for v in value]
    if value is None or type(value) in (str, int, float, bool):
        return value
    raise TypeError(type(value).__name__)


names = "d out r n_new n_guard KEY Cn Cg A B dWs mu A1 M dW_dense grad gap rank p1 ss Tn Tg N F mono_g mono_n slopes_ok p2 err err_terms src ge f_o4 info A_o4 Uk o4_res f_rm f_rr rm_gap f_ae fam P_n ok".split()
saved = {name: existing_value(namespace[name]) for name in names if name in namespace}
record = {"schema": "hepta.alter.official-example-existing-values.v1", "upstream_exit_code": exit_code,
          "exception": error, "package_versions": versions, "official_program_executions": 1,
          "capture_additional_solve_eigen_gradient_or_optimizer_calls": 0, "values": saved}
data = (json.dumps(record, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
assert len(data) <= protocol["capture_bytes"]
with Path(output).open("xb") as stream:
    stream.write(data)
sys.exit(exit_code)
