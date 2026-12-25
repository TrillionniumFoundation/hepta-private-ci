import ast
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import tomllib

start, cpu = time.monotonic_ns(), time.process_time_ns()
p = json.load(sys.stdin)
base = Path(p["base"])
assert str(base) == "/home/qian-qi/.cache/ndu-native-target-readback-harness-282018167c22-v1"
assert set(p["files"]) == set(p["groups"])
checks = []
for relative, source in sorted(p["files"].items()):
    assert not Path(relative).is_absolute() and ".." not in Path(relative).parts
    if relative.endswith(".py"):
        tree = ast.parse(source, filename=relative)
        assert not any(isinstance(n, ast.ImportFrom) and n.module == "__future__" for n in ast.walk(tree))
        checks.append(dict(path=relative, python_ast_parse_ok=True, code_object_compiled=False,
                           executed_by_ast_pass=False, ast_nodes=sum(1 for _ in ast.walk(tree))))
    elif relative.endswith("Cargo.toml.in"):
        value = tomllib.loads(source.replace("@NATIVE_ROOT@", "/SOURCE_ROOT"))
        assert value["package"]["edition"] == "2024" and value["bin"][0]["test"] is False
        checks.append(dict(path=relative, toml_parse_ok=True, cargo_invoked=False))
    elif relative.endswith(".rs"):
        assert "include!" not in source
        checks.append(dict(path=relative, rust_compile_attempted=False,
                           native_implementation_included=False, review="manual source review only"))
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
for relative, source in sorted(p["files"].items()):
    write(relative, source.encode(), p["groups"][relative])
review = dict(schema="hepta.native-readback.static-review.v1", checks=checks,
              scope="Python AST and TOML parse; byte writer itself runs via python -c",
              rust_compiles=0, native_executions=0, harness_python_imports=0, solver_reruns=0,
              new_admission_helper_executions=0,
              usage_until_this_record=dict(wall_ns=time.monotonic_ns()-start,
                  cpu_ns=time.process_time_ns()-cpu,
                  rss_peak_process_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
write("STATIC_REVIEW.json", encode(review), "01_target_constructor")
totals = {}
for row in records:
    totals[row["group"]] = totals.get(row["group"], 0) + row["lines"]
totals["01_target_constructor"] += 1
assert all(v < 500 for v in totals.values()), totals
manifest = dict(schema="hepta.native-readback.source-manifest.v1",
                phase="SOURCE_ONLY_NO_COMPILE_OR_EXECUTION",
                native_commit="ca4bf923d0be4ce3679f4a067134b1d0a81513c3",
                producer_result_sha256="0854ed4573296160f79a70cd3530a64eb474c83ec73087a55b28ca65a706e963",
                groups=totals, files=records.copy(), manifest_self_lines=1,
                freeze_job_key="ndu-native-target-readback-source-freeze-282018167c22-v1",
                rust_compiles=0, native_executions=0, solver_reruns=0)
write("SOURCE_MANIFEST.json", encode(manifest), "01_target_constructor")
print(json.dumps(dict(base=str(base), files=records, groups=totals,
                      total_bytes=sum(r["bytes"] for r in records), phase=manifest["phase"]),
                 sort_keys=True))
