# GOV-02：机器回执分类与稀疏检出复核

审阅基线：`adb081b28a1daa46552f022510e37db7a520270b`。

## 结论与本轮范围

**当前基线已经含有通用、严格的机器回执内容分类。** 本轮初次 development 检查的
`versioned-development-plan` 失败由稀疏工作树缺失原始回执触发，不能据此推导主干尚未修复分类。
本轮不修改分类器、文档规范、门限、旧回执、manifest 或下游 pin；也不把既有实现计作新代码修复。
补齐三个既有 fixture 后，原有 12 项分类回归全部通过，legacy inventory 为零命中。
随后依据 verifier 实际依赖批量补齐 54 个已有小型输入，**完整 development gate 也已通过**。
GOV-02 的分类问题按“主干既有修复，本轮重新验证”记录；本轮没有新增分类器修复。

`research/cell_system_review_20261229/BLOCKERS.md` 的 GOV-02 状态及
“verify_legacy／inventory 只用名称正则、不读内容”描述早于当前基线，不能原样继承为当前事实。
它提出的保留原始字节、成功与失败回执同类处理、真正历史计划继续拒绝等约束仍然适用。

## 故障定位

初次执行及错误保存在 [structural_checks](structural_checks/RESULT.json)，错误原文为：

```text
FAIL_HEPTA_DEVELOPMENT_DOCS_V8: legacy paths [('research/hcsn_continuation_20261228/editing/results/pocket4_v1/QUALIFICATION_STATUS.json', 'versioned-development-plan')]
```

当时 `git ls-files -t` 对该回执返回 `S`，工作树文件不存在。
`tracked()` 仍然枚举 Git 索引中的路径，而 `native_terminal_receipt` 必须读取工作树内容；
缺失或不可读时返回 False。因此该路径仍命中文件名规则。这是现有保守拒绝语义，
不应通过把“缺失文件”视为合格回执来修正。

从 `HEAD` 读取完全相同的原始 Git blob 并放入临时目录后，用**未修改的现有分类器**得到：

| 输入 | native_terminal_receipt | legacy_path_hits |
|---|---|---|
| 原始文件缺失 | False | 命中 versioned-development-plan |
| HEAD 原始字节已物化 | True | 空列表 |

该 blob 为 732 字节，SHA-256 为
`341dab5a675954d781987cc0b559a0bf7fdef1184a4ea801dfef487a98337a99`。
直接对照只验证分类与故障来源，不重新认证历史 job 的成功或实验结论。
实验记录见 [DIAGNOSTIC.json](gov_classification/DIAGNOSTIC.json)。

## 已有实现为何符合分类边界

源码依据为 [hepta_legacy_documents.py](../../scripts/hepta_legacy_documents.py)、
[hepta-docs.py](../../scripts/hepta-docs.py) 和
[DOCUMENT_SYSTEM.json](../../docs/governance/DOCUMENT_SYSTEM.json)。

现有 `native_terminal_receipt` 只识别闭合的 native terminal publication protocol 1 记录形状：

- 完整且无额外字段的 17 个顶层字段；七个状态／输出标记必须是布尔类型。
- terminal state 仅接纳 succeeded、failed、cancelled、timed_out；job_id 非空，launch_nonce 为 32 位十六进制。
- 时间及日志计数在 u64 范围，exit_code 在 i32 范围；布尔值不能冒充整数。
- stdout／stderr 日志对象及 seen／stored 对象的键集闭合；同步、截断和错误项有明确类型。
- 重复 JSON 键、缺失字段、额外计划字段、类型错误、不可读内容、非 JSON、符号链接文件和仓库外路径均不给内容例外。

分类不要求成功、输出完整或没有日志错误，因此失败和不完整执行仍是同一种观察记录，
不会为了通过文档检查而删除失败证据。反之，名称、摘要或自称有代码消费者本身均不能取得例外。

`legacy_path_hits` 只有在规范既有的 `implementationContractsPreserved` 为 true 时，
才对 `versioned-development-plan` **命名启发式**应用此内容分类。
其他路径规则、历史目录禁用规则和独立的禁用引用扫描照常运行。
`verify_legacy` 与 `inventory` 共用同一函数，没有两套不一致的豁免清单，也没有 research 全树放行。

此函数识别记录形状，不认证来源、不赋予运行权限、不证明任务成功；
来源与资格仍由其原有消费者、manifest、pin 及执行证据负责。

## 执行验证

原有回归位于 [test_hepta_legacy_documents.py](../../scripts/test_hepta_legacy_documents.py)，
已经覆盖正常／失败／超时／取消回执、恶意改名计划、额外字段、缺失字段、类型与范围、
重复键、不可读内容、其他路径规则、符号链接／越界、preserve policy、禁用引用以及历史原件字节保留。

协调方使用 `git restore --source=HEAD --worktree --ignore-skip-worktree-bits` 补齐三个已有 fixture：
QUALIFICATION_STATUS、PACKAGING_STATUS 和合成导入失败记录。
随后逐字节核对它们与 HEAD 相等；本审阅没有覆盖任何原件。
每个文件的长度、摘要和一致性见 [MATERIALIZATION.json](gov_classification/MATERIALIZATION.json)。

补齐回执后的第一轮实际执行结果保存在 [RESULT.json](gov_classification/RESULT.json) 及同目录日志，初次失败日志保持不变：

| 命令 | 实际结果 | 范围 |
|---|---|---|
| 既有 classification unittest | exit 0；12 通过，0 跳过 | 既有合法和异常样本、原件保留、两个入口的一致性 |
| inventory-legacy | exit 0；count 0，matches 空列表 | 当前索引路径及已有内容分类 |
| verify --profile development | exit 1 | 已越过 GOV-02；后续缺失 `qualification/openbao-compatibility/COMPATIBILITY_MATRIX.json` |

development 的新错误是独立的工作树材料缺失，不属于机器回执分类失败。
该失败也原样保留；后续处理没有修改规则、门限或回执内容。

## 原有依赖补齐及完整 development gate

协调方授权补齐 verifier 实际需要的已跟踪原始输入，约束为每个文件不超过 1 MiB、总量不超过 20 MiB，
exclusive create，已存在则只比对，不改 sparse 配置。本轮先阅读主 verifier 及其 module、implementation-map、
algorithm、readiness、CNS、HNMF 子检查逻辑，再批量建立依赖清单，没有逐次盲试文件名。

读取依赖分为以下几类：

| 来源 | 已有依赖 |
|---|---|
| `hepta-docs.status_text` | OpenBao 兼容性状态矩阵 |
| `hepta-hnmf.verify` 与 `hepta-cns.verify` | 显式 required files、集成参考 manifest、CNS 单元参考源及 test discovery 输入 |
| readiness／CNS gap 记录 | 当前 verifier 检查存在性的 evidence 路径 |
| `hepta-module-docs.verify_local_links` | module 技术指南实际指向的 dossier 文件及链接目标 |
| implementation-map development 检查 | observed source、operation test 等实际检查字段中的缺失文件 |

没有物化整个 qualification 目录，也没有为只在 refresh-indexes 或资格 profile 使用的清单额外补文件。
每个路径及读取依据保存在 [PLAN.json](gov_classification/development_inputs/PLAN.json)。

实际补齐 **54 个文件，总计 500,795 字节；最大文件 73,500 字节**。
全部路径先确认为 HEAD 的普通 Git blob，再检查单文件和累计大小上限；所有文件均 exclusive create，
写后与原 blob 比对。逐文件 Git blob、SHA-256、大小、创建状态见
[MATERIALIZATION.json](gov_classification/development_inputs/MATERIALIZATION.json)。

此后仅重新运行完整原 development 命令，得到：

```text
PASS_HEPTA_DEVELOPMENT_DOCS_V8
verificationProfile: development
exit_code: 0
wall_seconds: 23.40536690499721
legacyPaths: 0
unresolvedPathConflicts: 0
historicalEvidenceRevalidated: false
leaseActivationEvaluated: false
```

最终回执及原 stdout／stderr 位于
[development_inputs/RESULT.json](gov_classification/development_inputs/RESULT.json)。
执行后再次核对，54 个补齐文件的长度和摘要全部不变；八个相关 verifier 没有工作树源码差异。
此处的通过是文档及当前源码导航开发检查通过，不是历史资格重验、生产效果验证或权限激活。
本审阅没有执行 qualification profile，也没有把材料恢复计作源码修复。

```bash
python3 -B -m unittest discover -s scripts -p test_hepta_legacy_documents.py -v
python3 -B scripts/hepta-docs.py inventory-legacy
python3 -B scripts/hepta-docs.py verify --profile development
```

本项闭合范围只能是分类缺陷和本次检出误判；不代表其他文档、module registry、资格证据或 RSI blocker 均闭合。
