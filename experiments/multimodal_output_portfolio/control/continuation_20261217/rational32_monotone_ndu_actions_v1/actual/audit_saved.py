"""Independent saved-byte audit; never imports or executes product/carrier code."""
from pathlib import Path, PurePosixPath
from collections import Counter
import base64
import hashlib
import json
import re
import stat
import xml.etree.ElementTree as ET
import zipfile
import zlib

BASE = Path(__file__).resolve().parent
OUT = BASE / "originals"
GATE = OUT / "gate"
EVENT = "ad814ad712698feffc099425c1bbc8e79be32475"
SOURCE = "230a08cd239560cfb8340f0e3c2912bb8752e0aa"
TREE = "3d38f24f7ee38a79e86665a36e1d6890e72959b0"
RUN = 50561642895
JOB = 156013341548
ARTIFACT = 17343928367
CHECKS = []

def check(name, value, detail=None):
    row = {"name": name, "passed": bool(value)}
    if detail is not None:
        row["detail"] = detail
    CHECKS.append(row)
    if not value:
        raise AssertionError(name)

def ident(body):
    return {"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(body)).encode() + b"\0" + body).hexdigest()}

def load(path):
    return json.loads(path.read_bytes())

def stripped_pin(pin):
    return {k: pin[k] for k in ("bytes", "sha256", "git_blob")}

def protected(body):
    return [line.strip() for line in body.decode().splitlines()
            if "DENY_ALL" in line or "grants_any" in line
            or line.lstrip().startswith(("#[cfg(", "#[cfg_attr("))]

def ls_tree(body):
    check("git ls-tree NUL completeness", body.endswith(b"\0"))
    result = {}
    for record in body[:-1].split(b"\0"):
        meta, path = record.split(b"\t", 1)
        fields = meta.split()
        mode, kind, digest = fields[:3]
        key = path.decode()
        check("git ls-tree unique path " + key, key not in result)
        result[key] = {"mode": mode.decode(), "type": kind.decode(), "sha": digest.decode(),
                       "size": int(fields[3]) if len(fields) == 4 and fields[3] != b"-" else None}
    return result

def tree_hash(entries):
    rows = []
    for name, value in entries.items():
        if isinstance(value, dict):
            mode, digest = "40000", tree_hash(value)
            sort_key = name.encode() + b"/"
        else:
            mode, digest = value
            sort_key = name.encode() + b"\0"
        rows.append((sort_key, mode.encode() + b" " + name.encode() + b"\0" + bytes.fromhex(digest)))
    body = b"".join(v for _, v in sorted(rows))
    return hashlib.sha1(b"tree " + str(len(body)).encode() + b"\0" + body).hexdigest()

def diff_sections(body):
    sections = []
    for line in body.decode().splitlines(keepends=True):
        if line.startswith("diff --git "):
            m = re.fullmatch(r"diff --git a/(\S+) b/(\S+)\n", line)
            check("diff same safe path", bool(m) and m[1] == m[2])
            sections.append({"path": m[1], "hunks": []})
        elif line.startswith("index "):
            m = re.fullmatch(r"index ([0-9a-f]{40})\.\.([0-9a-f]{40}) 100644\n", line)
            check("diff complete blob IDs", m is not None)
            sections[-1]["old_git"], sections[-1]["new_git"] = m[1], m[2]
        elif line.startswith(("--- a/", "+++ b/")):
            check("diff header file", line[6:-1] == sections[-1]["path"])
        elif line.startswith("@@"):
            m = re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line)
            check("diff hunk header", m is not None)
            sections[-1]["hunks"].append({"old_start": int(m[1]), "old_count": int(m[2] or 1),
                "new_start": int(m[3]), "new_count": int(m[4] or 1), "lines": []})
        else:
            check("diff text hunk line", line[:1] in (" ", "+", "-"))
            sections[-1]["hunks"][-1]["lines"].append(line)
    return sections

def replay(before, section, reverse=False):
    original = before.decode().splitlines(keepends=True)
    result, position = [], 0
    a, b = ("new", "old") if reverse else ("old", "new")
    for h in section["hunks"]:
        start = h[a + "_start"] - 1
        check("diff ordered hunk", start >= position)
        result.extend(original[position:start]); position = start
        check("diff postimage hunk position", len(result) == h[b + "_start"] - 1)
        consumed = produced = 0
        for line in h["lines"]:
            op = line[0]
            if reverse and op in "+-":
                op = "+" if op == "-" else "-"
            if op in " -":
                check("diff exact preimage line", position < len(original) and original[position] == line[1:])
                position += 1; consumed += 1
            if op in " +":
                result.append(line[1:]); produced += 1
        check("diff hunk consumed count", consumed == h[a + "_count"])
        check("diff hunk produced count", produced == h[b + "_count"])
    result.extend(original[position:])
    return "".join(result).encode()

archive = BASE / "Rational32_Whole_NDU_50561642895_Originals.zip"
archive_pin = ident(archive.read_bytes())
check("normal artifact size/SHA", archive_pin["bytes"] == 2379069 and archive_pin["sha256"] == "3b4ac5e386e195376260da06eed63098d07670c9c64def4a8a3f3340c0ad5ccf")
members = []
with zipfile.ZipFile(archive) as z:
    infos = z.infolist()
    check("657 unique ZIP members", len(infos) == len({x.filename for x in infos}) == 657)
    check("ZIP total bytes", sum(x.file_size for x in infos) == 9341222)
    for i in infos:
        path = PurePosixPath(i.filename)
        check("ZIP path/type " + i.filename, not path.is_absolute() and not i.is_dir()
              and all(v not in ("", ".", "..") for v in path.parts) and stat.S_ISREG(i.external_attr >> 16)
              and not i.flag_bits & 1 and i.file_size <= 2 * 1024**2)
        body = z.read(i)
        check("ZIP CRC/full local bytes " + i.filename, len(body) == i.file_size
              and zlib.crc32(body) & 0xffffffff == i.CRC and (OUT / i.filename).read_bytes() == body)
        members.append({"name": i.filename, **ident(body)})

manifest = load(GATE / "artifact_manifest.json")
actual_gate_names = {x["name"].removeprefix("gate/") for x in members if x["name"].startswith("gate/")}
check("650 manifest entries plus self exact", len(manifest["files"]) == 650
      and actual_gate_names == set(manifest["files"]) | {"artifact_manifest.json"})
for name, pin in manifest["files"].items():
    check("manifest full identity " + name, ident((GATE / name).read_bytes()) == pin)
outer = {x["name"] for x in members if not x["name"].startswith("gate/")}
check("six outer files exact", outer == {"GATE_ORIGINAL_LOG_INDEX.json", "setup/rustup.stdout", "setup/rustup.stderr",
      "workflow_context.json", "workflow_steps.json", "workflow_metadata.sha256"})

normal_run = load(BASE / "normal/run.original.json")
normal_jobs = load(BASE / "normal/jobs.tool-response.json")["structuredContent"]["jobs"]
normal_artifacts = load(BASE / "normal/artifacts.tool-response.json")["structuredContent"]["artifacts"]
check("normal completed success exact event", normal_run["id"] == RUN and normal_run["head_sha"] == EVENT
      and normal_run["run_attempt"] == 1 and normal_run["status"] == "completed" and normal_run["conclusion"] == "success")
check("normal single job completed success", len(normal_jobs) == 1 and normal_jobs[0]["id"] == JOB
      and normal_jobs[0]["status"] == "completed" and normal_jobs[0]["conclusion"] == "success")
for step in normal_jobs[0]["steps"]:
    check("normal step " + step["name"], step["status"] == "completed" and step["conclusion"] == "success")
check("normal unique artifact binding", len(normal_artifacts) == 1 and normal_artifacts[0]["id"] == ARTIFACT
      and normal_artifacts[0]["workflow_run"]["head_sha"] == EVENT
      and normal_artifacts[0]["digest"] == "sha256:" + archive_pin["sha256"])
context = load(OUT / "workflow_context.json")
check("artifact workflow context", context["sha"] == EVENT and context["run_id"] == str(RUN)
      and context["run_attempt"] == "1" and context["source_commit"] == SOURCE)
for line in (OUT / "workflow_metadata.sha256").read_text().splitlines():
    expected, name = line.split(maxsplit=1)
    check("workflow metadata SHA " + Path(name).name, hashlib.sha256((OUT / Path(name).name).read_bytes()).hexdigest() == expected)
for name, row in load(OUT / "workflow_steps.json").items():
    check("saved workflow step " + name, row["outcome"] == row["conclusion"] == "success")

cfg_path = next((GATE / "engineering").rglob("RUN_ACTIONS.json"))
cfg = load(cfg_path)
check("RUN exact normal Git source", cfg_path.read_bytes() == (BASE / "prepared/RUN_ACTIONS.json").read_bytes())
check("80 pins and 65 required immutable plan", len(cfg["pins"]) == 80 and len(cfg["required_tests"]) == 65
      and len(set(cfg["required_tests"])) == 65 and cfg["source_commit"] == SOURCE and cfg["source_tree"] == TREE)
check("no inherited actual test result", cfg["reviewed_contract"]["actual_case_count"] is None
      and cfg["reviewed_contract"]["current_source_case_count"] is None)
receipt = load(GATE / "execution_receipt.json")
check("receipt exact source/event", receipt["source_commit"] == SOURCE and receipt["source_tree"] == TREE
      and receipt["engineering_event_sha"] == EVENT)
for field in ("gate_passed", "tests_passed", "test_source_unchanged", "fix_exit_zero", "fmt_exit_zero", "final_capture_complete", "allowed_fix_scope", "junit_original_complete"):
    check("receipt pass field " + field, receipt[field] is True)
for field in ("scientific_trial", "production_authority", "postprocessed_content_tested", "physical_memory_or_aggregate_cpu_limit_claimed"):
    check("receipt scope field " + field, receipt[field] is False)
check("zero gate replays", receipt["gate_command_replays"] == 0)
check("receipt no failure record", not any(k in receipt for k in ("error", "final_observation_error", "junit_retention_error")))

commit = load(BASE / "normal/source_commit.original.json")
root_tree = load(BASE / "normal/source_tree.original.json")
check("normal fixed source commit and direct parent", commit["sha"] == SOURCE and commit["tree"]["sha"] == TREE
      and [x["sha"] for x in commit["parents"]] == [cfg["base_commit"]])
root_nodes = {r["path"]: r for r in root_tree["tree"]}
check("normal root tree complete", root_tree["sha"] == TREE and root_tree["truncated"] is False)
root_hash = tree_hash({r["path"]: (r["mode"].lstrip("0"), r["sha"]) for r in root_tree["tree"]})
# Git directory sort uses '/' rather than NUL. Build explicit root payload for that distinction.
root_body = b"".join(r["mode"].lstrip("0").encode() + b" " + r["path"].encode() + b"\0" + bytes.fromhex(r["sha"])
    for r in sorted(root_tree["tree"], key=lambda r: r["path"].encode() + (b"/" if r["type"] == "tree" else b"\0")))
check("normal root tree hash recomputed", hashlib.sha1(b"tree " + str(len(root_body)).encode() + b"\0" + root_body).hexdigest() == TREE)
full_tree = ls_tree((GATE / "logs/14_complete_source_tree.stdout").read_bytes())
nested = {}
for path, row in full_tree.items():
    parts = PurePosixPath(path).parts; node = nested
    for part in parts[:-1]:
        node = node.setdefault(part, {})
    check("tree node is unique", parts[-1] not in node)
    node[parts[-1]] = (row["mode"], row["sha"])
check("complete saved source scope", set(nested) == {".cargo", "AGENTS.md", "codex-rs", "docs", "justfile", "scripts"})
for name, entries in nested.items():
    digest = tree_hash(entries) if isinstance(entries, dict) else entries[1]
    check("saved scope reconstructed against normal Git " + name, digest == root_nodes[name]["sha"])

source_pins = {r["path"]: r for r in cfg["pins"]}
check("all 80 source bytes", sum(r["bytes"] for r in source_pins.values()) == 1177055)
for name, pin in source_pins.items():
    check("original source pin " + name, ident((GATE / "source" / name).read_bytes()) == stripped_pin(pin))
    check("source bound to full Git tree " + name, full_tree[name]["sha"] == pin["git_blob"] and full_tree[name]["size"] == pin["bytes"])
for pin in cfg["engineering_sources"]:
    check("engineering source " + pin["path"], ident((GATE / "engineering" / pin["path"]).read_bytes()) == stripped_pin(pin))
wf = GATE / "engineering/.github/workflows/ndu-rational32-monotone-engineering-v1.yml"
check("workflow exact normal read", wf.read_bytes() == (BASE / "prepared/workflow.yml").read_bytes())
check("82 actual admission pins", receipt["verified_pins"] == [dict(p, scope="source") for p in cfg["pins"]]
      + [dict(p, scope="engineering") for p in cfg["engineering_sources"]])

snapshots = {}
allowed = set(cfg["changed_rust"])
for stage in ("before_test", "after_test", "after_fix", "after_fmt", "final"):
    p = GATE / "stages" / stage
    snap = load(p / "snapshot.json"); snapshots[stage] = snap
    check("snapshot saved equals receipt " + stage, snap == receipt["snapshots"][stage])
    check("snapshot exact 80 paths " + stage, set(snap["files"]) == set(source_pins))
    changed = []
    for name, row in snap["files"].items():
        original = (GATE / "source" / name).read_bytes(); current = (p / "files" / name).read_bytes()
        check("snapshot before identity " + stage + "/" + name, row["before"] == ident(original))
        check("snapshot after identity " + stage + "/" + name, row["after"] == ident(current))
        if original != current:
            changed.append(name)
        if name in allowed:
            check("protected line sequence " + stage + "/" + name, protected(original) == protected(current)
                  and row["protected_lines_unchanged"] is True)
        else:
            check("non-allowlisted file unchanged " + stage + "/" + name, original == current)
    check("snapshot actual changes " + stage, sorted(changed) == sorted(snap["tracked_changed"]) and not snap["untracked"]
          and set(changed) <= allowed)
    check("snapshot patch identity " + stage, ident((p / "source.patch").read_bytes()) == snap["patch"])
    check("snapshot clean/unchanged flags " + stage, snap["worktree_clean"] == (not changed)
          and snap["pinned_bytes_unchanged"] == (not changed) and snap["allowed_fix_scope"] is True)
    if stage in ("before_test", "after_test", "after_fix"):
        check("pre-format snapshot clean " + stage, not changed and not (p / "source.patch").read_bytes()
              and not (p / "status.nul").read_bytes())
for name in source_pins:
    check("final equals after_fmt " + name, (GATE / "stages/final/files" / name).read_bytes()
          == (GATE / "stages/after_fmt/files" / name).read_bytes())
patch = (GATE / "stages/final/source.patch").read_bytes()
check("both complete formatter patches identical", patch == (GATE / "stages/after_fmt/source.patch").read_bytes() and len(patch) == 15817)
sections = diff_sections(patch)
check("two formatted files only", {s["path"] for s in sections} == set(snapshots["final"]["tracked_changed"]) and len(sections) == 2)
for s in sections:
    original = (GATE / "source" / s["path"]).read_bytes()
    final = (GATE / "stages/final/files" / s["path"]).read_bytes()
    check("patch old/new Git identity " + s["path"], ident(original)["git_blob"] == s["old_git"] and ident(final)["git_blob"] == s["new_git"])
    check("exact formatter patch forward " + s["path"], replay(original, s) == final)
    check("exact formatter patch reverse " + s["path"], replay(final, s, True) == original)

xml_body = (GATE / "junit.xml").read_bytes()
xml = ET.fromstring(xml_body); cases = list(xml.iter("testcase"))
case_keys = [(c.get("classname"), c.get("name")) for c in cases]
check("actual 204 unique test identities", len(cases) == len(set(case_keys)) == 204)
for field, expected in (("tests", 204), ("failures", 0), ("errors", 0), ("skipped", 0)):
    check("JUnit root " + field, int(xml.get(field)) == expected)
for c in cases:
    check("JUnit actual successful " + c.get("classname", "") + "/" + c.get("name", ""),
          not any(c.find(t) is not None for t in ("failure", "error", "skipped", "rerunFailure", "flakyFailure")))
check("suite counts exact", [(s.get("name"), int(s.get("tests"))) for s in xml.findall("testsuite")]
      == [("codex-hepta-ndu", 198), ("codex-hepta-ndu::bin/ndu-modality-portfolio", 6)])
bindings = {v["test"]: v for v in cfg["required_test_source_bindings"]}
selected = []
for name in cfg["required_tests"]:
    leaf = name.split("::")[-1]
    found = [c for c in cases if c.get("name", "").split("::")[-1] == leaf]
    check("required leaf unique " + name, len(found) == 1)
    c = found[0]; binding = bindings[name]
    check("required recorded original testcase " + name, receipt["junit"]["required_tests"][name]
          == {"attributes": dict(c.attrib), "child_tags": [v.tag for v in c]})
    body = (GATE / "source" / binding["path"]).read_bytes()
    check("required source definition " + name, ident(body)["git_blob"] == binding["source_git"]
          and len(re.findall(rb'\bfn\s+' + re.escape(leaf.encode()) + rb'\s*\(', body)) == binding["definition_occurrences"] == 1)
    final = (GATE / "stages/final/files" / binding["path"]).read_bytes()
    check("required postimage definition retained " + name, len(re.findall(rb'\bfn\s+' + re.escape(leaf.encode()) + rb'\s*\(', final)) == 1)
    selected.append({"required": name, "classname": c.get("classname"), "actual_name": c.get("name"), **binding})
check("required 55 existing plus 10 rational32", sum("rational32_" in s for s in cfg["required_tests"]) == 10 and len(selected) == 65)
check("receipt actual JUnit identity", ident(xml_body) == receipt["junit_original"]
      == {k: receipt["junit"][k] for k in ("bytes", "sha256", "git_blob")} and receipt["junit"]["observed_testcases"] == 204)
stderr = (GATE / "logs/27_just_test.stderr").read_text()
passes = re.findall(r'^\s*PASS\s+\[[^\]]+\]\s+\(\s*(\d+)/204\)\s+(\S+)\s+(\S+)\s*$', stderr, re.M)
check("204 actual PASS log lines", [int(x[0]) for x in passes] == list(range(1, 205)))
check("PASS log exact JUnit set", {(x[1], x[2]) for x in passes} == set(case_keys))
check("independent stderr summary", re.search(r'Summary \[[^\]]+\] 204 tests run: 204 passed, 0 skipped', stderr) is not None)

check("50 complete commands", len(receipt["commands"]) == 50)
for i, c in enumerate(receipt["commands"]):
    stored = GATE / "logs" / (f"{i:02d}_" + c["label"] + ".json")
    check("command original record " + c["label"], load(stored) == c)
    check("command completed/stopped " + c["label"], c["state"] == "completed" and c["exit_code"] == 0
          and c["group_absent"] is True and c["elapsed_seconds"] < c["timeout_seconds"])
    for stream in ("stdout", "stderr"):
        check("command original log " + c["label"] + "/" + stream,
              ident((GATE / c[stream]["path"]).read_bytes()) == stripped_pin(c[stream]))
expected_argv = {"just_test": ["test", "--locked", "-p", "codex-hepta-ndu"],
                 "just_fix": ["fix", "-p", "codex-hepta-ndu"], "just_fmt": ["fmt", "--base", cfg["base_commit"]]}
for label, args in expected_argv.items():
    matching = [c for c in receipt["commands"] if c["label"] == label]
    check("single fixed phase " + label, len(matching) == 1 and matching[0] == receipt["phases"][label]
          and matching[0]["argv"][1:] == args)
check("phase chronology", receipt["phases"]["just_test"]["start_unix"] < receipt["phases"]["just_fix"]["start_unix"]
      < receipt["phases"]["just_fmt"]["start_unix"])

log = (BASE / "normal/job_156013341548.log").read_text()
published = []
for line in log.splitlines():
    m = re.match(r'^\d{4}-\d\d-\d\dT\S+\s+NDU_GATE_ORIGINAL (\{.*\})$', line)
    if m:
        published.append(json.loads(m[1]))
check("normal log full publication records", Counter(p["kind"] for p in published)
      == {"file": 5, "chunk": 67, "file_complete": 5, "all_complete": 1})
index = load(OUT / "GATE_ORIGINAL_LOG_INDEX.json")
for row in index["files"]:
    name = row["file"]; parts = [p for p in published if p.get("kind") == "chunk" and p["file"] == name]
    check("normal log chunk count " + name, len(parts) == len(row["chunks"]))
    body = bytearray()
    for part, expected in zip(parts, row["chunks"]):
        raw = base64.b64decode(part["data_base64"], validate=True)
        check("normal log chunk identity " + name + "/" + str(part["offset"]), part["offset"] == len(body)
              and {k: part[k] for k in ("offset", "bytes", "sha256")} == expected
              and len(raw) == part["bytes"] and hashlib.sha256(raw).hexdigest() == part["sha256"])
        body.extend(raw)
    check("normal log reconstructed original " + name, bytes(body) == (OUT / name).read_bytes() and ident(body) == stripped_pin(row))
    for kind in ("file", "file_complete"):
        matching = [p for p in published if p.get("kind") == kind and p.get("file") == name]
        check("normal log file marker " + kind + "/" + name, len(matching) == 1 and stripped_pin(matching[0]) == ident(body))
footer = published[-1]
check("normal publication final complete", footer["kind"] == "all_complete" and footer["error"] is None
      and footer["transport_verified"] is True and footer["gate_passed"] is True
      and footer["index"] == ident((OUT / "GATE_ORIGINAL_LOG_INDEX.json").read_bytes()))
check("publication byte counter", sum(len(("NDU_GATE_ORIGINAL " + json.dumps(p, sort_keys=True, separators=(",", ":")) + "\n").encode()) for p in published[:-1])
      == index["emitted_bytes_before_footer"] == 735564)

report = {"schema": "rational32-whole-ndu.independent-saved-data-review.v1", "passed": True,
    "run_id": RUN, "job_id": JOB, "artifact_id": ARTIFACT, "event_head": EVENT, "tested_source_commit": SOURCE,
    "source_tree": TREE, "archive": archive_pin, "members": len(members), "expanded_bytes": 9341222,
    "manifest_entries": 650, "source_pins": 80, "source_scope_tree_entries": len(full_tree),
    "tests": {"total": 204, "library": 198, "binary": 6, "failed": 0, "errors": 0, "skipped": 0,
              "required": 65, "new_rational32": 10, "old_required_retained": 55, "old_194_not_inherited": True},
    "snapshots": {k: {"files": len(v["files"]), "changed": v["tracked_changed"], "clean": v["worktree_clean"]} for k,v in snapshots.items()},
    "formatter": {"patch": ident(patch), "forward_and_reverse_exact": True, "postprocessed_content_tested": False,
                  "changed_files": [{"path": s["path"], "before": s["old_git"], "after": s["new_git"], "hunks": len(s["hunks"])} for s in sections]},
    "normal_log_publication": {"files": 5, "chunks": 67, "records": 78, "full_bytes_equal_archive": True},
    "phases": {k: {"argv": v["argv"], "exit_code": v["exit_code"], "seconds": v["elapsed_seconds"]} for k,v in receipt["phases"].items()},
    "reported_prepublication_wall_seconds": receipt["pre_publication_elapsed_seconds"],
    "reported_self_plus_reaped_cpu_seconds": receipt["aggregate_reaped_cpu_seconds"],
    "reported_usage": receipt["usage_before_publication"],
    "scope": {"saved_data_only": True, "product_or_test_execution": False, "workflow_dispatch": False,
              "source_or_ref_mutation": False, "semantics_or_performance_proof": False,
              "formatter_postimage_retested": False, "aggregate_memory_cgroup_claimed": False},
    "read_failures": load(BASE / "normal/read_failures.json"),
    "reader_negative_history": load(BASE / "AUDIT_READER_NEGATIVE_HISTORY.json"),
    "checks_count": len(CHECKS), "checks_all_pass": all(c["passed"] for c in CHECKS)}
(BASE / "CHECKS.json").write_text(json.dumps({"schema": "rational32-whole-ndu.saved-data-checks.v1", "checks": CHECKS}, indent=2) + "\n")
(BASE / "REPORT.json").write_text(json.dumps(report, indent=2) + "\n")
(BASE / "REQUIRED_TESTS_VERIFIED.json").write_text(json.dumps(selected, indent=2) + "\n")
print(json.dumps(report, indent=2))
