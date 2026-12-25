import ast
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

wall, cpu = time.monotonic_ns(), time.process_time_ns()
payload = json.load(sys.stdin)
base = Path(payload["base"])
files, groups = payload["files"], payload["groups"]
assert str(base) == "/home/qian-qi/.cache/ndu-native-finite-bellman-reference-282018167c22-v1"
assert set(files) == set(groups)
assert all(not Path(p).is_absolute() and ".." not in Path(p).parts for p in files)
vendor = files["source/interval_math.py"].encode()
blob = hashlib.sha1(b"blob " + str(len(vendor)).encode() + b"\0" + vendor).hexdigest()
assert blob == "e602cbbee55e7abc69d06f7057bfe49cd2abddd1", "VENDOR_GIT_BLOB_CHANGED"
ast_rows = []
for relative, source in sorted(files.items()):
    if not relative.endswith(".py"):
        continue
    tree = ast.parse(source, filename=relative)
    compile(tree, relative, "exec", dont_inherit=True)
    calls = [node.func for node in ast.walk(tree) if isinstance(node, ast.Call)]
    forbidden = [ast.unparse(call) for call in calls if
                 isinstance(call, ast.Attribute) and isinstance(call.value, ast.Name) and
                 ((call.value.id == "math" and call.attr in ("exp", "log", "log1p", "expm1"))
                  or (call.value.id == "im" and call.attr == "ce"))]
    assert not forbidden
    if relative not in ("source/interval_math.py", "FREEZE_WRITER.py"):
        assert not any(isinstance(call, ast.Name) and call.id in ("exec", "eval") for call in calls)
    ast_rows.append(dict(path=relative, ast_nodes=sum(1 for _ in ast.walk(tree)),
                        compile_ok=True, forbidden_transcendental_or_ce_calls=forbidden,
                        module_imported_or_executed=False))
base.mkdir(exist_ok=False)
records = []
def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode()
def write(relative, data, group):
    path = base / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    os.chmod(path, 0o444)
    assert path.read_bytes() == data
    records.append(dict(path=relative, bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                        lines=len(data.splitlines()), group=group))
for relative, source in sorted(files.items()):
    write(relative, source.encode(), groups[relative])
review = dict(schema="hepta.finite-reference.static-review.v1", rows=ast_rows,
              vendor_git_blob=blob, vendor_sha256=hashlib.sha256(vendor).hexdigest(),
              new_solver_runs=0, new_native_tests=0, new_model_runs=0,
              usage_until_this_record=dict(wall_ns=time.monotonic_ns() - wall,
                  cpu_ns=time.process_time_ns() - cpu,
                  rss_peak_process_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
              usage_scope="source parse/compile/write/readback; excludes this record and manifest")
write("AST_REVIEW.json", encode(review), "01_interval_reference")
totals = {}
for row in records:
    totals[row["group"]] = totals.get(row["group"], 0) + row["lines"]
totals["01_interval_reference"] += 1
assert all(lines < 500 for lines in totals.values()), totals
manifest = dict(schema="hepta.finite-bellman.source-manifest.v1", phase="FROZEN_SOURCE_ONLY",
                native_source_commit="ca4bf923d0be4ce3679f4a067134b1d0a81513c3",
                interval_source_commit="cbea3ae77d96a7b8338ce6124cfb4fde50958189",
                static_review_only=True, algebra_execution_authorized=False,
                freeze_job_key="ndu-native-finite-bellman-source-freeze-282018167c22-v1",
                groups=totals, files=sorted(records, key=lambda row: row["path"]),
                manifest_self_lines=1, numerical_results_present=False)
write("SOURCE_MANIFEST.json", encode(manifest), "01_interval_reference")
print(json.dumps(dict(base=str(base), files=records, groups=totals,
                      total_bytes=sum(row["bytes"] for row in records),
                      new_solver_runs=0, status="frozen_static_only"), sort_keys=True))
