# B v2r2：目标目的路径与跨版本恢复的最小修订

## 1. 原失败及不可变边界

本修订消费已成功的 A、其独立 R、原操作员目标转运，以及失败的 B。原 B `1a2b70297f3-d253-3ccb1` 仍是 FAILED / exit 1。其科学与控制 ZIP、两份失败 receipt、normal 原件、全部前缀均保持原样。本目录尚未进行 ROG 源码物化或任何科学运行；本地仅 create-only 源码装配、逐字比较及 AST/compile。

旧目标描述符保留原始名字 `private/targets/{m}.raw`。操作员实际转运和 `mm4_resume.admit_target_release` 的目的路径均是 `files_root/targets/{m}.raw`。原 TargetIO 把描述符名字直接拼到 `files_root`，因此寻找不存在的 `files_root/private/targets/0.raw`。这是两个路径命名空间未明确分开的源码错误，不能归咎于目标原件缺失。

原科学前沿已由保存的完整 `STUDY_FAILED_PREFIX.json` / `ACTUAL_PHASE_CONTROL.json` 给出：targets 7 次 named 尝试（6 完整返回、1 失败），baseline_score 1 次失败；描述符完整返回 2，payload 返回 0，decode 0。所有 reserved/returned work 项均为 0，training/shared/direct/summary 未开始。NativeClient 已建立失败作业自己的 HELLO 会话，不能把原作业说成完全没有 native 进程；没有 LINEARIZE/VJP。原异常链含 FileNotFoundError，最终阶段 close 的拒绝没有被改成成功。

## 2. 具体修复

`research/mm4_targets.py` 不再自行把原描述符名当作转运路径。新的恢复准入先调用原 A/R/操作员转运门，然后从已经核验的 ledger 为每个 `(local_row, modality)` 提取唯一 destination pin。读取器同时核验：

1. 描述符原名精确为 `private/targets/{m}.raw`；
2. destination 精确为原 `files_root/targets/{m}.raw`；
3. 文件 bytes/SHA 与描述符和已准入 ledger 相同。

不创建软链接、硬链接或第二份目标拷贝。不放宽原 `file_read` 的有限长度、单链接、稳定 stat、完整 SHA 门。新代码准备本身不打开描述符或目标正文。实际恢复若获根授权，会重新完整返回 2 描述符、8 payload 和 8 decode；此前两个已返回描述符的曝光保留在记录中。

## 3. 原 A 来源与新消费器身份分别绑定

仅替换目标路径代码后重新算 source MF 仍不足以运行：原 A/R 的 normal、源码、手递图、Owner 和 saved-generation 门均绑定旧 MF。v2r2 明确保存两个身份：

| 对象 | 身份语义 |
| --- | --- |
| 原 A/R、原 live handoff、原 Owner/初始 actuator/critic、kernel、target source manifest | 原 V2R1 身份，绝不重封或改写 |
| 新 B child、retention phase、提案来源、实际 SOURCE_AFTER/EXECUTOR_AFTER | 新 V2R2 source/executor MF |
| 目标内容 law | 原承诺的两个描述符及八 payload；不以修路径改变目标值 |
| 当前 TargetIO 的 reader_source_sha256 | 新实际读取器文件 SHA，独立记录旧/新 reader metadata |

新增 `runner/mm4_recovery.py` 先按原 MF 全面准入 A/R，再恢复原图。三个修改的旧 source 成员仅为 targets、artifacts 的显式 consumer 兼容门、run_modal4 的 B-only 接线。其余 73 个旧 source 成员逐字保留；11 核、训练/Direct、费用、native 算术、27 类 typed 格式、分片保全算法均不改。

跨版本 proof 保留 `source_manifest_sha256=旧A MF`，另附 `consumer_source_bridge` 的完整路径/bytes/SHA。新门要求：原 A source、stage admission、生成身份、handoff SHA、旧 B job 全部一致；当前 manifest 的原成员集合、三项精确修改范围和四项新增成员再次核同。没有把旧 A proof 的来源字段替换成新 SHA。

原 A 的 target binding 不在原图内就地改写。恢复器建立一个显式 metadata view，只将 `reader_source_sha256` 指到新读取器；原 Owner、数据数组、输出、receipt、alias 和手递图全部保留。`TARGET_READER_BINDING_REVISION.json` 保存两份 metadata 和路径对应。

## 4. 原失败作为新准入的组成部分

新输入绑定固定原失败 job、原四 normal 原件、PROCESS、失败前缀、phase 控制、两份失败 receipt 和两个 ZIP 的全身份。入口要求原 normal 真实 failed1 / 全流 durable；源码和执行器依旧原字；两个 ZIP 虽保存 FAILED 科学前缀，但必须完整 SHA/EOF/CRC 验证通过。原失败不会因归档完整而被标为科学成功。

新 profile 的输入仍引用原 `ROOT_STAGE_B_INPUT_BINDING.json` 和同一 operator ledger；没有再次跨主机转运。整个旧 ZIP 的只读完整性检查可能读到其中已返回描述符字节，这属于保存原件的核验，明确不算新 target source open，也不隐去此前监督曝光。

## 5. 次数、费用和时间

新 B 的科学矩阵仍是 2785 named calls：targets22、baseline_score463、training59、shared1491、direct749、summary1。重新使用 A 的 48 bundles / 192 payload；新 B 仅生成 shared192 + Direct128。当前成功链 A+B 是 3887 named，项目累计须另外计原失败 8 次尝试，因此新 B 若完整结束，累计为 3895 尝试、4 次描述符完整源返回、8 次 payload 完整源返回。原失败 payload open 尝试另列，不冒称返回。元数据/归档/来源准入 I/O 独立计量，不塞入上述科学 named 数。

费用、候选、方向、训练步长、50 菜单、阈值、所有 core budget 均不变。原 A PROCESS 工作和旧失败 B PROCESS 工作一起从 1200 秒中扣除：

`remaining = 1200 - actual_A_work - actual_failed_B_work - current_recovery_admission_elapsed`。

旧失败 B 的实际工作为 `79.78874542890117` 秒，来源是原 `PROCESS.work_wall_seconds`；没有生成不存在的 `ACTUAL_WORK_TIME.json`。新 child 仍 1250/1300 CPU、1320 wait、1470 normal、2 GiB AS、1 CPU、原磁盘门和原 raw/ZIP 门，均为上限而非耗用承诺。native 的逐进程限制仍独立，不宣称全进程合计 CPU 已受同一门约束。

新 B 是根在检查源码后授权的独立恢复，不是原 key 自动 retry。新 root、key、output、source/executor MF、publication 均独立。正常和所有失败前缀先保存，再解释成功门。若失败，停止并保留，不自动再试。

## 6. 实际执行前仍需的动作

根审 source/diff 和 peer 后，正常 source-only 物化新闭包；将原失败 normal 四原件以新模板的固定目的路径 create-only 安装并完整读回。它们是现成控制原件，无新增目标内容。根绑定真实新 commit/tree、输入/发布原字，再由根唯一 START。此文和 STATIC_REPORT 不构成科学成功或自动采用授权。

前瞻桥 V1 的 `preserve()` 返回未判失败问题单独记录，未借本 B 修订覆盖旧桥。七视频 producer 工作随后继续。
