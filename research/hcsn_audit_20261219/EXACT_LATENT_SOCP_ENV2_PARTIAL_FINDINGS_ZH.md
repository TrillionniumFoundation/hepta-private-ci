# Exact-latent SOCP ENVIRONMENT_V2：已保全的案例结果与 driver 故障

本文件先保全已实际读回的原始小文本。独立 raw 审查 job 已启动，但其终态和输出尚未成功读回，因此本文件不宣称已经完成独立数值复核。

## 当前能够确认的事实

原数学仍为 `032e6bc920dbe1d3811bfc7d98e325ec35ebd568` / manifest `28ec32abb6560d8e91133923488c0adffab8c3ea6570331b9c0ae3e8dd438c5c`。补充环境为 `3c55c533837ed2e765ff6923cb326d56b4f0bb20` / manifest `8559eaea282567a3a9a3bcf3fcd6a05bbbd4f18252acc80362021a5a7ccb5371`。

冻结 wrapper 成功完成 cffi 2.0.0、_cffi_backend 与 pycparser 2.23 的原生导入身份检查。数学源、环境源和 supplemental vendor 的运行前后哈希检查均为 true。没有系统安装、pip、换后端、参数搜索或模型训练。

随后原 runner 调用了 10 次 SOCP，并写出全部 12 个 case 的 summary 与各自分片 manifest。原 summary 报告 6 个正例 accepted、4 个严格不可行负控、2 个输入域拒绝，均与预设状态相符。6 个正例全部采用 α=1。这是原程序的保存结果，仍须与独立 NPZ 重算结果区分。

## 六个正例的原始摘要

| case | γ | 平均 CE 下降 | 最小真实 margin 增量 | 最小半 slack 比例 | 累计度量范数 |
|---|---:|---:|---:|---:|---:|
| scalar_budget_optimum | 0.4000000000 | 0.1801319282 | 0.4000000000 | 0.900332005375686 | 0.199999999998703 |
| scalar_half_slack_optimum | 2.197224577 | 0.5877866649 | 2.197224577 | 0.499999999999391 | 1.09861228866973 |
| protected_positive | 0.4000000000 | 0.1801319282 | 0.4000000000 | 0.900332005375990 | 0.199999999998089 |
| budget_boundary_inward | 0.8000000000 | 0.4000000000 | 0.8000000000 | 0.818730753078906 | 0.199999999997948 |
| weighted_budget | 0.2000000000 | 0.09500831118 | 0.2000000000 | 0.950041625042167 | 0.199999999999812 |
| one_population_hcsn | 0.09889907009 | 0.08741932780 | 0.09824910211 | 0.912803517471452 | 0.249999999997800 |

标量半 slack 极点实际为 0.49999999999939093，比 0.5 小约 6.09e-13；它依照原来冻结的 1e-12 浮点容差接受。不能将这个浮点结果写成严格精确的 0.5 下界。没有调整容差。

## 原 runner 没有成功完成

runner 最后为 case `nonorthogonal_Q` 保存 qualification_checks 分片时，将含大写 Q 的 case ID 直接交给仅接受小写文件名的 V3 CaseStore，触发：

`ValueError: invalid or closed immutable record`

该 case 自己的 input 和 summary 已写出，报告 `nonorthonormal_Q` 域拒绝；缺失的是最后一份 qualification_checks 分片及全局最终 summary。原进程 exit 1，完整 stderr 已保留。不能把 driver 的 operational gate 改写为通过。

允许的恢复方式是仅从现有原件在新审查目录重建总报告；本轮不再求解 10 次 SOCP。未来最小记账修复可只规范化审查分片文件名，保持原 case ID、数学、协议和阈值不变；本文件没有实施该修复。

## 成本和线程口径

- 补充 wheel metadata 收集：6.556497796 s。
- 新环境源码提取、哈希、AST 与原数学源复核：40.266699240 s。
- wrapper 的环境/源身份检查：0.001945603 s。
- supplemental 解包及原生导入：0.035916433 s。
- 原 runner 子进程完整 wall：0.314219981 s，包含其导入、全部 case、I/O 和最终异常。
- wrapper 内部最终摘要落盘后的总 wall：0.354837198 s。
- 每个任务固定为 1 CPU / 1 GiB / 600 s。

原 driver 的最终全局 ledger 因异常未生成。保存的每 case 最终 manifest 前快照只能作为分项下界；不能伪造一个精确完整分项账本。wrapper 已保留完整子进程 wall，因此没有忽略异常或 persistence 成本。

外层和子进程均明确设置 OPENBLAS_NUM_THREADS=1、OMP_NUM_THREADS=1；原 runner 历史进程的实际线程数尚未直接观测。独立审查若返回另一个进程的实际线程数，也会明确其观测对象，不将请求值冒充实测。

## 独立审查与保全范围

独立审查 job：`1a28d11d3f9-774e-7a13`；审查源 SHA256：`a7be43f9f3210802224858f6e4f2700758acad85fb7697774b72dce18d16151e`。它不导入原 editor、不会调用优化器，只读重建 F/J、conic 矩阵、KKT/dual separation 和真实候选门。连续几次 SSH 只读观察超时不等于审查失败；同一 job 身份保留，没有启动另一次科学运行。

配套 OBSERVED_CASE_SUMMARIES.json 保存本次实际读回的全部 12 个原始 summary 文本、大小、SHA256 和版本标识；不是凭摘要重造文件。完整 NPZ、vendor 和原异常仍保存在：

`/tmp/hepta-exact-latent-socp-20261219-b963-environment-v2`

这些小规模数学微例尚不支持泛化、训练速度、全模态大模型或 BP 替代优势结论。
