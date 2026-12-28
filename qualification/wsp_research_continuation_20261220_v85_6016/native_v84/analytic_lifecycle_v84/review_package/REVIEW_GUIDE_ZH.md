# V84：描述符接合修复后的独立原生生命周期提案

本包仅完成来源组装和字节核对，尚未暂存或启动 runtime。V80 审计名称拒绝与 V82 描述符拒绝的原始状态和原件完整保留；本次使用新的目录、配置副本和请求身份。它不是两次失败请求的重放。

## 实际构建依据

V83 原 controller `1a29c755239-d253-857c` 已权威 `succeeded / exit 0`，stdout 723 B、stderr 0，完整且耐久。8 件小型构建原件已逐件取回。`RESULT.json` 为 10,321 B / `099a7f44726337b3fcfe2628025eaf396d6562207a081fa767185ff5741119f0`。16 项精确 cohort / descriptor 测试全部通过；输出为 1,644 B / `f36d13234443e0d71758f0f7f388b21c039dd060187f68fe0f7fb355309e898f`。

隔离二进制为 121,447,040 B / `6020bba84e67c69ddcfe27d00c4cfa959ccee7dfb7dc3670817c6bd666081907`，已用正常 `file_info` 独立匹配 RESULT；没有下载二进制，没有安装。构建总 wall 为 500.39240939496085 秒。V77 的 12 项历史资格和 V81 的 6 项审计名称资格分别保留，不把它们冒称成这次重新执行的测试。

## 最小差异

原候选 `ANALYTIC_V80.safetensors` 16,364 B / `d13f61703f6af88312a105deddfde56c802376fa4ff02e3f7b2366a8704ae8ae` 与原 rank4 基线、全部 3,072 个替换 word、完整 WeightEditPlan、字节映射、原质量证据和 stdio helper 均保持原字。

PATCH_REQUEST 仅改变 `request_id` 与隔离输入路径。逆事务使用独立的新 restore ID。所有非 `main` 的 runner 函数 AST 保持 V82 原样。`main` 仅增加本次 V83 16 项资格及 V82 原失败的来源检查，并改为实际成功的 V83 二进制；退出前再次核对 7 份历史记录原字。

新配置只改 `controller_workspace_roots` 和 `state_dir`，指向本次新隔离根。原配置、旧 release、生产模型、旧 owner 和旧审计记录均不修改。没有将 3,072 项拆成小片，也没有扩大正式 contract 的累计上限。

## 待审具体动作

先按 `SOURCE_STAGE_REQUEST.private.json` 做一次 create-only 暂存，读回全部 13 件来源并核旧配置保持。确认完成后，单独审阅 `EXECUTE_REQUEST.json` 再执行。执行上限仍为 1 inspect、1 patch、2 status、1 restore；1 CPU、1 GiB、nice 15、outer 900 秒，正常逐调用 deadline 保持 V82 原值。任何未知只观察原身份，不重投。

成功意味着：新不可变候选工件完整 SHA 匹配；原生 retained owner 绑定原 patch 请求及完整结果；随后拒绝生产采用，并产生完整逆工件，其所有字节恢复原 rank4 基线。此隔离范围没有 live incumbent 指针，不能把逆工件说成生产模型已经回滚。

存储因子范数由 Rust 原生精确整数检查；本次不计算有效 BA 范数，不评价科学收益，不调用 HIA、模型或训练。已有 V80 外部预算结果仍只是来源，`effective_weight_control=not_evaluated`、`quality_qualified=false`、`production_eligible=false` 均保留。

## 冻结身份与审阅入口

`READY_FOR_ROOT_REVIEW.json` 含 31 个完整 pins，9,640 B / `dabaaab9554e0a87eacfa68560b74fd7e2b1fc86ee63e1d857eb59d8a7dba13b`。

`PROTOCOL.json` 为 9,729 B / `453a3cfc348e9a475358fe98525569b60f0cc452b881bb535872c2602d92f14f`；13 成员 ZIP 为 84,436 B / `1aae9c1a2dcaec0e9a5b7ed2aaf807e605dec87bd1ad96fd9eae0347624a8dac`。`STATIC_BYTE_VERIFICATION.json` 已实际核对 31 pins、13 ZIP 原字、嵌入 ZIP、请求 stdin 及仅两字段的 patch 差异，0 新科学或 runtime 执行。

建议先读 `RUNNER_FROM_V82.diff`、`PROTOCOL_FROM_V82.diff`、`SOURCE_STAGE_FROM_V82.diff`，再读完整 runner、stager 和两份 exact request。差异只用于导航，完整源和嵌入字节仍是审核依据。
