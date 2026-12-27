# 已有七窗口恢复：实际来源复核与 N7 最小消费修订

## 结论和范围

现存恢复来源是 manifest `ce2abc2d1b6a965cf6029eb82c3f794351eb5fc0beca927f2de7a55e98dd3dcf`，不是本代理此前未执行的 v3 草稿。七个 window 和 collect 的八组 normal 都有完整、持久的 exit 0 终态。已逐字读取 29 个实际源成员、32 个原始 normal 文件及八份完整 receipt；独立元数据核查 316 项通过。另一次源闭包和 JSON/AST 接口检查 325 项通过。这些是源码、保存元数据及有理字节身份检查，不是新的模型、窗口或数学实验。

本审没有读取七个科学 ZIP 的完整字节或重新展开其私有 typed 图，也没有读取 CSV、媒体、公开载荷正文、目标正文、F32 向量。receipt 的全成员清单、归档成功字段，以及已保存的 `COLLECT_ADMISSION.json` 均保留为原 producer/admission 的证据；不把这些字段称为本代理重新完成了全部私有归档审计。N7 新消费器仍将在实际准入时独立全读公开 collect ZIP 及其展开文件。

本代理的两个旧草稿（62 成员 window、227 成员 N7）已经停止，零候选导入、零窗口请求、零科学执行。它们没有成为本次实际恢复来源。此前停止说明首次写入遇 ENOSPC 的 partial 也未覆盖；本报告另行记录停止状态。

## 实际修复做了什么

与原 afc 25 成员相比，实际 ce2 闭包保留 20 成员原字，修改五项、新增四项。完整差异在 `ACTUAL_SOURCE_VS_AFC.patch`。

1. `source/vendor_window/native_identity.py` 只接受固定 libc 的原绝对路径、2,125,328 B 和 `18840a43…` 完整内容哈希，允许稳定链接数 1 或 2。每个路径组件按目录描述符用 `O_NOFOLLOW` 打开；比较前后 fstat 与目录项的 dev/inode/mode/nlink/size/mtime/ctime，完整 SHA 和 EOF 都保留。
2. `range_cohort_runtime.checked` 和 `codec_probe.identity` 仅对该固定 libc 使用专用 reader。其余普通输入、输出、模型、归档及目标文件仍走原 single-link 门；没有删除通用门或修改 host libc。这两项改动与已成功零媒体组件的原文件相同。
3. `recovery_lineage.inherited_phase` 只在 binding 与完整指定的原 select/head 对象相等时切回原 root 和 afc manifest。其它 phase 使用 ce2。`pp_admission.admit_phase` 的原 normal、归档、展开文件、PROCESS、SOURCE_AFTER、RESULT 完整门仍在。
4. runner 在参数解析后拒绝 select/head，只允许 window/collect。它在提取之前核原 25 源、原 checkpoint/plan/encoder lock、实际零媒体 preflight 和七份原 FAILED 记录；新 output/key 与旧 key 分开。

实际修复没有把每一次 reader 内部 fstat 的完整 tuple 作为科学返回写出。本机已有原诊断保留了 libc 的 nlink=2 等元数据；运行源码逐次比较该 tuple。不能在事后补造逐次 fstat 原返回。

`PLAN.json` 和 `INHERITANCE.json` 是原字继承文件，仍含旧 producer 的 root、七次 HEAD 计划及原 vendor pin。它们不能单独当作 recovery 的实际调用台账。新增 `RECOVERY_PROTOCOL_ZH.md`、`metadata/RECOVERY_LINEAGE.json` 和 runner 明确了本次覆盖：继承已完成 select/head，改动仅限列明的五个原文件及新 reader/lineage。实际源 manifest 如实列出新文件身份，没有把新 runtime 源冒充 afc。

## 来源与历史不能合并成一次成功

原 plan identity 仍是 `fd694da956c63607a8a129b0a88496b89c0d7338768ceb0b04fbeab894bceac8`。原 producer pin 仍是 afc；模型/mode freeze 仍是 `a43b7cbc…`，CPU lock 仍是 454845 B / `93db30c5…`。原 select 为 `1a2b872008b-49c7-205`，原 HEAD 为 `1a2b873909e-49c7-231`。七份旧 window FAILED 不能改成成功，也不能抹去它们的费用或 nullable GET 计数。

新七窗口是独立 recovery once-key；collect 为 `1a2b88c4c2a-49c7-49e`。collect archive 是 185136 B / `cc71c3872f4587b6c8882b533086d91a38b28fd6b3e5ad048865109fcc774c85`，40 成员、493661 展开字节。其完整 RESULT pin 来自原 receipt，为 62069 B / `6883a6bac8338d32f80b73a8217c071d1f84e7df1e7da72acb2788dce9829842`。

此次运行前源码发布形式是 HeptaRuntime 不可变、完整 SHA 固定的 source package。原请求及 receipt 的 `source_commit` 是 `sha256:ce2…`；协议明确 `github_commit_before_execution=null`。本审不将它追认为执行前已发布的 Git commit。未来 N7 修订自身仍需 root 的独立源码审核、发布及实际授权。

## 原 N7 的确定消费缺口及本次完整候选

已安装的 CPU N7 manifest `d7047eba…` 在 `n7_upstream.window_collect` 对 normal argv、receipt 和 SOURCE_AFTER 都要求 afc，并从 `dependencies/window` 读取原 25 源。因此它会拒绝真实 ce2 collect。仅把常量 afc 改为 ce2 会丢失原 plan 的承诺语义，不能作为本次修复。

独立 `consumer_source/` 保留原 `WINDOW_SOURCE=afc`、原 25 源、原 plan 和原 CPU lock，另外固定 `WINDOW_RECOVERY_SOURCE=ce2`。新增 `n7_recovered_windows.py` 与 `WINDOW_RECOVERY_ACCEPTANCE.json` 完整绑定实际恢复。新闭包包含实际 29 源、八份 receipt 和 11 组原始 normal（七窗口、collect、旧 select/head、零媒体 preflight）；旧科学、模型、评分、费用、四臂、G/R/T/S 预算和三个 executor 成员全部保留原字。

该 helper 不导入或运行 recovery producer。它只读来源文件和原 normal，明确区分原 preselection producer 与实际 window producer；在原 collect 全 ZIP/展开文件门之后，核归档内 lineage、recovery admission、BINDING/PUBLICATION、旧 select/head 的原 afc source-after、七个成功窗口的 ce2 source-after 与 normal/receipt/result pin、每行 8 codec /4 observed/4 target 的保存检查。所有实际 source release 字段均按 `sha256:ce2…` 消费，不伪造 Git 字段。

修改四个原文件：`DEPENDENCIES_PINNED.json`、`PLAN.json`、`source/n7_contract.py`、`source/n7_upstream.py`。原 162 成员中 158 项逐字继承；新增 85 项主要是实际依赖和 normal/receipt 元数据。总 247 源成员仍在原 256 成员上限内；140 个源 Python 加两个原 executor Python 仅做 AST。完整 patch 是 `N7_MINIMAL_RECOVERY.patch`，源 manifest 是 `704e68d1be7df603cdfa763c9c7c344f735c49d4caed0ab156297ac7b4bf017d`。该候选未 import、未实际运行，不能把 AST 当作实际端到端准入成功。

## CPU 当前阻断与剩余门

已有 `PUBLIC_STAGING_RESULT.json` 报告 28 个公开输入已保存、零 private payload 运输；`COLLECT_ADMISSION.json` 的归档及 source-after 与当前 ce2 完全一致。它们不构成 28 份 encoder 成功返回。

实际 CPU 作业 `1a2b89204ea-49c7-52a` 的 `CPU_PROFILE_RECEIPT.json` 仍为 FAILED：外层调用 `Popen` 时原冻结 venv 的 Python 路径不存在，`child_exit_code=null`、`scientific_archive=null`。这不能叫科学 child 成功或 28 forward 完成。并发环境修复由 root 跟踪；本代理未另起恢复。

本次 N7 候选严格保留原 CPU consumer 和 lock 门。即使窗口来源已接受，仍缺实际合格 CPU28、完整原字运输及 root 的最终 G 输入/发布授权。若环境修复改变了预选 lock 或模型/processor/包身份，需要另行显式、独立审核；本候选不静默放宽它。

仍需按原顺序执行 G 全部产物封存、独立 R 回读、root 的 T 目标释放、S 评分。七视频只有两个 participant clusters；本次 source amendment 不新增 IID、总体泛化、动态收益或免费计算的声明。
