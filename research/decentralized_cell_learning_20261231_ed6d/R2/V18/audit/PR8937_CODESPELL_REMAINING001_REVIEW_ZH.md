# PR8937：剩余 Codespell 诊断的逐项审阅与限定修复

## 交付状态

本轮已完成全部 440 条新增诊断与 13 对新增编码警告的来源核对，并完成独立候选、35 个测试方法、135 路径的限定扫描和原 `just fmt`。候选只涉及 Codespell 的精确审阅台账、其加载器与测试，以及三份原始 stderr 的无损压缩存储。没有修改远端分支、主线、词表、扫描 skip 配置或模型代码。

**本轮结果不等同全仓 Codespell 已通过。** 实际有限扫描返回 Codespell 预期的发现退出码 65；外层核验它恰好包含已逐项审阅的 428 条诊断及 13 对编码警告，无新增、缺失或过量项。完整仓库下一次正常 CI 仍须验证其他路径及与同期变更的组合。

## 1. 原失败的固定身份

| 对象 | 身份 |
|---|---|
| PR | `TrillionniumFoundation/hepta-private-ci#8937` |
| 原 head | `d87eaa1322cce022c5a15dcdfe265c1d236f4b92` |
| blocking run / Codespell job | `53121482123` / `164497672775` |
| 实际 merge commit | `613f0fc48683c36ea47289194d517aecb94a505f` |
| 实际 merge tree | `24f6fed60dd65d58fef7f44a69f4638e88e640b8` |
| merge 第一父 | `c35d156a427628d229815809c625285c86841741` |
| 原完整日志 | 172,711 UTF-8 字节；SHA256 `ce8954d7d20defa3d60c9a08e797a552b8deb5d2bc765bdaa0677348ad160258` |
| 原日志 Git blob | `a95da1d777442c1ce18d885b26ae3a896b90fbdd` |

原日志显示：Codespell 2.4.3 已安装，原 29 个测试通过；历史 220 条诊断与固定补项 4 条、16 对编码警告的核验通过。当前扫描实际产生 570 条诊断、16 对编码警告，旧当前台账的 130 条诊断全部匹配。首先报错的是新增编码警告，而其后仍有 440 条未接受诊断。因此，不能只补一条 warning 后便宣布整个门闭合。

440 条的来源分为两部分：c35 已有研究材料中的 428 条、115 个路径，以及本分支三份新增 stderr 中的 12 条。旧当前台账的 29 文件、130 条诊断、3 对警告保持原字节。源与原日志完整包另保存在 `ORIGINAL_SOURCE_AND_LOG_BUNDLE.json`，原 Git blob 为 `ebb3aa2e10e9a5964702899046a6f00a895bf4bd`。

## 2. 实际阅读与字节核对范围

已恢复并核对 87 个唯一源对象，共 59,046,802 字节。每个对象均核 Git blob、SHA256 和字节长度；相同对象在不同路径的出现仍按具体路径、行号和诊断分别绑定。机器清单和逐条上下文在 `SOURCE_ORIGIN_PRECHECK.json`、`DIAGNOSTIC_CONTEXT_REVIEW.json` 与 `CONTEXT_REVIEW_CLASSIFICATION.json`。

| 审阅分类 | 诊断数量 |
|---|---:|
| 固定图规范重编码函数及其调用标识符 | 180 |
| 编码载荷内的字节片段 | 142 |
| 区间树节点变量 | 89 |
| 数学乘积 `N×D` | 4 |
| 概率／损失区间的下端点变量 | 3 |
| 解码输出游标变量 | 2 |
| 原始公开作者 URL 中的域名文字 | 2 |
| 数学乘积 `n×D` | 2 |
| 调整系数语境中的技术动词 | 1 |
| 期望记号 | 1 |
| PDF 压缩流中的非正文片段 | 2 |
| **合计** | **428** |

其中 426 条 UTF-8 文本诊断全部与真实源行逐字匹配。142 条编码载荷诊断进一步核对了实际 Base64／Base85 内容及其有界 gzip／zlib 解码、声明长度和摘要；没有导入、执行载荷中的程序。审阅不是把文件名包含 `SOURCE` 或 `RESULT` 当作自动豁免条件，也不为这些研究材料的科学结论增加资格。

13 对编码警告来自一份 31,051 字节的 PDF 和 12 个小型二进制参数文件。12 个路径对应 7 个唯一二进制 blob，路径字节总量 132。最初某连接器把无效 UTF-8 转成替换字符再返回 Base64，这些运输结果因 Git hash 不匹配均未被接受。随后通过已授权 Mac 上实际 `gh api` 读取原 Git JSON 的 Base64，7 个对象均恢复为精确原字节；原错误、实际 job、stdout 和各路径绑定保存在 `BINARY_TRANSPORT_RECOVERY.json`。

## 3. 候选的实际修改

完整交付由 `FINAL_CANDIDATE_PAYLOAD.json` 描述：8 份后像及 3 份原路径删除记录。`candidate.patch` 只承载 5 份文本文件的差异；三个 gzip 新对象及原 `.log` 路径的替换必须按 payload／manifest 一起处理，不能只应用文本 patch。

### 3.1 独立的 c35 精确台账

新增 `scripts/codespell_c35_scan_review.json`，固定 115 个诊断路径、428 条出现次数、13 对编码警告及三个原扫描配置的 Git 身份。加载器还固定台账的完整 SHA256、来源 commit、schema、状态及 Codespell 2.4.3。每条接受项同时绑定路径、源 Git blob、原行号、诊断文本摘要和次数；警告同时绑定具体路径、源字节及编码对。

旧当前台账不变。合并函数只允许两个审阅表在三个原扫描配置路径重叠，且这些 Git 身份必须相等；诊断与 warning 作用域不得重叠。新表和源文件在扫描前后都要检查，执行过程中更改台账不能被默认接受。

原 11 个校验函数的完整函数字节保持不变，详情见 `PRESERVED_GUARDS.json`。旧配置、全局 skip、词表均未修改。下一次完整当前扫描的组合期望为 558 条诊断／16 对警告，即原 130／3 加新 428／13；这只是严格的期望合同，尚不是下一次 CI 的实测结果。

### 3.2 三份 stderr 无损存储

三份日志的 12 条新诊断均为原 Rust 编译输出中的合法类型参数 `TRE`。原日志的内容、失败、费用和源身份全部保留，以 `gzip(level=9, mtime=0)` 储存；实际逐字解压核对通过。没有加入允许单词 `TRE`。

| 原日志后缀 | 原 UTF-8 字节 | gzip 字节 |
|---|---:|---:|
| `actual/project-tests-003/stderr.log` | 34,233 | 5,389 |
| `actual/project-tests-004/stderr.log` | 122,173 | 22,615 |
| `actual/scoped-fix-001/stderr.log` | 100,204 | 18,182 |
| **合计** | **256,610** | **46,186** |

其共同前缀为 `research/source_score_composition_20270101_ed6d/`。新增 `STDERR_STORAGE_MANIFEST.json` 保存压缩前后路径、Git blob、SHA256 和字节数；README 说明如何解压并核对原回执。原证据中的 stderr 摘要继续指解压后的原始字节，不能用 gzip 摘要替代它。

## 4. 本轮实际执行与拒绝控制

| 步骤 | 实际结果 | 费用／边界 |
|---|---|---|
| 全部上下文与编码载荷核对 | exit 0；426 文本上下文及 142 编码诊断通过 | 外层 wall 4.947337827 秒；不执行载荷 |
| 原 29 + 新 6 个 unittest 方法 | **35／35 通过**，0 skip | unittest 自报 2.086 秒，外层 wall 2.247302091 秒 |
| 135 路径实际 Codespell 2.4.3 扫描 | raw exit **65**；精确 428 条／13 对；外层核验通过 | wall 22.825477016 秒；stdout 59,445 字节、stderr 2,346 字节 |
| 缺失一条诊断 | 拒绝，明确 1 missing/stale | 不减计数 |
| 注入一条新诊断 | 拒绝，明确 1 unexpected/excess | 不扩大词表 |
| 原三份未压缩日志仍留在扫描时的比较 | 仍有 12 条未接受诊断 | 证明台账没有把它们静默吸收 |
| 原 `just fmt` | exit 0，确实选中两份 Python 文件 | wall 10.444754991 秒；`git diff --check` exit 0 |

新六个方法覆盖台账摘要／来源／状态／扫描器／配置、缺失或额外项、重复项、非法路径和计数、warning 字节身份、两表的重叠与配置冲突。方法内的多个子案例没有额外充作方法数量。

完整命令、stdout、stderr、实际退出和源前后身份位于 `validation001/`；格式化原件在 `format001/`。135 路径包含本次已有诊断／警告的 127 个基线路径以及 8 个候选路径。新代码、台账、README 和三份 gzip 没有引入额外诊断或编码警告。

## 5. 格式化后的身份与未做事项

`just fmt` 使用固定 merge 的 `justfile`、`scripts/just-shell.py`、`scripts/format.py`、`scripts/pyproject.toml`、`scripts/uv.lock` 和 `.gitignore`，以及实际 just 1.60.0。两个 Python 后像只发生三处排版变化，AST 与受测版本相等；完整差异保存在 `format001/POST_TEST_FORMAT_REVIEW.json`。

**没有在格式化后重新测试。** 35 个方法与限定扫描的实测资格绑定格式化前字节；最终交付两源的格式化差异及身份明确保留。没有运行全仓扫描、Rust 编译、模型前向、训练、旧科学 panel 或新的 GitHub workflow；没有借用先前其他修复的测试结果。

最终 checker SHA256 为 `9b0cdf3220b58d9d73423931cf55c5f52170cf7d9771a840115e2bd5b8995c10`；最终 tests SHA256 为 `a3374a0164b0a72af573ea71690a7f22371427b1c2a57667534ca0e9f2a113a3`。完整候选 payload 为 227,213 字节，SHA256 `3e0e535390a657e28e6d52332838b2ab1e05a54f1d8bf942635811b316678267`；文本 patch 为 107,999 字节，SHA256 `9a58a5bfc2cd061eeb89e6fb28caa01d6e0c4b855a9fd3299b082f69a4d24742`。

后续应由统一提交过程正常合并这些精确后像与储存替换，再由真实 CI 判断完整仓库。同期 Cargo.lock／契约变化仍须使用各自原工具重新绑定，不能从本报告推导其已通过。
