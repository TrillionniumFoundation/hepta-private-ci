# hepta-private-ci 全仓清点与 HCSN 落地审计

2026 年 12 月 25 日。冻结 [main c85ff8b](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c85ff8b89a7111f5deb37e0c42434ab78dac2026)，根树 `83d6fe615215f8d2b1b6b0edc34e96d89c1634ad`。本次工作作为新增实验目录提交。未改默认分支、历史实验、发行开关或任何 Rust 服务。

## 覆盖范围

[结构和主树内容](census.json) · [按子系统的清单](inventory.json) · [跨分支内容复读](across.json) · [原数值路径核对](legacy.json)

* 主树 18,326 项、311,899,662 字节，以 Git 原始对象两次遍历。路径及内容命中 1,268 项，其中 30 项只由内容命中。含空字节的 401 项仍作字节扫描。一个符号链接按链接文本处理，未跟随到仓外。Git LFS 指针按指针处理。全部 1,748 个 Python 文件在 Python 3.12.16 下可解析。该检查没有执行所有模块。6,970 个 Rust 文件未逐项编译，未执行整仓 CI。
* 抓取时有 5,911 个远端分支头、5,886 个不同提交、5,850 棵不同根树。遍历 93,058 个树对象，按分支累计出现 85,891,905 个文件位置。247 个分支名含 HCSN，2,804 个头有相关路径。只按分支名会漏掉 2,557 个头。分支间有大量相同文件，不按出现次数计算独立研究次数。
* 对所有分支头另以 [12ef25a 的路径词表](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/12ef25af15e40b53b44b277e61d799f670127b4a/tools/hcsn/erlang_flow_20261224/across.py) 去重读取 HCSN、神经元、连续放电、权重空间和展期等相关源码及说明。13,937 个唯一对象、119,561,385 字节，包括 7,299 个 Python 源对象，7,297 个可独立解析。两个例外分别为 `qualification/hcsn_continuous_flow_20261209/math/optical_study/descent.py` 的带缩进拼装片段和 `experiments/hcsn_unknown_generator_r20_20261101/engineering_v2_bootstrap_syntax_failure/confirm_v2.py` 保存的失败样本，均不在当前 main。前者可对照[拼接程序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/15a6fe0d454d0dde1fdd995eb08908983ba9d7b9/qualification/hcsn_continuous_flow_20261209/math/optical_study/build_descent.py)。
* 主树扫描同时看路径和内容。非主树做完整目录遍历和选择性内容检索。没有逐行人工审查每个历史提交，也没有遍历不可达对象。分支集合会变化，冻结清单存有引用摘要。回查时 main 仍为同一提交，新增本研究分支，另有九个引用推进，其中 [NDU 与 HCSN 组合实验](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/82c148ec7868c0f997f972a9db37ce18ea0a156a/experiments/multimodal_output_portfolio/joint_feedback_20261224)继续处理观测成本和供应选择，和单独测算编码器优势是不同的实验。

| 主树区域 | 全部文件 | 相关命中 | 对本研究的意义 |
|---|---:|---:|---|
| codex-rs | 10,423 | 53 | 神经元、工件身份、训练回执、只读加载 |
| research | 4,943 | 98 | 审计、状态模型与实验方案 |
| tools | 1,193 | 1,068 | 解析式、数值核、算子及验证 |
| qualification | 683 | 18 | 已归档的资格检查 |
| experiments | 89 | 30 | 研究任务、实验执行 |
| 其余 | 995 | 1 | 根目录属性及其他应用与基础设施 |

## 已有实现与缺口

| 路径或版本 | 已有证据 | 不能由此推出 |
|---|---|---|
| [hepta-neuron 的 PenDigits](../../../codex-rs/hepta-neuron/src/hcsn_pen_phase.rs) | 24 单元的 HCSNPD01，八个原始笔迹点，只读，逐样本零状态 | 已有任意媒体或任意层模型加载器 |
| [QVI](../../../codex-rs/hepta-neuron/src/hcsn_qvi.rs) 与 [连续时间实现](../../../codex-rs/hepta-neuron/src/continuous_time.rs) | 前者为 166 参数、8 个细胞、40 个活动格点和 8 个年龄格点的研究推理，最长 16,384 步 | QVI、相位、当前定价网络可共用模型字节 |
| [训练适配](../../../codex-rs/hepta-automation/src/hcsn_taskflow.rs)、[候选绑定](../../../codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs)、[加载](../../../codex-rs/hepta-agentd/src/hcsn_pen_model.rs) | 已有持久任务、带身份的结果、候选发布通道和只读消费 | 回执能够证明梯度正确、独立净增益或已授权采用 |
| [主树连续边界实验](../../../research/hcsn_audit_20261222/README.md) 和 [移动边界延续](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d6bb277d16ff65ca9af6e193a53b8b6387b49552/research/hcsn_continuation_20261218) | 已有连续信号、多层反传、恢复、因果性与可识别性研究 | 只要采用连续边界就能超过储备池网络 |
| [期限组合、重启和更新](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/112f915f670bee4b1bb50156531bdcd006b264ee/tools/hcsn/hx_strip_20261224) | 已有平滑损失、可逆边界、群体有限样本校正、字符预测与 HIA。前序字符实验在同窗下 HCSN 2.668 位，GRU 2.607，离散表 2.453，越低越好 | 新目录首先提出整个 HCSN，或小语料成绩可以外推到多模态生成 |
| [两阶段到期](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/12ef25af15e40b53b44b277e61d799f670127b4a/tools/hcsn/erlang_flow_20261224/BENCHMARKS.md) | 同一 MNIST 方案，HCSN 写入 97.83%，BP 97.60%，Transformer 98.39%，全连接 98.16%。全连接用时更短 | 同网络内部的加速等于胜过其他可选模型 |

复核时查看了相关 PR [#7284](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7284)、[#8563](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8563)、[#8613](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8613) 和 [#8077](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8077)。抓取时分别为已合并、开放、开放、关闭未合并。这里以钉住的代码树判断是否落在主线。

## 数值复查及集成判断

1. [静态价格](../boundary_channels_20261221/validate.py)重放已有原生观测，80 位原方程参考，9 组物理参数、108 个取值点、19 个十坐标雅可比，11 项通过。价格雅可比最大混合误差 $2.64\times10^{-13}$ 以内。首达概率和贴现首达在界内的单侧斜率约为 −4.14012、−4.44666。未重新编译这份 Rust 观测。
2. [移动边界网络](../fixed_upper_moving_network_20261222/qualify.py)实际重跑 32 个可训练坐标、8 个输入和 12 个初态，208 次目标计算，最大缩放误差 $5.19\times10^{-10}$ 以内。跨块反传最大缩放误差低于 $2\times10^{-17}$。这一套带显式层延迟，新网络按帧内层序前向，不能混用时延结论。
3. 本目录可独立训练、从保存的 HAR 权重推理并核验直接机器码。产品接入仍需为新网络独立登记模型、表格、初态、归一化、精度、因果顺序与检查点版本，冻结同一候选，在独立任务上比较效用与成本，再走接受或拒绝更新、消费和冷恢复。不要把新权重当作旧 HCSNPD01 或 HCSNQ001 解码。此次没有触发服务端采用。
