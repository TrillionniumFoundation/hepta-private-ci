"""ROOT pure-data originals and bidirectional text-delta checks; no candidate import."""
import hashlib, json
from pathlib import Path
ROOT = Path("/tmp/hepta-ndu-root-20261218-recovered")
p = json.loads((ROOT/"assembler_v2_originals.json").read_text())
checks = []
def need(name, ok):
    checks.append({"check": name, "passed": bool(ok)})
    if not ok:
        raise ValueError(name)
def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
for row in p["files"]+[p["baseline"]]:
    got = identity(row["content"].encode())
    for k in ("bytes", "sha256", "git_blob"):
        need(row.get("path", "baseline")+" "+k, got[k] == row[k])
f = {r["path"]: r["content"] for r in p["files"]}
delta = json.loads(f["EXACT_DELTA.json"])
text = p["baseline"]["content"]
locations = []
for i, r in enumerate(delta["replacements"]):
    need("unique replacement "+str(i), text.count(r["before"]) == 1)
    pos = text.index(r["before"])
    locations.append(pos)
    text = text[:pos]+r["after"]+text[pos+len(r["before"]):]
need("unique insertion point", text.count(delta["insert_before"]) == 1)
text = text.replace(delta["insert_before"], delta["inserted_function"]+delta["insert_before"], 1)
need("full forward equality", text == f["assemble_inputs_v2.py"])
need("unique inserted function", text.count(delta["inserted_function"]) == 1)
text = text.replace(delta["inserted_function"], "", 1)
for i in reversed(range(len(delta["replacements"]))):
    r, pos = delta["replacements"][i], locations[i]
    need("reverse substring "+str(i), text[pos:pos+len(r["after"])] == r["after"])
    text = text[:pos]+r["before"]+text[pos+len(r["after"]):]
need("full reverse equality", text == p["baseline"]["content"])
create, process = json.loads(f["CREATE_SOURCE.json"]), json.loads(f["PROCESS_TEMPLATE.json"])
need("create exact full source", create["content"] == f["assemble_inputs_v2.py"])
need("actual source path", create["path"] == "ssh://desktop/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-extents-20261218-v1/assemble_inputs_v2.py")
req = process["process_request_template"]
need("source argv", req["args"][5] == identity(f["assemble_inputs_v2.py"].encode())["sha256"])
need("stdin equals model template", req["stdin"] == f["MODEL_BINDING_TEMPLATE.json"])
need("template explicitly nondispatchable", process["dispatchable"] is False)
need("unchanged outer resource envelope", req["timeout_seconds"] == 900 and req["memory_max_bytes"] == 1073741824 and req["cpu_quota_percent"] == 100 and req["nice"] == 5)
need("source read capacity", 'remember(Path(__file__).absolute(), 65536)' in f["assemble_inputs_v2.py"])
result = {"schema": "hepta.root.assembler-v2-originals-text.v1", "passed": True,
          "checks_count": len(checks), "checks": checks, "candidate_execution": False,
          "AST_or_import": False, "model_or_science": False, "actual_assembly": False}
(ROOT/"ASSEMBLER_V2_ROOT_CHECK.json").write_text(json.dumps(result, indent=2)+"\n")
print(json.dumps({k:v for k,v in result.items() if k != "checks"}))
