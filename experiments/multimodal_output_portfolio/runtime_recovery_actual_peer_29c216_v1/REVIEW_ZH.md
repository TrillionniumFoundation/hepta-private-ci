# 既有 CPU28 与 N7 I/O 后续的独立只读快照

## 结论

已有同一 CPU28 成功作业的完整独立准入，不应再执行本代理之前提出的第二套 CPU reader，更不能重复 28 次 forward。N7 后续有一次真实 G 失败，以及另外一次 V3 两入口、零科学的 I/O 资格成功；这些不是 G/R/T/S 科学成功。

本代理旧 `repo_audit_cpu_external_recovery_40af_v1` 中 MF `43cf0369d87ffc3c31c52cc57dca95d658ebe5d73033a1a610dfa78d6f7ae290` 的候选保留原字，现明确 **HOLD_SOURCE_ONLY_NOT_EXECUTED**。252 项源码虽在 `pp_io.source` 的 256 上限内，但真正先执行的外层 `actor72_io.manifest` 上限是 192，不能通过。旧归档器另有每成员固定预留 64 MiB 的问题；不能只改一个成员数比较就认定闭环已修。

本次只读取另一任务已公开的源码、normal、JSON 元数据与文件名。执行的两个本地程序是元数据/原字比对与 AST，分别退出 0；没有导入候选、重新调用任何准入 reader、模型、pooling、codec、native、生成、评分、目标源、H 或 Git。`METADATA_CONSISTENCY.json` 的 88 项是保存字段和身份检查，不是 88 个科学试验。

## 1. 原始作业链

六个作业的 REQUEST/START/STATUS/LOGS 均逐字保全。独立核对同一 job、host、key、argv、cwd、exit、无自动 retry/timeout/cancel、terminal publication、两流 offset=0/EOF、hex/text、seen=stored 和 durable/synced。完整流另存 `streams/`。

| 既有工作 | 原 job | 终态 | 完整 stdout/stderr | 含义 |
|---|---|---|---|---|
| CPU28 | `1a2b8b0b459-49c7-7e5` | succeeded / 0 | 910 / 0 B | 唯一已完成 28 次编码 |
| desktop→ROG 归档运输 | `1a2b8b58e07-49c7-84b` | succeeded / 0 | 见原两流 | 93,225,918 B 三原件运输，0 科学 |
| CPU 完整独立准入及公共 staging | `1a2b8b6a4f7-49c7-867` | succeeded / 0 | 755 / 0 B | 已经运行原 `admit_encoder`，不是只读 receipt 标签 |
| N7 V2 G | `1a2b8ba87fa-49c7-8be` | failed / 1 | 169 / 476 B | 源码清单门失败，`actual_child=null` |
| N7 V3 物化 | `1a2b8c706f4-49c7-964` | succeeded / 0 | 见原两流 | 新版本源码安装，0 科学 |
| N7 V3 两入口资格 | `1a2b8c96b29-49c7-989` | succeeded / 0 | 295 / 0 B | 实际外层和复制后 child 的 I/O 接口资格，0 科学 main |

时间、额度与每流身份以 `SNAPSHOT_REVIEW.json` 为准。没有把不同 normal 合为同一执行，也没有把旧失败记录重标成功。

## 2. CPU28 已完成的是什么

原 `PROCESS.json` 与最终两 receipt、RESULT 一致：processor、model_forward、pooling 各 attempted/returned/retained/recorded/durable = 28；实际 foundation forward = 28，language/vision/audio hooks 分别 28/14/7。原 child wall 216.3520461720036 s、self CPU 212.20977120700002 s、MaxRSS 5,052,404 KiB；outer wall 240.06174018499587 s。不得把 outer wall 全归模型，也不得把 before-archive `archive_success_claimed=false` 误读为最终归档失败；最终 receipt 同时要求两归档通过且 finalization errors 空。

原科学 ZIP 为 81,179,438 B / `4e24af62ef19fb3988015e82986e39775bac0e88a8b5ee70a83d634843f9164f`；control ZIP 为 12,045,570 B / `4ba1d160da8b8d41bf52649c84c94e1e233032e42f38285c4672c519ae270092`。这两份大档本次没有重新下载或扫描。

既有独立作业的实际 inline source 已完整读出并保全到 `inline_sources/cpu_independent_readback.original.py`。它按完整 MF `33608dc1bc5cae0536e9ba0129e28f5d71d14f4ce4bb983e63b3dddcbc064bca` 物化原 33 文件 CPU reader，然后真实调用 `admit_encoder(binding, OUT/'independent_readback')`，成功后才准备 28 observed + 28 F32 的公共 staging；F32 两半 SHA 与原返回相同，没有再次编码或归一化。

该作业 stdout 绑定的 RESULT 完整 1,021 B / `390d4c93c4ac9737507745f8ddfe654a57e7fe85a7b4426e7fdf73e08508d9a6` 与本地公开原件完全同字，不是近似重建。它明确指向：

* 完整 CPU 准入：ROG `/home/qian-qi/work/ndu-modal4-prospective-evaluator-93254713-recovery-v1/cpu_public_qualification_v1/independent_readback/ADMISSION.json`，44,042 B / `bb341953472bd2b05bdd1927ddc5f5edc2fc28922fc4b2f8caef3d37cb4414be`。
* CPU binding：同根 `CPU_ACTUAL_BINDING.json`，2,021 B / `f7b05d7adc593de5bbde19ddb2196e2615c7917072419488eb27da9d88bcfb61`。
* UPSTREAM binding：同根 `UPSTREAM_BINDING.json`，32,600 B / `7c03ee5e04e073e9eeeefa60dd81521919422c888150d1056e6e3d72e6b4c3bc`。

公开 normal wrapper 与该 binding 内的四份 compact 原文不是相同字节。本审从既有 reader REQUEST 的 `stdin.cpu_normal` 字符串提取其真实写入字节，逐份核到 binding 的 bytes/SHA；再核解包后的请求/启动/终态/两流与公开 wrapper 同值。两层原字都保留在 `originals/cpu/normal/` 与 `exact_bound_cpu_normals/`，没有把 JSON 再序列化充当原件。

本次亲自复核的是完整小原件、其 actual normal 和已执行 reader 的精确源码。没有冒称再次逐图展开 203 captures；根如需要进一步复核完整准入结论，应取得上述既有 44,042 B ADMISSION 原件或既有完整小索引，而非再次执行 reader。CPU 模型/样本/固定方法恢复的前轮源码审阅继续独立有效。

## 3. 192/256 两层门和真实失败前沿

实际失败 `EXECUTION.original.json` 保留 `ValueError('Finite exact source closure')`：`execute_n7.py:40` 调用 `actor72_io.manifest`，其第 146 行要求 `1 <= len(files) <= 192`。旧外部 V2 的 source 有 231 项；本代理旧 43cf 候选有 252 项，同样无法通过这个先行门。后者没有执行过，不能另计一次实际失败。

`dependencies/window/source/pp_io.py:105–109` 的上限 256 是另一个消费者，不能覆盖/替换外层门。原失败没有 child，因此没有进入 `run_n7`，也没有 N7 模型、生成、codec、native 或目标调用。`actual_child=null` 是已保存事实；“未启动科学 child”不需要猜测模型耗时。

实际旧 control 归档保留 22 B / `8739c76e681f900923b900c9df0ef75cf421d39cabb54650c4b9ad19b6a76d85`、`preservation_passed=false`、无完整 EOF/CRC 通过。其原因是原 `mm4_archive.py:123` 在每一成员前检查 `current_offset + member_bytes + MANIFEST_CAP <= cap`，其中 MANIFEST_CAP=64 MiB；对于 64 MiB control cap 的非空成员必然拒绝，16 MiB T science cap 更不可能通过。后来的完整失败原件另打包只是补保全，不改变旧 22 B 归档状态。

## 4. 外部 V3 是否实际修到了这两处

外部 V3 是独立版本：source MF `d9c3b7c7071398c870b1cf8c90916287e7274c9b516f395dd1562194d285956c`，233 listed members；executor MF `0bb652ac5107e0861a02fabd4489a50c4b50daba78b11c6b7e56a4a4a9ac56ed`。完整源 ZIP 的已保存定位是 ROG runtime-v3 根 `SOURCE.original.zip`，900,329 B / `6241bacb7800a5778b501bd78a6f7c786b65c67968c679f513c6f4bbbfafd0bf`，本次没有重新读此整包。

本次完整静读了 `n7_runtime_io.py`、outer、child、artifacts、contract、BUILD、QUALIFY 全文及其实际 inline source。`n7_runtime_io.manifest` 对 ≤192 仍调用旧原函数；193–256 只有新 schema、完整 MF、三个类别的确切 owned source 目录和 RUNTIME_IO_RECOVERY 明确声明才能通过。不是把所有 vendor 的上限全局放宽。

归档使用实际文件总量与有限 ZIP framing reserve，并由 CappedWriter 对每一次 header/body/footer 写入独立检查 physical cap；create-only、普通 single-link/nonsymlink、完整原 SHA/EOF/CRC verifier 仍保留。inventory/create/close/verify 任一失败都阻止成功，部分文件保留。

实际资格不是只导入 helper：它以非 `__main__` 名称加载真实 outer `execute_n7.py` 和真实 copied child `run_n7.py`，核两者绑定的是新 manifest/preserve；两个入口实际完整读 233 项，分别在 64 MiB 与 16 MiB cap 下生成/完整读回同一 8,602 B 两成员 fixture ZIP。此外，257 项 source、23 B write under 22 B cap、小 cap 完整归档均拒绝。实际主科学函数没有调用。

本地完整 57,013 B RESULT 与 normal stdout 的 `3ecd8b1a1e58674d11e237b38b85bfadc3c70ba846b621e68d8586f5bfaa7256` 完全相符，保存两入口结果与上述 negative 标志；另有完整 checkpoint/window/CPU upstream 已运行准入。后者完整 588,523 B 原件定位为 ROG runtime-v3 `interface_qualification_v1/upstream/UPSTREAM_ADMISSION.json` / `a03bc245f1c0c39d14c429a724b6b79556d18bd4cf4d4faec6fb27ee03c20fbd`，本次未另取该原件正文。

与本代理 43cf 相比，外部 V3 有 186 同路径同字成员，9 个同路径改变、38 个新增、57 个不再在 source 命名空间；完整列表在 MANIFEST_SCOPE_COMPARISON。其中大量差异是 CPU recovery 依赖与窗口历史从源码成员改到实际 binding；它不是可以只替换一个 MF 的同一候选。若采用外部 V3，应独立绑定其完整 source、实际正常资格和 upstream；不能把 233 项资格移作 252 项候选通过，也不能把旧 704e/43cf 写成该实际 job 的来源。

## 5. 尚不能从上述资格推出的事

现有 233 项资格没有调用 G/R/T/S 的 main，也没有生成新的 112 payload 或打开新前瞻目标。文件名快照仅覆盖 `/workspace/scratch/93254713cb3c` 下已公开 runtime_audit 和该公开实验目录；没有发现独立 Direct actual 或成功 G/R/T/S 产物，但这不能证明所有远端并发任务均不存在。任何后续科学 START 前仍须由根确认已有作业，不能用本次本地快照作为重启授权。

`QUALIFY_N7_IO_V3.py:114` 的 `T_candidate_registration_barrier_active=True` 是直接写入的声明。它没有新增 joint/Direct checkpoint pin 或针对其缺失的拒绝测试。已读 T/S 源仍严格核原 G/R 与正常 publication，但是新 joint/Direct 的注册顺序仍须根操作层实际保持；不能把这个 True 当成额外机器门已经验证。当前完整 public binding 的 freeze 仍是原 B2 `a43b7cbc…`，不是之后 shared-update 或 Direct-after。未来若采用新权重，必须明确冻结/对照与该旧 checkpoint 的区别。

两参与者 P17/P37 的七视频、28 observed、28 embeddings 的身份/hash 与 CPU RESULT、staging 和 N7 qualifier 逐项相同。没有读任何媒体、F32、目标正文或做新的样本选择；七视频不是七个独立参与者。

## 6. 给根的具体接续建议

保留 43cf 原包及本次两项 HOLD，暂停其科学入口与重复 CPU 只读提案。复用已经真实存在的 CPU independent admission；优先只读补取其小 ADMISSION 与 V3 完整 upstream 原件以完成根审核，而非重复 81 MB 科学档的同一验收执行。

若根选择外部 V3 为后续入口，则绑定它自己的完整源 ZIP、MF、normal qualification 和既有 checkpoint/plan/CPU upstream；当前完整审阅范围支持“两项 I/O blocker 已在真实入口资格关闭”，不支持“G 科学必然成功”或“前瞻结果已经得到”。生成/评分后的证据仍必须来自那一次真实作业。

独立 Direct 的公平性条件及与静态菜单诊断的区别另见 DIRECT_FAIRNESS_ZH.md。本次没有写入那个作者目录，也没有读取其未冻结草稿。
