# 首次资格的固定执行合同

当前目录是未执行候选。只有完整源码、源 manifest、实际执行器和计划被 root 发布并逐字核准后，才能进行一次首次资格。此文不是执行授权，也不是 PASS 收据。

## 源与环境

科学闭包包括当前目录的新源码、`qualified_observation/` 的24个不变源及其 manifest、`theory_reference/` 的完整理论字节。原15f4资格入口只作为闭包原件保存，不由本次运行调用。源码准入和环境核对均在 NumPy/模型模块导入前完成；正常 gate 还会复核原上游4个核心的固定 SHA。

唯一允许的本地科学环境是 CPython3.12.16、NumPy2.3.5；实际解释器：

`/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3.12`

解释器 SHA256 为 `ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796`。四个线程变量与 `PYTHONDONTWRITEBYTECODE` 均固定为1。没有数据文件参数，没有新云资源申请，也不探测已有认证状态。

## 发布后的唯一命令

用实际发布完整 commit 替换 `PUBLISHED_COMMIT`；`OUTPUT_DIRECTORY` 必须尚不存在，且位于至少有128MiB可用空间的任务自有目录。使用实际命令的 stdout/stderr，不用这里的文字生成结果。

```bash
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 \
/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3.12 \
SOURCE_DIRECTORY/execution/execute_once.py \
  --source SOURCE_DIRECTORY \
  --output OUTPUT_DIRECTORY \
  --published-commit PUBLISHED_COMMIT
```

监督器读取冻结 `execution/PLAN_FIXED.json` 内的科学 manifest，验证完整源后复制同字节快照，并从快照启动唯一新进程组。命令源相对已执行 observation42d4监督器只有子入口文件名变化；精确差分见 `execution/SUPERVISOR_DELTA.patch`。不运行旧37图，不执行本目录的第二遍资格。

## 原始输出与失败

子进程先写 `ADMISSION.json`，再创建 `data/`。每个实际 operator 调用前预留返回空间，所有返回对象经原v2 typed NPZ保全；派生指标另存。资格比较前保存中央差分两侧值、完整好/坏梯度、完整180原子、static和shared输入梯度、18拒绝以及全部计数。成功尾写 `data/RESULT.json`，进程信息和完整文件 SHA 清单分别写 `PROCESS.json`、`FILE_MANIFEST.json`。

首次异常保留 traceback、所有当前 entered/completed/return-retention failure 状态、已存原件，不修完后自动重跑。CPU/OS/硬终止可能使子尾 manifest 不存在；监督器仍保存当时已有前缀。计算完成但写入失败必须保留为失败，不能假造丢失的返回值。

外层始终保留 `source/`、`executor/`、`CHILD_INTENT.json`、实际 `stdout.raw`/`stderr.raw`、已发生的 `CHILD_STARTED.json`、`EXECUTION.json`、外层逐文件清单和同级 `.original.zip`。即使 child 返回0，ZIP超过32MiB也使整体返回1；原档保持，不缩包掩盖失败。之后只读核验全部保存字节并存 Library；不重跑数学或模型来补原件。

## 期限的准确含义

CPU85/90s、AS2GiB、单文件4MiB、NOFILE64在子进程科学导入前设置；外层最多等待到 `min(parent_entry+120s, child_start+90s)`。durable intent和stream创建后，Popen紧前再检查剩余期限。超时发送进程组TERM并等2s，必要时KILL再等2s；这些终止宽限、归档I/O、调度不是父进程硬实时120s保证。

科学原件逻辑门为64MiB；最大操作返回仍受继承32768B数组门和128KiB返回预留约束。若无预留，不进入该操作。128MiB空闲只是执行前准入阈值，不保证共享盘以后不会满。保存原数据和明确失败优先于任何成功声明。

