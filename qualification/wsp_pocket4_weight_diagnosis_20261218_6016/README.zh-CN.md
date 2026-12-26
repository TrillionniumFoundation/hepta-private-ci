# Pocket4 当前权重与收益来源核查

## 结论

2026-12-18 01:23–01:30 EST 的实际只读核查确认：Pocket4 的训练服务存在，但任务计数为 **114 completed、2 failed、0 running、0 admitted**。控制器停在 `HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE`，当前资源原因是 `HOST_FULL_MEMORY_PSI_PRESSURE`。服务进程存活与实际正在训练必须区分。此核查没有执行模型 forward、梯度步骤、实盘订单或在线权重写入。

当前主线是 Laya / ModernBERT 底座和小型 PRICE、ACT/ESCALATE 适配器。它与研究仓库的历史 Fit53 85→48→4 模型、166 个 F64 参数的 HCSNQ001 模型是不同的模型，不能混用 checkpoint 或指标。

## 完整文件身份

以下三项均在 01:30 EST 重新读取完整文件并计算 SHA256，读取前后的 stat 稳定；不只是 safetensors 头部摘要。

| 对象 | 字节数 | SHA256 |
|---|---:|---|
| 当前冻结底座 | 643,835,514 | `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204` |
| 冻结父适配器 | 9,572 | `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73` |
| 最新候选适配器 | 9,988 | `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` |

底座有 170 个张量、321,908,998 个标量（包括温度 buffer）。父适配器有 4 个 F32 张量、2,313 个标量，最新候选有 6 个 F32 张量、2,379 个标量。完整小适配器和原始主机回执保存在私有证据包，Git 中保留身份、聚合结果和复核程序。

对低秩因子应比较有效矩阵 `B_child A_child − B_parent A_parent`，单独比较 A 或 B 范数会受等价缩放影响。用实际保存的 F32 因子重建，有效修改的 Frobenius 范数如下；这些是实数代数近似值，不是完整底座的相对 trust 检查，也不声称与所有 F32 推理舍入次序逐字等价。

| 适配器 | 可编辑有效坐标 | rank 上限 | 相对父适配器的有效修改范数 |
|---|---:|---:|---:|
| scorer.1 | 3,072 | 2 | 0.006038992990 |
| scorer.3 | 768 | 1 | 0.001952419352 |
| act_head.2 | 128 | 1 | 0.001376527637 |

父 ACT 的有效矩阵为零。合计 3,968 个允许修改的矩阵坐标与 2,379 个因子标量是不同计数，均不能当成可独立任意设置的完整模型参数。

最近候选记录 SHA256 为 `4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9`。候选要求独立未来评估；当前未获得 forward trial 是数据窗口/可用性门的结果，不能写成质量试验已失败。

同时观察到可用融合窗口 0、不可用 24，最新记录行情距快照约 44 天；执行服务反复退出，两个控制 socket 不存在。`automatic_trading=false`、canonical owner 未连接。这些是权重之外的实际阻塞；修改参数不能补回缺失行情或消除源端时效问题。本次没有变更上述服务。

## 训练收益的解析拆分

候选的价格校准明确使用**同一批 32 个训练样本**，类别计数为 `[0,5,8,9,5,4,1]`，没有新增独立样本。校准器采用训练先验加中心化模型残差：

\[
\widetilde p_i=\pi+\alpha(p_i-\overline p),\qquad
J(\alpha)=J(0)-\frac{2\alpha C-\alpha^2D}{n}.
\]

其中 `C`、`D` 是候选记录中的二次目标统计量，`alpha` 是有界闭式解。分别对父模型与子模型给予相同校准预算，再比较，可隔离参数更新带来的训练集增益。

| 比较对象 | 同一训练集 mean Brier，越小越好 |
|---|---:|
| 原始子模型概率 | 0.9829790930804314 |
| 仅训练类别先验 | 0.7950361604207759 |
| 父模型 + 相同预算校准，元数据重建 | 0.7949827849186403 |
| 子模型 + 相同预算校准，保存测量与重建一致 | 0.7949825827383402 |

校准子模型相对于先验的增益约 `5.35777e-5`；父模型相对于先验已经有 `5.33755e-5`。**子模型参数更新在相同校准预算下的增量约 `2.02180e-7`**。原始子模型只有 1/32 命中，先验和校准子模型均为 9/32；此处没有新增父模型命中率测量。

这个结果解释了为什么表面训练损失改善不能直接当成权重能力提升。它是对已保存训练统计的解析重建，既不是重新执行 32 行的 forward，也不是对未来金融收益的估计。`Fraction` 精确表示已序列化 binary64 数值；它不会把已舍入的统计量升级成对原始样本的无限精度证明。程序另行验证先验 Brier、闭式最优 alpha、父子样本身份以及已记录子模型 Brier。

## ACT 结构限制与温度作用域

实际安装的 `resident_model.py` SHA256：`5d4c0dc65fd5b765f4f01e949220854a352ef5cb2e984e5551d2470ec4f34cdb`。

- ACT 标签是 `ACT=0 / ESCALATE=1`，目标来自冻结父模型回答是否正确；它不是 BUY/SELL，也不授予交易权限。
- 原层输入 256 维、输出 2 维，rank-one 适配器只允许改变前 64 列，原 bias 不可编辑。64 维 A 对应受限掩码，不是架构维度错误。
- 初始化是固定种子的随机 A 与零 B；父 checkpoint 没有 ACT 张量时保留此初始化。因此有效更新 `BA=0`，但 A、B **不是同时为零**，不存在据此推断的双零梯度死锁。
- 最新 B 两行精确相反，当前有效更新的共同 logit 分量精确为零。ACT–ESCALATE 对比行的 L2 范数约 `0.00194670405`，所以 `|delta(logit_ACT−logit_ESCALATE)| <= 0.001946704054 * ||x[:64]||_2`。这是参数容量界，不是对未读取激活的实际输出变化测量。
- 底座 safetensors 内三个温度 buffer 实际值均为 1。候选记录的 `2688.9150390625` 明确位于 **action_temperature_training_only**，总体正确率校准标志为 false。训练缩放不能当成已经部署的概率温度。

在错误代价 3、升级代价 0.5 的简化损失下，若 `p` 确为当前自然总体上的正确概率，则 ACT 的 Bayes 阈值是 `5/6`。目前概率校准前提不成立，因此不能只调整这个阈值或直接修改训练专用温度来宣称价值修复。

## PRICE-only NDU 与 ACT 的实际目标边界

本轮又重新读取了安装目录的 `model.py`、`resident_train.py`、`resident_training_v2.py`、`resident_action_v2_research.py`、`native.py`。完整 SHA 与此前仓库证明的绑定逐项一致，见 `OBJECTIVE_SOURCE_BINDING.json`。当前 model loader 在允许 inference 前仍要求 upstream `common.py` 的 Git blob 为 `45b5e2a43d437cb50e4ac41320c4c18181749cda`；本轮没有另外 import 或执行该 upstream 包，也没有把加载前的源检查当成模型推理。

现有 native caller 的 utility 输入是 PRICE Brier、固定行、数据与目标身份。对于这个固定且合法的确定求值合同，单独改变 ACT 末层、固定 PRICE 参数和评估行时，PRICE logits、Brier、NDU 输入及递归输出均不变。这是有限编辑的功能依赖结论，不只是某一点上梯度为零；原证明在 `qualification/wsp_checkpoint_graph_audit_20261217_77ebb/price_act_objective_boundary/PRICE_ACT_OBJECTIVE_BOUNDARY_ZH.md`。

因此，纯 ACT 修复应单独测量正确采纳、错误采纳和升级成本。如果将其纳入全局 NDU，必须形成绑定真实结果来源的新目标/episode 合同并独立评估。更换指标名称或调整 ACT 权重不会自动改变当前 PRICE-only 效用。若 ACT 改变未来采样或状态分布，或同时编辑 scorer，则固定评估对象的前提已经改变，必须重新测量 PRICE 和 ACT，不能复用旧 hidden 或旧 Brier。

## 复核

`SOURCE_INPUTS.json` 包含从完整候选记录提取的相关统计，`RESULT.json` 是本目录程序实际生成的结果。只需 Python 标准库与两个已固定 SHA 的私有小适配器：

```bash
python analyze_checkpoint.py --metadata SOURCE_INPUTS.json --parent parent.safetensors --child latest.safetensors --output NEW_RESULT.json
```

现有输出会被拒绝覆盖。实际执行 exit 0；输出重建通过，所有适配器标量有限。仓库 `just fmt` 已尝试，本地执行环境没有 `just`；本次没有 Rust 改动。Python 语法编译通过。

优先修复应为输入时效与未来评估条件、正确概率的独立校准，以及带保留约束的结构化参数编辑。直接编辑具有明确试验价值，但本次数据不足以宣布当前 Laya 已获得未来质量或交易收益提升。
