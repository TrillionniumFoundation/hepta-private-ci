# CI 必需输入完整性 P2：最小修复与独立新证据

## 固定基线与结论

本阶段源码与执行基线锁定从 `origin` 读取的 main **`1475073bd1d1262860d016f28a4cbc3aeee1d30d`**。该点的 workflow、CPU wrapper 和 renewal qualifier 与前次审计点 `10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0` 对应文件无差异，缺少 stochastic renewal sparse 路径的问题仍存在。原审计报告 `validation/LATE_RENEWAL_Q48_INCREMENT.md` 保持原文冻结，SHA256 `0711ce0b5cfb9e65e5418c74b67a09fc372c3f034f18d65d40425d39dfc64bea`。

完成定向执行后，root 提供新 main **`b7a9acca608d2fb1570ec8471cda3a765c05b5a0`**。只读比对确认 `1475073…→b7a9acca…` 的本轮 workflow、整个 qualification 目录以及下述 57 个受保护输入均无差异，未发现 owned 路径并发改动。本阶段没有因此切换代码、重跑资格或扩大科学审计范围；测试回执继续保留真实的 `1475073…` 基线。

**P2 已完成源码修复及限定本地验证：8 个 sibling 回归通过；真实 CPU wrapper 的一次新 renewal 限定执行为 1550/1550，39 个必需输入在 preflight、qualifier 运行前、运行后三处身份完全一致。** 本阶段不是八模块 CI 或整个最新 main 的通过资格。源码尚未经过 root 最终 fmt，也未 commit/push。

工作区为独立 detached checkout `/home/agent/hepta-ci-input-v2-82bfb0d6061d`；没有切换或覆盖原共享工作区。历史 [workflow][baseline-workflow] 的 sparse 列表遗漏两个 stochastic 文件，而 [原 qualifier][baseline-qualifier] 先枚举存在的文件，再比较枚举集合运行前后不变；目录不存在可使集合由 39 静默缩为 37。

## 四个源码文件；307 行总变更

| 文件 | 本次变更与定位 | SHA256（测试时／交付时相同） |
| --- | --- | --- |
| `.github/workflows/hcsn-numerics.yml` | L15/L46 增加 stochastic 的触发路径、sparse 路径；L59–60 在数值资格前执行 sibling 回归 | `84cd500afde0487e977a9eb6d8bb66e4923e9a1562598ee780f32e809199e94e` |
| `tools/hcsn/qualification_20261229/run_cpu.py` | L35–44 在数值执行前要求完整输入并落盘；L116–125 校验新数值结果的两份身份；新 v4 schema 明确 `selection` | `166b2feebc6f53c9d1f50c02b245d372bfb594ba1a33d7ac8d0a521ca8ca6ffc` |
| `tools/hcsn/qualification_20261229/renewal_inputs.py` | 新 84 行模块：显式 39 路径及来源，逐文件读取和哈希，完整性报告及结果绑定 | `db87235898fa718a6c40a228f8c4d0d819182b5f22fd784e81229c8a7521844c` |
| `tools/hcsn/qualification_20261229/renewal_inputs_tests.py` | 新 150 行 sibling 回归，含真实 Git sparse checkout 与真实 driver 的失败前置路径 | `db4991558d3a459bb521e3761c576eb22bc9e61e1fe16113f5eea04abdda67cf` |

`SOURCE.patch` 只含以上四个源码文件，统计为 **285 行新增、22 行删除，共 307 行**。`git diff --check` 和 `git apply --reverse --check SOURCE.patch` 均 exit 0；后者仅校验交付 patch 与当前候选匹配，没有执行回滚。

必需路径明确来自固定旧结果的 `frozen_before_sha256` 键集合，来源提交、路径、原结果 SHA 和字段名均写在 `PATH_SET_ORIGIN`。没有在运行时从 `rglob` 或现存目录推导“必需集合”，也没有把旧结果的 1550 个通过项导入新结果。运行时记录的是当前 checkout 的字节身份；旧哈希不是未来所有合法更新都必须满足的隐含约束。额外文件不减少这 39 项必需条件。

`preflight()` 对缺目录、缺单文件、以目录替代文件、读取错误逐项记录失败，生成 `INPUT_PREFLIGHT.json`。失败时 driver 写 `SUMMARY.json`、退出 1，`sections` 为空，尚未进入数值模块。三个历史 `stderr.log` 原本均为空，因此合法零字节文件被接受；“空目录存在”不能替代其中的必需文件。限定运行和默认完整运行均经过同一个前置检查。

数值执行结束时，wrapper 要求未修改 qualifier 产生的 `frozen_before_sha256`、`frozen_after_sha256` 同时覆盖 preflight 的全部 39 项且哈希相同；缺项、内容不一致或者缺整个身份字段均拒绝。保留原 1550 数值／身份检查及原门限，额外输入检查记入 wrapper 层，不把检查数改成 1589。

## 全部执行 attempt

| 执行 | 实际结果 | 保存位置 |
| --- | --- | --- |
| 001 sibling 回归 | **8 tests，0 failures/errors，exit 0**；进程耗时 1.479300795 s，unittest 内计时 1.246 s | [EXECUTION.json](attempts/001-regression/EXECUTION.json)、[完整测试日志](attempts/001-regression/stderr.log) |
| 002 真实 `run_cpu.py --renewal-risk-only` | **1550 checked / 1550 passed，exit 0**；仅 `renewal_risk` 一节；`required_input_binding_passed=true` | [EXECUTION.json](attempts/002-renewal-risk-only/EXECUTION.json)、[SUMMARY.json](attempts/002-renewal-risk-only/results/SUMMARY.json)、[原始新结果](attempts/002-renewal-risk-only/results/renewal_risk.json)、[preflight](attempts/002-renewal-risk-only/results/INPUT_PREFLIGHT.json) |

仅执行以上两个 attempt，没有失败后删除记录或可选同源重测。回归中的预期拒绝是成功断言的负例，不是被省略的资格失败。8 个测试覆盖：完整集合与三个合法空日志；缺整个目录；缺一个文件；空目录；以目录替代文件；结果的任一前后身份缺项／变更／字段缺失；真实 driver 在默认和限定模式下都于数值执行前拒绝；真实 Git sparse checkout 的 workflow 布局与旧遗漏布局。

真实 sparse 测试读取候选 workflow 路径列表，以本地 Git clone、cone sparse-checkout 和固定 HEAD checkout 实际物化文件。新列表通过 39 项；删去 stochastic 路径后目录实际不存在，观察为 37 项并明确拒绝。此测试没有执行模型，也不等同于已经启动 GitHub Actions。CI 内 workflow 文件若未被物化，测试从当前 `HEAD` 的同一路径读取其字节。

新限定运行的环境是 Python **3.12.16**、NumPy **2.3.5**、SciPy **1.17.0**、mpmath **1.3.0**，与 workflow 中的 NumPy 2.2.6／SciPy 1.15.3 固定环境有区别。本机没有 Torch，未尝试完整八模块运行。默认 workflow 仍调用不带限定标志的完整入口；`--renewal-risk-only` 在 schema 的 `selection` 和 `scope` 中明确标注受限范围。新运行的 `github_sha=null` 如实表示本地执行，提交基线与候选身份由独立冻结回执绑定。

新 qualifier 内计时 **3.101868438 s**，wrapper 内计时 **4.894978082 s**，外层进程计时 **5.312746186 s**，三者口径不同；这些数不是整个研究成本、训练速度或 CI 耗时。

### 旧 CI 的后续观察

root 在本轮消息中提供后续 API 实查：旧八模块 [run 52490923799](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52490923799)，head `67d1d8a964d60d55c5470eb892e291830b723748`，状态 **completed / success**，`updated_at=2026-12-29T09:33:55Z`。来源为 root 的本轮观察，API receipt 由 root 保存；本阶段未重新请求 API 或下载该 run 产物。原报告中 `09:27:32 UTC queued` 是较早快照，予以保留，不能继续作为这次后续观察时的状态。

该 success 属于旧 wrapper/sparse 配置，不包含本次四文件修复。它不能证明当时缺失的两个 stochastic 文件已进入身份门，也不消除 39→37 静默缩小的 P2；本阶段没有仅凭 run 状态宣称已从该产物实际数到 37 项。新修复的证据是本目录两次独立执行，不把旧 CI success 借作新入口或当前全 main 的资格。

## 源与新证据分别绑定

| 身份 | SHA256 |
| --- | --- |
| 四源码集合：按相对路径排序，每行为 `sha256␠␠path\n` 的 UTF-8 | `262d129e5dfc12aa9e603039158dc60d20b0ecfe27c27ecaed47979f4c92f4d0` |
| [SOURCE_FREEZE.json](SOURCE_FREEZE.json)，在测试前冻结，两次执行均引用此摘要 | `0ba7afc5f86836579427bf50195ed61f0b0a0c6e92dc72a2117fd3f975e80041` |
| [SOURCE.patch](SOURCE.patch) | `f016f65aeee3c9371b87877d23edb37a891b293258bbcedd362a9346ada20a95` |
| [BASELINE.json](BASELINE.json) | `ed411cfc0c45dbbd38358948ed8f83d1b232a0305a64d9f7f144bf6fb71a468d` |
| 本次新执行 `renewal_risk.json`，830873 字节 | `18d9f5af058e916b54b6cae1b9bb761f8991e7f093e21a24a3e575f658ed0f07` |
| 原历史 `tools/hcsn/renewal_risk_20261229/RESULTS.local.v1.json`，保留原身份和执行语义 | `87b884726bfe0c5cf079982603f5a821edbc83a0f4f94d9a9fcab9e1f70f6030` |

[POST_EXECUTION.json](POST_EXECUTION.json) 记录执行后四个源码仍与冻结相同，且 **57 个受保护文件**（renewal 原目录的 18 文件及 39 个历史必需输入）全部保持基线字节身份。其中原 model、qualifier、protocol、oracle revision、manifest、两次原失败材料及原通过结果均未修改。新结果的数值源身份另与固定基线直接对照；没有重训或扩展科学结论。

[EVIDENCE_MANIFEST.json](EVIDENCE_MANIFEST.json) 逐项绑定本目录的报告、源冻结、patch、全部执行记录与新输出，排除其自身以避免自指。root 的最终 fmt 若改变源码字节，应保留此测试时冻结身份，并另记格式化后的身份与差异；本回执不提前声称格式化完成或后续 CI 已通过。

[baseline-workflow]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1475073bd1d1262860d016f28a4cbc3aeee1d30d/.github/workflows/hcsn-numerics.yml#L35-L49
[baseline-qualifier]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1475073bd1d1262860d016f28a4cbc3aeee1d30d/tools/hcsn/renewal_risk_20261229/qualify.py#L109-L235
