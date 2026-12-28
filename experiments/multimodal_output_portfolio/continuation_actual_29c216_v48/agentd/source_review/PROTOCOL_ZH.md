# R4 精确应用与原四 gate 恢复

本包供根审阅后执行一次。作者只生成源码、AST/compile-only、字节/ZIP 元数据，未调用恢复脚本、Cargo、Rust fixture、H 或 Git ref 操作。

## 唯一入口

`NORMAL_REQUEST.json` 使用正式 `h_process_start` 的 **`stdin`** 字段。当前工具声明该字段为一次写入的字符串、上限 1 MiB。请求为 desktop `/usr/bin/python3 -I -B -u -`，标准输入是完整 `source/RESUME_BUILD_v1r4.py`。不用 `stdin_text`，不经 shell；145,099 B 源码避免放入可能超过 Linux 单参数上限的 `-c` 参数。

固定 key：`ndu-agentd-lifecycle-build-29c21622-v1r4`。

固定已有工作根：

`/home/qian-qi/HeptaRuntimeTasks/ndu-agentd-four-gate-source-29c21622-v1`

新输出为 `build_actual_v1r4`，首次创建必须成功。旧 source、`.git` 基线、Cargo 缓存、工具链、R1/R2a 输出均复用。只有根执行这一新请求；不存在自动重启、换 key 或部分成功后续写原输出的分支。

## 原来源与前置身份

运行时首先逐字保全 R4 原源码 ZIP，核 86,271 B / `0e6fbdabcd4787ddbe9975d1a48c7a9d348227b10252a8f9548be2137a97a7af`，核 MF `a00e6b9e7dd781ce7795b2a8c157a44b0a784330f93f27f31edb89ad18aefcd3` 的全部 25 payload 与第 26 个 MF 成员，逐成员 CRC/EOF/SHA。原两份 before、两份 corrected、R4.patch、原失败原件均在该 ZIP。

新控制绑定实际 R2a：

| 原件 | bytes / SHA256 |
| --- | --- |
| `build_actual_v1r2a/RESULT.json` | 21,787 / `af5e38c104c19fcae4fc8a5f8c893b5bec6ec1497783044bbfec1d94377a3502` |
| `03_owner_behavior_INPUT_SOURCE.original.json` | 444,965 / `288aab26352f9c818b057130456edb49e7e031d1e66e7d318cd0dc334b262a31` |
| 原 publication diff | 98,971 / `304737c384cd7aa9d87e53d0ef022b1c12f6fe1c97e6e35f5b23f083988e2807` |
| 原完整 Git status | 678 / `59b6ee46d545815b1c4c6a8938550e00dcec5691134690fafcd85024683895d4` |

保全全部 9 个旧命令的 REQUEST/START/RESULT 和 stdout/stderr。结果必须是 owner 行为 gate exit 100，旧四 gate 状态 `FAIL, NOT_RUN_AFTER_FAILURE, NOT_RUN_AFTER_FAILURE, NOT_RUN_AFTER_FAILURE`；原 `fmt` 与 `prepared` 历史 PASS 分开保留。不会把旧编译失败、行为失败或正常流改成成功。

原 supervisor 逐字核对后才导入：`run_command.py` 8,189 B / `e9cfbdeede2b59561d68bba8c498940c588caa374fd7e431f3773bf859fad9a0`；`run_build.py` 20,435 B / `19ad151d284bd608861b7c42565ef864d99f3ad888c34982b2068c238de79124`。其导入不会运行 gate，实际四 gate 只由本包 main 调用原 `run_command`。

现有 derived HEAD `1237051b9a950f6e8a576edd0721edf832d3356d` 和无 remote 条件保持。只使用原禁 hooks/外部 diff/可选锁的只读 Git 命令观察；本脚本没有 commit、reset、checkout、patch 重放或 ref 写入。

## 全源校验及两文件替换

在任何源码变更之前，重建并全字检查原声明源集合：研究基线 10,476 件，加原 lifecycle 新增 3 路径，加已经真实恢复的 `docs/modules/MODULES.json`，合计 **10,480 件**。原 owner 实际 14 件完整 source snapshot 覆盖 lifecycle 13 件与 MODULES；其原字、SHA、Git blob、mode 都核同。其它声明文件沿原 research closure 核 mode、bytes、Git blob，并记录这次真实全 SHA。

原 MODULES 必须已经存在并与 60,169 B / `6b46c1514ef59ec1b9a593f01802d3daa3e6b159a17ed8bf58c98db652bf90f7` 相同；不再恢复或覆盖它。Git 可见范围同时核：原 tracked changed paths 恰为 13 件，唯一 untracked 原 source 为 MODULES。Cargo 生成缓存不是 source 集合，不删除、不重建。

替换限定如下：

| 文件 | before SHA256 | after SHA256 |
| --- | --- | --- |
| `intelligence_neuron_tests.rs` | `deb50465f50897b5287d054ae27ad4ebda565fa9c180a945900b20e388c4a982` | `b800007c6c1d8757cc01be3d8981742bd0c3c6507479535e252ebc61bab14c40` |
| `intelligence_product_signed_tests.rs` | `ed3b6099d70c5e954e523328f81336ec8594f735cb9c7ec2b45fa74779ac6c8a` | `8673b1e5f68bdcec4652645f4083e423f14f7e11ab75edfb55f70d98638b7397` |

两个 before、两个 after、R4.patch 全部 create-only 保存并 file/parent fsync 完成后，才开始 source mutation。每件使用新输出中的私有 staged 文件，核新完整 SHA、UID/GID/mode，再以目录 fd 和原 inode/stat token 检查当前目标，原子 replace。新文件与原 source parent fsync 后再完整读回。替换不是原 inode 不变的声明；只保留同一路径、owner/group、0644 mode 和严格新源码字节。

每次替换先有独立 INTENT，成功才写 APPLIED。若仅一件替换完成后失败，原前缀和两件 before/after 都保留，结果非成功；不自动回滚或再执行测试，根须对真实当前状态另行处理。

替换后再次核全部 10,480 件，确认与 before 相比的内容变化集合**精确等于这两个文件**。没有新增或删除 source 路径。Git tracked changed paths 由原 13 件变为 14 件（新的 signed fixture helper 原先是已有且未修改的 tracked 文件），untracked 仍仅 MODULES。这是脚本应用阶段的全源不变性结论。

## gate 矩阵和保全

严格继承原四项，第一项已包含两失败测试，不另外重跑同一两项：

| 顺序 | 原 `just` 参数 | wall | 每进程 CPU soft/hard |
| --- | --- | ---: | ---: |
| 1 | `test -p codex-hepta-agentd intelligence_product::tests::neuron_owner_tests` | 7200 s | 7200/7230 s |
| 2 | `test -p codex-hepta-agentd` | 7200 s | 7200/7230 s |
| 3 | `fix -p codex-hepta-neuron` | 3600 s | 3600/3630 s |
| 4 | `fix -p codex-hepta-agentd` | 3600 s | 3600/3630 s |

每 gate 原 per-process AS 16 GiB、合并日志上限 256 MiB、最多多读 65,536 B、5 秒 owned process-group drain/reap 均继承原 supervisor。保留实际原 nextest profile/retry 行为，不新增 test flag，不关闭 sandbox。

每 gate 之前保存 14 个已修改 Rust 路径加 MODULES 的 **15 件完整原源码**，并核工具与实际 Rust 工具链身份。命令首个失败即停止后续 gate，后续明确 `NOT_RUN_AFTER_FAILURE`。所有运行过的命令有原 REQUEST/START/RESULT、完整双流和 EOF/字节数关系。

四项 fix/test 完成或失败之后，仍在原预算内保存完整最终 diff、numstat、status、changed/untracked path list、两个 R4 目标的实际最终源。应用成功时，再记录全 10,480 件最终源身份及原 fix gate 造成的任何变化；不会把 fix 的真实修改写成未变化。若变化超出已声明 14 个 Rust 路径或 MODULES 原身份变化，则本次失败并保留实际差分。`publication_ready` 始终 false，由根另做最终审阅/发布。

## 资源和终态

normal 与 R2a 相同：36,000 秒、MemoryMax 32 GiB、CPUQuota 200%、nice 15。内部 AS 32 GiB，CPU 33,000/34,500，35,500 秒总闹钟，core dump 关闭。没有增加科学矩阵、资源或自动资格调用。固定 Cargo 两 jobs、Rust `1.96.0-x86_64-unknown-linux-gnu`，不修改原 `CODEX_SANDBOX`。

本包保留原 supervisor 终止/完整流契约。若外层硬截止或主机终止发生，可能只留下已经 fsync 的真实前缀，没有 RESULT 不构成成功；不得重标旧请求或自动换 key。正常保存 RESULT 时，passed 同时要求四 gate 真实 PASS、主 error 为空、最终来源保全无 error。

本包执行后应先取新 `build_actual_v1r4/RESULT.json` 与完整 normal，再据真实输出读取 before/after/source closure、各 gate 原件和最终 diff。此处不填写未来 job id、terminal 状态或成功结果。
