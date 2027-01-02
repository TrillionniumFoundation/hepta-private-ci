# 保存 Newton 编码的两点实际资格：待冻结的新请求

本目录仅准备独立请求 `hcsn-joint-rate-fano-newton-completion-20261231-ed6d-v1`。编写及静态检查时的新科学执行次数为 **0**。原 R12 的 180 秒超时失败、原编辑器、原严格求解器和保存的数学结果保持原样。父代理负责独立审阅、冻结清单和真实 Linux 资源包装；冻结前不启动点求解。

## 固定输入与唯一目标

上游提交为 `e06730e5416b708598fc3e6968afcb005a75b6a5`。保存 Newton 结果的 SHA256 是 `38028d60ff7bf162b5291ac9eeff89909b67d6df3bcf313ef1b6edaa4c27e30d`；其 `actual_moments_queried=false`、`clock_written=false`，所以它只提供候选，不提供两个新点的实际解。

按 F64、F32 固定顺序，各调用一次原 `store_format`，内部仍由原 `point → core.solve → core.query(reset)` 求自己的严格矩区间。新 driver 不调用 `bisect` 或 `run_edit`，也不替换它们。

| 项目 | F64 | F32 |
|---|---|---|
| little-endian c 字节 | `bc9025459ba2dbbf` | `da14ddbe` |
| 实际 c | `-1944653033727023/4503599627370496` | `-7244397/16777216` |
| rate/Fano 各自绝对误差门 | `1e-9` | `1e-7` |
| 额外实际归一化残差门 | `1e-10` | 不新增此门 |

FIELD 是原 R11 Git 归档的原始成员，SHA256 `46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6`，没有重构。域只取原 `finite_inverse/run_v1/RESULTS.json`，SHA256 `bb31ab2c609893e95478488d87712ab40f9eba5c5b85e2506e0425151e9f9ac8`；保存 Newton 结果里的扩大域不参与准入。

调用原 `bind_domain` 和 `fixed_target`，保持唯一目标

\[
r_*=21/50,\quad C_*=(C_{\mathrm{old,point,hi}}+C_{\mathrm{old,domain,hi}})/2,
\quad F_*=C_*(1-r_*/5)^2.
\]

refractory 是 `1/5`，reset 是 `17/20`，clock 严格位于 `(1,3/2)`，目标必须在原小域内部。失败后不得换目标、扩大域、改门或追加点解。

## 实际求解、编码、独立重算

对每个 c，使用其新 query 的严格 mean 区间 `[m_lo,m_hi]`，原编辑器计算 `s0=(1/r*-1/5)/midpoint(mean)`。原 `struct` 路径写 `(c,s0)` 为 `<2d` 或 `<2f`，经 flush/fsync/readback 后，用实际读回 s 调用原 `core.observables`。保存的 Newton 算术界不能替代 mean。

独立验证器只用实际 query 和字节，令 `d_lo=1/5+s*m_lo`、`d_hi=1/5+s*m_hi`，以 Fraction 重算

\[
r\in[1/d_{hi},1/d_{lo}],\quad F\in[s^2v_{lo}/d_{hi}^2,s^2v_{hi}/d_{lo}^2],
\quad C\in[v_{lo}/m_{hi}^2,v_{hi}/m_{lo}^2].
\]

区间、中心值、clock 和字节必须与原观测完全一致；误差取区间两端到目标的最大距离。两格式都通过，才通过原 `write_bytes` 写两份 `QUALIFIED_*.bin` 并再次读回。独立验证器不增加 solver/query/observation。

## 计数与历史成本

保留原十项非 oracle 控制，一次 FIELD 数值表示准备。成功计数必须恰为：

| 计数 | 精确值 |
|---|---:|
| solves / queries | 2 / 2 |
| steps | 314 = 157 × 2 |
| field transform terms | 36,267 |
| coefficient rounds | 40,192 = 128 × 314 |
| recurrence products | 911,856 = 2,904 × 314 |
| residual products | 1,554,300 = 4,950 × 314 |
| observations / stored format points | 2 / 2 |
| bisection points | 0 |
| parameter write attempts / completions | 4 / 4 |
| arithmetic controls | 10 |

预算是原 `EditBudget` 的局部子类，只增加上述较紧上限，不改 editor/core 的全局 LIMITS。写入尝试与成功完成分别保留。

两个新点仍完整计算 `r,z,w,t` 四状态；原 journal 保留 `r=-1/c`、`z=1/c²`、`w=-2D/c³`、`t=6D/c⁴` 的严格初始化。导数和初始化不是免费操作。原 R11 的 FIELD、初始化、矩及导数资格是历史必要成本；保存 Newton 算术也依赖它们。**当前两点成本不等于端到端训练总成本。** 此处未重构历史数字总账；如要汇总，须另读 SHA256 `3adad43f9fd0fddd808657c9c45320b4ec0b6b6ef095cc9a9d2b4cdf06f8f3fa` 的原 R11 回执，且保留原 R12 失败成本。

## 资源与失败前缀

保持 180 秒科学预算，包含 editor 导入、全部控制与精确算术、表示准备、两点解/query/observation、实际写入/读回、独立检查、journal 关闭和源/输入终检。最终 JSON 序列化在科学计时之外；完整 worker wall/CPU 由外层另外记录。

包装真实设置一核 affinity、768 MiB 双 address-space 限额、CPU soft/hard 200/210 秒。worker 的 240 秒 wall 从 Popen 起计，30 秒 READY 等待包含在其中；外层总预算 360 秒；artifact 上限 32 MiB。worker 核对实际 PID/PGID/PPID、限额、affinity、fegetround=0 与 PR_GET_PDEATHSIG=SIGTERM，不自行放宽设置。

输出目录必须全新，计划使用 `/tmp/hepta-newton-completion-ed6d-run001/`。原件包括 RESULTS.json、SUMMARY.json、EDIT_RESULTS.json、STEP_EVENTS.jsonl.gz、LAST_PROGRESS.json 和 edit/ 内实际参数文件。原 journal 每事件同步刷盘；若未完成关闭，gzip 前缀仍须按原字节保存，不能称完整日志。

任何控制、点解、资源、时间、字节、输入或终检失败，都拒绝所有参数前缀，即使文件名已含 QUALIFIED。只有 worker RESULTS.accepted、外层 science_accepted 与 worker exit 0 同时成立，才可称这个固定目标的局部科学候选通过。runtime_adopted 始终 false；不提供真实用户收益、全域可编辑、通用 BP 替代或生产采用资格。

## 来源与文件职责

- [原编辑器与写入逻辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e06730e5416b708598fc3e6968afcb005a75b6a5/tools/hcsn/joint_rate_fano_edit_20261231_r12/editor.py)
- [原严格矩求解器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e06730e5416b708598fc3e6968afcb005a75b6a5/tools/hcsn/rate_variability_20261231_r11/variance_core.py)
- [保存 Newton 算术原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e06730e5416b708598fc3e6968afcb005a75b6a5/tools/hcsn/rate_variability_20261231_r11/finite_inverse/monotone_fixed_box_20261231/run_v1/RESULTS.json)

completion_contract.py 绑定原件、资源和两个保存编码；qualify_newton.py 只编排原函数和持久失败前缀；verify_completion.py 独立核对实际结果。PROTOCOL.json 是机器可读协议；SOURCE_REQUIREMENTS.json 列出原输入、源及尚待冻结的外层包装。静态检查只解析 AST、验证原字节和调用结构，不导入或运行科学代码。
