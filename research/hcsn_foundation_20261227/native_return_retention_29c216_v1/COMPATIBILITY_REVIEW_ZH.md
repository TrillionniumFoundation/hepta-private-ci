# NativeRenewal 内部签名兼容性及记录容量核查

## 结论

对固定 main `0ee2e903989acacb471fdb183b163f6d6208fd88` 和本次收口时的研究分支 `8b078127ccd8f9a14ec20ab01a80dd0cafdfbcb8`，未发现遗漏的外部 tracked Python 调用者需要随本补丁改签名。唯一活动模块中的 1 个构造调用、1 个 `_qualify` 调用和 4 个 `native.step` 调用均已在同一文件修订中接入 recorder/location。公开 CLI 和 `qualify(..., source_root=None)` 保持原接口。

研究分支新发布的 main 审计目录保留一份原模块及原测试，仍采用旧内部签名；它是自洽的历史源码副本，不能为了本次修补覆盖。四份 `audit_saved*.py` 只读旧保存字节，不导入或执行 `NativeRenewal`。本次补丁应应用到正式目标运行源，不能只替换历史副本中的 class、同时保留旧 `_qualify` 调用者。

含全部 Torch compare 的最大成功路径为 **12,852 次标量 native 调用、25,706 条 journal 记录**，低于 26,000 上限，尚余 **294 条**。不含 Torch 时为 12,544 次调用、25,090 条记录，尚余 910 条。这里只证明记录数量覆盖，不证明新的 fsync 成本能满足旧 180 秒执行预算。

## 搜索覆盖与原件

| 固定快照 | tracked Python | 入口/配置文件 | 搜索结果 |
|---|---:|---:|---|
| main `0ee2e9…` | 2,753 | 775 | 全部完整读取并核 Git blob；0 缺失 |
| 初始 research `d68299c11283d565f0d7fc910271bf7229771542` | 9,602 | 1,958 | 全部 Git grep 完成；无 NativeRenewal / native_renewal 引用 |
| 收口 research `8b078127ccd8f9a14ec20ab01a80dd0cafdfbcb8` | 9,680 | 1,971 | 全部 Git grep 完成；新增命中均在刚发布的 main 审计副本及其只读检查器 |

Python 搜索覆盖 `NativeRenewal`、`_qualify`、`.step`、`native_renewal` 和 `hia_renewal`。main 的完整 blob 读取另用 AST 枚举同名调用，因此包含跨行参数。入口/配置范围为全部 tracked `*.sh`、`*.bash`、`*.toml`、`*.yaml`、`*.yml`、`*Makefile`、`*justfile`、`*REQUEST*.json`、`*request*.json`、`*PLAN*.json`、`*plan*.json`、`*COMMAND*.json`、`*command*.json`；还独立读取了 10 件 `hia_renewal` 历史过程控制、源码快照与入口说明。

完整文件集分别在：

- `fixed_main_complete/SEARCHED_FILE_SET.json`：3,528 文件，逐文件 Git blob、SHA256、bytes 与读取来源。
- `fixed_main_complete/ALL_REFERENCES.json`、`AST_CALLS.json`：完整匹配及调用位置，未裁掉同名但无关的方法。
- `research_latest/TRACKED_PYTHON.json`、`TRACKED_ENTRY_FILES.json`：完整研究分支搜索文件集。
- `research_latest/PYTHON_REFERENCES.stdout.original`、`PYTHON_NATIVE_IMPORTS.stdout.original`、`ENTRY_REFERENCES.stdout.original`：原 git grep 输出及对应命令/退出码。
- `retained_entry_controls/READ_LIST.json`：10 件实际入口/历史控制的精确来源及身份。

main 首次带 blob-size 的树读取在 55 秒边界超时，保留了原部分输出，没有将它算作完整搜索。随后禁用 lazy fetch，树元数据读取完整；Git grep 因本地缺两份格式化脚本正文而明确失败。只通过正式只读 GitHub blob GET 取得 `scripts/format.py` 与 `scripts/test_hepta_format_scope.py`，重算 Git blob 完全相同后，在独立目录合并完成全量读取。没有将这两份正文写入 `.git`，没有执行它们。缺件/失败原输出和两份 GitHub tool 原件均保留。

这些结论针对上述完整 tracked 文件集及保存的实际入口；不声称证明未跟踪的外部代码、任意拼接反射名称或第三方手工注入调用都兼容。

## 逐个调用者

以下位置都是原 main 的 `tools/hcsn/direct_stem_20261227/hia_renewal/native_renewal.py`，行号只用于核对原件。

| 原调用位置 | 原行为 | 新完整文件中的接线 |
|---|---|---|
| 169 | `qualify` 调用 `_qualify(directory, output, source_root)` | 397：额外传入已经创建的 `prefix` |
| 184 | `_qualify` 构造 `NativeRenewal(directory)` | 449：显式传 `retention` |
| 197 | 轨迹循环 `native.step(words, qc)` | 462：位置包含 profile、initial、step_index |
| 225 | 冻结服务序列 `native.step(state, ...)` | 490：位置包含 frozen_service 与 index/2 |
| 240 | 预设拒绝输入 `native.step(state, qc)` | 505：位置包含 expected_rejection 与原 case_index；原前置门仍先拒绝 |
| 311 | Torch 比较 `native.step(words, quantize(...))` | 574：位置包含 torch_comparison、dtype 与 t |

原 tracked Python 中共得到 107 个所搜名称的 AST 调用，只有上述 6 个属于 NativeRenewal 图；其它同名 `.step` 不含该模块/class 导入或绑定。修订后 6 个位置的完整参数 AST 保存在 `PATCHED_CALLS.json`。

另外唯一相关 Python 文件是 `test_explicit_gates.py`。它不调用内部 class、`_qualify` 或 `.step`，而是通过 subprocess CLI 执行 `--runtime` 文件，测试 `-O` 与已有输出拒绝。参数名称和入口行为未改；原文件逐字保留。本次没有再运行该历史测试或资格。

## 实际资格入口与历史边界

`PROCESS_RECEIPT.json` 的实际 job `1a2b8b4dabc-49c7-83d` 使用：

```
/home/alex/hcsn_direct_c7da57679085/hia_renewal_explicit_gates_v2/native_renewal.py
--directory /home/alex/hcsn_direct_c7da57679085/hia_renewal
--output /home/alex/hcsn_direct_c7da57679085/hia_renewal_qualification_explicit_gates_v2
--source-root /home/alex/hcsn_direct_c7da57679085/source
```

它是完整文件 CLI，绑定原 `ab376777…` 来源，不是从别处直接调用旧内部签名。修订保留这套参数结构，但新的实际运行仍必须采用新源、新输出与新的明确来源绑定；本报告不重用该历史 key/output。

`GATE_PROCESS_RECEIPT.json` 的 job `1a2b8b4e010-49c7-83f` 显式指定同一 `--runtime`，同样不受内部必需参数变化影响。

更早 `INITIAL_ATTEMPT` 与 `PRE_EXPLICIT_GATES_PROCESS_RECEIPT` 的请求没有 `--output`，分别绑定历史 `a6d07861…` / `1969aaad…` 文件。这些请求本来就不属于 fixed-main 的 explicit-output CLI 合同，不能把它们换指本次新源后原请求重放。原请求和两份 `.py.txt` 快照继续保留；这不是本次 recorder/location 改动新增的遗漏调用者。

研究分支所保留的上述模块、测试和 10 件入口控制均与 main 对应 blob 相同。只读审计器检查原 SHA、过程记录与返回，未加载 native 模块。历史审计目录因此无需修改，原 SHA 检查也不应被放宽。

## 26,000 记录上限静态闭合

`STATIC_RECORD_COUNT.json` 从修订 Python AST 的 literal loop 域与原冻结 workload 的 status 字段提取计数，没有 import 或执行候选、prepare、quantize、Torch、参考递推、native。

| 成功路径部分 | 状态步数 | 每步标量调用 | 标量调用总数 |
|---|---:|---:|---:|
| 4 profiles × 3 initial states × 512 | 6,144 | 2 | 12,288 |
| 冻结服务的 256 returned scalar cases，两两组成一步 | 128 | 2 | 256 |
| Torch：11 drive × 7 time × 2 dtype | 154 | 2 | 308 |
| 总数，含 Torch | 6,426 | 2 | **12,852** |

12 个 trapped 输入仍在原 FFI 前置门拒绝，成功路径不产生 native request/outcome。每个真实标量调用恰有一个 request 和一个 returned；header 与 terminal 各一条。因此

\[
1+2\times12852+1=25706<26000.
\]

Python 调用异常用一条 raised 替代 returned，并终止该资格，不添加自动 retry。断言失败的失败 terminal 也只是一条。故这里没有遗漏日志中的“错误额外再调用”。若保全失败，未确认尾部不增加 durable 计数，也不得准入成功。

本次只作来源/调用图/记录数量核查。原修补包、原测试实际、main/研究分支源码、refs、index 和历史归档均未被修改；未运行 native、模型或资格，也未调用 H。
