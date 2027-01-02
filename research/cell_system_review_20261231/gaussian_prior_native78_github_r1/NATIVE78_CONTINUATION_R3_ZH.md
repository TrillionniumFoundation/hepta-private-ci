# Gaussian prior 原 78 调用计划的独立 native 接续 R3

## 当前状态与前置原件

这是一份尚未派发的新控制封套；新编译、VM、native、模型采用和迁移安装均为 0。它消费 reference R2 的已保存结果，不重新生成参考。旧 R1 reference 的目录准备失败、R0 保存件读者的 base64 折行拒绝及其原始记录均保留。

唯一原参考是 GitHub run `53295324661`、attempt 1、控制提交 `0294711298298ee0b8916fffa9efc39633e600d2`、job `165048725609`、artifact `18464952305`。原外层 ZIP 为 15,523,206 字节 / SHA-256 `22c16a3f79bfe423191abd162e06d667c58d18dbb813438347119cfcad26888d`，406 个成员、展开 15,401,880 字节。其内层 `STAGE_RAW.zip` 为 9,002,077 字节 / `8f3c808950bc463b85822795880208beec1f29e8fe06e721b57977dc96938590`，167 成员。原完整保存件 R1 读者一次 exit 0，完整 stdout 计 68,339 项检查；读者自身没有重新计算质量平面或 raw-lift 积分。

`REFERENCE_ACCEPTANCE_TEMPLATE_R1.json` 在本新封套中填入这些已发生的事实，名称沿用原接口。`accepted=true` 只表示可消费这份已接受的参考字节。新 native 工作流仍需根端对本完整封套的审核与唯一发布触发；这不是用原参考结果签发业务采用权限。原 `CONTROL_PLAN_R1.json`、`EXECUTION_CONTRACT_R1_ZH.md` 与 prototype 文件是未改字节的历史计划，实际本阶段的差异和当前状态以本文件与 `NATIVE78_PROTOCOL_R3.json` 为准。

## 运输与完整集合

工作流只用固定 `actions/download-artifact@d3f86a106a0bac45b974a628896c90dbdf5c8093`，指定上述原 run 和唯一原 artifact 名称。所需只读 token 由标准 action 使用，不进入科学子进程环境、不写入原件。action 的 digest mismatch 只有 warning，因此它的完成状态不是资格判断。

准备器在任何官方编译或 native 调用前，用已冻结的 `ACCEPTED_REFERENCE_ARTIFACT_FILES_R0.json` 核完整 406 文件和全部父目录集合；不接受多项、缺项、链接或非普通文件。每项逐字节核长度、SHA-256 与原 ZIP 条目 CRC32，复制到独立 `reference_input` 后再核原路径与副本全字节。内层 ZIP 原字节单独核定为 9,002,077 字节并置于只读 frozen 输入中。编译器与每个后继 native 阶段的原 `case_io.read_reference` 继续核内层 CRC、167 成员闭集、166 payload 的完整 SHA、原 RESULT、binding 与 51 行参考。新控制不重建 ZIP 或期望值。

这里核的是标准 action 展开的完整成员字节与原 CRC 值，不虚称新控制重新下载并读取了外层 ZIP 的压缩头字节。原外层压缩 ZIP 的完整身份已在独立保存件读者中核过并保管。传输结果会明确记录这个范围。参考输入副本、传输 INTENT、逐项结果和原接续日志随本次 artifact 留存。运输或准备失败即保留失败，不进入编译或 native，也不回退到任何旧路径。

本封套不遍历整个 Rust checkout；它只核本独立研究胶囊与官方固定 dc7 的 250 个普通源文件投影。不能把它称作含 mode 120000 链接的全仓树校验。ACT 路线中 `vendor/bubblewrap/LICENSE` 的链接问题不以 follow 或 skip 规则在此规避；该路径不属于本路线的显式输入闭包。

## 数值与 ABI 范围不变

Core 仍为原 62,809 字节 / `6f6b4d84bd01bfda69a81ae510f16760b555b2dd39d61cce921502df711053c4`。所有 prototype 源、51 个标准 case、调用布局、原 oracle、compile/native stage 与环境守卫逐字保持 reference R2 胶囊版本。只给保存件读者删去 `oracle_lift` 导入和 13 次再次调用，把报告改成对已接受参考字节的比较；原父读者保留在差分来源中。

| 调用类别 | 数量 | 接受条件 |
| --- | ---: | --- |
| 原 standard | 51 | 13 成功，38 Core 拒绝；全返回和完整缓冲逐字等于原参考 |
| 同输入 repeat | 13 | 与同一原 positive 输出逐字相同，不称连续编辑幂等 |
| ABI | 12 | extent、null、overflow、alias 各 3；原返回分类和完整 backing 不变 |
| adjacency | 2 | 接壤且不重叠的合法区域；全缓冲按原配方验收 |
| 合计 | 78 | 28 成功、38 Core 拒绝、12 ABI 拒绝 |

共同 foreign extent 保持 21,073；合法 Core 输入 21,072、输出 17,648、work 0。每个调用先持久化完整 intent，再进入原函数；返回后先持久化返回码、计时及全部 allocation，再做断言。input/output/work 的完整 backing、32 字节红区、空 work 的独立 dummy、原 13 repeat 与 2 adjacency 断言都不变。没有新增 warmup、抽样、histories、观测或 native 调用。

官方路线仍为固定 dc7 250 文件 / 3,820,564 字节的 hosted-direct Python compiler + GNU ld，不是 B3、self-host 或生产 ET_REL。计划只 assemble 1、build 1、emit 2、compile 1、verify 6；明确 scalar_entrypoints 为空且只显式导出 f0。两次 ld 的原完整日志和 pdeathsig 合同必须成立。compile 的原服务 exit 0、原 held cgroup 已闭合、完整 ELF hash 一致后，才能生成唯一 handoff 并进入独立 native 子进程。

## 原监督、限制与终态

`ci/held_service.py` 全文复用实际 reference R2，包括失败仅供 cleanup 的 E 修订；`ci/launch_actions.py` 与所有 stage 控制逐字不变。context 只允许新的 native R3 工作流、main push、attempt 1 和专用提交标记；原 reference 分支不在可接受工作流集合内。没有自动重试、rerun、并行阶段或替换原 identity。

| 阶段 | CPU soft/hard | AS | 墙钟 / 外层 |
| --- | --- | --- | --- |
| 输入准备与真实环境观测 | 20 / 25 s | 1 GiB | 90 s / 工作流步骤 2 min |
| 新 hosted-direct compile | 180 / 190 s | 2 GiB | 300 s / 315 s |
| 新 native78 | 60 / 65 s | 512 MiB | 90 s / 120 s |
| native 保存件读者 | 30 / 35 s | 512 MiB | 60 s / timeout 70 s，kill 后限 3 s |
| controller | 45 / 50 s | 1 GiB | 590 s / 工作流步骤 11 min |
| 原件收集 | 30 / 35 s | 512 MiB | 60 s / 步骤 2 min |

compile/native 服务各 2 GiB cgroup、CPUQuota 100%、TasksMax 64、swap 0、stop 5 s；每阶段前 free 至少 1 GiB。各 stage raw 64 MiB、ZIP 66 MiB、聚合 artifact 192 MiB 全部不变。新增完整原参考运输展开上限 32 MiB，固定实际 15,401,880 字节；它占用原准备与总原件预算，不额外提高科学门。整个 Actions job 仍为 20 min 的额外总上限，任一上限先触发即保留失败。

服务持有原 InvocationID、pidfd 与 cgroup 目录身份。失败清理可以观察已绑定的失败原 unit，但不能把失败终态当作 qualification 成功；原进程退出、同一原 group empty/removed、完整输出与原阶段 CLOSED 必须分别成立。调用者超时不等于 child 已终止；未知终态不得重派。CPU/RSS 观测按原接口范围记录，不将缺失值写成 0，也不声称已验证所有后代资源峰值。

一次新任务只有 compile/native 两服务、78 原调用、156 个 call records、保存件 reader、源前后全守卫与完整 artifact 收集全部实际 0，且外部原 run/job/artifact API 身份与完整原件复核通过后，才能记有限 native 资格。单独下载、准备、reference acceptance、compile 0 或 action upload 成功均不足。它仍不赋 Gaussian live owner、prior 安装、业务 ACK、数据效用或 RSI 资格。
