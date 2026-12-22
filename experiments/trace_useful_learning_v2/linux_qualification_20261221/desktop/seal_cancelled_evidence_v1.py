import hashlib, json, os, shutil, tarfile, time, gzip
from pathlib import Path

BASE=Path("/home/qian-qi/hepta-linux-combination-d01ae8c518bc-v1")
DEST=BASE/"evidence-cancelled-v1"
ARCHIVE=BASE/"linux-combination-desktop-cancelled-v1.tar.gz"

def sha(p):
    with p.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def out(p,v):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("x") as f:
        json.dump(v,f,ensure_ascii=False,indent=2); f.write("\n"); f.flush(); os.fsync(f.fileno())
def copy(p,rel):
    if not p.is_file() or p.is_symlink(): raise RuntimeError("not an ordinary evidence file: "+str(p))
    q=DEST/rel; q.parent.mkdir(parents=True,exist_ok=True); before=sha(p)
    with p.open("rb") as r,q.open("xb") as w: shutil.copyfileobj(r,w)
    if sha(q)!=before or sha(p)!=before: raise RuntimeError("changed evidence: "+str(p))

DEST.mkdir()
fixed=[
"GATE_PLAN_V1.json","LINUX_SCOPE.md","OLD_CANCELLATION_RECORDS.json",
"PREPARATION_FAILURE.json","PREPARATION_RESULT_V2.json","artifact-inspection.json",
"offline-cache-inventory.json","source-installation-verification-v2.json",
"toolchain-and-entrypoints.json","prepare_source_v1.py","verify_prepared_source_v2.py",
"run_gate_stage_v1.py","run_gate_stage_v2.py","input/PREFLIGHT_CONTEXT.json",
"input/README.md","input/handoff.json","input/combined-source-manifest.json",
"input/locked-dependency-inventory.json","input/restore-r2-interrupted-evidence.tar.gz",
"logs/cli-build-attempt1-start.json","logs/cli-build-attempt1.json",
"logs/cli-build-attempt1.log","logs/worker-linux-attempt1-start.json",
"logs/worker-linux-attempt1.log"]
for rel in fixed: copy(BASE/rel,rel)
for p in sorted((BASE/"diagnostics").rglob("*")):
    if p.is_file() and not p.is_symlink():
        if p.stat().st_size>4*1024*1024: raise RuntimeError("unexpected large diagnostic")
        copy(p,p.relative_to(BASE).as_posix())

original=Path("/tmp/hlc-d01ae8c518bc-v1/hepta-nextest-t0qegglu/metadata.json")
mobs={"schema":"original_cancelled_nextest_metadata_observation_v1",
      "original_path":str(original),"observed_unix_s":time.time(),"exists":original.is_file()}
if original.is_file():
    copy(original,"diagnostics/original-nextest-metadata.json")
    m=json.loads(original.read_text()); build=Path(m.get("build_directory",m["target_directory"]))
    mobs.update({"bytes":original.stat().st_size,"sha256":sha(original),
    "target_directory":m.get("target_directory"),"build_directory":m.get("build_directory"),
    "workspace_root":m.get("workspace_root"),"workspace_package_count":len(m.get("workspace_members",[])),
    "actual_build_directory_exists":build.exists(),
    "actual_build_directory_entries":sorted(x.name for x in build.iterdir()) if build.is_dir() else None})
out(DEST/"diagnostics/ORIGINAL_NEXTEST_METADATA_OBSERVATION.json",mobs)
worker=BASE/"logs/worker-linux-attempt1.log"
if sha(worker)!="6f3be5d6303439662c92af4b7d538fa35924b9f2db90571f102c7f77e8185bf7":
    raise RuntimeError("cancelled worker log changed")
txt=worker.read_text(errors="replace")
summary={
"schema":"linux_combination_desktop_cancelled_capsule_v1","observed_unix_s":time.time(),
"source":{"full_tree":"ee850c3f8d29da5bac7260d9399b173acfb3f6f8",
"codex_tree":"0040786aab89b22d17cdd5331437fe5abdd838ad",
"manifest_sha256":"c3c21cd72e3373f4ef8e5b105f0eb38f9e226a0afba47446757b3e3f9716ecf3",
"verified_entries":13585,"cargo_lock_sha256":"6e5743bd09843892112cbf1f9286e92f760f05207eeff1536802f88717c4599c",
"source_archive_path":str(BASE/"input/combined-source-ee850c3f.tar.gz"),"source_archive_bytes":89845216,
"source_archive_sha256":"48df64144d0e5d1796778794c5f2c672e536cb67df48d93228eea3ca3b76bdc7"},
"stages":[
{"stage":"cli-build","job_id":"1a29b89855f-d253-73d2","state":"succeeded","exit_code":0,
"wall_seconds":1623.7422376,"child_user_cpu_seconds":2347.619867,"child_system_cpu_seconds":317.239166,
"cli_sha256":"eea066652ac0eafea2e681a1728ffcd7750ab3f1bfd9dd46477f85bfd192c97a","cli_bytes":1456902288},
{"stage":"worker-linux","job_id":"1a29ba3e518-d253-75f6","state":"cancelled","exit_code":-15,
"timed_out":False,"requested_timeout_seconds":7200,"supervisor_start_unix_ms":1797907541893,
"cancel_request_unix_ms":1797908449310,"exit_unix_ms":1797908450228,
"approx_supervisor_wall_seconds":908.335,"journal_cpu_usage_seconds":1596.978127,
"journal_memory_peak_bytes":8685993984,"journal_swap_peak_bytes":0,
"nextest_result_observed":False,
"wrapper_final_receipt_exists":(BASE/"logs/worker-linux-attempt1.json").exists(),
"required_marker_counts":{s:txt.count(s) for s in ["HEPTA_SEQUENCE_PROVIDER_EVIDENCE",
"HEPTA_ASYNC_HOST_EVIDENCE","HEPTA_CELL_ASYNC_INPUT","RESTORE_PROCESS_EVIDENCE","CIRCUIT_RESTORE_PROCESS_EVIDENCE"]},
"last_log_lines":txt.splitlines()[-8:]},
{"stage":"native-route","state":"not_started"},{"stage":"agentd-restore-circuit","state":"not_started"}],
"cancellation_cause":{"initiator":"unknown in available records",
"observed":"Durable cancel-request followed by signal 15 before a test result.",
"not_established":["timeout exhaustion","OOM","initiator","whether absent cache shares cancellation cause"],
"later_unit_not_found":"Default systemctl Result=success does not supersede the durable cancelled exit."},
"cache":{"observed":"Declared target/debug retains actual CLI and Cargo locks, but no deps/.fingerprint/test ELF/JUnit.",
"current_cargo_metadata":"build_directory equals target_directory; original Nextest metadata is also preserved if present.",
"cache_reuse_claim":False,"no_cache_delete_by_this_diagnostic":True},
"auxiliary_failures":["Initial /var/tmp transfer failed before preparation.",
"Preparation v1 rejected archive physical 0664 beyond tracked Git mode; v2 checked Git mode without editing source.",
"Old archive inspection v1 used closed tar context; corrected inspection completed.",
"Cancellation diagnostic v1 assumed .fingerprint existed; v2 recorded absence and completed.",
"Main read-only probe first rejected unsupported detached resource controls before launch; valid probe omitted unsupported controls.",
"Transient observation errors are not test results."],
"scope":"No source, lockfile, production checks or cancelled job changed. No Rust test passed in this desktop attempt. Any next attempt has separate identity and costs."
}
out(DEST/"STATUS.json",summary)
readme="""# 固定组合源码的 Linux 首次验收：取消状态证据

此包封存 desktop 的真实首次 Linux 验收。真实同源 Codex CLI 构建成功；worker 正常 just test 在产生 Nextest 测试结果前收到取消，退出 −15。**这不是 Linux 验收通过，也没有以 Mac 的 UnsupportedPlatform 分支替代 Linux 成功路径。**

## 已观察状态

| 阶段 | H job | 真实终态 |
| --- | --- | --- |
| 同源实际 CLI 构建 | 1a29b89855f-d253-73d2 | succeeded，exit 0 |
| Linux worker provider/host/bridge | 1a29ba3e518-d253-75f6 | cancelled，exit −15，timed_out=false |
| Native route | 未启动 | 无结果 |
| Agentd restore/Circuit | 未启动 | 无结果 |

源码固定为完整树 ee850c3f8d29da5bac7260d9399b173acfb3f6f8、codex 树 0040786aab89b22d17cdd5331437fe5abdd838ad，manifest SHA256 c3c21cd72e3373f4ef8e5b105f0eb38f9e226a0afba47446757b3e3f9716ecf3。安装时与取消后均对全部 13,585 项复核路径、类型、Git 模式、字节、SHA256、Git blob 与重建树；源码与 Cargo.lock 未变。大源码 tar 和 CLI 本体保留在原独立目录，此包以真实 SHA/大小引用，避免重复包含 1.45 GB 二进制。

CLI 使用 Rust 1.96.0 和 cargo build -p codex-cli --bin codex --locked --offline 构建，wall 1623.742 秒，子进程 user CPU 2347.620 秒 / system CPU 317.239 秒。其 ELF 仍在、重新哈希一致，SHA256 eea066652ac0eafea2e681a1728ffcd7750ab3f1bfd9dd46477f85bfd192c97a。它是真实 exact-source CLI；以后若跨主机复制复用，必须标记 desktop 构建来源，不能冒称新主机构建。

worker 运行约 908.335 秒后被取消；请求预算 7200 秒未用尽。保存 unit 日志报告 CPU 1596.978 秒、MemoryPeak 8,685,993,984 B、swap peak 0。cancel-request 仅有时间、job id、nonce，未指明发起人或理由。可见日志未提供 OOM 或取消原因证据。后续 unit 已卸载时 systemctl 的默认 Result=success 不能覆盖实际 cancelled 记录。

worker log 以 just test 被 signal 15 终止收尾，没有 Nextest Summary/JUnit、四个 Linux 成功测试的结果或数值证据标记。包装器未写出 final receipt；原 start receipt、完整日志、H 终态与原 cancel/exit/witness 文件均保留。没有把缺失 final receipt 改造成成功记录。

## 缓存与恢复边界

取消后 declared target/debug 实际仅剩 CLI 与 Cargo 锁文件，deps、.fingerprint、测试 ELF 不存在。本任务没有删除这些文件。读取实际配置和正常 cargo metadata --no-deps --locked --offline 后，当前 build_directory 与 target_directory 指向同一独立 target；原 Nextest metadata 若仍在，也原字纳入并记录其中路径。**不把没有编译缓存的状态称为缓存恢复。** 缓存缺失原因与取消是否相关尚未确证。

旧四次 R2 服务取消的原压缩包及记录一并保留，仍均为 cancelled / −15，不能作为 PASS。路径准备、Git 模式额外假设、只读辅助诊断脚本失败也保留并分别解释；没有删除不利结果。

## 后续资源发现

已检查配置主机、现有工具目录与 Colab/Kaggle 插件搜索。可见工具中没有相应计算入口，插件搜索没有匹配；main、ai395、pocket4、ROG 的当前 PATH 与选定 Python 未发现对应客户端。此范围不证明所有账户/虚拟环境不可用，没有读取凭据内容。

ROG 独立 Linux boot、已装 Rust 1.96、约 46.8 GiB 当时可用内存及约 242 GiB home 余量已实际观察。root 明确授权在新目录以同源、锁定依赖和正常 just test 做一次新验收，并允许经 ABI/哈希复核后复用 desktop 真实 CLI。后续尝试保留独立 job/log/成本；本取消包不包含任何尚未发生的新测试通过声明。若再次同类取消，不作盲目循环。

## 内容与复核

STATUS.json 给出身份与结果；logs 保留完整原日志；diagnostics 保留原 durable job 记录、unit journal、源复核、缓存/metadata 检查、H 终态与资源发现记录；input 保留完整 manifest、依赖清单和旧取消包。MANIFEST.json 对包内每个文件给出长度与 SHA256。源码、日志、历史结果不因封包而修改。
"""
with (DEST/"README.md").open("x") as f: f.write(readme)
copy(Path(__file__),"seal_cancelled_evidence_v1.py")
entries=[{"path":p.relative_to(DEST).as_posix(),"bytes":p.stat().st_size,"sha256":sha(p)}
         for p in sorted(DEST.rglob("*")) if p.is_file()]
out(DEST/"MANIFEST.json",{"schema":"sealed_evidence_files_v1","entries":entries,
"manifest_excludes_itself":True,"source_or_target_files_modified":False})
with ARCHIVE.open("xb") as raw:
    with gzip.GzipFile(filename="",mode="wb",fileobj=raw,mtime=0) as gz:
        with tarfile.open(fileobj=gz,mode="w") as tf:
            for p in sorted(DEST.rglob("*")):
                if not p.is_file(): continue
                info=tf.gettarinfo(str(p),arcname="linux-combination-desktop-cancelled-v1/"+p.relative_to(DEST).as_posix())
                info.uid=0; info.gid=0; info.uname=""; info.gname=""; info.mtime=0
                with p.open("rb") as inp: tf.addfile(info,inp)
result={"schema":"linux_cancel_capsule_seal_v1","directory":str(DEST),
"archive":{"path":str(ARCHIVE),"bytes":ARCHIVE.stat().st_size,"sha256":sha(ARCHIVE)},
"manifest":{"path":str(DEST/"MANIFEST.json"),"bytes":(DEST/"MANIFEST.json").stat().st_size,"sha256":sha(DEST/"MANIFEST.json")},
"readme":{"path":str(DEST/"README.md"),"bytes":(DEST/"README.md").stat().st_size,"sha256":sha(DEST/"README.md")},
"member_count_including_manifest":len(entries)+1,"original_nextest_metadata":mobs}
out(BASE/"CANCELLED_EVIDENCE_SEAL_V1.json",result)
print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)
