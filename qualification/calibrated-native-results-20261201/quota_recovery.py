import json,shutil,time
from pathlib import Path
start=time.perf_counter()
paths=[
"/tmp/hepta-kernel-router-recovered-d965",
"/tmp/hepta-kernel-router-evidence-d965/payload",
"/tmp/hepta-kernel-router-evidence-d965/ci",
"/tmp/hepta-kernel-router-evidence-d965/parts",
"/tmp/hepta-kernel-evidence-git-readback-d965/repo.git",
"/tmp/hepta-kernel-router-native-d965/source/codex-rs/target",
"/tmp/hepta-kernel-router-native-d965/subject/codex-rs/target"
]
rows=[]
for raw in paths:
 path=Path(raw)
 if not path.exists():rows.append(dict(path=raw,status="absent"));continue
 if path.is_symlink():raise ValueError("root symlink refused")
 files=[p for p in path.rglob("*") if p.is_file() and not p.is_symlink()]
 count=len(files);size=sum(p.stat().st_size for p in files)
 shutil.rmtree(path)
 rows.append(dict(path=raw,status="removed_reproducible_copy",files=count,logical_bytes=size))
result=dict(schema="hepta.calibrated-router.owned-quota-recovery.v1",durable_results_pr=7758,durable_results_commit="544d1246e1835ca5a9ed9cc5aacbc2d056fd32b4",durable_original_control_pr=7748,root_source_trees_touched=False,root_integration_target_touched=False,rows=rows,wall_seconds=time.perf_counter()-start)
Path("/tmp/hepta-kernel-router-calibrated-d965/QUOTA_RECOVERY.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
print(json.dumps(result),flush=True)
