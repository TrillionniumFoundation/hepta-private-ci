"""Pure bytes/JSON/static text checks; never imports, compiles or runs candidates."""
from pathlib import Path
import base64
import hashlib
import json

ROOT = Path("/tmp/hepta_ndu_722d298732ac/runtime_root_margin_v1")
NEW, OLD = ROOT/"final", ROOT/"baseline"
checks = []
def need(name, passed):
    checks.append({"name": name, "passed": bool(passed)})
    if not passed:
        raise ValueError(name)
def no_duplicates(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate JSON key")
        out[key] = value
    return out
def parsed(raw):
    return json.loads(raw, object_pairs_hook=no_duplicates)
def take(root, name):
    return (root/name).read_bytes()
def pin(raw):
    return {"bytes": len(raw), "lines": raw.count(b"\n"),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
def function_text(raw, name):
    lines = raw.decode().splitlines(keepends=True)
    starts = [i for i, line in enumerate(lines)
              if line.startswith("def "+name+"(") or line.startswith("class "+name+"(")
              or line.startswith("class "+name+":")]
    need("one text definition: "+name, len(starts) == 1)
    begin, end = starts[0], len(lines)
    for i in range(begin+1, len(lines)):
        if lines[i].strip() and not lines[i][0].isspace() and not lines[i].startswith("#"):
            end = i
            break
    return "".join(lines[begin:end]).rstrip()

pins = parsed(take(OLD, "FINAL_PIN_INDEX.json"))
for row in pins:
    actual = pin(take(NEW, row["name"]))
    need("full artifact identity: "+row["name"], all(actual[k] == row[k] for k in actual))
    if row["name"].endswith(".py"):
        need("source cap: "+row["name"], row["bytes"] <= 65536 and row["lines"] < 800)
for filename, source in [("MODEL_EXACT_DELTA.json", "neural_media_model.py"),
                         ("WORKER_EXACT_DELTA.json", "neural_media_worker.py"),
                         ("PARENT_EXACT_DELTA.json", "run_training_parent.py"),
                         ("RUN_EXACT_DELTA.json", "RUN_BOUND.json")]:
    delta = parsed(take(NEW, filename))
    original, wanted = take(OLD, source).decode(), take(NEW, source).decode()
    forward = original
    for i, change in enumerate(delta["replacements"]):
        need(filename+" one forward occurrence "+str(i), forward.count(change["old"]) == 1)
        forward = forward.replace(change["old"], change["new"])
    need(filename+" exact forward", forward == wanted)
    backward = wanted
    for i, change in enumerate(reversed(delta["replacements"])):
        need(filename+" one backward occurrence "+str(i), backward.count(change["new"]) == 1)
        backward = backward.replace(change["new"], change["old"])
    need(filename+" exact backward", backward == original)
for source, names in {
    "neural_media_model.py": ["tensor_words", "NeuralMedia", "soft_feedback", "soft_quality", "soft_partition"],
    "neural_media_worker.py": ["need", "sha", "canonical", "no_duplicates", "parse", "read_relative",
                              "Output", "load_sources", "load_bank", "unchanged", "record_cost"],
    "run_training_parent.py": ["need", "ident", "read", "encoded", "put", "alarm", "resource_state",
                               "load_module", "output_schedule", "inventory_output"]
}.items():
    for name in names:
        need("unchanged text definition "+source+":"+name,
             function_text(take(OLD, source), name) == function_text(take(NEW, source), name))

old_run, run = parsed(take(OLD, "RUN_BOUND.json")), parsed(take(NEW, "RUN_BOUND.json"))
need("RUN exact changed keys", {k for k in run if run[k] != old_run[k]} == {"schema", "task_root"})
need("RUN keys and limits unchanged", set(run) == set(old_run) and run["limits"] == old_run["limits"])
manifest, prior = parsed(take(NEW, "SOURCE_MANIFEST.json")), parsed(take(OLD, "SOURCE_MANIFEST.json"))
need("five science names", set(manifest["files"]) == set(prior["files"]) and len(manifest["files"]) == 5)
for name, row in manifest["files"].items():
    if name in ("neural_media_model.py", "neural_media_worker.py"):
        need("science tuple actual "+name, all(pin(take(NEW, name))[k] == row[k] for k in pin(take(NEW, name))))
    else:
        need("unchanged science tuple "+name, row == prior["files"][name])
closure = parsed(take(NEW, "SOURCE_CLOSURE.json"))
need("nine source closure", len(closure["sources"]) == closure["source_count"] == 9)
need("source byte ledger", sum(x["bytes"] for x in closure["sources"]) == closure["total_source_bytes"] == 145406)
need("same external encoder producer", closure["unchanged_external_producer"] == parsed(take(OLD, "SOURCE_CLOSURE.json"))["unchanged_external_producer"])
stage = parsed(take(NEW, "STAGING_FILES.json"))
need("ten exact task names", len(stage["files"]) == stage["file_count"] == 10
     and {x["name"] for x in stage["files"]} == {x["name"] for x in closure["sources"]} | {"RUN_BOUND.json"})
need("TASK raw total", sum(x["bytes"] for x in stage["files"]) == stage["total_raw_bytes"] == 151351)
source_rows = {x["name"]: x for x in closure["sources"]}
for row in stage["files"]:
    body = base64.b64decode(row["data_base64"], validate=True)
    need("canonical stage body "+row["name"], base64.b64encode(body).decode() == row["data_base64"])
    identity = pin(body)
    need("stage full bytes/SHA/Git "+row["name"], all(identity[k] == row[k] for k in identity))
    declared = source_rows.get(row["name"], closure["run_plan"])
    need("stage closure tuple "+row["name"], all(declared[k] == row[k] for k in identity))
    if row["name"] == "RUN_BOUND.json":
        need("exact staged RUN", body == take(NEW, "RUN_BOUND.json"))
input_ = parsed(take(NEW, "MATERIALIZER_INPUT.json"))
old_input = parsed(take(OLD, "MATERIALIZER_INPUT.json"))
need("18 rows/schema", input_["schema"] == old_input["schema"] and len(input_["files"]) == 18)
need("18 unique paths", len({x["path"] for x in input_["files"]}) == 18)
newtask, oldtask = run["task_root"], old_run["task_root"]
need("ten new task paths", sum(x["path"].startswith(newtask+"/") for x in input_["files"]) == 10)
old_ext = [x for x in old_input["files"] if not x["path"].startswith(oldtask+"/")]
new_ext = [x for x in input_["files"] if not x["path"].startswith(newtask+"/")]
need("eight external rows exact", new_ext == old_ext and len(new_ext) == 8)
need("all materialized raw bytes", sum(x["bytes"] for x in input_["files"]) == 299114 <= 524288)
need("bounded stdin", len(take(NEW, "MATERIALIZER_INPUT.json")) == 403661 <= 1048576)
for row in input_["files"]:
    body = base64.b64decode(row["data_base64"], validate=True)
    need("exact input data "+row["path"], len(body) == row["bytes"] <= 262144
         and hashlib.sha256(body).hexdigest() == row["sha256"]
         and base64.b64encode(body).decode() == row["data_base64"])
    if row["path"].startswith(newtask+"/"):
        source = next(x for x in stage["files"] if x["name"] == row["path"][len(newtask)+1:])
        need("new input = staging tuple "+source["name"],
             all(row[k] == source[k] for k in ("bytes", "sha256", "data_base64")))

stager, prior_stager = take(NEW, "materialize_inputs.py").decode(), take(OLD, "materialize_inputs.py").decode()
need("stager ten paths only", prior_stager.count(oldtask) == 10 and prior_stager.replace(oldtask, newtask) == stager
     and stager.replace(newtask, oldtask) == prior_stager)
allowed = next(x for x in stager.splitlines() if x.startswith("ALLOWED = frozenset("))
allowed = parsed(allowed[len("ALLOWED = frozenset("):-1])
need("input exactly allowed namespace", set(allowed) == {x["path"] for x in input_["files"]})
p, old_p = parsed(take(NEW, "PROCESS.json")), parsed(take(OLD, "PROCESS.json"))
for k in ("host", "executable", "timeout_seconds", "memory_max_bytes", "cpu_quota_percent", "nice"):
    need("science request unchanged "+k, p[k] == old_p[k])
need("science argv exact", p["args"] == ["-I","-B","-u",newtask+"/control/run_training_parent.py",
     "--plan",newtask+"/RUN_BOUND.json","--plan-sha256",pin(take(NEW,"RUN_BOUND.json"))["sha256"],
     "--source-sha256",pin(take(NEW,"run_training_parent.py"))["sha256"]])
need("new science identity and cwd", p["cwd"] == newtask and p["idempotency_key"] != old_p["idempotency_key"])
mp, old_mp = parsed(take(NEW, "MATERIALIZER_PROCESS.json")), parsed(take(OLD, "MATERIALIZER_PROCESS.json"))
need("materializer exact inline code and input", mp["args"] == ["-I","-S","-B","-u","-c",stager,
     pin(take(NEW,"materialize_inputs.py"))["sha256"],pin(take(NEW,"MATERIALIZER_INPUT.json"))["sha256"]]
     and mp["stdin"] == take(NEW,"MATERIALIZER_INPUT.json").decode())
for k in ("host", "executable", "timeout_seconds", "memory_max_bytes", "cpu_quota_percent", "nice", "cwd"):
    need("management request unchanged "+k, mp[k] == old_mp[k])
create = parsed(take(NEW, "MATERIALIZER_CREATE.json"))
need("four supported CREATE fields", set(create) == {"host","path","data_base64","expected_version"})
need("create exact source and absence", create["host"] == "desktop" and create["expected_version"] == "absent"
     and base64.b64decode(create["data_base64"], validate=True) == stager.encode()
     and not create["path"].startswith(newtask+"/"))
mkdir = parsed(take(NEW,"MKDIR_PROCESS.json"))
need("mkdir only fixed directories", mkdir["args"] == ["-p",newtask+"/control",newtask+"/sources"])
caps = parsed(take(OLD,"OUTPUT_CAPS.json"))
need("485 unchanged caps", caps["file_count"] == len(caps["files"]) == 485 and caps["file_caps_total"] == 100104332)
need("total cap unchanged", caps["file_caps_total"]+524288 == 100628620 < 100663296
     and 100663296-(caps["file_caps_total"]+524288) == 34676)
projection = parsed(take(NEW,"PROPOSAL_JSON_CAP_PROJECTION.json"))
compact = (json.dumps(projection["synthetic_union_shape"],sort_keys=True,separators=(",",":"))+"\n").encode()
need("independent compact projection", len(compact) == projection["compact_ascii_bytes"] == 25815 < 32768)
need("projection 25/123 exact cohorts", len(projection["synthetic_union_shape"]["root_text_repair"]["solver_slots"]) == 25
     and sum(len(x["active_roots"]) for x in projection["synthetic_union_shape"]["root_text_repair"]["solver_slots"]) == 123)
need("projection safe full finite-F32 gap digit bound", len(str(2*((2**24-1)<<253)))+1 <= 91)
need("projection safe box-bounded norm digit bound", len(str(109225*(8*(1<<149))**2)) <= 100)
need("gamma units and complete edited words", (1<<141) == (1<<149)//256 and 25*257*17 == 109225)
budget = parsed(take(NEW,"BUDGET.json"))
need("budget fixed limits", budget["limits"] == run["limits"])
need("400 solves no extra tree trials", budget["added_proposal_work"]["lstsq_calls_per_completed_stage"] == 400
     and budget["added_proposal_work"]["extra_actual_tree_evaluations"] == 0)
need("unchanged all decision and content acceptance text",
     take(OLD,"neural_media_worker.py").decode().split('            gate = tree_api.improvement')[1].split('    need(len(set(initial_actual_inputs))')[0]
     == take(NEW,"neural_media_worker.py").decode().split('            gate = tree_api.improvement')[1].split('    need(len(set(initial_actual_inputs))')[0])
need("unchanged heldout evaluation path",
     take(OLD,"neural_media_worker.py").decode().split('    extensions = ')[1].split('    REPORT.update({"comparisons"')[0]
     == take(NEW,"neural_media_worker.py").decode().split('    extensions = ')[1].split('    REPORT.update({"comparisons"')[0])
result = {"schema":"hepta.root-margin.static-pure-data-checks.v1",
          "all_checks_passed":all(x["passed"] for x in checks), "check_count":len(checks), "checks":checks,
          "candidate_executed":False,"candidate_AST_parsed":False,"candidate_imported":False,
          "new_H_calls":0,"new_ref_changes":0,"numeric_science_evaluated":False,
          "actual_memory_or_time_pass_claimed":False}
(NEW/"STATIC_CHECKS.json").write_text(json.dumps(result,indent=2)+"\n")
print(json.dumps({k:result[k] for k in ("all_checks_passed","check_count","candidate_executed","candidate_AST_parsed")}))
