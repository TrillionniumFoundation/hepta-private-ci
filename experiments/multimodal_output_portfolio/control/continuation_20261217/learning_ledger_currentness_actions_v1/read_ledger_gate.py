import hashlib, json
from pathlib import Path
p = Path("/tmp/hepta-ndu-root-20261218-recovered")
d = json.loads((p / "ledger_gate_packet.json").read_text())
checks = []
def need(ok, label):
    checks.append({"label": label, "passed": bool(ok)})
    if not ok:
        raise ValueError(label)
def ident(text):
    b = text.encode("utf-8")
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest(), "git_blob": hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()}
files = {v["meta"]["local_name"]: v for v in d["files"]}
for name, row in files.items():
    for k, value in ident(row["text"]).items():
        need(value == row["meta"][k], name + " " + k)
delta = json.loads(files["EXACT_DELTA.json"]["text"])
for label, before, after, changes in (
    ("helper", d["base_helper"], files["run_learning_ledger_currentness_ci.py"]["text"], delta["helper_substitutions"]),
    ("workflow", d["base_workflow"], files["ndu-learning-ledger-currentness-engineering-v1.yml"]["text"], delta["workflow_substitutions"]),
):
    need(ident(before)["git_blob"] == delta["base_" + label], label + " actual base identity")
    value = before
    for i, change in enumerate(changes):
        need(value.count(change["old"]) == change["occurrences"], label + " old count " + str(i))
        value = value.replace(change["old"], change["new"])
    need(value == after, label + " exact forward")
    for i, change in reversed(list(enumerate(changes))):
        need(value.count(change["new"]) == change["occurrences"], label + " new count " + str(i))
        value = value.replace(change["new"], change["old"])
    need(value == before, label + " exact inverse")
cfg = json.loads(files["RUN_ACTIONS.json"]["text"])
need(len(cfg["pins"]) == 64 and len({v["path"] for v in cfg["pins"]}) == 64, "64 unique pins")
need(sum(v["bytes"] for v in cfg["pins"]) == 1220547, "pin byte sum")
for k, value in d["delivery"]["source_binding"].items():
    need(cfg[k] == value, "source " + k)
need(set(cfg["changed_rust"]) == set(d["delivery"]["changed_rust"]), "four changed Rust owners")
need(cfg["packages"] == d["delivery"]["packages"], "one actual package")
need(cfg["required_tests"] == d["delivery"]["required_tests"], "two necessary fixtures")
need(len(cfg["engineering_sources"]) == 2, "two engineering pins")
for row in cfg["engineering_sources"]:
    text = files[Path(row["path"]).name]["text"]
    for k, value in ident(text).items():
        need(row[k] == value, "engineering " + Path(row["path"]).name + " " + k)
need("postprocessed_content_tested" in files["run_learning_ledger_currentness_ci.py"]["text"], "postprocessed scope explicit")
report = {"schema": "hepta.learning-ledger-currentness.gate.root-reception.v1", "checks": checks, "check_count": len(checks),
          "candidate_executed": False, "AST": False, "source_binding": d["delivery"]["source_binding"],
          "root_semantic_review": "Full 356-line helper, 114-line workflow, 73-line protocol, delta and independent peer; complete RUN parsed for pins and source/limits. Original whole-crate product review remains scoped to its published audit.",
          "actual_test_result": None}
(p / "ledger_gate_ROOT_RECEPTION.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps({"checks": len(checks), "all_passed": all(v["passed"] for v in checks), "candidate_executed": False}))
