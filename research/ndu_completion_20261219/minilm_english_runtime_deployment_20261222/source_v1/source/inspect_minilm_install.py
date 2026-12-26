"""Observe installed distribution metadata only; no numeric frontend is imported."""
from hashlib import sha256
from importlib.metadata import distributions
from pathlib import Path
import json
import sys
import sysconfig

ROOT = Path("/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v1")
VENV = ROOT / "venv_v1"

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

raw = sys.stdin.buffer.read(65537)
need(len(raw) <= 65536, "fixed_expected_distribution_input")
expected = json.loads(raw)
need(set(expected) == {"versions"} and len(expected["versions"]) == 21,
     "twenty_inputs_plus_actual_local_pip")
need(sys.prefix == str(VENV) and sys.flags.isolated == 1
     and sys.dont_write_bytecode, "private_installed_environment")
purelib = Path(sysconfig.get_path("purelib"))
platlib = Path(sysconfig.get_path("platlib"))
need(purelib == platlib and purelib.resolve(strict=True) == purelib
     and VENV in purelib.parents, "one_private_site_packages")
rows = {}
for distribution in distributions(path=[str(purelib)]):
    name = distribution.metadata["Name"].lower().replace("_", "-").replace(".", "-")
    need(name in expected["versions"] and name not in rows, "exact_installed_distribution_set")
    need(distribution.version == expected["versions"][name], "exact_installed_version")
    members = distribution.files
    need(members is not None and len(members) <= 20000, "installed_record_present")
    choices = [p for p in members if str(p).endswith(".dist-info/METADATA")]
    need(len(choices) == 1, "one_installed_metadata")
    path = Path(distribution.locate_file(choices[0]))
    need(path.resolve(strict=True) == path and purelib in path.parents
         and path.is_file() and path.stat().st_nlink == 1
         and path.stat().st_size <= 2 << 20, "private_installed_metadata")
    data = path.read_bytes()
    rows[name] = {"version": distribution.version, "metadata": str(path),
                  "pin": {"bytes": len(data), "sha256": sha256(data).hexdigest()},
                  "record_entries": len(members)}
need(set(rows) == set(expected["versions"]), "all_fixed_distributions_present")
need(not any(n == "numpy" or n.startswith("numpy.") or n == "onnxruntime"
             or n.startswith("onnxruntime.") or n == "tokenizers"
             or n.startswith("tokenizers.") for n in sys.modules), "no_numeric_imports")
report = {"schema": "hepta.minilm.installed-distributions-observation.v1",
          "complete": True, "executable": sys.executable, "prefix": sys.prefix,
          "base_prefix": sys.base_prefix, "version": sys.version,
          "site": str(purelib), "distributions": rows, "numeric_forward_calls": 0}
text = json.dumps(report, sort_keys=True, separators=(",", ":")) + "\n"
need(len(text.encode()) <= 65536, "installed_observation_output_cap")
sys.stdout.write(text)
sys.stdout.flush()
