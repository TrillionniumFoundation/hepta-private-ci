
import json, re, sys
from pathlib import Path
from pip._vendor.packaging.requirements import Requirement
report = json.loads(Path(sys.argv[1]).read_text())
rows = {re.sub(r"[-_.]+", "-", x["metadata"]["name"]).lower(): x for x in report["install"]}
torch = rows["torch"]["metadata"]["version"]
seen = []
for raw in rows["torchvision"]["metadata"].get("requires_dist", []):
    req = Requirement(raw)
    if re.sub(r"[-_.]+", "-", req.name).lower() != "torch":
        continue
    active = req.marker is None or req.marker.evaluate({**report["environment"], "extra": ""})
    fits = torch in req.specifier
    seen.append({"requires_dist": raw, "active": active, "fixed_torch_satisfies": fits})
    if active and not fits:
        raise RuntimeError("Actual torchvision METADATA rejects fixed Torch")
if not any(x["active"] and x["fixed_torch_satisfies"] for x in seen):
    raise RuntimeError("No active torchvision Torch requirement was verified")
value = {"complete": True, "torch": torch, "torchvision": rows["torchvision"]["metadata"]["version"],
         "requires_dist_checks": seen, "pip_version": report["pip_version"],
         "basis": "Actual resolver METADATA and its installed PEP440 implementation",
         "package_imports_performed": False}
with Path(sys.argv[2]).open("x") as handle:
    json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
    handle.write("\n")
