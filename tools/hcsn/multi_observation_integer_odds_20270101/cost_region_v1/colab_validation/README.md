# 费用区域 Colab 单次资格证据

实际结果为 **127 / 127 项通过**，科学调用只有 1 次，无自动重试。本次复用此前 integer-odds Colab 资格的四份原始头；线性求解、策略评估、缓存生成计数全部为 0，也没有重做此前的参考策略枚举。

## 原始结果与边界

scientific_result/RESULT.json 是云端原始结果。CALLS.jsonl 有 255 条连续编号记录：127 条检查、64 次进入、53 次正常返回、11 次预期拒绝。40 个原始 Budget 对象保留真实算术用量；区域预算继承装载预算。

24 条手工半空间全部吻合：20 条 Bellman 条件、2 条正费用条件、2 条新 envelope 包含条件。4 个端点各保存新头和 9 行实际 forward 结果，共 36 行；4 个区间外编辑被正确拒绝。固定源效用、固定观测规律和非空原缓存内部是适用前提。本包不宣称任意观测规律、自然任务效果提升或全局应用接入完成。

## 精确坐标切片

| 固定费用 | 变化费用 | 实际返回的切片 |
|---|---|---|
| c₁ = 7/50 | c₀ | [7/160, 233/2800]，两端闭合 |
| c₀ = 2/25 | c₁ | [202/1475, 14/75]，两端闭合 |
| c₁ = 12/55 | c₀ | {3/44}，闭单点 |
| c₁ = 1/4 | c₀ | 空集；下界 5/64 大于上界 9/160 |
| c₁ = 1/100 | c₀ | 空集；固定坐标已违反约束 |

频道索引从 0 开始。详细绑定约束见 REGION_SUMMARY.json 和 scientific_result/sections/。原始 exterior 点索引为 −3、3，belief 为 1/28、27/28，envelope threshold 为 1/28。单独 envelope 反例的内部 Bellman 条件成立，但 envelope:0 残差为 −1/812，缓存正确拒绝其新费用。

## 执行、完整性与释放

请求 hcsn-f7fe-cost-region-colab-v1 在 Colab CPU、CPython 3.13.18、Linux x86_64 上使用标准库执行。科学 wall time 为 0.26669107099996836 秒，CPU time 为 0.265436978 秒；编排和回收时间单列。科学上限为 180 秒，provider job 上限为 240 秒。

HeptaRuntime 负责接入、提交、取回与释放；科学 Python 进程实际在 Colab 运行。process_local_cpu 是执行进程的设备标签，不表示改在编排主机完成数值工作。RECEIPT.json 包含实际 provider、adapter 和编排 job、同资源所有权核验及释放回执，省略账号、端点、私有主机路径。

请求最终为 COLLECTED，同一 provision 绑定的 owned runtime/kernel 已 released，释放 effect 为 confirmed。本任务临时上传目录已清理，持久请求日志与原件保留。旧 arbitrary-prior v3 未知状态独立保留，本结果不替代该请求。

原始 science_bundle.tar.gz 含 10 个冻结传输文件与 23 个科学文件，33 个成员逐一核验。manifest 所列 9 个依赖共 62,444 字节，加上 3,174 字节 manifest 后是 10 文件、65,618 字节。全部源文件运行前后与回收后均匹配冻结字节。

TRANSFER_VERIFICATION.json 记录分块和整文件校验，execution_manifest.json 绑定归档成员，VERIFICATION.json 汇总验证。stdout.log / stderr.log 是科学子进程输出；provider_stdout.log / provider_stderr.log 是 provider 封装输出。accepted_cost_edit 和 new_abstain 使用前次真实 cache edit 产物，没有替换为 fresh compile 头。

## 核心身份

- 输入 manifest SHA-256：511cc3c409a423625811ffea1737871984b5297222a1350d41930401ef333086
- 协议 SHA-256：3a8b230e5a06d6f062a2efe8af02936058641dbc9af9980a81af04da3a67e8cc
- driver SHA-256：ac27158e5c8c33b21225fff7d61d1ea740eb798fd9385729181dab7cd69644b8
- 原始 RESULT SHA-256：e3775b59fe3b6cc17cc41c3081c12c536592ee5c980acfb4ef7cac7a866b55fb
- capsule SHA-256：150bea26101f909209541aa1b40873387d5511a0e081ab02cc2235800caaf77a

