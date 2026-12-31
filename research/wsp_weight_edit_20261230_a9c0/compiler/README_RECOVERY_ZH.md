# 最新 WSP 编译论文：固定源码、修复与有限复验

## 来源与恢复范围

本次直接核查的一手论文为 Ahmed Bahloul 的 [Weight-Space Programming as Compilation](https://arxiv.org/abs/2612.46094)，2026-12-29 提交。官方源码为 [ahmedehabb/wsp-compiler](https://github.com/ahmedehabb/wsp-compiler)。固定 commit 为 `90f9f4aa60c087e9e13657a148a26fc40fb9c918`，提交时间 2026-12-30 07:50:44 UTC，tree 为 `4b13129b77a9f181a025971686c0e8cc640536b5`。

环境重连后原 `${FORMER_TEMP_ROOT}` 已不可见。本包重新取得 27 个官方文件，逐一验证 Git blob SHA 与长度，并保存 SHA-256。该固定 tree 未截断，未发现 AGENTS.md。原始源码和 MIT LICENSE 保存在 `upstream`，隔离修复副本在 `fixed_upstream`；原始文件未被修改。

旧完整运行文件与 ZIP 没有伪造或重建为历史证据。本包使用新运行编号 `recovery_r1`。新 patch 与旧修复语义一致，但不是旧 patch 的逐字恢复；以本包新 SHA 和新结果为准。

## 这篇工作实际提供什么

作者把已知控制逻辑写成 Python，再确定性生成神经网络参数；splicing 把小网络插入既有网络的槽位，pruning 寻找可移除的 ReLU 单元。此路径没有 SGD，也不要求 LLM 直接写浮点权重。它适合已知、可写明的局部规则，但没有因此解决未知状态表示、目标错配或任意训练模型的电路发现。论文的全部任务分数与 LLM/LoRA 结果不是本包复现范围。

本次仅执行控制策略编译、静态剪枝与 splice；没有下载大模型、调用付费模型、运行通用离散问题 benchmark，也没有训练或修改真实 Hepta checkpoint。

## 两个已复现的 prune 缺陷及修复

| 缺陷 | 官方固定版本的新反例 | 隔离修复结果 |
| --- | --- | --- |
| 正容差把仍活跃的 ReLU 判死 | hidden bias `5e-10`，输入权重 0，输出增益 `1e9`：输出从 `0.5` 变成 `0`，误报一个 dead neuron | 判定改为计算所得 `pre_hi <= 0.0`，该神经元不剪枝，输出仍为 `0.5` |
| 忽略真实激活类型 | `Linear → Tanh → Linear`，hidden bias `-1`：输出从 `-0.7615941559557649` 变成 `0` | 对不支持架构明确拒绝；要求 exact flat Sequential、Linear/ReLU 交替、Linear 结尾和显式 bias |

边界回归覆盖 7 个 hidden bias：`-1e-9,-1e-12,0,1e-12,5e-10,1e-9,2e-9`，修复后均为零输出变化，正值全部不判 dead。Tanh、Sigmoid、LeakyReLU、Identity、Dropout、ReLU6 六类不支持激活均被拒绝，原参数保持不变。

修复只消除这两个已证实错误。NumPy float64 区间计算**没有 outward rounding**，因此报告不再声称严格实数区间证书或对所有输入自动零干扰。dict 无激活元数据，仍按调用方约定解释为 ReLU；上游 dict 返回值会转为 float32，不能把这个接口当作任意 dtype 的逐位保持工具。

## 官方有限例与两个负对照

5 个选定官方测试在原始和修复代码下均通过：thermostat/HVAC、prune-then-splice、连续域 Sequential 剪枝、plain Python MLP/splice、统一 dict/prune/fingerprint。通过 AST 仅执行这些原始函数，保留原文件位置供 inspect 读取；**不是完整 pytest 测试套件通过**。

dead-slot 例采用官方 6→24→24→3 合成 MLP 结构和权重 seed 123。在 64 个 Boolean 角点加 512 个随机输入上，剪枝前后最大输出差为 0；512 个 off-trigger 输入的 splice 前后最大差为 0；128 个 on-trigger 输入均选择指定动作。该结论限定于本次有限样本及已知 dead-slot 构造。

编辑预算必须相对最初原始参数累计：共 843 个参数，original→pruned 改动 318，pruned→spliced 只改 20，但 **original→final 仍改动 318/843 = 37.722%**。只报 20/843 会隐藏剪枝成本。

live-slot min-norm 负对照保持相同结构，在 512 个 off-trigger 输入上最大输出变化为 `0.29282718896865845`，改变 7 次动作，改动 172/843 个参数。低范数槽位本身不是非干扰证书。

## 严格不等式缺陷：明确未修复

对单输入策略分别写 `x[0] > 0.5` 和 `x[0] >= 0.5`，官方编译器生成逐张量相同的权重。在精确输入 `0.5`，两个输出均为 `[5,5]`，argmax 选动作 0；严格比较的 Python 语义应选动作 1。五个邻界输入中 strict 版本错 1 个，inclusive 版本错 0 个。

连续 ReLU logits 的边界 tie 与离散动作选择规则必须明确。这里没有通过调整测试输入避开该点，也没有把该问题计为已修复。First-Passage 命中、reset 和离散事件轨迹可能刻意落在边界，因此 Hepta 集成测试不能仅以一般随机输入的“测度零”理由排除这些状态。

## 对 Hepta Neuron / NDU 的具体映射

这些是研究建议，不是已经定位到真实 checkpoint 的新缺陷：

- **状态表示**：先测冻结表示的可分离/可预测上限；若残差不在读出支持内，编译已知规则不能自动创造缺失的信息。不能用权重范数指纹代替因果定位。
- **First-Passage / Reset**：把命中、离开、重复命中、精确阈值、reset 后第一个状态编成明确事件规则，并保留完整路径级回放。上述 strict/inclusive 负例是集成前必须关闭的语义门。
- **Call/Put 双通道**：对共享状态和通道输出做分离干预，分别量化另一通道及未触发区域的变化；min-norm 不是保持两通道行为的依据。
- **Belief**：已知的归一化/边界规则可以编译，但概率校准和缺失观测必须在冻结数据与评估器上验证；规则插入不等于 belief 估计质量改善。
- **Continuation Q**：已知吸收/continuation 方程可作为参数编辑约束；局部读出修复应同时保留指定特征子空间。特征冻结下无法消除的残差应单独报告。
- **NDU 价值控制**：直接编辑是否采用由完整候选的 NDU 质量门决定，成本从原 checkpoint 计算；需要与相同支持、相同反馈预算的梯度基线比较。该编译器有限例没有证明金融目标提升或全局最优修改。

## 可复核文件与运行环境

`UPSTREAM_MANIFEST.json`、`SOURCE_HASH_VERIFICATION.json` 固定 27 个来源；`prune_recovery_r1.patch` 是唯一源码修改的 diff。`reproduce_recovery_r1.py` 冻结新协议并执行；完整结果、有限输入/输出与三份参数文件在 `recovery_r1`。`COMMAND_RECEIPT.json` 和 stdout/stderr 保留命令、退出码与摘要。

实际运行使用 Python 3.12.16、torch 2.10.0+cpu、NumPy 2.3.5、单个 torch CPU 线程，`grad_enabled=False`，梯度/外部模型调用均为 0。独立新目录可复验；已有 `recovery_r1` 不会被覆盖。原始许可证在两个源码副本内保留。

若仅从 Git 取得 patch/驱动/manifest，在一个新的证据目录中准备固定上游副本后运行：

```bash
git clone https://github.com/ahmedehabb/wsp-compiler.git upstream
git -C upstream checkout 90f9f4aa60c087e9e13657a148a26fc40fb9c918
cp -a upstream fixed_upstream
git -C fixed_upstream apply ../prune_recovery_r1.patch
python -B reproduce_recovery_r1.py
```

驱动会核对所需 27 个原始源码文件的 SHA-256；执行范围仍限定于本包登记的函数和有限样本。

## 公开环境路径导出说明

本文件及 `COMMAND_RECEIPT.json`、`RECOVERY_HISTORY.json`、`recovery_r1/RESULT.json` 是明确标注的公开导出副本：本机执行路径已替换为逻辑占位符，未重跑实验，也未修改执行源码、数值结果或来源固定信息。原始字节与摘要保存在私有审计归档。`RECOVERY_HISTORY.json` 中 `new_result_sha256` 继续指向原始运行结果；公开导出副本具有独立摘要，见 `PUBLIC_PATH_EXPORTS.json`。这个前向提交不声称改写已存在的 Git 历史。
